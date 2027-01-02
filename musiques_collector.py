#!/usr/bin/env python3
"""Musiques des séries Ma Minette — référencement automatique des bandes-son officielles.

Pour chaque série du catalogue public, le robot cherche les albums officiels
de bande-son (« soundtrack ») sur l'iTunes Search API (source officielle,
sans clé) : titres, artistes, pochettes, aperçus audio 30 s et liens
Apple Music. Les résultats sont classés par série dans donnees/musiques.json :

    {slug: {"titre": ..., "affiche": ..., "maj": ...,
            "albums": [{"titre", "pochette", "annee", "apple",
                        "titres": [{"titre", "artiste", "preview"}]}]}}

Rotation bornée (--max par passage) : les séries jamais traitées d'abord,
puis les plus anciennes (état dans donnees/musiques-etat.json). Une série
retraitée sans aucun album retrouvé garde ses données existantes (on
n'efface jamais une information valide). Non bloquant : en cas d'échec sur
une série, on continue les suivantes.

Options : --max N (séries traitées par passage, défaut 12), --only SLUG (test).
"""
import argparse, datetime, time, json, pathlib, re, sys, unicodedata, urllib.parse, urllib.request

BASE = pathlib.Path("donnees")
OUT_PATH = BASE / "musiques.json"
ETAT_PATH = BASE / "musiques-etat.json"
UA = {"User-Agent": "Mozilla/5.0 (Ma Minette robot; +https://ma-minette-2.pages.dev)"}


def load_json(path, defaut):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return defaut


def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


def api_json(url):
    # iTunes 429 = trop de requêtes : on attend puis on réessaie (2 fois),
    # les données existantes ne sont jamais écrasées par un échec.
    for essai in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode("utf-8", "ignore"))
        except Exception as e:
            if getattr(e, "code", None) == 429 and essai < 2:
                time.sleep(5 * (essai + 1))
                continue
            raise


def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s).strip()


def titres_serie(serie):
    out = []
    for k in ("titre", "titre_en", "titre_fr"):
        t = (serie.get(k) or "").strip()
        if t and t not in out:
            out.append(t)
    return out


EXCLUSIONS = ("tribute", "karaoke", "covers", "cover version", "piano cover")

def album_ok(nom_album, titres_norm):
    """Filtre anti-hors-sujet : le nom de l'album doit contenir le titre
    complet de la série, ou « soundtrack » + un mot significatif du titre.
    Les albums de reprises/hommages (tribute, karaoke, covers…) ne sont pas
    des bandes-son officielles : ils sont écartés."""
    na = norm(nom_album)
    if any(x in na for x in EXCLUSIONS) and "soundtrack" not in na and "orijinal" not in na:
        return False
    for tn in titres_norm:
        if not tn:
            continue
        if tn in na:
            return True
        if "soundtrack" in na or "bande originale" in na or "original series" in na:
            mots = [m for m in tn.split() if len(m) >= 4]
            if mots and all(m in na for m in mots[:2]):
                return True
    return False


def chercher_albums(serie):
    """Albums officiels de bande-son pour une série (iTunes Search API, TR puis US)."""
    titres = titres_serie(serie)
    titres_norm = [norm(t) for t in titres]
    vus, albums = set(), []
    for country in ("tr", "us"):
        for t in titres:
            for terme in (f"{t} soundtrack", f"{t} original soundtrack"):
                q = urllib.parse.urlencode({
                    "term": terme, "media": "music", "entity": "album",
                    "country": country, "limit": 10,
                })
                try:
                    res = api_json(f"https://itunes.apple.com/search?{q}").get("results") or []
                except Exception as e:
                    print("  iTunes KO:", str(e)[:100], flush=True)
                    continue
                for r in res:
                    cid = r.get("collectionId")
                    if not cid or cid in vus:
                        continue
                    if not album_ok(r.get("collectionName") or "", titres_norm):
                        continue
                    vus.add(cid)
                    albums.append(r)
                if albums:
                    break
            if albums:
                break
        if albums:
            break
    return albums[:3]


