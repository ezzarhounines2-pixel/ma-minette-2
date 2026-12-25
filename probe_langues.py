#!/usr/bin/env python3
"""Détecte, pour chaque épisode déjà intégré, la langue audio et la disponibilité
de sous-titres en français et en albanais (manuels ou traduction automatique
YouTube). Le français est la priorité (l'utilisatrice principale vit en France
depuis longtemps et le lit bien) ; l'albanais (sq) n'est utilisé qu'en secours,
quand aucun français n'est détecté pour un épisode.

Résultat : donnees/langues-episodes.json, lu par build_site.py pour afficher
la petite pastille « FR » sur les boutons d'épisodes concernés.
Reprise possible : les épisodes déjà vérifiés sont sautés (sauf --force).
"""
import glob
import json
import os
import sys
import time
from datetime import date

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'donnees')
OUT = os.path.join(DATA, 'langues-episodes.json')
sys.path.insert(0, '/tmp/ytdlp_pkg')
from yt_dlp import YoutubeDL  # noqa: E402

FILE_TO_SERIE = {'askmemnu': 'askimemnu', 'erkenci': 'erkenci-kus'}


def load_eps():
    """{serie_id: {n_str: ep}} depuis donnees/*-episodes.json."""
    out = {}
    for path in sorted(glob.glob(os.path.join(DATA, '*-episodes.json'))):
        stem = os.path.basename(path)[:-len('-episodes.json')]
        if stem.startswith('resumes'):
            continue
        try:
            d = json.load(open(path, encoding='utf-8'))
        except Exception:
            continue
        if isinstance(d, dict) and d and all(isinstance(v, dict) for v in d.values()):
            eps = d
        elif isinstance(d, list) and d and isinstance(d[0], dict):
            eps = {str(e.get('n', i + 1)): e for i, e in enumerate(d)}
        else:
            continue
        out[FILE_TO_SERIE.get(stem, stem)] = eps
    return out


def classify(info):
    audio = (info.get('language') or '')[:2].lower()
    subs = info.get('subtitles') or {}
    auto = info.get('automatic_captions') or {}

    def has(d, code):
        return any(k == code or k.startswith((code + '-', code + '_')) for k in d)

    fr_sub, fr_auto = has(subs, 'fr'), has(auto, 'fr')
    sq_sub, sq_auto = has(subs, 'sq'), has(auto, 'sq')
    if audio == 'fr':
        fr_kind, fr_label = 'audio-fr', 'Version française'
        fr_note = '🇫🇷 Version française : l’audio de cet épisode est en français.'
    elif fr_sub:
        fr_kind, fr_label = 'sous-titres-fr', 'Sous-titres français disponibles'
        fr_note = '🇫🇷 Sous-titres français disponibles : touchez CC dans le lecteur, puis choisissez « Français ».'
    elif fr_auto:
        fr_kind, fr_label = 'trad-auto-fr', 'Sous-titres français automatiques disponibles'
        fr_note = '🇫🇷 Sous-titres français automatiques (audio en turc) : touchez CC dans le lecteur, puis Paramètres → Sous-titres → Français.'
    else:
        fr_kind, fr_label, fr_note = 'audio-' + (audio or 'inconnu'), '', ''
    if audio == 'sq':
        sq_kind, sq_label = 'audio-sq', 'Version albanaise'
        sq_note = '🇦🇱 Version albanaise : l’audio de cet épisode est en albanais (pas de français détecté).\nVersioni shqip: audioja është në shqip.'
    elif sq_sub:
        sq_kind, sq_label = 'sous-titres-sq', 'Sous-titres albanais disponibles'
        sq_note = '🇦🇱 Sous-titres albanais disponibles (pas de français détecté) : touchez CC dans le lecteur, puis choisissez « Albanais ».\nTitrat në shqip: prekni CC në player, pastaj zgjidhni « Shqip ».'
    elif sq_auto:
        sq_kind, sq_label = 'trad-auto-sq', 'Sous-titres albanais automatiques disponibles'
        sq_note = '🇦🇱 Sous-titres albanais automatiques (audio en turc, pas de français détecté) : CC → Paramètres → Sous-titres → Albanais.\nTitrat në shqip (përkthim automatik): CC → Cilësimet → Titrat → Shqip.'
    else:
        sq_kind, sq_label, sq_note = 'audio-' + (audio or 'inconnu'), '', ''
    return {'audio': audio or None,
            'fr': fr_kind.startswith(('audio-fr', 'sous-titres-fr', 'trad-auto')), 'fr_kind': fr_kind,
            'fr_label': fr_label, 'fr_note': fr_note,
            'sq': sq_kind.startswith(('audio-sq', 'sous-titres-sq', 'trad-auto')), 'sq_kind': sq_kind,
            'sq_label': sq_label, 'sq_note': sq_note}

