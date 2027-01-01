#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ma Minette — collecteur « Prochainement » (veille actualités -> fiches enrichies).

Lit donnees/veille-actualites.json (titres surveillés, dates SOURCÉES uniquement),
enrichit chaque titre sans jamais inventer :
  - synopsis + première diffusion via l'API publique TVMaze (gratuite, sans clé) ;
  - recherche d'une bande-annonce/teaser officiel sur YouTube (yt-dlp ytsearch),
    avec score de confiance (mots-clés officiel/trailer, chaîne du diffuseur,
    durée plausible) + contrôle oEmbed — le candidat reste marked
    "a_verifier" : avant toute publication, le robot appliquera les contrôles
    habituels (chaîne officielle/partenaire vérifié, métadonnées pays France) ;
  - détection « déjà au catalogue » (titres normalisés vs catalogues locaux).
Écrit donnees/prochainement.json (consommé ensuite par le builder :
section « Prochainement » de l'accueil + page dédiée).

Usage : python3 prochainement_collector.py [--limite N]
"""
import html
import json
import re
import subprocess
import sys
import unicodedata
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent
VEILLE = BASE / "donnees" / "veille-actualites.json"
SORTIE = BASE / "donnees" / "prochainement.json"
CATALOGUES = [
    BASE / "donnees" / "v3-catalogue.json",
    BASE / "catalogue-fr.json",
    BASE / "catalogue-anime.json",
]
DIFFUSEURS_CONNUS = [
    "now", "atv", "show tv", "kanal d", "trt", "star tv", "netflix", "prime video",
    "disney", "hbo", "max", "sony", "t-series", "zee", "colors", "star plus",
    "crunchyroll", "arte", "france tv", "tf1", "m6",
]
MARQUES_OFFICIELLES = [
    "now", "atv", "show-tv", "kanal-d", "trt", "star-tv", "netflix", "prime-video",
    "disney", "hbo", "max", "sony", "rajshri", "shemaroo", "goldmines", "ultra",
    "pen-movies", "pen-studios", "nh-studioz", "t-series", "bhansali", "dharma",
    "yash-raj", "yrf", "maddock", "excel-entertainment", "red-chillies",
    "jio-studios", "crunchyroll", "arte", "france-tv", "tf1", "m6", "zee-tv",
    "zee5", "colors-tv", "star-plus",
]
MOTS_BANDE_ANNONCE = [
    "officiel", "official", "teaser", "trailer", "bande-annonce", "bande annonce",
    "fragman", "tanıtım", "tanitim", "first look", "premier aperçu",
]


def slugify(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def catalogue_titres():
    titres = set()
    for chemin in CATALOGUES:
        if not chemin.exists():
            continue
        try:
            data = json.loads(chemin.read_text(encoding="utf-8"))
        except Exception:
            continue
        items = data if isinstance(data, list) else data.get("series") or data.get("titres") or []
        for s in items:
            if isinstance(s, dict):
                for cle in ("id", "titre", "titre_fr", "titre_en"):
                    v = s.get(cle)
                    if v:
                        titres.add(slugify(str(v)))
    return titres


def http_get_json(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (MaMinetteBot)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def texte_propre(html_txt):
    if not html_txt:
        return ""
    txt = re.sub(r"<[^>]+>", " ", html_txt)
    txt = html.unescape(txt)
    return re.sub(r"\s+", " ", txt).strip()


def cherche_tvmaze(titre, casting=None):
    """Retourne (synopsis, premiered, reseau, affiche) ou des vides."""
    vide = ("", "", "", "")
    try:
        q = urllib.parse.quote(titre)
        res = http_get_json(f"https://api.tvmaze.com/search/shows?q={q}")
    except Exception:
        return vide
    if not res:
        return vide

    def score(entree):
        show = entree.get("show") or {}
        noms = [slugify(show.get("name") or "")]
        noms += [slugify(a.get("name") or "") for a in (show.get("aliases") or [])]
        cible = slugify(titre)
        s = 0
        if cible in noms:
            s += 10
        elif any(cible in n or n in cible for n in noms if n):
            s += 4
        s += int(entree.get("score") or 0)
        return s

    meilleur = max(res, key=score)
    if score(meilleur) < 4:
        return vide
    show = meilleur.get("show") or {}
    prem = show.get("premiered") or ""
    if prem and prem < "2025-01-01":
        return vide  # homonyme ancien (ex. serie de 1992 meme titre qu'un film 2027)
    if casting:
        try:
            cast = http_get_json(f'https://api.tvmaze.com/shows/{show.get("id")}/cast')
            noms_cast = " ".join(
                slugify(((c.get("person") or {}).get("name") or "")) for c in (cast or []))
            if noms_cast.strip() and not any(
                    slugify(n) in noms_cast
                    or slugify(n).split("-")[-1] in noms_cast.split("-")
                    for n in casting):
                return vide  # casting TVMaze incompatible avec la veille : autre oeuvre
        except Exception:
            pass
    reseau = ""
    if show.get("network") and show["network"].get("name"):
        reseau = show["network"]["name"]
    elif show.get("webChannel") and show["webChannel"].get("name"):
        reseau = show["webChannel"]["name"]
    affiche = ""
    if show.get("image") and show["image"].get("medium"):
        affiche = show["image"]["medium"]
    synopsis = texte_propre(show.get("summary") or "")
    if len(synopsis) > 420:
        synopsis = synopsis[:417].rsplit(" ", 1)[0] + "…"
    return synopsis, show.get("premiered") or "", reseau, affiche


def oembed_ok(vid):
    url = "https://www.youtube.com/oembed?url=" + urllib.parse.quote(
        "https://www.youtube.com/watch?v=" + vid, safe=""
    ) + "&format=json"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except Exception:
        return False


def cherche_bande_annonce(titre, diffuseur, categorie=""):
    """ytsearch bornée ; retourne le meilleur candidat ou None (à vérifier ensuite)."""
    requete = f"ytsearch10:{titre} {diffuseur} bande annonce officiel teaser trailer"
    try:
        sortie = subprocess.run(
            ["yt-dlp", "--flat-playlist", "--no-warnings", "--print",
             "%(id)s\\t%(duration)s\\t%(channel)s\\t%(upload_date)s\\t%(title)s", requete],
            capture_output=True, text=True, timeout=90,
        )
    except Exception:
        return None
    candidats = []
    titre_slug = slugify(titre)
    for ligne in (sortie.stdout or "").splitlines():
        p = ligne.split("\\t")
        if len(p) < 5 or not p[0]:
            continue
        vid, duree_s, chaine, date_s, titre_video = p[0], p[1], p[2], p[3], p[4]
        if len(date_s) == 8 and date_s.isdigit() and date_s < "20240101":
            continue  # trop ancien pour une nouveaute 2026/2027 : probable homonyme
        slug_chaine = slugify(chaine)
        jetons = slug_chaine.split("-")
        officiel = any((m in jetons) or ("-" in m and m in slug_chaine)
                       for m in MARQUES_OFFICIELLES)
        if diffuseur and all(j in jetons for j in slugify(diffuseur).split("-") if j):
            officiel = True
        if not officiel:
            continue  # chaine non reconnue comme officielle/partenaire : pas de candidat
        if "film" in (categorie or "").lower() and "anim" not in (categorie or "").lower() \
                and "crunchyroll" in slug_chaine:
            continue  # bande-annonce anime homonyme pour un film live-action
        try:
            duree = int(float(duree_s))
        except Exception:
            duree = 0
        low_titre = titre_video.lower()
        low_chaîne = chaine.lower()
        # Garde-fou anti faux amis (ex. recherche "Centilmen" -> teaser Netflix
        # "The Gentlemen") : le titre cherché, ou ses deux premiers mots,
        # doivent apparaître dans le titre de la vidéo.
        mots = slugify(titre).split("-")
        cle = "-".join(mots[:2]) if len(mots) > 1 else slugify(titre)
        if cle and cle not in slugify(titre_video):
            continue
        score = 0
        if any(m in low_titre for m in MOTS_BANDE_ANNONCE):
            score += 3
        if slugify(titre) in slugify(titre_video) or titre_slug.split("-")[0] in slugify(titre_video):
            score += 2
        if diffuseur and slugify(diffuseur).split("-")[0] in slugify(chaine):
            score += 3
        if any(d in low_chaîne for d in DIFFUSEURS_CONNUS):
            score += 2
        if 20 <= duree <= 360:
            score += 1
        candidats.append((score, vid, titre_video.strip(), chaine.strip(), duree))
    if not candidats:
        return None
    candidats.sort(key=lambda c: -c[0])
    score, vid, titre_video, chaine, duree = candidats[0]
    if score < 4:
        return None
    return {
        "youtube_id": vid,
        "titre": titre_video,
        "chaine": chaine,
        "duree_secondes": duree,
        "score_confiance": score,
        "oembed_ok": oembed_ok(vid),
        "a_verifier": True,
        "lien": f"https://www.youtube.com/watch?v={vid}",
        "note": "Candidat repéré par recherche : officialité et disponibilité France à confirmer avant publication (contrôles robot habituels).",
    }


def main():
    limite = None
    if "--limite" in sys.argv:
        try:
            limite = int(sys.argv[sys.argv.index("--limite") + 1])
        except Exception:
            limite = None
    veille = json.loads(VEILLE.read_text(encoding="utf-8"))
    watchlist = veille.get("watchlist") or []
    # Preservation de l'existant valide (jamais d'ecrasement aveugle) :
    # - les titres presents dans l'ancien prochainement.json mais absents
    #   de la veille sont conserves (union des deux sources) ;
    # - une bande_annonce deja validee (id YouTube en chaine) est conservee
    #   telle quelle ; le candidat de recherche reste dans
    #   bande_annonce_candidate (dict, a_verifier) et n'est jamais publie
    #   directement dans le champ bande_annonce lu par le site ;
    # - si la re-recherche TVMaze rend un synopsis/affiche/premiere vide,
    #   l'ancienne valeur validee est conservee.
    existants = {}
    if SORTIE.exists():
        try:
            _vieux = json.loads(SORTIE.read_text(encoding="utf-8"))
            _vieux_titres = _vieux.get("titres") if isinstance(_vieux, dict) else _vieux
            if isinstance(_vieux_titres, list):
                for _x in _vieux_titres:
                    if isinstance(_x, dict) and _x.get("titre"):
                        existants[_x["titre"]] = _x
        except Exception:
            existants = {}
    _vus = set()
    for _e in watchlist:
        if isinstance(_e, dict) and _e.get("titre"):
            _vus.add(_e["titre"])
    for _titre, _x in existants.items():
        if _titre not in _vus:
            watchlist.append({
                "titre": _titre,
                "categorie": _x.get("categorie", ""),
                "diffuseur": _x.get("diffuseur", ""),
                "maison": _x.get("maison", ""),
                "casting_connu": _x.get("casting_connu") or [],
                "sortie_annoncee": _x.get("sortie_annoncee", "non annoncée"),
                "source": _x.get("source_annonce", ""),
            })
    if limite:
        watchlist = watchlist[:limite]
    au_catalogue = catalogue_titres()
    resultats = []
    for entree in watchlist:
        titre = entree.get("titre", "").strip()
        if not titre:
            continue
        diffuseur = entree.get("diffuseur") or entree.get("plateforme") or ""
        if "film" in (entree.get("categorie") or "").lower():
            # TVMaze ne connait que les series TV : pas de synopsis pour les films
            synopsis, premiered, reseau, affiche = "", "", "", ""
        else:
            synopsis, premiered, reseau, affiche = cherche_tvmaze(titre, entree.get("casting_connu") or [])
        trailer = cherche_bande_annonce(titre, diffuseur, entree.get("categorie") or "")
        _vieux = existants.get(titre) or {}
        if not synopsis and _vieux.get("synopsis"):
            synopsis = _vieux["synopsis"]
        if not affiche and _vieux.get("affiche_tvmaze"):
            affiche = _vieux["affiche_tvmaze"]
        if not premiered and _vieux.get("premiered_tvmaze"):
            premiered = _vieux["premiered_tvmaze"]
        deja = slugify(titre) in au_catalogue
        fiche = {
            "titre": titre,
            "categorie": entree.get("categorie", ""),
            "diffuseur": diffuseur,
            "maison": entree.get("maison", ""),
            "casting_connu": entree.get("casting_connu", []),
            "sortie_annoncee": entree.get("sortie_annoncee", "non annoncée"),
            "source_annonce": entree.get("source", ""),
            "synopsis": synopsis,
            "premiered_tvmaze": premiered,
            "premiered_precision": ("annee" if premiered.endswith("-01-01") else "jour") if premiered else "",
            "reseau_tvmaze": reseau,
            "affiche_tvmaze": affiche,
            "bande_annonce": (_vieux.get("bande_annonce") if isinstance(_vieux.get("bande_annonce"), str) and _vieux.get("bande_annonce") else None),
            "bande_annonce_candidate": trailer,
            "deja_au_catalogue": deja,
            "statut": "disponible" if deja else "en_surveillance",
            "maj": date.today().isoformat(),
        }
        resultats.append(fiche)
        print(f"- {titre} | synopsis={'oui' if synopsis else 'non'} | "
              f"premiered={premiered or '—'} | bande-annonce="
              f"{trailer['youtube_id'] + ' (score ' + str(trailer['score_confiance']) + ')' if trailer else 'aucune retenue'} | "
              f"catalogue={'OUI' if deja else 'non'}")
    SORTIE.write_text(json.dumps(
        {"maj": date.today().isoformat(), "titres": resultats},
        ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n{len(resultats)} fiches écrites dans {SORTIE}")


if __name__ == "__main__":
    main()
