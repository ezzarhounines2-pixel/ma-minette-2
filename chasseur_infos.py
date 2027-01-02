#!/usr/bin/env python3
"""CHASSEUR D'INFOS Ma Minette — robot spécialisé chasse aux informations.

Sources FIABLES uniquement (jamais du web au hasard) :
  - TVmaze API : personnes (photo, naissance, pays), séries (affiche,
    genres, années, chaîne, statut, synopsis, casting + personnages) ;
  - Wikipédia FR puis TR (intro) : biographies des acteurs ;
  - MyMemory : traduction TR/EN -> FR des textes récupérés.
Il ne remplit QUE les champs vides (ou presque vides) : jamais il
n'écrase une information valide. Rotation bornée par passage,
les plus incomplets d'abord. Sans correspondance exacte, il passe
son chemin — aucune info inventée.

Usage : python3 chasseur_infos.py [--max-acteurs 8] [--max-series 5]
"""
import argparse, html, json, pathlib, re, sys, time, unicodedata, urllib.parse, urllib.request

RACINE = pathlib.Path(__file__).resolve().parent
BASE = RACINE / "donnees"
UA = {"User-Agent": "Mozilla/5.0 (Ma Minette robot chasseur d'infos)"}


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.lower().strip()


def api_json(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    for essai in range(3):
        if essai:
            time.sleep(3 * essai * essai)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "ignore"))
        except Exception as e:
            code = getattr(e, "code", None)
            if essai < 2 and (code in (429, 500, 502, 503) or code is None):
                continue
            raise


def traduis(texte, langue_src):
    """Traduction MyMemory courte (limitée ~450 car. par appel)."""
    texte = re.sub(r"\s+", " ", (texte or "")).strip()
    if not texte or langue_src == "fr":
        return texte
    morceaux = [texte[i:i + 450] for i in range(0, len(texte), 450)][:3]
    sortie = []
    for m in morceaux:
        try:
            q = urllib.parse.urlencode({"q": m, "langpair": f"{langue_src}|fr"})
            d = api_json("https://api.mymemory.translated.net/get?" + q, timeout=20)
            t = (d.get("responseData") or {}).get("translatedText") or ""
            if t and "MYMEMORY WARNING" not in t.upper():
                sortie.append(t)
        except Exception:
            pass
        time.sleep(0.2)
    return " ".join(sortie).strip()


def _wiki_titre(nom, langue):
    try:
        q = urllib.parse.urlencode({
            "action": "query", "prop": "extracts", "explaintext": 1, "exintro": 1,
            "redirects": 1, "format": "json", "titles": nom,
        })
        d = api_json("https://%s.wikipedia.org/w/api.php?%s" % (langue, q), timeout=20)
        pages = (d.get("query") or {}).get("pages") or {}
        for p in pages.values():
            txt = (p.get("extract") or "").strip()
            if txt:
                return txt[:1200], "https://%s.wikipedia.org/wiki/%s" % (langue, urllib.parse.quote(nom.replace(" ", "_")))
    except Exception:
        pass
    return "", ""


def wiki_intro(nom, langue):
    txt, url = _wiki_titre(nom, langue)
    if txt:
        return txt, url
    try:
        q = urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": nom, "srlimit": 3, "format": "json"})
        d = api_json("https://%s.wikipedia.org/w/api.php?%s" % (langue, q), timeout=20)
        for res in (d.get("query") or {}).get("search") or []:
            titre = res.get("title") or ""
            if titre and norm(titre).replace("-", " ")[:12] == norm(nom).replace("-", " ")[:12]:
                return _wiki_titre(titre, langue)
    except Exception:
        pass
    return "", ""


def tvmaze_people(nom):
    try:
        d = api_json("https://api.tvmaze.com/search/people?q=" + urllib.parse.quote(nom), timeout=20)
    except Exception:
        return None
    cible = norm(nom)
    for res in d:
        pers = res.get("person") or {}
        if norm(pers.get("name")) == cible:
            return pers
    return None


def tvmaze_show(titre):
    try:
        d = api_json("https://api.tvmaze.com/search/shows?q=" + urllib.parse.quote(titre), timeout=20)
    except Exception:
        return None
    cible = norm(titre)
    for res in d:
        show = res.get("show") or {}
        if norm(show.get("name")) == cible:
            return show
    return None


def sans_html(html_txt):
    t = re.sub(r"<[^>]+>", " ", html_txt or "")
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def champ_vide(v):
    return v is None or (isinstance(v, str) and v.strip() in ("", "[]")) or (isinstance(v, list) and len(v) == 0)


