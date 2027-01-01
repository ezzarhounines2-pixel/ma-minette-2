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
import datetime
import json, os, re, sys, time, urllib.error, urllib.request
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


def pick_fr_formats(info):
    """[(ext, url)] piste FR : manuelle d'abord, auto ensuite ; srv3 avant json3/vtt
    (json3 est souvent limité en HTTP 429 alors que srv3 répond)."""
    out = []
    for source in (info.get('subtitles') or {}, info.get('automatic_captions') or {}):
        formats = source.get('fr') or []
        for ext in ('srv3', 'json3', 'vtt'):
            for f in formats:
                if f.get('ext') == ext and f.get('url'):
                    out.append((ext, f['url']))
                    break
    return out


def _fetch_bytes(url, essais=2):
    dernier = None
    for n in range(essais):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            dernier = e
            if e.code in (429, 403) and n < essais - 1:
                time.sleep(8)
                continue
            raise
        except Exception as e:
            dernier = e
            if n < essais - 1:
                time.sleep(5)
                continue
            raise
    raise dernier


def convert_srv3(brut):
    import xml.etree.ElementTree as ET
    texte = brut.decode('utf-8', 'ignore') if isinstance(brut, (bytes, bytearray)) else str(brut or '')
    racine = ET.fromstring(texte)
    cues, prev = [], []
    for p in racine.iter('p'):
        try:
            t = int(p.get('t') or 0)
            d = int(p.get('d') or 0)
        except Exception:
            continue
        parties = []
        for enfant in list(p):
            if enfant.tag == 's':
                parties.append(''.join(enfant.itertext()))
            elif enfant.tag == 'br':
                parties.append('\n')
        brut_txt = ''.join(parties) or ''.join(p.itertext())
        lignes = [l.strip() for l in brut_txt.split('\n') if l.strip()]
        if not lignes:
            continue
        cur = lignes[:]
        if prev:
            for k in range(min(len(prev), len(cur)), 0, -1):
                if cur[:k] == prev[-k:]:
                    cur = cur[k:]
                    break
        prev = lignes
        if not cur:
            continue
        txt = re.sub(r'\s+', ' ', ' '.join(cur)).strip()
        if txt:
            cues.append([round(t / 1000, 2), round((t + d) / 1000, 2), txt])
    return cues


def convert_vtt(texte):
    if isinstance(texte, (bytes, bytearray)):
        texte = texte.decode('utf-8', 'ignore')
    def _sec(hms):
        parties = hms.strip().replace(',', '.').split(':')
        try:
            if len(parties) == 3:
                return int(parties[0]) * 3600 + int(parties[1]) * 60 + float(parties[2])
            if len(parties) == 2:
                return int(parties[0]) * 60 + float(parties[1])
        except Exception:
            pass
        return None
    cues = []
    for bloc in re.split(r'\n\s*\n', texte or ''):
        lignes = [l for l in bloc.splitlines() if l.strip()]
        pos = next((k for k, l in enumerate(lignes) if '-->' in l), None)
        if pos is None:
            continue
        deb_s, fin_s = lignes[pos].split('-->')
        deb, fin = _sec(deb_s.split(' ')[0]), _sec(fin_s.split(' ')[0])
        if deb is None or fin is None:
            continue
        txt = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', ' '.join(lignes[pos + 1:]))).strip()
        if txt:
            cues.append([round(deb, 2), round(fin, 2), txt])
    return cues


def cues_depuis_formats(info):
    formats = pick_fr_formats(info)
    if not formats:
        return []
    derniere = None
    for ext, url in formats:
        try:
            brut = _fetch_bytes(url)
        except Exception as e:
            derniere = e
            continue
        try:
            if ext == 'srv3':
                cues = convert_srv3(brut)
            elif ext == 'vtt':
                cues = convert_vtt(brut)
            else:
                cues = convert_json3(json.loads(brut.decode('utf-8', 'ignore')))
        except Exception as e:
            derniere = e
            continue
        if cues:
            return cues
    if derniere is not None:
        raise derniere
    return []


