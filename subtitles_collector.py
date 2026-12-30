#!/usr/bin/env python3
"""Robot sous-titres Ma Minette — collecte web + génération de secours (activation 29/12).

Chaîne par épisode, dans cet ordre :
  1. piste FR YouTube MANUELLE, texte vérifié FR       -> source "youtube-fr"
  2. collecte web (OpenSubtitles si clé API présente)     -> source "web-collecte"
  3. piste existante en autre langue (anglais d'abord, puis
     es/pt/it/de/ru/ar) + traduction FR (MyMemory)       -> source "<langue>-mt"
  4. piste ASR turque YouTube + traduction FR (MyMemory)  -> source "tr-asr-mt"
  5. générateur vocal (Whisper) + traduction, si installé -> source "whisper-mt"
Sortie : fichier horodaté du site {"lang":"fr","source":...,"cues":[[deb,fin,texte],...]}
dans site/sous-titres/<serie>-<n>.json (+ copie public/ si elle existe).

Le module est autonome (ne modifie pas auto_update.py) : genere_sous_titres()
de l'auto_update actuel reste en place ; ce collecteur sert à couvrir les
épisodes que la piste FR directe ne couvre pas. Budgets : deadline globale
optionnelle vérifiée entre chaque étape.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request

# --------------------------------------------------------------------------
# Conversions (même logique que le robot actuel, + SRT pour les collectes web)
# --------------------------------------------------------------------------

def nettoie_texte(txt):
    txt = re.sub(r'<[^>]+>', '', txt or '')
    return ' '.join(txt.split())


def trie_cues(cues):
    cues = [c for c in cues if c[1] > c[0] and c[2]]
    cues.sort(key=lambda c: (c[0], c[1]))
    sortie = []
    for debut, fin, txt in cues:
        if sortie and debut < sortie[-1][1]:
            debut = sortie[-1][1]
        if fin <= debut:
            fin = debut + 0.5
        sortie.append([round(debut, 2), round(fin, 2), txt])
    return sortie


def cues_depuis_json3(data):
    cues = []
    for ev in (data or {}).get('events', []) or []:
        txt = nettoie_texte(''.join(sg.get('utf8', '') for sg in (ev.get('segs') or [])))
        if not txt:
            continue
        debut = (ev.get('tStartMs') or 0) / 1000.0
        fin = debut + (ev.get('dDurationMs') or 0) / 1000.0
        cues.append([round(debut, 2), round(fin, 2), txt])
    return trie_cues(cues)


def _parse_temps(vol):
    parties = []
    for morceau in vol.strip().replace(',', '.').split(':'):
        try:
            parties.append(float(morceau))
        except Exception:
            return None
    if len(parties) == 2:
        return parties[0] * 60 + parties[1]
    if len(parties) == 3:
        return parties[0] * 3600 + parties[1] * 60 + parties[2]
    return None


def cues_depuis_vtt(txt):
    cues = []
    for bloc in re.split(r'\n\s*\n', txt or ''):
        lignes = bloc.strip().splitlines()
        for i, ligne in enumerate(lignes):
            if '-->' in ligne:
                morceaux = ligne.split('-->')
                debut = _parse_temps(morceaux[0])
                fin = _parse_temps(morceaux[1].strip().split()[0]) if len(morceaux) > 1 else None
                texte = nettoie_texte(' '.join(lignes[i + 1:]))
                if debut is not None and fin is not None and texte:
                    cues.append([round(debut, 2), round(fin, 2), texte])
                break
    return trie_cues(cues)


def cues_depuis_srt(txt):
    cues = []
    for bloc in re.split(r'\n\s*\n', txt or ''):
        lignes = [l for l in bloc.strip().splitlines() if l.strip()]
        for i, ligne in enumerate(lignes):
            if '-->' in ligne:
                morceaux = ligne.split('-->')
                debut = _parse_temps(morceaux[0])
                fin = _parse_temps(morceaux[1].strip().split()[0]) if len(morceaux) > 1 else None
                texte = nettoie_texte(' '.join(lignes[i + 1:]))
                if debut is not None and fin is not None and texte:
                    cues.append([round(debut, 2), round(fin, 2), texte])
                break
    return trie_cues(cues)


# --------------------------------------------------------------------------
# Validation qualité avant mise en place
# --------------------------------------------------------------------------

_MOTS_FR = set('le la les de des du un une et est dans que qui pour avec sur plus pas aux au ce cette je tu il elle nous vous ils elles'.split())
_MOTS_TR = set('bir ve ile çok daha için gibi kadar sonra önce zaman insan kadın adam çocuk'.split())


def detecte_fr(cues):
    """Heuristique simple : part de mots-outils FR vs TR dans les cues."""
    fr = tr = 0
    for _d, _f, txt in cues:
        for mot in re.findall(r"[A-Za-zÀ-ÿ']+", txt.lower()):
            if mot in _MOTS_FR:
                fr += 1
            elif mot in _MOTS_TR:
                tr += 1
    total = fr + tr
    return (fr / total) if total else 0.0


def valide_cues(cues, duree_connue=None):
    raisons = []
    if len(cues) < 5:
        raisons.append('trop peu de cues (%d)' % len(cues))
    if cues:
        if cues[0][0] > 900:
            raisons.append('début trop tardif (%.0fs)' % cues[0][0])
        if duree_connue:
            if cues[-1][1] > duree_connue * 1.05:
                raisons.append('fin au-delà de la durée connue')
            if cues[-1][1] < duree_connue * 0.5:
                raisons.append('couverture trop courte (%.0f%%)' % (100 * cues[-1][1] / duree_connue))
    return {
        'ok': not raisons,
        'nb': len(cues),
        'score_fr': round(detecte_fr(cues), 3) if cues else 0.0,
        'raisons': raisons,
    }


# --------------------------------------------------------------------------
# Vérification de langue réelle (correction proprio 27/12/2026)
# Une piste libellée « FR » sur YouTube peut contenir du turc (mauvais
# étiquetage) ou être une auto-traduction YouTube (code « fr-tr »). On ne
# branche donc jamais une piste sur son libellé seul : le texte réel est lu
# et contrôlé (lettres propres au turc + mots-outils des deux langues).
# --------------------------------------------------------------------------

_VL_MOTS_TURCS = {
    'bir', 've', 'bu', 'şu', 'da', 'de', 'ki', 'mı', 'mi', 'mu', 'mü',
    'çok', 'için', 'gibi', 'daha', 'sen', 'ben', 'biz', 'siz', 'onlar',
    'hayır', 'evet', 'tamam', 'anne', 'baba', 'hanım', 'bey', 'bekle',
    'gel', 'git', 'neden', 'nasıl', 'şimdi', 'sonra', 'önce', 'yine',
    'artık', 'belki', 'çünkü', 'ama', 'fakat', 'hem', 'kadar', 'yok',
    'var', 'değil', 'olsun', 'olsa', 'olarak', 'üzere', 'rağmen',
    'dolayı', 'tarafından', 'kendi', 'herkes', 'hiçbir', 'şey', 'insan',
    'zaman', 'adam', 'kadın', 'çocuk',
}

_VL_MOTS_FRANCAIS = {
    'le', 'la', 'les', 'un', 'une', 'des', 'je', 'tu', 'il', 'elle',
    'nous', 'vous', 'ils', 'elles', 'est', 'sont', 'suis', 'es', 'ont',
    'pas', 'que', 'qui', 'quoi', 'dans', 'sur', 'sous', 'pour', 'avec',
    'sans', 'chez', 'plus', 'très', 'trop', 'aussi', 'alors', 'après',
    'avant', 'maintenant', 'oui', 'non', 'merci', 'bonjour', 'monsieur',
    'madame', 'maman', 'papa', 'encore', 'toujours', 'jamais', 'parce',
    'mais', 'donc', 'car', 'comme', 'tout', 'tous', 'cette', 'cet',
    'mon', 'ton', 'son', 'ma', 'ta', 'sa', 'mes', 'tes', 'ses', 'notre',
    'votre', 'leur', 'aux', 'être', 'avoir', 'faire', 'dire',
    'aller', 'venir', 'voir', 'savoir', 'pouvoir', 'falloir', 'vouloir',
}


def verdict_langue_texte(texte):
    """Lit un texte et dit s'il est 'turc', 'francais' ou 'incertain'."""
    propre = str(texte or '').replace('İ', 'i').replace('I', 'ı').lower()
    mots = re.findall(r"[^\W\d_]+", propre, flags=re.UNICODE)
    n = max(len(mots), 1)
    points_tr = points_fr = 0.0
    for m in mots:
        if m in _VL_MOTS_TURCS:
            points_tr += 1.0
        elif m in _VL_MOTS_FRANCAIS:
            points_fr += 1.0
    points_tr += min(sum(propre.count(c) for c in 'ışğ') * 0.7, 40.0)
    points_fr += min(sum(propre.count(c) for c in 'éèêàëïùœ') * 0.25, 15.0)
    score_tr = points_tr * 100.0 / n
    score_fr = points_fr * 100.0 / n
    if score_tr >= 4.0 and score_tr >= 2.0 * max(score_fr, 0.001):
        return 'turc'
    if score_fr >= 4.0 and score_fr >= 2.0 * max(score_tr, 0.001):
        return 'francais'
    return 'incertain'