def chasse_acteurs(acteurs, cat, max_n, rapport):
    def priorite(a):
        bio = (a.get("bio") or "").strip()
        score = 0
        if not bio: score += 4
        elif len(bio) < 200: score += 2
        if not a.get("naissance"): score += 1
        if not a.get("photo"): score += 2
        return -score
    cibles = [a for a in acteurs if isinstance(a, dict) and a.get("nom")
              and (priorite(a) < 0)]
    mentions = {}
    for s in cat:
        if not isinstance(s, dict): continue
        cast_n = norm(s.get("casting") if isinstance(s.get("casting"), str) else " ".join(s.get("casting") or []))
        if cast_n:
            for a in acteurs:
                if isinstance(a, dict) and a.get("nom") and len(norm(a["nom"])) >= 8 and norm(a["nom"]) in cast_n:
                    mentions[a["nom"]] = mentions.get(a["nom"], 0) + 1
    cibles.sort(key=lambda a: (1 if a.get("_chasseur_vu") else 0, -mentions.get(a.get("nom"), 0), priorite(a), (a.get("nom") or "").lower()))
    for a in cibles[:max_n]:
        nom = a["nom"]
        try:
            pers = tvmaze_people(nom); time.sleep(0.35)
            if pers:
                if champ_vide(a.get("photo")) and (pers.get("image") or {}).get("original"):
                    a["photo"] = pers["image"]["original"]; a["photo_source"] = "TVmaze"; rapport["photos"] += 1
                if champ_vide(a.get("naissance")) and pers.get("birthday"):
                    a["naissance"] = pers["birthday"]; rapport["naissances"] += 1
                _pays = ((pers or {}).get("country") or {}).get("name")
                if champ_vide(a.get("pays")) and _pays:
                    a["pays"] = _pays; rapport["pays"] += 1
                if pers and champ_vide(a.get("source_tvmaze")) and pers.get("id"):
                    a["source_tvmaze"] = "https://www.tvmaze.com/people/%s/%s" % (pers["id"], nom.lower().replace(" ", "-"))
            if len((a.get("bio") or "").strip()) < 200:
                txt, url = wiki_intro(nom, "fr")
                if txt and len(txt) > len((a.get("bio") or "").strip()):
                    a["bio"] = txt; a["bio_langue"] = "fr"; a["bio_source"] = "Wikipédia (fr)"; a["bio_url"] = url; rapport["bios_fr"] += 1
                else:
                    txt, url = wiki_intro(nom, "tr"); time.sleep(0.6)
                    if txt:
                        tr = traduis(txt, "tr")
                        if tr and len(tr) >= 40 and len(tr) > len((a.get("bio") or "").strip()):
                            a["bio"] = tr; a["bio_langue"] = "fr"; a["bio_source"] = "Wikipédia (tr)"; a["bio_url"] = url; rapport["bios_traduites"] += 1
                        else:
                            rapport["bios_tr_non_traduites"] = rapport.get("bios_tr_non_traduites", 0) + 1
            if not (a.get("bio") or "").strip():
                a["_chasseur_vu"] = time.strftime("%Y-%m-%d")
            print(f"  acteur OK : {nom}", flush=True)
        except Exception as e:
            print(f"  ! acteur {nom} : {str(e)[:120]}", flush=True)
        time.sleep(0.5)