def main():
    _cool = os.path.join(DATA, 'youtube-cooldown.txt')
    try:
        _until = float(open(_cool, encoding='utf-8').read().strip())
    except Exception:
        _until = 0
    if _until > time.time():
        print(f"Pause anti-robot YouTube en cours jusqu'à épuisement du délai ({int(_until - time.time())} s) : aucun appel YouTube, reprise plus tard.", flush=True)
        return
    wanted = [a for i, a in enumerate(sys.argv[1:]) if not a.startswith('--') and not (i > 0 and sys.argv[i] == '--limit')]
    force = '--force' in sys.argv
    limit = None
    if '--limit' in sys.argv:
        try:
            limit = int(sys.argv[sys.argv.index('--limit') + 1])
        except Exception:
            limit = None
    done = {}
    if os.path.exists(OUT):
        try:
            done = json.load(open(OUT, encoding='utf-8'))
        except Exception:
            done = {}
    all_eps = load_eps()
    today = date.today().isoformat()
    opts = {'quiet': True, 'no_warnings': True, 'skip_download': True, 'noplaylist': True}
    total = ok = fr_count = err = 0
    with YoutubeDL(opts) as ydl:
        for sid in sorted(all_eps):
            if wanted and sid not in wanted:
                continue
            done.setdefault(sid, {})
            for n_str in sorted(all_eps[sid], key=lambda x: int(x) if str(x).isdigit() else 0):
                if limit is not None and total >= limit:
                    break
                if not force and n_str in done[sid]:
                    continue
                ep = all_eps[sid][n_str]
                vid = ep.get('id')
                if not vid:
                    continue
                total += 1
                try:
                    info = ydl.extract_info(f'https://www.youtube.com/watch?v={vid}', download=False)
                    res = classify(info)
                    res['verifie'] = today
                    done[sid][n_str] = res
                    ok += 1
                    fr_count += 1 if res['fr'] else 0
                    print(f"[{total}] {sid} ép{n_str} {vid} -> fr={res['fr']} ({res['fr_kind']}) sq={res['sq']} ({res['sq_kind']})", flush=True)
                    time.sleep(6.0)
                except Exception as e:
                    err += 1
                    print(f"[{total}] {sid} ép{n_str} {vid} -> ERREUR {type(e).__name__}: {str(e)[:100]}", flush=True)
                    if 'Sign in to confirm' in str(e) or 'not a bot' in str(e):
                        json.dump(done, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
                        try:
                            open(os.path.join(DATA, 'youtube-cooldown.txt'), 'w', encoding='utf-8').write(str(int(time.time() + 12 * 3600)))
                        except Exception:
                            pass
                        print("YouTube bloque temporairement (anti-robot) : pause propre imposée de 12 h, reprise plus tard.", flush=True)
                        return
                if ok and ok % 10 == 0:
                    json.dump(done, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
            if limit is not None and total >= limit:
                break
    json.dump(done, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
    sq_count = sum(1 for v in done.values() for r in v.values() if r.get('sq'))
    print(f"Terminée : {ok} vérifiés ({fr_count} avec français dans ce passage, {sq_count} SQ au total dans le fichier), {err} erreurs. Fichier : {OUT}")


if __name__ == '__main__':
    main()