def verdict_langue_cues(cues):
    """Verdict de langue sur l'ensemble des textes de cues horodatées."""
    return verdict_langue_texte(' '.join(c[2] for c in (cues or []) if len(c) > 2))


# --------------------------------------------------------------------------
# Collecte YouTube (yt-dlp) : piste FR, puis piste ASR turque
# --------------------------------------------------------------------------

def telecharge_piste(vid, motif, env=None, timeout=120):
    """Télécharge une piste (motif 'fr' ou 'tr') via yt-dlp.

    Retourne (cues, etat, lang_reelle) : etat 'ok' | 'absent' | 'echec' ;
    lang_reelle est le code lu dans le nom du fichier téléchargé
    ('fr', 'fr-tr', 'tr'...), '' si rien n'a été téléchargé. Indispensable
    pour distinguer une vraie piste FR manuelle d'une auto-traduction
    YouTube ('fr-tr' = « French from Turkish »).
    """
    tmp = tempfile.mkdtemp(prefix='mmstc_')
    try:
        gabarit = os.path.join(tmp, 'cap.%(ext)s')
        url = 'https://www.youtube.com/watch?v=' + str(vid)
        dernier_rc = 1
        for fmt in ('json3', 'vtt'):
            try:
                r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--skip-download',
                                    '--no-warnings', '--no-playlist',
                                    '--write-auto-subs', '--write-subs',
                                    '--sub-format', fmt, '--sub-langs', motif,
                                    '-o', gabarit, url],
                                   capture_output=True, text=True, timeout=timeout, env=env)
            except Exception:
                return (None, 'echec', '')
            dernier_rc = r.returncode
            err = r.stderr or ''
            if r.returncode != 0 and ('Sign in to confirm' in err or 'not a bot' in err):
                return (None, 'echec', '')
            trouves = [os.path.join(tmp, f) for f in os.listdir(tmp)
                       if f.startswith('cap.') and f.endswith('.' + fmt)]
            if not trouves:
                continue
            try:
                if fmt == 'json3':
                    cues = cues_depuis_json3(json.load(open(trouves[0], encoding='utf-8')))
                else:
                    cues = cues_depuis_vtt(open(trouves[0], encoding='utf-8').read())
            except Exception:
                return (None, 'absent', '')
            if len(cues) < 5:
                return (None, 'absent', '')
            lang_reelle = os.path.basename(trouves[0]).split('.', 1)[1].rsplit('.', 1)[0]
            return (cues, 'ok', lang_reelle)
        return (None, 'absent', '') if dernier_rc == 0 else (None, 'echec', '')
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


