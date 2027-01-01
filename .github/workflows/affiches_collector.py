#!/usr/bin/env python3
"""Robot affiches (Phase 1) — complète les séries sans affiche via TVmaze.

Lit donnees/v3-catalogue.json, pour chaque série dont le champ `affiche`
est vide cherche le titre sur TVmaze (recherche par le titre original),
ne retient que les correspondances exactes (nom normalisé sans accents),
remplit `affiche` avec l'image originale TVmaze et sauvegarde le catalogue.
Affiche un rapport : trouvées / introuvables. Jamais d'affiche inventée :
sans correspondance exacte, le champ reste vide et la série est listée.

Usage : python3 affiches_collector.py [--sec]   (--sec = simulation, n'écrit rien)
"""
import json, pathlib, sys, time, unicodedata, urllib.parse, urllib.request

RACINE = pathlib.Path(__file__).resolve().parent
CAT = RACINE / "donnees" / "v3-catalogue.json"


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.lower().strip()


def cherche(titre):
    url = "https://api.tvmaze.com/search/shows?q=" + urllib.parse.quote(titre)
    req = urllib.request.Request(url, headers={"User-Agent": "MaMinetteAffiches/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            resultats = json.load(r)
    except Exception as e:
        print(f"  ! TVmaze erreur pour « {titre} » : {e}")
        return None
    cible = norm(titre)
    for res in resultats:
        show = res.get("show") or {}
        if norm(show.get("name")) == cible and (show.get("image") or {}).get("original"):
            return show["image"]["original"]
    return None


def main():
    simulation = "--sec" in sys.argv
    if not CAT.is_file():
        print("ERREUR : catalogue introuvable :", CAT); sys.exit(1)
    cat = json.loads(CAT.read_text(encoding="utf-8"))
    manquantes = [s for s in cat if not (s.get("affiche") or "").strip()]
    print(f"Séries sans affiche : {len(manquantes)}")
    trouvees, introuvables = [], []
    for s in manquantes:
        titre = (s.get("titre") or "").strip()
        url_img = cherche(titre) if titre else None
        time.sleep(0.15)
        if url_img:
            trouvees.append((s.get("id"), titre, url_img))
            if not simulation:
                s["affiche"] = url_img
            print(f"  OK  {s.get('id')} — « {titre} »")
        else:
            introuvables.append((s.get("id"), titre))
            print(f"  --  {s.get('id')} — « {titre} » : aucune correspondance exacte")
    if not simulation and trouvees:
        CAT.write_text(json.dumps(cat, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"\nCatalogue sauvegardé : {len(trouvees)} affiche(s) ajoutée(s).")
    print(f"\nRAPPORT affiches : {len(trouvees)} trouvée(s), {len(introuvables)} introuvable(s)"
          + (" (simulation, rien écrit)" if simulation else ""))
    if introuvables:
        print("Introuvables :", ", ".join(f"{i} ({t})" for i, t in introuvables))


if __name__ == "__main__":
    main()
