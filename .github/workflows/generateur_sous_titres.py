#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Ma Minette — Générateur de sous-titres FR à la demande (outil visiteurs, Phase 2).

Lancé MANUELLEMENT depuis GitHub Actions (.github/workflows/generateur-sous-titres.yml) :
le visiteur colle le lien d'une vidéo publique, la propriétaire valide et déclenche,
le robot fabrique les sous-titres FR avec le pipeline existant (Whisper + traduction),
écrit les fichiers téléchargeables (.srt / .vtt / .json du site) dans
site/sous-titres-generes/, met à jour donnees/sous-titres-generes.json (manifeste),
et peut générer une vidéo MP4 avec sous-titres incrustés (sortie artefacts du run).

Garde-fous : vidéo publique uniquement (oEmbed), durée bornée, aucune date inventée,
la vidéo d'origine n'est jamais réhébergée dans le dépôt (limites GitHub/Pages) —
seuls les sous-titres (quelques Ko) sont commités ; le MP4 incrusté part en artefact.

Usage : python3 generateur_sous_titres.py --url "https://youtube.com/watch?v=ID"
        [--titre "Titre"] [--langue auto|tr|en|...] [--sortie srt|video|les-deux]
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import date

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

try:
    import subtitles_collector as sc
except Exception:
    sc = None

DOSSIER_SRT = os.path.join(BASE, "site", "sous-titres-generes")
MANIFESTE = os.path.join(BASE, "donnees", "sous-titres-generes.json")
DOSSIER_SORTIES = os.path.join(BASE, "sorties")
DUREE_MAX_S = 4 * 3600  # 4 h : au-delà, découper en épisodes


def extrait_id(url):
    """ID YouTube depuis un lien (watch/shorts/embed/youtu.be) ou un ID brut."""
    if not url:
        return ""
    url = url.strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", url):
        return url
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})", url)
    return m.group(1) if m else ""


def slugify(s):
    s = unicodedata.normalize("NFC", s or "")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "video"


def fmt_temps(sec, separateur=":"):
    """Secondes -> HH:MM:SS,mmm (srt) ou HH:MM:SS.mmm (vtt)."""
    if sec is None or sec < 0:
        sec = 0
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int(round((sec - int(sec)) * 1000))
    if ms == 1000:
        s += 1
        ms = 0
    sep_ms = "," if separateur == "," else "."
    return "%02d:%02d:%02d%s%03d" % (h, m, s, sep_ms, ms)


def cues_vers_srt(cues):
    lignes = []
    for i, c in enumerate(cues, 1):
        lignes.append(str(i))
        lignes.append("%s --> %s" % (fmt_temps(c[0], ","), fmt_temps(c[1], ",")))
        lignes.append(str(c[2]).strip())
        lignes.append("")
    return "\n".join(lignes)


def cues_vers_vtt(cues):
    lignes = ["WEBVTT", ""]
    for c in cues:
        lignes.append("%s --> %s" % (fmt_temps(c[0], "."), fmt_temps(c[1], ".")))
        lignes.append(str(c[2]).strip())
        lignes.append("")
    return "\n".join(lignes)


def oembed_ok(vid):
    url = ("https://www.youtube.com/oembed?url=" +
           urllib.parse.quote("https://www.youtube.com/watch?v=" + vid, safe="") +
           "&format=json")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200, json.load(r).get("title", "")
    except Exception:
        return False, ""


def duree_video(vid):
    """Durée via yt-dlp plat (métadonnée seule, pas de téléchargement)."""
    try:
        r = subprocess.run(
            [sys.executable, "-m", "yt_dlp", "--skip-download", "--no-warnings",
             "--print", "%(duration)s", "https://www.youtube.com/watch?v=" + vid],
            capture_output=True, text=True, timeout=120)
        return int(float((r.stdout or "0").strip().splitlines()[-1]))
    except Exception:
        return 0