def _traduit_mymemory(texte, src='tr'):
    try:
        url = ('https://api.mymemory.translated.net/get?q='
               + urllib.parse.quote(texte[:480]) + '&langpair=%s|fr' % src)
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        d = json.load(urllib.request.urlopen(req, timeout=25))
        trad = str((d.get('responseData') or {}).get('translatedText') or '').strip()
        if trad and 'MYMEMORY WARNING' not in trad and 'INVALID' not in trad:
            return trad
    except Exception:
        pass
    return ''


_CODES_FLORES = {'tr': 'tur_Latn', 'en': 'eng_Latn', 'fr': 'fra_Latn',
                 'es': 'spa_Latn', 'pt': 'por_Latn', 'it': 'ita_Latn',
                 'de': 'deu_Latn', 'ru': 'rus_Cyrl', 'ar': 'arb_Arab',
                 'hi': 'hin_Deva'}

_NLLB_SCRIPT = r"""
import sys, json
code, textes = json.loads(sys.stdin.read())
import torch
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
torch.set_num_threads(4)
tok = AutoTokenizer.from_pretrained('facebook/nllb-200-distilled-600M', src_lang=code)
tok.tgt_lang = 'fra_Latn'
model = AutoModelForSeq2SeqLM.from_pretrained('facebook/nllb-200-distilled-600M')
model.eval()
tgt = tok.convert_tokens_to_ids('fra_Latn')
sortie = []
with torch.no_grad():
    for i in range(0, len(textes), 16):
        lot = textes[i:i + 16]
        enc = tok(lot, return_tensors='pt', padding=True, truncation=True, max_length=256)
        gen = model.generate(**enc, forced_bos_token_id=tgt, num_beams=4, max_length=256)
        sortie.extend(tok.batch_decode(gen, skip_special_tokens=True))
sys.stdout.write(json.dumps(sortie, ensure_ascii=False))
"""


