#!/usr/bin/env python3
"""Robot photos des personnes — versions légères hébergées sur le site.

Les photos d'acteurs du catalogue pointent vers des originaux TVmaze
(~700 Ko chacune) : sur téléphone, l'annuaire met une éternité à afficher
les visages. Ce robot télécharge chaque photo, la réduit en JPEG léger
(max 600 px, qualité 74) dans site/images/personnes/ et met à jour le
champ `photo` de donnees/acteurs.json avec le chemin local relatif.
Idempotent : les photos déjà locales ne sont pas retraitées.
En cas d'échec sur une photo, l'URL d'origine est conservée.

Usage : python3 personnes_images.py [--max N]   (défaut : toutes)
"""
import argparse, concurrent.futures, hashlib, io, json, pathlib, re, sys, unicodedata, urllib.request

RACINE = pathlib.Path(__file__).resolve().parent
ACTEURS = RACINE / "donnees" / "acteurs.json"
DOSSIER = RACINE / "site" / "images" / "personnes"
UA = {"User-Agent": "Mozilla/5.0 (Ma Minette robot)"}


def nom_fichier(nom):
    t = unicodedata.normalize("NFKD", nom or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    slug = re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:40] or "personne"
    h = hashlib.sha1((nom or "").encode("utf-8")).hexdigest()[:8]
    return f"personne-{slug}-{h}.jpg"


def traite(a):
    """Retourne (acteur, nouveau_chemin_ou_None)."""
    url = a.get("photo") or ""
    if not url.startswith("http"):
        return a, None
    try:
        from PIL import Image
        req = urllib.request.Request(url, headers=UA)
        raw = urllib.request.urlopen(req, timeout=25).read()
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        if im.width > 600:
            im = im.resize((600, round(im.height * 600 / im.width)))
        DOSSIER.mkdir(parents=True, exist_ok=True)
        nom = nom_fichier(a.get("nom") or "")
        im.save(DOSSIER / nom, "JPEG", quality=74, optimize=True)
        return a, "images/personnes/" + nom
    except Exception as e:
        print(f"  ! photo KO pour {a.get('nom')} : {str(e)[:100]}", flush=True)
        return a, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=0, help="0 = toutes les photos distantes")
    args = ap.parse_args()
    if not ACTEURS.is_file():
        print("ERREUR : acteurs introuvables :", ACTEURS); sys.exit(1)
    acteurs = json.loads(ACTEURS.read_text(encoding="utf-8"))
    if isinstance(acteurs, dict):
        acteurs = acteurs.get("acteurs") or []
    cibles = [a for a in acteurs if isinstance(a, dict) and str(a.get("photo") or "").startswith("http")]
    print(f"Photos distantes à convertir : {len(cibles)}")
    if args.max:
        cibles = cibles[: args.max]
    faites = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        for a, nouveau in ex.map(traite, cibles):
            if nouveau:
                a["photo"] = nouveau
                faites += 1
    if faites:
        ACTEURS.write_text(json.dumps(acteurs, ensure_ascii=False, indent=1), encoding="utf-8")
    deja = sum(1 for a in acteurs if isinstance(a, dict) and str(a.get("photo") or "").startswith("images/"))
    print(f"RAPPORT personnes : {faites} convertie(s) ce passage, {deja} photo(s) locale(s) au total, {len(cibles) - faites} échec(s)/restantes.")


if __name__ == "__main__":
    main()