def _fmt_srt(sec):
    total_ms = int(round(max(0.0, float(sec or 0)) * 1000))
    h, r = divmod(total_ms, 3600000)
    m, r = divmod(r, 60000)
    sec2, ms = divmod(r, 1000)
    return '%02d:%02d:%02d,%03d' % (h, m, sec2, ms)


def cues_vers_srt(cues):
    blocs = []
    for i, c in enumerate(cues or [], 1):
        try:
            deb, fin, txt = c[0], c[1], c[2]
        except Exception:
            continue
        blocs.append('%d\n%s --> %s\n%s\n' % (i, _fmt_srt(deb), _fmt_srt(fin),
                                               re.sub(r'\s+', ' ', str(txt)).strip()))
    return '\n'.join(blocs)


STATE_EXTRACT = os.path.join(DATA, 'sous-titres-extract-state.json')


def _load_state_extract():
    st = load_json_file(STATE_EXTRACT)
    if not isinstance(st, dict):
        st = {'curseur': 0, 'vus': {}}
    if not isinstance(st.get('vus'), dict):
        st['vus'] = {}
    return st


def _save_state_extract(st):
    try:
        with open(STATE_EXTRACT, 'w', encoding='utf-8') as f:
            json.dump(st, f, ensure_ascii=False, indent=1, sort_keys=True)
    except Exception:
        pass


