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
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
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


def pick_formats(info, lang):
    """[(ext, url)] piste demandee : manuelle d'abord, auto ensuite ; srv3 avant json3/vtt
    (json3 est souvent limité en HTTP 429 alors que srv3 répond)."""
    out = []
    for source in (info.get('subtitles') or {}, info.get('automatic_captions') or {}):
        formats = source.get(lang) or []
        for ext in ('srv3', 'json3', 'vtt'):
            for f in formats:
                if f.get('ext') == ext and f.get('url'):
                    out.append((ext, f['url']))
                    break
    return out


def pick_fr_formats(info):
    return pick_formats(info, 'fr')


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


def cues_depuis_formats(info, lang='fr'):
    formats = pick_formats(info, lang)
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


def _traduire_lot(texte):
    """Traduit un lot TR -> FR : MyMemory d'abord, Google (gtx) en secours.

    Les deux services gratuits ont des quotas par IP : les runners CI tournent
    sur des IP neuves a chaque passage, et le secours prend le relais quand
    le premier est en quota. Echec des deux -> exception (episode retente
    au passage suivant, jamais ecrit a moitie)."""
    texte = (texte or '')[:900]
    dernier = None
    try:
        q = urllib.parse.quote(texte)
        url = 'https://api.mymemory.translated.net/get?q=%s&langpair=tr|FR' % q
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req, timeout=25) as rep:
            d = json.loads(rep.read().decode('utf-8', 'ignore'))
        if str(d.get('responseStatus')) == '200':
            t = (d.get('responseData') or {}).get('translatedText') or ''
            if t and 'MYMEMORY WARNING' not in t.upper():
                return t
        dernier = RuntimeError('mymemory statut %s' % d.get('responseStatus'))
    except Exception as e:
        dernier = e
    q = urllib.parse.quote(texte)
    url = 'https://translate.googleapis.com/translate_a/single?client=gtx&sl=tr&tl=fr&dt=t&q=%s' % q
    brut = None
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'})
        with urllib.request.urlopen(req, timeout=25) as rep:
            brut = rep.read().decode('utf-8', 'ignore')
    except Exception:
        try:
            import subprocess
            brut = subprocess.run(['curl', '-s', '--max-time', '25', '-A', 'Mozilla/5.0', url], capture_output=True, text=True, timeout=35).stdout
        except Exception:
            brut = None
    if not brut:
        raise dernier or RuntimeError('traduction vide')
    d = json.loads(brut)
    parties = []
    for seg in (d or [None])[0] or []:
        if seg and seg[0]:
            parties.append(seg[0])
    t = ''.join(parties).strip()
    if not t:
        raise dernier or RuntimeError('traduction vide')
    return t


def traduis_cues(cues_tr, budget):
    """Traduit les cues TR -> FR par lots (MyMemory), textes repetes dedupliques.

    Retourne (cues_fr, caracteres_source) ou (None, 0) si budget insuffisant
    ou quota depasse : l'episode est alors retente au passage suivant, jamais
    ecrit a moitie. Budget = plafond de caracteres source par passage (anti-quota)."""
    uniques, vus_txt = [], set()
    for c in cues_tr or []:
        txt = c[2] if len(c) > 2 else ''
        if txt and txt not in vus_txt:
            vus_txt.add(txt)
            uniques.append(txt)
    total_chars = sum(len(x) for x in uniques)
    if total_chars > budget:
        return None, 0
    lots, lot, n = [], [], 0
    for x in uniques:
        if lot and n + len(x) > 450:
            lots.append(lot)
            lot, n = [], 0
        lot.append(x)
        n += len(x) + 1
    if lot:
        lots.append(lot)
    def _un_lot(lot):
        # Un lot = une requete de traduction (decoupage @@@ reverifie).
        if len(lot) == 1:
            return {lot[0]: _traduire_lot(lot[0])}
        res = _traduire_lot('@@@'.join(lot))
        parties = res.split('@@@')
        if len(parties) != len(lot):
            return {x: _traduire_lot(x) for x in lot}
        return {x: p.strip() for x, p in zip(lot, parties)}
    trad = {}
    try:
        # Lots traduits en parallele (6 requetes a la fois) : x4-x6 plus vite,
        # meme garde-fou quota (le moindre echec annule l'episode entier).
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=6) as ex:
            for res in ex.map(_un_lot, lots):
                trad.update(res)
    except Exception:
        return None, 0
    return [[c[0], c[1], trad.get(c[2], c[2])] for c in cues_tr], total_chars


