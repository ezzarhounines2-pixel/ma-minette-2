#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Extraction légère des sous-titres français des vidéos du site « Ma Minette ».

Pour chaque épisode confirmé en français (donnees/langues-episodes.json, fr=True,
hors audio doublé), on récupère la piste française existante sur YouTube :
la piste manuelle « fr » si elle existe, sinon la traduction automatique
française fournie par YouTube. On la convertit en cues compacts
[[début_s, fin_s, "texte"], ...] écrits dans site/sous-titres/<série>-<n>.json.
Le lecteur du site affiche ces cues en surimpression, synchronisés via
l'API YouTube (getCurrentTime) : aucun fichier vidéo n'est hébergé et la page
reste légère (un seul petit fichier chargé, pour l'épisode regardé).

Reprise automatique (les fichiers existants sont sautés, sauf --force),
pause de 6 secondes entre vidéos, arrêt propre si YouTube bloque (pause imposée de 12 h partagée)
temporairement (anti-robot). Options : séries en arguments (ids du site),
--limit N (nombre max de vidéos traitées dans ce passage), --force.
"""
import json, os, re, sys, time, urllib.request
from glob import glob

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'donnees')
LANGUES = os.path.join(DATA, 'langues-episodes.json')
OUT_DIR = os.path.join(BASE, 'site', 'sous-titres')
_ALIAS = {'askmemnu': 'askimemnu', 'erkenci': 'erkenci-kus'}  # fichier -> id site

if os.path.isdir('/tmp/ytdlp_pkg'):
    sys.path.insert(0, '/tmp/ytdlp_pkg')
from yt_dlp import YoutubeDL  # noqa: E402


def load_maps():
    """{id_site: {n_str: episode}} à partir de donnees/*-episodes.json."""
    maps = {}
    for path in glob(os.path.join(DATA, '*-episodes.json')):
        name = os.path.basename(path)
        if 'resumes' in name or 'langues' in name:
            continue
        stem = name[:-len('-episodes.json')]
        sid = _ALIAS.get(stem, stem)
        try:
            maps[sid] = json.load(open(path, encoding='utf-8'))
        except Exception:
            pass
    return maps


def convert_json3(data):
    """json3 YouTube -> [[début, fin, texte], ...] compacts.

    Les pistes ASR « roulent » : chaque événement reprend la fin du précédent.
    On retire le préfixe commun aux lignes pour ne garder que le nouveau texte.
    """
    cues, prev_lines = [], []
    for e in data.get('events', []):
        raw = ''.join(s.get('utf8', '') for s in e.get('segs', []))
        lines = [l.strip() for l in raw.split('\n') if l.strip()]
        if not lines:
            continue
        start = round((e.get('tStartMs', 0) or 0) / 1000, 2)
        end = round(((e.get('tStartMs', 0) or 0) + (e.get('dDurationMs', 0) or 0)) / 1000, 2)
        cur = lines[:]
        if prev_lines:
            for k in range(min(len(prev_lines), len(cur)), 0, -1):
                if cur[:k] == prev_lines[-k:]:
                    cur = cur[k:]
                    break
        prev_lines = lines
        if not cur:
            continue
        text = re.sub(r'\s+', ' ', ' '.join(cur)).strip()
        if text:
            cues.append([start, end, text])
    return cues


def pick_fr_url(info):
    """URL json3 de la piste française : manuelle d'abord, sinon auto-traduite."""
    for source in (info.get('subtitles') or {}, info.get('automatic_captions') or {}):
        formats = source.get('fr') or []
        for f in formats:
            if f.get('ext') == 'json3' and f.get('url'):
                return f['url']
    return None


def main():
    _cool = os.path.join(DATA, 'youtube-cooldown.txt')
    try:
        _until = float(open(_cool, encoding='utf-8').read().strip())
    except Exception:
        _until = 0
    if _until > time.time():
        print(f"Pause anti-robot YouTube en cours jusqu'à épuisement du délai ({int(_until - time.time())} s) : aucun appel YouTube, reprise plus tard.", flush=True)
        return
    args = sys.argv[1:]
    wanted = [a for a in args if not a.startswith('--')]
    force = '--force' in args
    limit = None
    if '--limit' in args:
        try:
            limit = int(args[args.index('--limit') + 1])
        except Exception:
            limit = None
    try:
        langues = json.load(open(LANGUES, encoding='utf-8'))
    except Exception:
        print("langues-episodes.json illisible, abandon.")
        return
    maps = load_maps()
    os.makedirs(OUT_DIR, exist_ok=True)
    opts = {'quiet': True, 'no_warnings': True, 'skip_download': True, 'noplaylist': True}
    total = ok = no_track = err = 0
    with YoutubeDL(opts) as ydl:
        for sid in sorted(langues):
            if wanted and sid not in wanted:
                continue
            for n_str in sorted(langues[sid], key=lambda x: int(x) if str(x).isdigit() else 0):
                info_lang = langues[sid][n_str] or {}
                if not info_lang.get('fr') or info_lang.get('fr_kind') == 'audio-fr':
                    continue
                out_path = os.path.join(OUT_DIR, f"{sid}-{n_str}.json")
                if not force and os.path.exists(out_path):
                    continue
                ep = (maps.get(sid) or {}).get(n_str) or {}
                vid = ep.get('id')
                if not vid:
                    continue
                if limit is not None and total >= limit:
                    break
                total += 1
                try:
                    info = ydl.extract_info(f'https://www.youtube.com/watch?v={vid}', download=False)
                    url = pick_fr_url(info)
                    if not url:
                        no_track += 1
                        print(f"[{total}] {sid} ép{n_str} {vid} -> pas de piste FR téléchargeable", flush=True)
                        continue
                    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
                    data = json.load(urllib.request.urlopen(req, timeout=30))
                    cues = convert_json3(data)
                    if not cues:
                        no_track += 1
                        print(f"[{total}] {sid} ép{n_str} {vid} -> piste FR vide", flush=True)
                        continue
                    payload = {'v': 1, 'lang': 'fr', 'cues': cues}
                    with open(out_path, 'w', encoding='utf-8') as f:
                        json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
                    ok += 1
                    print(f"[{total}] {sid} ép{n_str} {vid} -> {len(cues)} sous-titres FR "
                          f"({os.path.getsize(out_path)} o) : {out_path}", flush=True)
                    time.sleep(6.0)
                except Exception as e:
                    err += 1
                    msg = str(e)
                    print(f"[{total}] {sid} ép{n_str} {vid} -> ERREUR {type(e).__name__}: {msg[:100]}", flush=True)
                    if 'Sign in to confirm' in msg or 'not a bot' in msg or '429' in msg:
                        try:
                            open(os.path.join(DATA, 'youtube-cooldown.txt'), 'w', encoding='utf-8').write(str(int(time.time() + 12 * 3600)))
                        except Exception:
                            pass
                        print("YouTube bloque temporairement (anti-robot) : pause propre imposée de 12 h, reprise plus tard.", flush=True)
                        return
            if limit is not None and total >= limit:
                break
    print(f"Terminée : {ok} fichiers créés, {no_track} sans piste FR, {err} erreurs "
          f"({total} vidéos traitées). Dossier : {OUT_DIR}")


if __name__ == '__main__':
    main()