_NLLB_MARQUEUR = os.path.join(tempfile.gettempdir(), 'ma-minette-nllb-tente.ok')
_NLLB_PRESENT = None


def _moteur_nllb_present():
    """True si torch + transformers + sentencepiece sont importables."""
    global _NLLB_PRESENT
    if _NLLB_PRESENT:
        return True
    try:
        r = subprocess.run([sys.executable, '-c',
                            'import torch, transformers, sentencepiece'],
                           capture_output=True, timeout=180)
        _NLLB_PRESENT = (r.returncode == 0)
    except Exception:
        _NLLB_PRESENT = False
    return _NLLB_PRESENT


def _installe_moteur_nllb(timeout_s=None):
    """Installe le traducteur interne UNE fois par passage du robot.

    Le workflow de production n'installe pas torch : le robot se prépare
    lui-même, avec les mêmes commandes que le workflow de test validé.
    Échec silencieux -> l'appelant retombe sur l'ancien traducteur en ligne.
    """
    if os.environ.get('MA_MINETTE_NLLB_INSTALL', '1') == '0':
        return False
    if os.path.exists(_NLLB_MARQUEUR):
        return _moteur_nllb_present()
    budget = int(timeout_s) if timeout_s else 1800
    if budget < 900:
        return False  # trop peu de temps devant : ne pas gaspiller le passage
    commandes = [
        [sys.executable, '-m', 'pip', 'install', '--quiet',
         '--break-system-packages', 'torch',
         '--index-url', 'https://download.pytorch.org/whl/cpu'],
        [sys.executable, '-m', 'pip', 'install', '--quiet',
         '--break-system-packages', 'transformers', 'sentencepiece'],
    ]
    try:
        for cmd in commandes:
            subprocess.run(cmd, capture_output=True, timeout=min(1200, budget))
        with open(_NLLB_MARQUEUR, 'w', encoding='utf-8') as fh:
            fh.write('ok')
    except Exception:
        pass
    return _moteur_nllb_present()