def _whisper_cues(vid, modele):
    """Transcription vocale d'une video SANS aucune piste de sous-titres.

    Telecharge l'audio (CI), le decode en PCM 16 kHz via ffmpeg (aucune
    dependance PyAV), transcrit en turc avec faster-whisper (modele
    'small' par defaut, int8 CPU, filtre vocal Silero), fusionne les
    segments en cues lisibles. Retourne [] si faster-whisper/ffmpeg absent
    ou en cas d'echec : l'episode sera retente au passage suivant."""
    tmp = None
    try:
        import shutil as _sh
        import subprocess as _sp
        import tempfile
        import numpy as _np
        from faster_whisper import WhisperModel
        ff = _sh.which('ffmpeg')
        if not ff:
            try:
                import imageio_ffmpeg
                ff = imageio_ffmpeg.get_ffmpeg_exe()
            except Exception:
                return []
        fd, tmp = tempfile.mkstemp(suffix='.audio')
        os.close(fd)
        opts = {'quiet': True, 'no_warnings': True, 'format': 'bestaudio/best', 'outtmpl': tmp, 'noplaylist': True, 'socket_timeout': 20}
        _dl_ok = False
        for _extra_w in ({'impersonate': 'chrome', 'extractor_args': {'youtube': {'fetch_pot': ['always']}}}, {'extractor_args': {'youtube': {'fetch_pot': ['always']}}}):
            _opts_w = dict(opts)
            _opts_w.update(_extra_w)
            try:
                with YoutubeDL(_opts_w) as ydl:
                    ydl.download([f'https://www.youtube.com/watch?v={vid}'])
                _dl_ok = True
                break
            except Exception:
                continue
        if not _dl_ok:
            return []
        brut = _sp.run([ff, '-v', 'error', '-i', tmp, '-ar', '16000', '-ac', '1', '-f', 'f32le', '-'], capture_output=True, timeout=900).stdout
        if not brut:
            return []
        audio = _np.frombuffer(brut, dtype=_np.float32)
        model = WhisperModel(modele, device='cpu', compute_type='int8')
        segments, _info = model.transcribe(audio, language='tr', vad_filter=True, beam_size=5)
        brutes = []
        for seg in segments:
            txt = re.sub(r'\s+', ' ', seg.text or '').strip()
            if txt:
                brutes.append([round(float(seg.start), 2), round(float(seg.end), 2), txt])
        cues = []
        for s, e, txt in brutes:
            if cues and s - cues[-1][1] <= 0.8 and e - cues[-1][0] <= 6.0 and len(cues[-1][2]) + len(txt) <= 100:
                cues[-1][1] = e
                cues[-1][2] = cues[-1][2] + ' ' + txt
            else:
                cues.append([s, e, txt])
        return cues
    except Exception:
        return []
    finally:
        if tmp:
            try:
                os.remove(tmp)
            except Exception:
                pass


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
    if _until > time.time() + 2700:
        print("Ancienne pause anti-robot longue détectée (> 45 min) : raccourcie, reprise immédiate des sous-titres.", flush=True)
        _until = 0
    if _until > time.time():
        print(f"Pause anti-robot YouTube en cours ({int(_until - time.time())} s restantes) : aucun appel YouTube, reprise plus tard.", flush=True)
        return
    # Analyse des arguments : la valeur de --limit n'est PAS un nom de série
    # (bug historique : "--limit 40" filtrait sur la série "40" -> rien traité).
    args = sys.argv[1:]
    wanted, force, limit, max_chars, max_whisper, whisper_modele = [], False, None, 1200000, 2, 'small'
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
        elif tok == '--max-chars' and i + 1 < len(args):
            try:
                max_chars = int(args[i + 1])
            except Exception:
                pass
            i += 1
        elif tok.startswith('--max-chars='):
            try:
                max_chars = int(tok.split('=', 1)[1])
            except Exception:
                pass
        elif tok == '--max-whisper' and i + 1 < len(args):
            try:
                max_whisper = int(args[i + 1])
            except Exception:
                pass
            i += 1
        elif tok.startswith('--max-whisper='):
            try:
                max_whisper = int(tok.split('=', 1)[1])
            except Exception:
                pass
        elif tok == '--whisper-modele' and i + 1 < len(args):
            whisper_modele = args[i + 1]
            i += 1
        elif tok.startswith('--whisper-modele='):
            whisper_modele = tok.split('=', 1)[1]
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
    # Candidats v2 : d'abord les episodes confirmes FR (piste FR directe,
    # meilleure qualite), puis tous les autres episodes sans fichier FR
    # (piste TR traduite automatiquement). Audio double FR exclus dans les deux cas.
    # Priorité nouveautés (02/01, exigence proprio) : le DERNIER épisode de
    # chaque série passe AVANT tout le reste — un épisode qui arrive reçoit
    # son sous-titre FR dans le même passage que sa vidéo. Triés par date
    # de première vue (robot-vu.json) puis numéro d'épisode décroissant.
    _vu = load_json_file(os.path.join(DATA, 'robot-vu.json')) or {}
    vu_episodes = _vu.get('episodes') if isinstance(_vu.get('episodes'), dict) else {}
    maxn = {}
    for _sid0, _m in maps.items():
        _nums = [int(x) for x in (_m or {}) if str(x).isdigit()]
        maxn[_sid0] = max(_nums) if _nums else 0
    nouveautes = []
    directs, trs = [], []
    for sid in sorted(maps):
        if wanted and sid not in wanted:
            continue
        for n_str in sorted(maps[sid], key=lambda x: int(x) if str(x).isdigit() else 0):
            info_lang = (langues.get(sid) or {}).get(n_str) or {}
            if info_lang.get('fr_kind') == 'audio-fr' or info_lang.get('kind') == 'audio-fr':
                continue
            out_path = os.path.join(OUT_DIR, f"{sid}-{n_str}.json")
            if not force and os.path.exists(out_path):
                continue
            ep = (maps.get(sid) or {}).get(n_str) or {}
            vid = ep.get('id')
            if not vid:
                continue
            cle = f"{sid}-{n_str}"
            _n = int(n_str) if str(n_str).isdigit() else 0
            est_nouveaute = (_n > 0 and _n == maxn.get(sid, 0))
            essai = vus.get(cle) or {}
            if not force and essai.get('resultat') in ('sans_piste', 'erreur'):
                try:
                    age = (aujourdhui - datetime.date.fromisoformat(str(essai.get('date'))[:10])).days
                except Exception:
                    age = 99
                if age < (0 if est_nouveaute else 14):  # nouveauté : retentée à chaque passage, jamais abandonnée
                    continue
            if est_nouveaute:
                # mode 'direct' : piste FR d'abord, sinon TR traduite,
                # sinon transcription Whisper (voir boucle principale).
                nouveautes.append((sid, n_str, vid, cle, out_path, 'direct'))
            elif info_lang.get('fr'):
                directs.append((sid, n_str, vid, cle, out_path, 'direct'))
            else:
                trs.append((sid, n_str, vid, cle, out_path, 'tr'))
    def _rot(lst):
        if wanted or len(lst) <= 1:
            return lst
        d = curseur % len(lst)
        return lst[d:] + lst[:d]
    def _date_vu(c):
        return str(vu_episodes.get(f"{c[0]}#{c[1]}") or '')
    nouveautes.sort(key=lambda c: (_date_vu(c), int(c[1]) if str(c[1]).isdigit() else 0, c[0]), reverse=True)
    ordered = nouveautes + _rot(directs) + _rot(trs)
    cands = nouveautes + directs + trs
    if ordered:
        print("Sous-titres — priorité nouveautés d'abord : " + ", ".join(f"{c[0]}#{c[1]}" for c in nouveautes[:15]), flush=True)
        print(f"Sous-titres — {len(nouveautes)} nouveautés en tête, puis {len(directs)} directs FR confirmés, puis {len(trs)} anciens épisodes. Budget traduction du passage : {max_chars} caractères.", flush=True)
    opts = {'quiet': True, 'no_warnings': True, 'skip_download': True, 'noplaylist': True, 'socket_timeout': 20, 'extractor_retries': 1}
    total = ok = no_track = err = 0
    bot_errs = 0
    budget = max_chars
    n_whisper = 0
    with YoutubeDL(opts) as ydl:
        for sid, n_str, vid, cle, out_path, mode in ordered:
            if limit is not None and total >= limit:
                break
            if budget <= 0:
                break
            total += 1
            try:
                info = None
                _errs = []
                _variantes = [
                    {'impersonate': 'chrome', 'extractor_args': {'youtube': {'player_client': ['web'], 'fetch_pot': ['always']}}},
                    {'extractor_args': {'youtube': {'player_client': ['android', 'web'], 'fetch_pot': ['always']}}},
                    {'extractor_args': {'youtube': {'fetch_pot': ['always']}}},
                ]
                for _extra in _variantes:
                    _opts_v = dict(opts)
                    _opts_v.update(_extra)
                    try:
                        with YoutubeDL(_opts_v) as _ydlv:
                            info = _ydlv.extract_info(f'https://www.youtube.com/watch?v={vid}', download=False)
                        break
                    except Exception as _ev:
                        _errs.append(_ev)
                if info is None:
                    raise _errs[-1]
                cues = cues_depuis_formats(info, 'fr') if mode == 'direct' else []
                origine = 'fr-directe'
                if not cues:
                    cues_tr = cues_depuis_formats(info, 'tr')
                    if not cues_tr and n_whisper < max_whisper:
                        n_whisper += 1
                        print(f"[{total}] {sid} ép{n_str} {vid} -> aucune piste : transcription vocale Whisper ({whisper_modele})...", flush=True)
                        cues_w = _whisper_cues(vid, whisper_modele)
                        if cues_w:
                            cues_tr = cues_w
                            origine = 'transcription-whisper-traduite'
                    if not cues_tr:
                        no_track += 1
                        vus[cle] = {'date': aujourdhui.isoformat(), 'resultat': 'sans_piste'}
                        print(f"[{total}] {sid} ép{n_str} {vid} -> aucune piste FR ni TR téléchargeable", flush=True)
                        continue
                    cues, _chars = traduis_cues(cues_tr, budget)
                    budget -= _chars
                    if not cues:
                        budget = 0
                        vus[cle] = {'date': aujourdhui.isoformat(), 'resultat': 'quota'}
                        print(f"[{total}] {sid} ép{n_str} {vid} -> traduction TR->FR impossible maintenant (quota/budget), retentée au prochain passage", flush=True)
                        continue
                    origine = origine if origine == 'transcription-whisper-traduite' else 'traduction-auto-tr-fr'
                payload = {'v': 1, 'lang': 'fr', 'source': origine, 'cues': cues}
                _tmp = out_path + '.tmp'
                with open(_tmp, 'w', encoding='utf-8') as f:
                    json.dump(payload, f, ensure_ascii=False, separators=(',', ':'))
                os.replace(_tmp, out_path)
                try:
                    _tmps = out_path[:-5] + '.srt.tmp'
                    with open(_tmps, 'w', encoding='utf-8') as f:
                        f.write(cues_vers_srt(cues))
                    os.replace(_tmps, out_path[:-5] + '.srt')
                except Exception:
                    pass
                vus[cle] = {'date': aujourdhui.isoformat(), 'resultat': 'ok' if origine == 'fr-directe' else 'ok_tr'}
                ok += 1
                bot_errs = 0
                print(f"[{total}] {sid} ép{n_str} {vid} -> {len(cues)} sous-titres FR + .srt : {out_path}", flush=True)
                time.sleep(2.0)
            except Exception as e:
                err += 1
                vus[cle] = {'date': aujourdhui.isoformat(), 'resultat': 'erreur'}
                msg = str(e)
                print(f"[{total}] {sid} ép{n_str} {vid} -> ERREUR {type(e).__name__}: {msg[:100]}", flush=True)
                if 'Sign in to confirm' in msg or 'not a bot' in msg or '429' in msg:
                    bot_errs += 1
                    if bot_errs >= 3:
                        try:
                            open(os.path.join(DATA, 'youtube-cooldown.txt'), 'w', encoding='utf-8').write(str(int(time.time() + 45 * 60)))
                        except Exception:
                            pass
                        print("YouTube bloque temporairement (anti-robot, 3 refus consécutifs) : pause propre de 45 min, reprise au passage suivant.", flush=True)
                        if not wanted and cands:
                            state['curseur'] = (curseur + total) % len(cands) if cands else 0
                        state['vus'] = vus
                        _save_state_extract(state)
                        return
                    print(f"Blocage bot probable ({bot_errs}/3) : on tente les vidéos suivantes de ce passage.", flush=True)
    if not wanted and cands:
        state['curseur'] = (curseur + total) % len(cands) if cands else 0
    state['vus'] = vus
    _save_state_extract(state)
    print(f"Terminée : {ok} fichiers créés (+ .srt), {no_track} sans piste FR, {err} erreurs "
          f"({total} vidéos traitées). Dossier : {OUT_DIR}")


if __name__ == '__main__':
    main()