def load_json_file(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def main():
    _cool = os.path.join(DATA, 'youtube-cooldown.txt')
    try:
        _until = float(open(_cool, encoding='utf-8').read().strip())
    except Exception:
        _until = 0
    if _until > time.time():
        print(f"Pause anti-robot YouTube en cours ({int(_until - time.time())} s restantes) : aucun appel YouTube, reprise plus tard.", flush=True)
        return
    # Analyse des arguments : la valeur de --limit n'est PAS un nom de série
    # (bug historique : "--limit 40" filtrait sur la série "40" -> rien traité).
    args = sys.argv[1:]
    wanted, force, limit = [], False, None
    i = 0
    while i < len(args):
        tok = args[i]
        if tok == '--force':
            force = True
        elif tok == '--limit' and i + 1 < len(args):
            try:
                limit = int(args[i + 1])
            except Exception:
                limit = None
            i += 1
        elif tok.startswith('--limit='):
            try:
                limit = int(tok.split('=', 1)[1])
            except Exception:
                limit = None
        elif not tok.startswith('--'):
            wanted.append(tok)
        i += 1
    langues = load_json_file(LANGUES)
    if not isinstance(langues, dict):
        print("langues-episodes.json illisible, abandon.")
        return
    maps = load_maps()
    os.makedirs(OUT_DIR, exist_ok=True)
    # Anciens JSON déjà extraits mais sans .srt : conversion sur place (aucun réseau).
    _conv = 0
    for _p in glob(os.path.join(OUT_DIR, '*.json')):
        _srt = _p[:-5] + '.srt'
        if not os.path.exists(_srt):
            try:
                _d = load_json_file(_p)
                with open(_srt, 'w', encoding='utf-8') as _f:
                    _f.write(cues_vers_srt((_d or {}).get('cues') or []))
                _conv += 1
            except Exception:
                pass
    if _conv:
        print(f"{_conv} ancien(s) JSON converti(s) en .srt.", flush=True)
    state = _load_state_extract()
    vus = state.get('vus') or {}
    try:
        curseur = int(state.get('curseur') or 0)
    except Exception:
        curseur = 0
    aujourdhui = datetime.date.today()
    cands = []
    for sid in sorted(langues):
        if wanted and sid not in wanted:
            continue
        for n_str in sorted(langues[sid], key=lambda x: int(x) if str(x).isdigit() else 0):
            info_lang = langues[sid][n_str] or {}
            if not info_lang.get('fr') or info_lang.get('fr_kind') == 'audio-fr' or info_lang.get('kind') == 'audio-fr':
                continue
            out_path = os.path.join(OUT_DIR, f"{sid}-{n_str}.json")
            if not force and os.path.exists(out_path):
                continue
            ep = (maps.get(sid) or {}).get(n_str) or {}
            vid = ep.get('id')
            if not vid:
                continue
            cle = f"{sid}-{n_str}"
            essai = vus.get(cle) or {}
            if not force and essai.get('resultat') in ('sans_piste', 'erreur'):
                try:
                    age = (aujourdhui - datetime.date.fromisoformat(str(essai.get('date'))[:10])).days
                except Exception:
                    age = 99
                if age < 14:
                    continue
            cands.append((sid, n_str, vid, cle, out_path))
    if wanted or len(cands) <= 1:
        ordered, decalage = cands, 0
    else:
        decalage = curseur % len(cands)
        ordered = cands[decalage:] + cands[:decalage]
    opts = {'quiet': True, 'no_warnings': True, 'skip_download': True, 'noplaylist': True}
    total = ok = no_track = err = 0
    with YoutubeDL(opts) as ydl:
        for sid, n_str, vid, cle, out_path in ordered:
            if limit is not None and total >= limit:
                break
            total += 1
            try:
                info = ydl.extract_info(f'https://www.youtube.com/watch?v={vid}', download=False)
                if not pick_fr_formats(info):
                    no_track += 1
                    vus[cle] = {'date': aujourdhui.isoformat(), 'resultat': 'sans_piste'}
                    print(f"[{total}] {sid} ép{n_str} {vid} -> pas de piste FR téléchargeable", flush=True)
                    continue
                cues = cues_depuis_formats(info)
                if not cues:
                    no_track += 1
                    vus[cle] = {'date': aujourdhui.isoformat(), 'resultat': 'sans_piste'}
                    print(f"[{total}] {sid} ép{n_str} {vid} -> piste FR vide", flush=True)
                    continue
                payload = {'v': 1, 'lang': 'fr', 'cues': cues}
                with open(out_path, 'w', encoding='utf-8') as f:
                    json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
                try:
                    with open(out_path[:-5] + '.srt', 'w', encoding='utf-8') as f:
                        f.write(cues_vers_srt(cues))
                except Exception:
                    pass
                vus[cle] = {'date': aujourdhui.isoformat(), 'resultat': 'ok'}
                ok += 1
                print(f"[{total}] {sid} ép{n_str} {vid} -> {len(cues)} sous-titres FR + .srt : {out_path}", flush=True)
                time.sleep(6.0)
            except Exception as e:
                err += 1
                vus[cle] = {'date': aujourdhui.isoformat(), 'resultat': 'erreur'}
                msg = str(e)
                print(f"[{total}] {sid} ép{n_str} {vid} -> ERREUR {type(e).__name__}: {msg[:100]}", flush=True)
                if 'Sign in to confirm' in msg or 'not a bot' in msg or '429' in msg:
                    try:
                        open(os.path.join(DATA, 'youtube-cooldown.txt'), 'w', encoding='utf-8').write(str(int(time.time() + 12 * 3600)))
                    except Exception:
                        pass
                    print("YouTube bloque temporairement (anti-robot) : pause propre imposée de 12 h, reprise plus tard.", flush=True)
                    if not wanted and cands:
                        state['curseur'] = (decalage + total) % len(cands)
                    state['vus'] = vus
                    _save_state_extract(state)
                    return
    if not wanted and cands:
        state['curseur'] = (decalage + total) % len(cands)
    state['vus'] = vus
    _save_state_extract(state)
    print(f"Terminée : {ok} fichiers créés (+ .srt), {no_track} sans piste FR, {err} erreurs "
          f"({total} vidéos traitées). Dossier : {OUT_DIR}")


if __name__ == '__main__':
    main()