def chasse_series(cat, max_n, rapport):
    def priorite(s):
        score = 0
        if champ_vide(s.get("casting")): score += 3
        if champ_vide(s.get("synopsis")): score += 2
        if champ_vide(s.get("affiche")): score += 2
        return -score
    def _exclue(s):
        return str(s.get("categorie", "")).upper() in ("MANGA", "FR", "ASIA") or s.get("type") == "film"
    cibles = [s for s in cat if isinstance(s, dict) and s.get("titre") and priorite(s) < 0 and not _exclue(s)]
    cibles.sort(key=lambda s: (priorite(s), -len(s.get("episodes") or [])))
    for s in cibles[:max_n]:
        titre = s["titre"]
        try:
            show = s.get("tvmaze_id") and None
            if s.get("tvmaze_id"):
                try: show = api_json("https://api.tvmaze.com/shows/%s" % s["tvmaze_id"], timeout=20)
                except Exception: show = None
            if not show:
                show = tvmaze_show(titre)
            time.sleep(0.2)
            if not show:
                print(f"  série sans correspondance TVmaze : {titre}"); continue
            if champ_vide(s.get("tvmaze_id")) and show.get("id"):
                s["tvmaze_id"] = show["id"]
            if champ_vide(s.get("affiche")) and (show.get("image") or {}).get("original"):
                s["affiche"] = show["image"]["original"]; rapport["affiches"] += 1
            if champ_vide(s.get("genre")) and show.get("genres"):
                s["genre"] = show["genres"]; rapport["genres"] += 1
            if champ_vide(s.get("annees")) and show.get("premiered"):
                a1 = show["premiered"][:4]; a2 = (show.get("ended") or "")[:4]
                s["annees"] = f"{a1}–{a2}" if a2 else f"{a1}–"; rapport["annees"] += 1
            if champ_vide(s.get("statut")) and show.get("status"):
                s["statut"] = "En cours" if show["status"] == "Running" else ("Terminée" if show["status"] == "Ended" else s.get("statut", ""))
                rapport["statuts"] += 1
            if champ_vide(s.get("chaine")):
                ch = (show.get("network") or show.get("webChannel") or {}).get("name")
                if ch: s["chaine"] = ch; rapport["chaines"] += 1
            if champ_vide(s.get("casting")) and show.get("id"):
                try:
                    cast = api_json("https://api.tvmaze.com/shows/%s/cast" % show["id"], timeout=25)
                    noms = []
                    for item in cast[:12]:
                        pn = ((item.get("person") or {}).get("name") or "").strip()
                        cn = ((item.get("character") or {}).get("name") or "").strip()
                        if pn: noms.append(f"{pn} ({cn})" if cn else pn)
                    if noms:
                        s["casting"] = ", ".join(noms); rapport["castings"] += 1
                except Exception:
                    pass
                time.sleep(0.2)
            if champ_vide(s.get("synopsis")) and show.get("summary"):
                resumes_en = sans_html(show["summary"])[:700]
                fr = traduis(resumes_en, "en")
                if fr and len(fr) >= 60:
                    s["synopsis"] = fr; rapport["synopsis"] += 1
            print(f"  série OK : {titre}", flush=True)
        except Exception as e:
            print(f"  ! série {titre} : {str(e)[:120]}", flush=True)
        time.sleep(0.2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-acteurs", type=int, default=8)
    ap.add_argument("--max-series", type=int, default=5)
    args = ap.parse_args()
    rapport = {k: 0 for k in ("photos", "naissances", "pays", "bios_fr", "bios_traduites", "bios_tr",
                               "affiches", "genres", "annees", "statuts", "chaines", "castings", "synopsis")}

    p_acteurs = BASE / "acteurs.json"
    brut = json.loads(p_acteurs.read_text(encoding="utf-8"))
    acteurs = brut.get("acteurs") if isinstance(brut, dict) else brut
    if not isinstance(acteurs, list):
        print("ERREUR : acteurs.json illisible"); sys.exit(1)
    avant_a = sum(1 for a in acteurs if isinstance(a, dict) and (a.get("bio") or "").strip())
    cat = json.loads((BASE / "v3-catalogue.json").read_text(encoding="utf-8"))
    chasse_acteurs(acteurs, cat, args.max_acteurs, rapport)
    p_acteurs.write_text(json.dumps(brut, ensure_ascii=False, indent=1), encoding="utf-8")
    apres_a = sum(1 for a in acteurs if isinstance(a, dict) and (a.get("bio") or "").strip())
    print(f"Acteurs avec bio : {avant_a} -> {apres_a}", flush=True)

    p_cat = BASE / "v3-catalogue.json"
    avant_c = sum(1 for s in cat if isinstance(s, dict) and not champ_vide(s.get("casting")))
    avant_s = sum(1 for s in cat if isinstance(s, dict) and not champ_vide(s.get("synopsis")))
    chasse_series(cat, args.max_series, rapport)
    p_cat.write_text(json.dumps(cat, ensure_ascii=False, indent=1), encoding="utf-8")
    apres_c = sum(1 for s in cat if isinstance(s, dict) and not champ_vide(s.get("casting")))
    apres_s = sum(1 for s in cat if isinstance(s, dict) and not champ_vide(s.get("synopsis")))
    print(f"Séries avec casting : {avant_c} -> {apres_c} | avec synopsis : {avant_s} -> {apres_s}", flush=True)
    print("RAPPORT chasseur d'infos :", json.dumps(rapport, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
