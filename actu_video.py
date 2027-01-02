#!/usr/bin/env python3
"""Vidéos d'actus Ma Minette — génération automatique par le robot.

Pour chaque actualité sans vidéo, le robot :
1. choisit les meilleures images (stills d'épisodes TVmaze de la série,
   sinon photo de l'acteur mentionné dans donnees/acteurs.json, sinon affiche) ;
2. lit l'essentiel de l'article à voix haute (Edge TTS, voix fr-FR-DeniseNeural —
   femme, tono chaleureux et familier, sans répéter : titre puis phrases dans l'ordre) ;
3. compose une vidéo verticale (cartes image + titre/texte, zooms lents façon
   magazine vidéo) synchronisée sur la voix, segment par segment ;
4. écrit site/videos/actu-<slug-du-titre>-<hash8>.mp4 (nom stable, indépendant
   de la position de l'article dans la liste) et met à jour donnees/actu-videos.json ;
5. choisit aussi une belle image de repli par actu (still TVmaze récent, sinon photo
   d'acteur mentionné, sinon affiche) dans donnees/actu-images.json (clé = titreFr),
   pour les actus dont la vidéo n'est pas encore générée.

Options : --max N (nb max de nouvelles vidéos par passage, défaut 4),
 --only IDX (une seule actu, pour tests), --force (régénérer même si existante),
 --width PX (largeur vidéo, défaut 720 ; hauteur = largeur * 16/9).
Dépendances : ffmpeg (préinstallé sur les runners Ubuntu), Pillow, edge-tts.
Idempotent : une actu déjà générée (fichier + index) est sautée sauf --force.
Non bloquant côté workflow : en cas d'échec sur une actu, on continue les suivantes.
"""
import argparse, asyncio, collections, datetime, hashlib, json, pathlib, re, shutil, subprocess, sys, tempfile, unicodedata, urllib.parse, urllib.request

BASE = pathlib.Path("donnees")
OUT_DIR = pathlib.Path("site/videos")
INDEX_PATH = BASE / "actu-videos.json"
IMG_DIR = pathlib.Path("site/images/actu")
VOICE = "fr-FR-DeniseNeural"
SERIF_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SANS_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SANS_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"

def ffexe():
    w = shutil.which("ffmpeg")
    if w: return w
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"

FF = ffexe()

def load_json(path, defaut):
    try: return json.loads(path.read_text())
    except Exception: return defaut

def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n")

def duration_of(path):
    r = subprocess.run([FF, "-i", str(path)], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", r.stderr or "")
    if not m: return 5.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))

def nom_fichier(titre):
    """Nom de fichier stable d'une actu : slug du titre + hash court.

    Indépendant de la position de l'article dans actualites.json : si le
    collecteur ajoute un article en tête de liste, les vidéos déjà générées
    gardent leur bon nom (aucune actu ne récupère la vidéo d'une autre)."""
    t = unicodedata.normalize("NFKD", titre or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    slug = re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:40] or "actu"
    h = hashlib.sha1((titre or "").encode("utf-8")).hexdigest()[:8]
    return f"actu-{slug}-{h}.mp4"

def phrases(txt):
    if isinstance(txt, list): txt = " ".join(str(x) for x in txt)
    txt = re.sub(r"\s+", " ", str(txt or "")).strip()
    if not txt: return []
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", txt) if len(s.strip()) > 25]

def api_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return json.loads(urllib.request.urlopen(req, timeout=25).read())

IMG_CACHE = {}
def download_img(url):
    if not url: return None
    if url in IMG_CACHE: return IMG_CACHE[url]
    try:
        from PIL import Image
        import io
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        raw = urllib.request.urlopen(req, timeout=25).read()
        im = Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception as e:
        print("image illisible:", str(url)[:80], str(e)[:80], flush=True)
        im = None
    IMG_CACHE[url] = im
    return im

