#!/usr/bin/env python3
"""Test grandeur nature : sous-titres FR automatiques pour UN épisode.

Chaîne testée, dans l'ordre :
  1. Liste des pistes YouTube de la vidéo (provenances visibles, ex. fr-tr).
  2. Échantillon de la piste libellée FR + verdict de langue réelle
     (verif-langue integré via subtitles_collector.verdict_langue_cues).
     - si piste FR MANUELLE et texte confirmé français : rien à faire, stop.
     - sinon (turc déguisé, auto-traduction fr-tr, absence, échec réseau) :
       on ne branche rien, on passe à la transcription.
  3. Téléchargement audio du tronçon demandé + transcription turque
     (faster-whisper small int8, correctif PyAV du cahier des charges).
  4. Traduction turc -> français (NLLB-200-distilled-600M, tur_Latn->fra_Latn).
     Si le modèle ne peut pas se charger (mémoire du bac à sable), le script
     s'arrête proprement : transcription + rapport sont conservés, et le
     message dit que la traduction se teste dans GitHub Actions.
  5. Sorties : rapport lisible, <sid>-<n>.tr.srt, et si traduction OK le
     fichier du site <sid>-<n>.json + <sid>-<n>.fr.srt.

Usage (test = 1 minute au milieu d'un dialogue) :
  python3 test_episode_auto.py --video qbWtPFMgRk8 --sid askimemnu --n 1 \
      --debut 390 --minutes 1
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)


def horodatage_srt(sec):
    sec = max(float(sec), 0.0)
    h = int(sec // 3600); m = int((sec % 3600) // 60); s = sec % 60
    return f"{h:02d}:{m:02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"


def ecris_srt(cues, chemin):
    with open(chemin, 'w', encoding='utf-8') as f:
        for i, (d, fin, txt) in enumerate(cues, 1):
            f.write(f"{i}\n{horodatage_srt(d)} --> {horodatage_srt(fin)}\n{txt}\n\n")


def ffmpeg_exe():
    """ffmpeg portable (imageio-ffmpeg), comme dans le cahier des charges."""
    import shutil
    exe = shutil.which('ffmpeg')
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def decode_audio_corrige(input_file, sampling_rate=16000):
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



def _traduit_json(entree, sortie):
    """Mode sous-processus : traduit les cues TR (json) -> FR (json)."""
    import torch
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
    torch.set_num_threads(2)
    cues_tr = json.load(open(entree, encoding='utf-8'))
    tok = AutoTokenizer.from_pretrained('facebook/nllb-200-distilled-600M',
                                        src_lang='tur_Latn')
    model_n = AutoModelForSeq2SeqLM.from_pretrained('facebook/nllb-200-distilled-600M')
    model_n.eval()
    tok.tgt_lang = 'fra_Latn'
    cues_fr = []
    for d, f_, txt in cues_tr:
        entrees = tok(txt, return_tensors='pt')
        with torch.no_grad():
            sortie_t = model_n.generate(**entrees, max_length=120)
        fr = tok.decode(sortie_t[0], skip_special_tokens=True).strip()
        cues_fr.append([d, f_, fr or txt])
    with open(sortie, 'w', encoding='utf-8') as fh:
        json.dump(cues_fr, fh, ensure_ascii=False)
    print(f'TRADUIT {len(cues_fr)} cues')


def main():
    if len(sys.argv) > 1 and sys.argv[1] == '--traduit-json':
        _traduit_json(sys.argv[2], sys.argv[3])
        return
    ap = argparse.ArgumentParser(description="Test sous-titres auto pour 1 épisode")
    ap.add_argument('--video', required=True, help="ID vidéo YouTube ou URL")
    ap.add_argument('--sid', required=True, help="slug série (ex. askimemnu)")
    ap.add_argument('--n', type=int, required=True, help="numéro d'épisode")
    ap.add_argument('--debut', type=float, default=0, help="début du tronçon (secondes)")
    ap.add_argument('--minutes', type=float, default=2, help="durée du tronçon (minutes)")
    ap.add_argument('--outdir', default=os.path.join(HERE, 'test_auto_sortie'))
    ap.add_argument('--audio-fichier', default='', help="audio déjà téléchargé : saute l'étape téléchargement")
    args = ap.parse_args()

    vid = args.video
    if 'v=' in vid:
        vid = vid.split('v=')[1].split('&')[0]
    url = 'https://www.youtube.com/watch?v=' + vid
    os.makedirs(args.outdir, exist_ok=True)
    base = f"{args.sid}-{args.n}"
    rapport = []
    def log(msg):
        print(msg, flush=True)
        rapport.append(msg)

    t_debut = time.time()
    log("=" * 70)
    log(f"TEST SOUS-TITRES AUTO — {base} — vidéo {vid}")
    log(f"Tronçon testé : {args.debut:.0f}s à {args.debut + args.minutes * 60:.0f}s")
    log("=" * 70)

    # --- 1) Pistes disponibles (provenances) ---
    log("\n[1/5] Pistes YouTube disponibles...")
    try:
        r = subprocess.run([sys.executable, '-m', 'yt_dlp', '-j', '--skip-download',
                            '--no-warnings', '--no-playlist', url],
                           capture_output=True, text=True, timeout=180)
        info = json.loads(r.stdout)
        manuelles = sorted((info.get('subtitles') or {}).keys())
        autos = sorted((info.get('automatic_captions') or {}).keys())
        log(f"  manuelles : {manuelles or 'aucune'}")
        log(f"  automatiques (traductions YouTube 'depuis le turc') : "
            f"{[a for a in autos if not a.endswith('-tr')][:5]}... "
            f"dont fr-tr présent : {'fr-tr' in autos}")
        duree = info.get('duration')
        if duree:
            log(f"  durée vidéo : {duree}s ({duree // 60} min)")
    except Exception as e:
        log(f"  (infos pistes indisponibles : {e})")

    # --- 2) Échantillon de la piste libellée FR + verdict réel ---
    log("\n[2/5] Contrôle de la piste libellée « FR » (texte réel, pas l'étiquette)...")
    import subtitles_collector as sc
    cues_fr, etat, lang_reelle = sc.telecharge_piste(vid, 'fr')
    log(f"  téléchargement : etat={etat}, langue réelle du fichier={lang_reelle or '—'}")
    franchi = False
    if etat == 'ok':
        verdict = sc.verdict_langue_cues(cues_fr)
        v = sc.valide_cues(cues_fr)
        log(f"  texte lu : verdict={verdict}, score_fr(ancien)={v['score_fr']}, cues={len(cues_fr)}")
        if lang_reelle == 'fr' and verdict == 'francais':
            log("  ✅ VRAIE piste FR manuelle confirmée : rien à transcrire pour cet épisode.")
            franchi = True
        else:
            log("  ⚠️ Pas de vrai FR fiable (auto-traduction YouTube, texte turc, ou incertain) :")
            log("     on ne branche rien — transcription en secours ci-dessous.")
    else:
        log("  ⚠️ Piste FR illisible/absente depuis cet environnement : transcription en secours.")
    if franchi:
        _fin(args, rapport, base, 'fr_manuelle_verifiee')
        return

    # --- 3) Audio du tronçon ---
    log(f"\n[3/5] Téléchargement audio ({args.debut:.0f}s → {args.debut + args.minutes * 60:.0f}s)...")
    tmp = tempfile.mkdtemp(prefix='mmtest_')
    ff = ffmpeg_exe()
    ffdir = os.path.join(tmp, 'ffbin')
    os.makedirs(ffdir)
    lien = os.path.join(ffdir, 'ffmpeg')
    try:
        os.symlink(ff, lien)
    except Exception:
        import shutil; shutil.copyfile(ff, lien)
    fin_sec = args.debut + args.minutes * 60
    if args.audio_fichier:
        wav = os.path.join(tmp, 'seg.wav')
        subprocess.run([ff, '-y', '-v', 'error', '-i', args.audio_fichier,
                        '-ac', '1', '-ar', '16000', wav], check=True, timeout=300)
        log("  audio fourni localement, converti en wav 16 kHz mono.")
        _etape4(args, sc, wav, base, rapport)
        return
    gabarit = os.path.join(tmp, 'seg.%(ext)s')
    r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--no-warnings', '--no-playlist',
                        '--ffmpeg-location', ffdir, '-f', '140',
                        '--download-sections', f'*{args.debut:.0f}-{fin_sec:.0f}',
                        '-o', gabarit, url],
                       capture_output=True, text=True, timeout=600)
    fichiers = [os.path.join(tmp, f) for f in os.listdir(tmp)
                if f.startswith('seg.') and os.path.isfile(os.path.join(tmp, f))]
    if r.returncode != 0 or not fichiers:
        log("  ❌ Téléchargement audio échoué : " + (r.stderr or '')[-300:])
        _fin(args, rapport, base, 'echec_audio')
        return
    wav = os.path.join(tmp, 'seg.wav')
    subprocess.run([ff, '-y', '-v', 'error', '-i', fichiers[0], '-ac', '1', '-ar', '16000', wav],
                   check=True, timeout=300)
    log("  audio prêt (wav 16 kHz mono).")
    _etape4(args, sc, wav, base, rapport)
    return


def _etape4(args, sc, wav, base, rapport):
    def log(msg):
        print(msg, flush=True)
        rapport.append(msg)
    # --- 4) Transcription turque (whisper small int8) ---
    log("\n[4/5] Transcription turque (whisper small, int8)...")
    try:
        import faster_whisper.audio as fa
        import faster_whisper.transcribe as ft
        fa.decode_audio = decode_audio_corrige
        ft.decode_audio = decode_audio_corrige
        from faster_whisper import WhisperModel
    except Exception as e:
        log(f"  ❌ faster-whisper indisponible : {e}")
        _fin(args, rapport, base, 'whisper_absent')
        return
    t1 = time.time()
    model = WhisperModel('small', device='cpu', compute_type='int8', cpu_threads=2)
    segments, _info = model.transcribe(wav, language='tr', beam_size=1)
    cues_tr = []
    for s in segments:
        txt = ' '.join((s.text or '').split())
        if txt:
            cues_tr.append([round(args.debut + float(s.start), 2),
                            round(args.debut + float(s.end), 2), txt])
    duree_tr = time.time() - t1
    log(f"  {len(cues_tr)} segments en {duree_tr:.0f}s. Verdict langue : "
        f"{sc.verdict_langue_cues(cues_tr)}")
    for c in cues_tr[:8]:
        log(f"    [{c[0]:.0f}s] {c[2]}")
    chemin_tr = os.path.join(args.outdir, base + '.tr.srt')
    ecris_srt(cues_tr, chemin_tr)
    log(f"  srt turc de travail : {chemin_tr}")

    # --- 5) Traduction NLLB en SOUS-PROCESSUS séparé (RAM isolée) ---
    log("\n[5/5] Traduction turc → français (NLLB, sous-processus séparé)...")
    try:
        del model
        import gc; gc.collect()
    except Exception:
        pass
    tmp_in = os.path.join(args.outdir, base + '.cues_tr.json')
    tmp_out = os.path.join(args.outdir, base + '.cues_fr.json')
    with open(tmp_in, 'w', encoding='utf-8') as fh:
        json.dump(cues_tr, fh, ensure_ascii=False)
    t2 = time.time()
    r = None
    try:
        r = subprocess.run([sys.executable, os.path.abspath(__file__),
                            '--traduit-json', tmp_in, tmp_out],
                           capture_output=True, text=True, timeout=3600)
    except Exception as e:
        log(f"  ⚠️ Sous-processus de traduction interrompu : {e}")
    if r is None or r.returncode != 0 or not os.path.exists(tmp_out):
        detail = (((r.stderr or '')[-400:]) if r else '').strip().replace('\n', ' | ')
        log(f"  ⚠️ Traduction non terminée dans cet environnement (retour {getattr(r, 'returncode', None)}) : {detail}")
        log("     → transcription conservée (.tr.srt) ; la traduction se teste dans GitHub Actions")
        log("       (plus de mémoire). Recette prête : tur_Latn -> fra_Latn, </s> + préfixe cible.")
        _fin(args, rapport, base, 'transcription_ok_traduction_a_tester_actions')
        return
    cues_fr2 = json.load(open(tmp_out, encoding='utf-8'))
    log(f"  {len(cues_fr2)} répliques traduites en {time.time() - t2:.0f}s. "
        f"Verdict : {sc.verdict_langue_cues(cues_fr2)}")
    for c in cues_fr2[:8]:
        log(f"    [{c[0]:.0f}s] {c[2]}")
    chemin_srt = os.path.join(args.outdir, base + '.fr.srt')
    ecris_srt(cues_fr2, chemin_srt)
    chemin_json = os.path.join(args.outdir, base + '.json')
    with open(chemin_json, 'w', encoding='utf-8') as fh:
        json.dump({'lang': 'fr', 'source': 'robot-auto-test', 'cues': cues_fr2},
                  fh, ensure_ascii=False, separators=(',', ':'))
    log(f"  fichier du site : {chemin_json}")
    log(f"  srt français lisible : {chemin_srt}")
    _fin(args, rapport, base, 'ok_traduit')


def _fin(args, rapport, base, statut):
    rapport.append(f"\nSTATUT : {statut}")
    rapport.append("(fichier de rapport du test_episode_auto)")
    chemin = os.path.join(args.outdir, base + '.rapport.txt')
    with open(chemin, 'w', encoding='utf-8') as f:
        f.write("\n".join(rapport) + "\n")
    print(f"\nRapport écrit : {chemin}")


if __name__ == '__main__':
    main()