def _traduit_nllb_textes(textes, src='tr', timeout_s=None):
    """Traduit src -> FR dans un sous-processus (RAM séparée).

    Retourne la liste traduite, ou None si le moteur est indisponible
    (torch/transformers absents, timeout, mémoire...) : l'appelant
    retombe alors sur l'ancien traducteur en ligne, sans rien casser.
    """
    code = _CODES_FLORES.get((src or 'tr').lower()[:2])
    textes = [str(t or '') for t in textes]
    if not code or not textes:
        return None
    if not _moteur_nllb_present() and not _installe_moteur_nllb(timeout_s):
        return None
    try:
        r = subprocess.run([sys.executable, '-c', _NLLB_SCRIPT],
                           input=json.dumps([code, textes], ensure_ascii=False),
                           capture_output=True, text=True,
                           timeout=int(timeout_s) if timeout_s else 1800)
        if r.returncode != 0:
            return None
        lignes = (r.stdout or '').strip().splitlines()
        if not lignes:
            return None
        sortie = json.loads(lignes[-1])
        if isinstance(sortie, list) and len(sortie) == len(textes) and all(str(x).strip() for x in sortie):
            return [str(x).strip() for x in sortie]
    except Exception:
        return None
    return None


def traduis_cues(cues, deadline=None, traducteur=None, pause=0.15, src='tr'):
    """Traduit les cues src -> FR par lots (MyMemory), avec repli par cue.

    Retourne (cues_fr, nb_traduits). Les cues non traduits gardent le texte
    source (à filtrer ensuite par detecte_fr).
    """
    if traducteur is None:
        _dl = None
        if deadline is not None:
            _dl = max(60, int(deadline - time.time()))
        _nllb = _traduit_nllb_textes([c[2] for c in cues], src=src, timeout_s=_dl)
        if _nllb is not None:
            return ([[c[0], c[1], t] for c, t in zip(cues, _nllb)], len(_nllb))
        traducteur = lambda texte: _traduit_mymemory(texte, src=src)
    textes = [c[2] for c in cues]
    traduits = [None] * len(textes)
    n = 0
    i = 0
    SEP = ' ||| '
    while i < len(textes):
        if deadline is not None and time.time() > deadline:
            break
        lot = []
        taille = 0
        j = i
        while j < len(textes) and taille + len(textes[j]) + len(SEP) <= 430:
            lot.append(textes[j])
            taille += len(textes[j]) + len(SEP)
            j += 1
        if not lot:
            lot = [textes[i]]
            j = i + 1
        joint = SEP.join(lot)
        trad = traducteur(joint) if len(joint) <= 480 else ''
        morceaux = [m.strip() for m in trad.split('|')] if trad else []
        morceaux = [mass.strip() for mass in morceaux if mass.strip()]
        if len(morceaux) == len(lot):
            for k, m in enumerate(morceaux):
                traduits[i + k] = m
            n += len(lot)
        else:
            for k in range(i, j):
                if deadline is not None and time.time() > deadline:
                    break
                t1 = traducteur(textes[k])
                if t1:
                    traduits[k] = t1
                    n += 1
                if pause:
                    time.sleep(pause)
        i = j
        if pause:
            time.sleep(pause)
    sortie = []
    for (d0, f0, t0), tt in zip(cues, traduits):
        sortie.append([d0, f0, tt or t0])
    return sortie, n


# --------------------------------------------------------------------------
# Collecte web (OpenSubtitles) — active seulement avec une clé API
# --------------------------------------------------------------------------