def variante_legere(url, cle):
    """Télécharge l'image, la réduit en JPEG léger (max 900 px, qualité 74)
    dans site/images/actu/ et retourne le chemin relatif au site.
    En cas d'échec, retourne l'URL d'origine (jamais d'image inventée)."""
    if not url or not str(url).startswith("http"):
        return url
    try:
        im = download_img(url)
        if im is None:
            return url
        im = im.copy()
        if im.width > 900:
            im = im.resize((900, round(im.height * 900 / im.width)))
        IMG_DIR.mkdir(parents=True, exist_ok=True)
        nom = nom_fichier(cle).replace(".mp4", ".jpg")
        im.save(IMG_DIR / nom, "JPEG", quality=74, optimize=True)
        return "images/actu/" + nom
    except Exception as e:
        print("variante_legere KO:", str(e)[:120], flush=True)
        return url

def stills_pour(serie):
    """Stills d'épisodes TVmaze pour une série du catalogue (récents d'abord)."""
    if not serie: return []
    tid = serie.get("tvmaze_id")
    if not tid:
        try:
            q = urllib.parse.quote(serie.get("titre") or "")
            res = api_json(f"https://api.tvmaze.com/search/shows?q={q}")
            titre = (serie.get("titre") or "").lower()
            for r in res:
                if (r["show"].get("name") or "").lower() == titre:
                    tid = r["show"]["id"]; break
            if not tid and res: tid = res[0]["show"]["id"]
        except Exception as e:
            print("recherche TVmaze KO:", str(e)[:100], flush=True); return []
    if not tid: return []
    try:
        eps = api_json(f"https://api.tvmaze.com/shows/{tid}/episodes")
    except Exception as e:
        print("épisodes TVmaze KO:", str(e)[:100], flush=True); return []
    urls = []
    for e in eps:
        im = e.get("image") or {}
        u = im.get("original") or im.get("medium")
        if u and u not in urls: urls.append(u)
    return list(reversed(urls))

def tts_save(text, path):
    import edge_tts
    async def _run():
        await edge_tts.Communicate(text, VOICE).save(str(path))
    asyncio.run(_run())

def cover(img, w, h, focus_y=0.35):
    iw, ih = img.size
    scale = max(w / iw, h / ih)
    nw, nh = max(w, int(iw * scale + 0.5)), max(h, int(ih * scale + 0.5))
    im = img.resize((nw, nh))
    x = (nw - w) // 2
    y = int((nh - h) * focus_y)
    return im.crop((x, y, x + w, y + h))

def wrap(draw, text, font, max_w):
    words = text.split()
    lines, cur = [], ""
    for wd in words:
        test = (cur + " " + wd).strip()
        if draw.textlength(test, font=font) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur); cur = wd
    if cur: lines.append(cur)
    return lines

def render_card(img, kicker, titre, texte, w, h, out_png):
    from PIL import Image, ImageDraw, ImageFont
    scale = w / 720.0
    def font(path, size):
        try: return ImageFont.truetype(path, max(8, int(size * scale)))
        except Exception: return ImageFont.load_default()
    if img is None:
        card = Image.new("RGB", (w, h), (24, 10, 16))
    else:
        card = cover(img, w, h)
    dr = ImageDraw.Draw(card, "RGBA")
    # voile dégradé bas
    for yy in range(h):
        if yy > h * 0.45:
            a = int(235 * ((yy - h * 0.45) / (h * 0.55)))
            dr.line([(0, yy), (w, yy)], fill=(8, 4, 8, a))
    # badge haut gauche
    f_badge = font(SANS_BOLD, 21)
    badge = "L'ACTU EN VIDEO"
    bw = dr.textlength(badge, font=f_badge) + 36 * scale
    dr.rounded_rectangle([24 * scale, 24 * scale, 24 * scale + bw, 24 * scale + 46 * scale], radius=23 * scale, fill=(8, 4, 4, 150), outline=(232, 199, 102, 200), width=max(1, int(2 * scale)))
    dr.text((42 * scale, 34 * scale), badge, font=f_badge, fill=(232, 199, 102, 255))
    y = h - 470 * scale
    if kicker:
        dr.text((34 * scale, y), kicker.upper(), font=font(SANS_BOLD, 23), fill=(232, 199, 102, 255))
        y += 44 * scale
    if titre:
        f_t = font(SERIF_BOLD, 47)
        for ln in wrap(dr, titre, f_t, w - 68 * scale)[:4]:
            dr.text((34 * scale, y), ln, font=f_t, fill=(255, 255, 255, 255))
            y += 58 * scale
        y += 10 * scale
    if texte:
        f_x = font(SANS_REG, 31)
        for ln in wrap(dr, texte, f_x, w - 68 * scale)[:7]:
            dr.text((34 * scale, y), ln, font=f_x, fill=(245, 239, 226, 255))
            y += 44 * scale
    card.save(out_png)