def titres_album(collection_id):
    q = urllib.parse.urlencode({"id": collection_id, "entity": "song", "limit": 200})
    res = api_json(f"https://itunes.apple.com/lookup?{q}").get("results") or []
    chansons = []
    for r in res:
        if r.get("wrapperType") != "track" or r.get("kind") != "song":
            continue
        chansons.append({
            "titre": (r.get("trackName") or "").strip(),
            "artiste": (r.get("artistName") or "").strip(),
            "preview": r.get("previewUrl") or "",
            "pochette": (r.get("artworkUrl100") or "").replace("100x100bb", "600x600bb"),
            "_disc": r.get("discNumber") or 1,
            "_n": r.get("trackNumber") or 99,
        })
    chansons.sort(key=lambda c: (c["_disc"], c["_n"]))
    for c in chansons:
        c.pop("_disc", None); c.pop("_n", None)
    return [c for c in chansons if c["titre"]]


def cherche_clip(titre, artiste, suffixe=" official video"):
    """Clip officiel YouTube d'une chanson (yt-dlp, recherche bornée).

    On garde la meilleure candidate : titre de la vidéo contenant le nom de
    la chanson, chaîne officielle (vérifiée, « - Topic » de l'artiste, ou
    nom de l'artiste dans la chaîne/le titre), durée réaliste pour un clip.
    Les versions karaoke/cover/lyrics ne sont prises qu'en dernier repli.
    Retourne (video_id, miniature) ou (None, None). Rien n'est inventé :
    seuls des identifiants réellement trouvés sont retournés."""
    import shutil as _sh, subprocess as _sp
    if not _sh.which("yt-dlp"):
        return None, None
    q = f"{titre} {artiste}{suffixe}"
    try:
        r = _sp.run(["yt-dlp", "--flat-playlist", "-J", f"ytsearch5:{q}"],
                    capture_output=True, text=True, timeout=30)
        data = json.loads(r.stdout or "{}")
    except Exception:
        return None, None
    nt = norm(titre)
    mots = [m for m in nt.split() if len(m) >= 3]
    na = norm(artiste)
    meilleur, meilleur_score = None, -1
    for e in data.get("entries") or []:
        vid = e.get("id")
        if not vid:
            continue
        titre_v = norm(e.get("title") or "")
        chaine = e.get("channel") or ""
        chaine_n = norm(chaine)
        duree = e.get("duration") or 0
        if duree and not (40 <= duree <= 1200):
            continue
        score = 0
        if mots and all(m in titre_v for m in mots[:3]):
            score += 4
        elif any(m in titre_v for m in mots):
            score += 2
        if e.get("channel_is_verified"):
            score += 3
        if chaine.rstrip().endswith("- Topic"):
            score += 3
        if na and (na in chaine_n or na.split()[0] in chaine_n):
            score += 2
        if any(x in titre_v for x in ("official", "clip", "music video", "video oficial")):
            score += 1
        if any(x in titre_v for x in ("karaoke", "cover", "nightcore", "lyrics", "instrumental")):
            score -= 3
        if score > meilleur_score:
            meilleur, meilleur_score = e, score
    if meilleur is None or meilleur_score < 3:
        return None, None
    vignette = ""
    thumbs = meilleur.get("thumbnails") or []
    if thumbs:
        vignette = thumbs[-1].get("url") or ""
    return meilleur.get("id"), vignette


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=12)
    ap.add_argument("--max-clips", type=int, default=40)
    ap.add_argument("--only", default=None)
    args = ap.parse_args()

    catalogue = load_json(BASE / "v3-catalogue.json", [])
    if not isinstance(catalogue, list):
        catalogue = []
    series = [s for s in catalogue if isinstance(s, dict) and s.get("id")
              and str(s.get("categorie", "")).upper() not in ("MANGA", "FR", "ASIA")
              and s.get("type") != "film"]
    musiques = load_json(OUT_PATH, {})
    if not isinstance(musiques, dict):
        musiques = {}
    etat = load_json(ETAT_PATH, {})
    if not isinstance(etat, dict):
        etat = {}

    # Rotation : jamais traitées d'abord, puis les plus anciennes.
    def cle_rotation(s):
        d = etat.get(s["id"]) or ""
        return (0 if not d else 1, d)

    series.sort(key=cle_rotation)
    if args.only:
        cibles = [s for s in series if s["id"] == args.only]
    else:
        cibles = series[: args.max]

    auj = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    faites = 0
    for serie in cibles:
        slug = serie["id"]
        titre_affiche = str(serie.get("titre_fr") or serie.get("titre") or slug)
        print(f"Musiques {slug} ({titre_affiche}) ...", flush=True)
        try:
            albums = []
            for r in chercher_albums(serie):
                try:
                    titres = titres_album(r["collectionId"])
                except Exception as e:
                    print("  titres KO:", str(e)[:100], flush=True)
                    titres = []
                if not titres:
                    continue
                pochette = (r.get("artworkUrl100") or "").replace("100x100bb", "600x600bb")
                annee = str(r.get("releaseDate") or "")[:4]
                albums.append({
                    "titre": (r.get("collectionName") or "").strip(),
                    "pochette": pochette,
                    "annee": annee,
                    "apple": r.get("collectionViewUrl") or "",
                    "titres": titres,
                })
            if albums:
                entree = {"titre": titre_affiche, "maj": auj, "albums": albums}
                aff = serie.get("affiche") or ""
                if str(aff).startswith("http"):
                    entree["affiche"] = aff
                musiques[slug] = entree
                nb = sum(len(a["titres"]) for a in albums)
                print(f"  -> {len(albums)} album(s), {nb} titres", flush=True)
            else:
                print("  -> aucun album officiel trouvé (données existantes conservées)", flush=True)
            etat[slug] = auj
            faites += 1
        except Exception as e:
            print(f"  ÉCHEC {slug} (on continue) : {str(e)[:150]}", flush=True)
    # Passe clips : pour les titres sans clip officiel, on cherche le clip
    # YouTube (borné par passage, non bloquant). Les pochettes par titre déjà
    # présentes dans les anciennes données sont complétées au passage.
    try:
        cherches = 0
        # Passe clip garanti par album : chasse renforcee (requetes TR/FR/EN)
        # sur le premier titre sans clip de chaque album sans aucun clip,
        # au plus 12 albums par passage, rotation de 7 jours par marqueur.
        _tentes = 0
        for slug, entree in musiques.items():
            if cherches >= args.max_clips or _tentes >= 12:
                break
            for album in entree.get("albums") or []:
                if cherches >= args.max_clips or _tentes >= 12:
                    break
                if any(t.get("clip") for t in (album.get("titres") or [])):
                    continue
                _cands = [t for t in (album.get("titres") or []) if not t.get("clip")]
                if not _cands:
                    continue
                t = _cands[0]
                _mg = t.get("_clip_garanti_le")
                if _mg:
                    try:
                        if (datetime.date.today() - datetime.date.fromisoformat(str(_mg)[:10])).days < 7:
                            continue
                    except Exception:
                        pass
                _tentes += 1
                _trouv = False
                for suffixe in (" klip", " clip officiel", " official video"):
                    if cherches >= args.max_clips:
                        break
                    cherches += 1
                    vid, vign = cherche_clip(t.get("titre") or "", t.get("artiste") or "", suffixe)
                    if vid:
                        t["clip"] = vid
                        if vign:
                            t["vignette"] = vign
                        t.pop("_noclip", None)
                        _trouv = True
                        break
                t["_clip_garanti_le"] = datetime.date.today().isoformat()
                if _trouv:
                    print(f"  clip garanti trouve ({slug}) : {t.get('titre')}", flush=True)
        for slug, entree in musiques.items():
            if cherches >= args.max_clips:
                break
            for album in entree.get("albums") or []:
                if cherches >= args.max_clips:
                    break
                for t in album.get("titres") or []:
                    if cherches >= args.max_clips:
                        break
                    if not t.get("pochette") and album.get("pochette"):
                        t["pochette"] = album["pochette"]
                    if t.get("clip"):
                        continue
                    _nc = t.get("_noclip")
                    if _nc:
                        try:
                            _d = datetime.date.fromisoformat(str(_nc)[:10])
                            if (datetime.date.today() - _d).days < 30:
                                continue  # déjà cherché il y a moins de 30 jours
                        except Exception:
                            continue
                    cherches += 1
                    vid, vign = cherche_clip(t.get("titre") or "", t.get("artiste") or "")
                    if vid:
                        t["clip"] = vid
                        if vign:
                            t["vignette"] = vign
                    else:
                        t["_noclip"] = datetime.date.today().isoformat()
        if cherches:
            print(f"Clips cherchés ce passage : {cherches}", flush=True)
    except Exception as e:
        print("Passe clips KO (on continue) :", str(e)[:150], flush=True)
    save_json(OUT_PATH, musiques)
    save_json(ETAT_PATH, etat)
    print(f"Musiques : {faites} série(s) traitée(s), {len(musiques)} avec albums.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