def collecte_opensubtitles(titre, n_episode=None, env=None, timeout=30):
    """Cherche un SRT FR sur OpenSubtitles. Retourne (cues, etat)."""
    cle = os.environ.get('OPENSUBTITLES_API_KEY', '')
    if not cle:
        return (None, 'pas_de_cle')
    try:
        requete = titre or ''
        if n_episode:
            requete = (requete + ' ' + str(n_episode)).strip()
        url = 'https://api.opensubtitles.com/api/v1/subtitles?' + urllib.parse.urlencode(
            {'query': requete, 'languages': 'fr'})
        req = urllib.request.Request(url, headers={
            'Api-User-Agent': 'MaMinetteSubRobot/1',
            'X-API-Key': cle,
            'Accept': 'application/json',
        })
        data = json.load(urllib.request.urlopen(req, timeout=timeout))
        items = (data or {}).get('data') or []
        if not items:
            return (None, 'absent')
        file_id = (((items[0].get('attributes') or {}).get('files') or [{}])[0]).get('file_id')
        if not file_id:
            return (None, 'absent')
        req2 = urllib.request.Request(
            'https://api.opensubtitles.com/api/v1/download',
            data=json.dumps({'file_id': file_id}).encode('utf-8'),
            headers={'Api-User-Agent': 'MaMinetteSubRobot/1', 'X-API-Key': cle,
                     'Content-Type': 'application/json', 'Accept': 'application/json'})
        lien = (json.load(urllib.request.urlopen(req2, timeout=timeout)) or {}).get('link')
        if not lien:
            return (None, 'echec')
        req3 = urllib.request.Request(lien, headers={'User-Agent': 'Mozilla/5.0'})
        brut = urllib.request.urlopen(req3, timeout=timeout).read()
        for enc in ('utf-8-sig', 'utf-8', 'latin-1'):
            try:
                txt = brut.decode(enc)
                break
            except Exception:
                continue
        else:
            return (None, 'echec')
        cues = cues_depuis_srt(txt) or cues_depuis_vtt(txt)
        return (cues, 'ok') if len(cues) >= 5 else (None, 'absent')
    except Exception:
        return (None, 'echec')


# --------------------------------------------------------------------------
# Générateur vocal de secours (Whisper) — seulement si installé
# --------------------------------------------------------------------------

def _decode_audio_corrige(input_file, sampling_rate=16000):
    """Correctif validé : av.open SANS metadata_errors (PyAV 19 + fw 1.2.1)."""
    import av
    import numpy as np
    container = av.open(input_file, mode='r')
    stream = container.streams.audio[0]
    resampler = av.AudioResampler(format='fltp', layout='mono', rate=sampling_rate)
    morceaux = []
    for frame in container.decode(stream):
        frame.pts = None
        for f in resampler.resample(frame):
            morceaux.append(f.to_ndarray().ravel())
    container.close()
    if not morceaux:
        return np.array([], dtype=np.float32)
    return np.concatenate(morceaux).astype(np.float32)


def genere_whisper(vid, env=None, timeout=1200):
    """Transcrit la bande-son (TR) en cues si whisper/faster-whisper est là."""
    moteur = None
    try:
        import faster_whisper  # noqa: F401
        moteur = 'faster_whisper'
    except Exception:
        try:
            import whisper  # noqa: F401
            moteur = 'whisper'
        except Exception:
            return (None, 'generateur_indisponible')
    tmp = tempfile.mkdtemp(prefix='mmwh_')
    try:
        gabarit = os.path.join(tmp, 'audio.%(ext)s')
        url = 'https://www.youtube.com/watch?v=' + str(vid)
        r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--skip-download',
                            '--no-warnings', '--no-playlist',
                            '-f', 'bestaudio/best', '-o', gabarit, url],
                           capture_output=True, text=True, timeout=600, env=env)
        fichiers = [os.path.join(tmp, f) for f in os.listdir(tmp)]
        if r.returncode != 0 or not fichiers:
            return (None, 'echec')
        audio = fichiers[0]
        cues = []
        if moteur == 'faster_whisper':
            from faster_whisper import WhisperModel
            modele = WhisperModel('small', device='cpu', compute_type='int8')
            try:
                import faster_whisper.audio as _fwa
                _fwa.decode_audio = _decode_audio_corrige
            except Exception:
                pass
            segments, _info = modele.transcribe(audio, language='tr', vad_filter=True)
            for seg in segments:
                txt = nettoie_texte(seg.text)
                if txt:
                    cues.append([round(float(seg.start), 2), round(float(seg.end), 2), txt])
        else:
            import whisper
            modele = whisper.load_model('small')
            res = modele.transcribe(audio, language='tr', fp16=False)
            for seg in res.get('segments', []):
                txt = nettoie_texte(seg.get('text', ''))
                if txt:
                    cues.append([round(float(seg.get('start', 0)), 2), round(float(seg.get('end', 0)), 2), txt])
        cues = trie_cues(cues)
        return (cues, 'ok') if len(cues) >= 5 else (None, 'absent')
    except Exception:
        return (None, 'echec')
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)