def build_video(actu, idx, images, width, work):
    """images: liste de PIL Images (repli dégradé si vide). Retourne (path, durée totale)."""
    h = int(width * 16 / 9)
    sents = phrases(actu.get("texteFr"))
    titre = actu.get("titreFr") or actu.get("titre") or ""
    segs_txt = []
    if sents:
        segs_txt.append((titre + ". " if titre else "") + sents[0])
        if len(sents) > 1: segs_txt.append(" ".join(sents[1:3]))
        if len(sents) > 3: segs_txt.append(" ".join(sents[3:5]))
    else:
        segs_txt.append(titre)
    outro = f"Retrouvez l'article complet ci-dessous. Source : {actu.get('source') or 'Ma Minette'}, le {actu.get('date') or ''}."
    segs_txt.append(outro)
    kickers = ["L'actu en vidéo", "L'essentiel", "L'essentiel", "À lire ci-dessous"]
    seg_files, aud_files, total = [], [], 0.0
    for si, txt in enumerate(segs_txt):
        if not txt.strip(): continue
        aud = work / f"seg{si}.mp3"
        tts_save(txt, aud)
        aud_files.append(aud)
        dur = duration_of(aud) + (0.9 if si == len(segs_txt) - 1 else 0.45)
        total += dur
        img = images[si % len(images)] if images else None
        png = work / f"card{si}.png"
        if si == 0:
            render_card(img, kickers[min(si, 3)], titre, sents[0] if sents else "", width, h, png)
        elif si == len(segs_txt) - 1:
            render_card(img, kickers[3], "Bonne lecture", outro, width, h, png)
        else:
            render_card(img, kickers[min(si, 3)], "", txt, width, h, png)
        frames = max(60, int(dur * 30))
        z = f"z=1+0.10*on/{frames-1}" if si % 2 == 0 else f"z=1.10-0.10*on/{frames-1}"
        out = work / f"vseg{si}.mp4"
        subprocess.run([FF, "-y", "-i", str(png), "-vf",
                        f"zoompan={z}:d={frames}:s={width}x{h}:fps=30,format=yuv420p",
                        "-c:v", "libx264", "-preset", "veryfast", "-crf", "30", str(out)],
                       check=True, capture_output=True)
        seg_files.append(out)
    lst = work / "vlist.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in seg_files))
    joined_v = work / "joined.mp4"
    subprocess.run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                    "-c:v", "copy", str(joined_v)], check=True, capture_output=True)
    alst = work / "alist.txt"
    alst.write_text("".join(f"file '{p.resolve()}'\n" for p in aud_files))
    joined_a = work / "joined.m4a"
    subprocess.run([FF, "-y", "-f", "concat", "-safe", "0", "-i", str(alst),
                    "-c:a", "aac", "-b:a", "64k", str(joined_a)], check=True, capture_output=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    final = OUT_DIR / nom_fichier(titre)
    subprocess.run([FF, "-y", "-i", str(joined_v), "-i", str(joined_a),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy",
                    "-movflags", "+faststart", str(final)], check=True, capture_output=True)
    return final, duration_of(final)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max", type=int, default=4)
    ap.add_argument("--only", type=int, default=None)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--width", type=int, default=720)
    args = ap.parse_args()

    catalogue = load_json(BASE / "v3-catalogue.json", [])
    actualites = load_json(BASE / "actualites.json", [])
    acteurs_list = load_json(BASE / "acteurs.json", [])
    index = load_json(INDEX_PATH, {})
    if not isinstance(index, dict): index = {}
    by_id = {s.get("id"): s for s in catalogue if isinstance(s, dict) and s.get("id")}
    photo_by_nom = {a.get("nom"): a.get("photo") for a in acteurs_list
                    if isinstance(a, dict) and a.get("nom") and a.get("photo")}

    cibles = []
    for idx, a in enumerate(actualites if isinstance(actualites, list) else []):
        if args.only is not None and idx != args.only: continue
        cle = a.get("titreFr") or a.get("titre") or ""
        f = OUT_DIR / nom_fichier(cle)
        if cle and cle in index and f.exists() and not args.force: continue
        cibles.append(idx)
    cibles = cibles[: args.max] if args.only is None else cibles

    fabriquees = 0
    with tempfile.TemporaryDirectory() as td:
        work = pathlib.Path(td)
        for idx in cibles:
            a = actualites[idx]
            print(f"Actu {idx} : {(a.get('titreFr') or '')[:70]}", flush=True)
            try:
                serie = by_id.get(a.get("series") or "")
                urls = []
                for u in stills_pour(serie)[:3]:
                    if u not in urls: urls.append(u)
                blob = ((a.get("titreFr") or "") + " " + (a.get("titre") or "") + " " + " ".join(a.get("texteFr") or []))
                for nm, ph in photo_by_nom.items():
                    if nm in (a.get("acteurs") or []) or nm in blob:
                        if ph not in urls: urls.append(ph)
                        if len(urls) >= 3: break
                if serie and serie.get("affiche") and serie["affiche"] not in urls:
                    urls.append(serie["affiche"])
                images = [download_img(u) for u in urls]
                images = [im for im in images if im is not None]
                sub = work / f"a{idx}"; sub.mkdir(exist_ok=True)
                final, duree = build_video(a, idx, images, args.width, sub)
                index[a.get("titreFr") or a.get("titre") or str(idx)] = {
                    "fichier": "videos/" + nom_fichier(a.get("titreFr") or a.get("titre") or ""),
                    "duree": round(duree, 1),
                    "genere_le": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "titre": a.get("titreFr") or a.get("titre") or "",
                }
                save_json(INDEX_PATH, index)
                fabriquees += 1
                print(f"  -> {final} ({final.stat().st_size} octets, {duree:.1f}s)", flush=True)
            except Exception as e:
                print(f"  ÉCHEC actu {idx} (on continue) : {str(e)[:200]}", flush=True)
    # Images de repli (actus sans vidéo encore) : une belle image par actu,
    # écrite dans donnees/actu-images.json (clé = titreFr). Idempotent : une
    # actu déjà couverte n'est pas recalculée.
    try:
        images_path = BASE / "actu-images.json"
        images_map = load_json(images_path, {})
        if not isinstance(images_map, dict): images_map = {}
        cache_stills, modifie = {}, False
        for idx, a in enumerate(actualites if isinstance(actualites, list) else []):
            cle = a.get("titreFr") or a.get("titre") or ""
            if not cle: continue
            _exist = images_map.get(cle) or ""
            if _exist.startswith("images/actu/"): continue
            if _exist.startswith("http"):
                # ancienne entrée lourde (original TVmaze) : on la convertit
                _leg = variante_legere(_exist, cle)
                if _leg != _exist:
                    images_map[cle] = _leg; modifie = True
                continue
            serie = by_id.get(a.get("series") or "")
            url = ""
            if serie is not None:
                sid = serie.get("id")
                if sid not in cache_stills:
                    try: cache_stills[sid] = stills_pour(serie)
                    except Exception: cache_stills[sid] = []
                st = cache_stills[sid]
                if st: url = st[idx % len(st)]
            if not url:
                blob = ((a.get("titreFr") or "") + " " + (a.get("titre") or "") + " " + " ".join(a.get("texteFr") or []))
                for nm, ph in photo_by_nom.items():
                    if nm in (a.get("acteurs") or []) or nm in blob:
                        url = ph; break
            if not url and serie and str(serie.get("affiche") or "").startswith("http"):
                url = serie["affiche"]
            if url:
                images_map[cle] = variante_legere(url, cle); modifie = True
        if modifie: save_json(images_path, images_map)
        print(f"Images d'actus : {len(images_map)} actus couvertes.", flush=True)
    except Exception as e:
        print("Images d'actus KO (on continue) :", str(e)[:200], flush=True)

    print(f"Vidéos fabriquées ce passage : {fabriquees} (cibles: {len(cibles)})", flush=True)

if __name__ == "__main__":
    main()