def transcrit(vid, langue):
    """Transcription Whisper multi-langues (auto si langue='auto'). Retourne (cues, langue_detectee)."""
    from faster_whisper import WhisperModel
    tmp = tempfile.mkdtemp(prefix="mmgen_")
    try:
        gabarit = os.path.join(tmp, "audio.%(ext)s")
        url = "https://www.youtube.com/watch?v=" + vid
        r = subprocess.run([sys.executable, "-m", "yt_dlp", "--skip-download",
                            "--no-warnings", "--no-playlist",
                            "-f", "bestaudio/best", "-o", gabarit, url],
                           capture_output=True, text=True, timeout=900)
        fichiers = [os.path.join(tmp, f) for f in os.listdir(tmp)]
        if r.returncode != 0 or not fichiers:
            return None, ""
        modele = WhisperModel("small", device="cpu", compute_type="int8")
        try:
            import faster_whisper.audio as fwa
            if sc is not None and hasattr(sc, "_decode_audio_corrige"):
                fwa.decode_audio = sc._decode_audio_corrige
        except Exception:
            pass
        kwargs = {"vad_filter": True}
        if langue and langue != "auto":
            kwargs["language"] = langue
        segments, info = modele.transcribe(fichiers[0], **kwargs)
        cues = []
        for seg in segments:
            txt = (seg.text or "").strip()
            if txt:
                cues.append([round(float(seg.start), 2), round(float(seg.end), 2), txt])
        detectee = getattr(info, "language", "") or ""
        return (sc.trie_cues(cues) if sc else cues), detectee
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def fabrique_video_incrustee(vid, srt_path, dest):
    """Télécharge la vidéo (<=720p) et incruste les sous-titres via ffmpeg."""
    if not shutil.which("ffmpeg"):
        print("[generateur] ffmpeg absent : vidéo incrustée impossible ici.", flush=True)
        return False
    tmp = tempfile.mkdtemp(prefix="mmvid_")
    try:
        gabarit = os.path.join(tmp, "video.mp4")
        url = "https://www.youtube.com/watch?v=" + vid
        r = subprocess.run([sys.executable, "-m", "yt_dlp", "--no-warnings", "--no-playlist",
                            "-f", "bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[height<=720]/best",
                            "--merge-output-format", "mp4", "-o", gabarit, url],
                           capture_output=True, text=True, timeout=1800)
        if r.returncode != 0 or not os.path.exists(gabarit):
            print("[generateur] téléchargement vidéo en échec.", flush=True)
            return False
        shutil.copyfile(srt_path, os.path.join(tmp, "sous-titres.srt"))
        cmd = ["ffmpeg", "-y", "-i", "video.mp4", "-vf",
               "subtitles=sous-titres.srt:force_style='FontSize=22,PrimaryColour=&HFFFFFF&,OutlineColour=&H80000000&,BorderStyle=3'",
               "-c:a", "copy", "video-st.mp4"]
        r2 = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True, timeout=3600)
        sortie = os.path.join(tmp, "video-st.mp4")
        if r2.returncode != 0 or not os.path.exists(sortie):
            print("[generateur] incrustation ffmpeg en échec.", flush=True)
            return False
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        shutil.copyfile(sortie, dest)
        return True
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True, help="Lien YouTube ou ID vidéo")
    ap.add_argument("--titre", default="", help="Titre pour le nom de fichier (optionnel)")
    ap.add_argument("--langue", default="auto", help="Langue source : auto ou code (tr, en, es...)")
    ap.add_argument("--sortie", default="les-deux", choices=["srt", "video", "les-deux"])
    args = ap.parse_args()

    vid = extrait_id(args.url)
    if not vid:
        print("[generateur] Lien ou ID YouTube invalide.", flush=True)
        return 2
    ok, titre_oembed = oembed_ok(vid)
    if not ok:
        print("[generateur] Vidéo introuvable ou non publique (oEmbed refusé).", flush=True)
        return 2
    titre = args.titre.strip() or titre_oembed or vid
    duree = duree_video(vid)
    if duree and duree > DUREE_MAX_S:
        print("[generateur] Vidéo trop longue (%d s > %d max) : merci de découper." % (duree, DUREE_MAX_S), flush=True)
        return 2
    print("[generateur] %s (%s) — %d s" % (titre, vid, duree), flush=True)

    if sc is None:
        print("[generateur] subtitles_collector.py introuvable (dépôt incomplet).", flush=True)
        return 2

    # 1) Transcription (langue auto par défaut, jamais forcée à tort)
    try:
        cues, detectee = transcrit(vid, args.langue)
    except Exception as e:
        print("[generateur] moteur Whisper indisponible : %s" % e, flush=True)
        cues, detectee = None, ""
    source = "whisper-auto"
    if not cues:
        # Secours : piste de transcription automatique YouTube, quelle que soit la langue
        try:
            cues_auto, etat, _lr = sc.telecharge_piste(vid, ".*", env=None)
        except Exception:
            cues_auto, etat = None, "echec"
        if etat == "ok" and cues_auto:
            cues, source = cues_auto, "youtube-asr"
    if not cues:
        print("[generateur] Aucune piste transcrite (audio inaccessible ou trop court).", flush=True)
        return 1

    # 2) Traduction FR si la source n'est pas déjà française
    lang_src = (detectee or args.langue or "").lower()
    if lang_src and lang_src != "fr" and lang_src != "auto":
        deadline = time.time() + 45 * 60
        cues_fr, ntrad = sc.traduis_cues(cues, deadline=deadline, src=lang_src)
        motif = max(5, len(cues) // 2)
        if ntrad >= motif:
            cues = cues_fr
            source += "+trad-%s" % lang_src
        else:
            print("[generateur] Traduction incomplète (%d/%d cues) : abandon par sécurité." % (ntrad, len(cues)), flush=True)
            return 1
    valide = sc.valide_cues(cues, None)
    if lang_src != "fr" and valide.get("score_fr", 0) < 0.35:
        print("[generateur] Validation FR refusée (score %s) : rien n'est publié." % valide.get("score_fr"), flush=True)
        return 1

    # 3) Écriture des fichiers téléchargeables + manifeste
    slug = slugify(titre)
    nom = "%s-%s" % (slug, vid)
    os.makedirs(DOSSIER_SRT, exist_ok=True)
    srt_path = os.path.join(DOSSIER_SRT, nom + ".srt")
    vtt_path = os.path.join(DOSSIER_SRT, nom + ".vtt")
    json_path = os.path.join(DOSSIER_SRT, nom + ".json")
    with open(srt_path, "w", encoding="utf-8") as f:
        f.write(cues_vers_srt(cues))
    with open(vtt_path, "w", encoding="utf-8") as f:
        f.write(cues_vers_vtt(cues))
    sc.ecris_fichier(cues, source, json_path)

    video_ok = False
    if args.sortie in ("video", "les-deux"):
        dest = os.path.join(DOSSIER_SORTIES, nom + "-st.mp4")
        video_ok = fabrique_video_incrustee(vid, srt_path, dest)

    manifeste = []
    if os.path.exists(MANIFESTE):
        try:
            manifeste = json.load(open(MANIFESTE, encoding="utf-8"))
        except Exception:
            manifeste = []
    manifeste = [m for m in manifeste if m.get("video_id") != vid]
    manifeste.append({
        "video_id": vid,
        "titre": titre,
        "slug": slug,
        "langue_source": lang_src or "inconnue",
        "source": source,
        "date": date.today().isoformat(),
        "nb_cues": len(cues),
        "fichiers": {
            "srt": "site/sous-titres-generes/%s.srt" % nom,
            "vtt": "site/sous-titres-generes/%s.vtt" % nom,
            "json": "site/sous-titres-generes/%s.json" % nom,
        },
        "video_incrustee": (DOSSIER_SORTIES + "/" + nom + "-st.mp4") if video_ok else None,
        "lien": "https://www.youtube.com/watch?v=" + vid,
    })
    os.makedirs(os.path.dirname(MANIFESTE), exist_ok=True)
    with open(MANIFESTE, "w", encoding="utf-8") as f:
        json.dump(manifeste, f, ensure_ascii=False, indent=1)

    print("[generateur] OK : %d cues (%s, source %s) -> %s" % (len(cues), lang_src or "?", source, nom), flush=True)
    print("[generateur] Vidéo incrustée : %s" % ("oui (artefact du run)" if video_ok else "non"), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