# --------------------------------------------------------------------------
# Pipeline par épisode + écriture au format du site
# --------------------------------------------------------------------------

def collecte_episode(vid, titre='', n_episode=None, env=None, deadline=None,
                     duree_connue=None, autorise_generateur=True):
    """Chaîne complète pour un épisode. Retourne un dict de résultat."""
    def reste():
        return deadline is None or time.time() < deadline

    # 1) Piste FR YouTube manuelle uniquement, texte réellement français.
    #    Correction proprio 27/12/2026 : une piste libellée FR peut contenir
    #    du turc (mauvais étiquetage) ou être une auto-traduction YouTube
    #    ('fr-tr') : on ne la branche jamais sur le libellé seul. Si rejetée,
    #    la chaîne continue vers les voies vérifiées ci-dessous.
    if reste():
        cues, etat, lang_reelle = telecharge_piste(vid, 'fr', env=env)
        if etat == 'ok':
            v = valide_cues(cues, duree_connue)
            if verdict_langue_cues(cues) == 'francais' and lang_reelle.startswith('fr'):
                _src = 'youtube-fr' if lang_reelle == 'fr' else 'youtube-fr-auto'
                return {'etat': 'ok', 'source': _src, 'cues': cues, 'valid': v}
    # 2) Collecte web
    if reste():
        cues, etat = collecte_opensubtitles(titre, n_episode, env=env)
        if etat == 'ok' and cues:
            v = valide_cues(cues, duree_connue)
            if v['score_fr'] >= 0.35 and verdict_langue_cues(cues) == 'francais':
                return {'etat': 'ok', 'source': 'web-collecte', 'cues': cues, 'valid': v}
    # 2bis) Piste existante en autre langue (anglais d'abord) -> traduction FR
    for lg in ('en', 'es', 'pt', 'it', 'de', 'ru', 'ar'):
        if not reste():
            break
        cues_src, etat, _lang_reelle = telecharge_piste(vid, lg, env=env)
        if etat == 'ok' and cues_src:
            cues_fr, ntrad = traduis_cues(cues_src, deadline=deadline, src=lg)
            v = valide_cues(cues_fr, duree_connue)
            if v['score_fr'] >= 0.35 and ntrad >= max(5, len(cues_src) // 2) and verdict_langue_cues(cues_fr) == 'francais':
                return {'etat': 'ok', 'source': '%s-mt' % lg, 'cues': cues_fr, 'valid': v}
    # 3) ASR turque -> traduction FR
    if reste():
        cues_tr, etat, _lang_reelle = telecharge_piste(vid, 'tr', env=env)
        if etat == 'ok' and cues_tr:
            cues_fr, ntrad = traduis_cues(cues_tr, deadline=deadline)
            v = valide_cues(cues_fr, duree_connue)
            if v['score_fr'] >= 0.35 and ntrad >= max(5, len(cues_tr) // 2) and verdict_langue_cues(cues_fr) == 'francais':
                return {'etat': 'ok', 'source': 'tr-asr-mt', 'cues': cues_fr, 'valid': v}
    # 4) Générateur vocal + traduction (secours seulement)
    if autorise_generateur and reste():
        cues_src, etat = genere_whisper(vid, env=env)
        if etat == 'ok' and cues_src:
            cues_fr, ntrad = traduis_cues(cues_src, deadline=deadline)
            v = valide_cues(cues_fr, duree_connue)
            if v['score_fr'] >= 0.35 and ntrad >= max(5, len(cues_src) // 2) and verdict_langue_cues(cues_fr) == 'francais':
                return {'etat': 'ok', 'source': 'whisper-mt', 'cues': cues_fr, 'valid': v}
        if etat == 'generateur_indisponible':
            return {'etat': 'generateur_indisponible', 'source': '', 'cues': None}
    return {'etat': 'absent', 'source': '', 'cues': None}


def ecris_fichier(cues, source, dest):
    """Écrit le fichier du site + copie public/ si elle existe (comme le robot)."""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, 'w', encoding='utf-8') as f:
        json.dump({'lang': 'fr', 'source': source, 'cues': cues}, f, ensure_ascii=False, separators=(',', ':'))
    if os.sep + 'site' + os.sep + 'sous-titres' + os.sep in dest:
        dest_pub = dest.replace(os.path.join('site', 'sous-titres'), os.path.join('public', 'sous-titres'), 1)
        dir_pub = os.path.dirname(dest_pub)
        if os.path.isdir(dir_pub):
            try:
                import shutil
                shutil.copyfile(dest, dest_pub)
            except Exception:
                pass
    return dest


def file_prioritaire(episodes, existants):
    """Episodes sans fichier FR : jamais vus d'abord, externes exclus (comme le robot)."""
    todo = []
    for ep in episodes:
        if not isinstance(ep, dict) or not ep.get('id') or ep.get('subfr'):
            continue
        if ep.get('mode') == 'external':
            continue
        cle = ep.get('cle')
        if cle and cle in existants:
            continue
        todo.append(ep)
    return todo


def main(argv=None):
    ap = argparse.ArgumentParser(description='Robot sous-titres : collecte + génération FR par épisode.')
    ap.add_argument('--vid', required=True, help='ID vidéo YouTube')
    ap.add_argument('--sid', default='', help='ID série (nom du fichier)')
    ap.add_argument('--n', default='', help='Numéro d\'épisode (nom du fichier)')
    ap.add_argument('--out', default='', help='Dossier de sortie (défaut: ./sous-titres)')
    ap.add_argument('--titre', default='', help='Titre pour la collecte web')
    ap.add_argument('--duree', type=float, default=None, help='Durée connue (secondes)')
    ap.add_argument('--budget-sec', type=float, default=600, help='Budget temps global (s)')
    ap.add_argument('--dry-run', action='store_true', help='Ne rien écrire')
    args = ap.parse_args(argv)
    deadline = time.time() + args.budget_sec if args.budget_sec else None
    res = collecte_episode(args.vid, titre=args.titre, n_episode=args.n or None,
                           deadline=deadline, duree_connue=args.duree)
    sortie = {'etat': res['etat'], 'source': res.get('source', ''),
              'nb_cues': len(res['cues']) if res.get('cues') else 0}
    if res.get('valid'):
        sortie['valid'] = res['valid']
    if res['etat'] == 'ok' and res.get('cues') and not args.dry_run:
        dossier = args.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sous-titres')
        nom = ('%s-%s.json' % (args.sid, args.n)) if (args.sid and args.n) else ('%s.json' % args.vid)
        dest = os.path.join(dossier, nom)
        ecris_fichier(res['cues'], res['source'], dest)
        sortie['fichier'] = dest
    print(json.dumps(sortie, ensure_ascii=False))
    return 0 if res['etat'] == 'ok' else 1


if __name__ == '__main__':
    sys.exit(main())
