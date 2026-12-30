#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fabrication des sous-titres FR par l'audio (mission du 30/12/2026,
choix de la propriétaire : TOUT le catalogue, audio d'abord, piste
YouTube française en secours seulement si l'audio échoue).

Lancé par .github/workflows/fabrication-sous-titres.yml (job long dédié,
borné par --minutes) : pour chaque épisode sans fichier FR, dans l'ordre
nouveaux épisodes d'abord, séries prioritaires ensuite, reste du
catalogue après :
1) téléchargement de l'audio + transcription turque par Whisper
   (fabrication maison, aucune piste YouTube) ;
2) traduction en français (moteur interne du collecteur, repli service
   en ligne) avec validation du français réel avant écriture ;
3) secours si l'audio échoue : transcription automatique turque lue
   chez YouTube puis traduite ; en dernier recours, piste FR YouTube
   convertie en fichier du site.
Chaque issue est notée dans le diagnostic du robot
(donnees/langues-episodes.json) : le passage principal ordinaire ne
reprend ensuite que les échecs audio, en secours. Un épisode déjà
fabriqué n'est jamais refait ; un échec audio est réessayé le lendemain.

Lancement : python3 fabrication_audio.py [--minutes 60] [--max-episodes N]
"""
import argparse, json, os, sys, time

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

import auto_update as au
import subtitles_collector as sc

AUJ = au.now_paris().date().isoformat()


def _diag_ep(diag_global, sid, n):
    return (diag_global.get(sid) or {}).get(str(n)) or {}


def _sauve_diag(diag_global):
    try:
        with open(au.LANGUES_FILE, 'w', encoding='utf-8') as f:
            json.dump(diag_global, f, ensure_ascii=False, indent=1)
    except Exception as e:
        print('[fabrication] diagnostic non enregistré (%s)' % e, flush=True)


def _file_existe(sid, n):
    cle = '%s-%s.json' % (sid, n)
    return (os.path.exists(os.path.join(au._SOUS_DIR, cle)) or
            os.path.exists(os.path.join(BASE, 'public', 'sous-titres', cle)))


def _valide_fr(cues_fr, cues_src):
    try:
        v = sc.valide_cues(cues_fr, None)
        return (v.get('score_fr', 0) >= 0.35
                and sc.verdict_langue_cues(cues_fr) == 'francais')
    except Exception:
        return False


def _fabrique_un(vid, sid, n, deadline_ep):
    """Un épisode : audio d'abord. Retourne (etat, source, cues_fr|None).
    etat : 'ok' (source précisée) ou 'audio_echec' (toutes les voies ont échoué)"""
    # 1) Audio direct : téléchargement + transcription Whisper (turc)
    try:
        cues_tr, etat_w = sc.genere_whisper(str(vid), env=None)
    except Exception:
        cues_tr, etat_w = None, 'echec'
    if etat_w == 'generateur_indisponible':
        print("  [fabrication] %s ép.%s : moteur d'écoute indisponible (installation du workflow requise)." % (sid, n), flush=True)
    if etat_w == 'ok' and cues_tr:
        cues_fr, ntrad = sc.traduis_cues(cues_tr, deadline=deadline_ep, src='tr')
        if ntrad >= max(5, len(cues_tr) // 2) and _valide_fr(cues_fr, cues_tr):
            return ('ok', 'whisper-mt', cues_fr)
        print("  [fabrication] %s ép.%s : traduction de l'écoute non validée." % (sid, n), flush=True)
    # 2) Secours : transcription automatique turque (texte ASR) traduite
    try:
        cues_tr2, etat2, _lr = sc.telecharge_piste(str(vid), 'tr', env=None)
    except Exception:
        cues_tr2, etat2 = None, 'echec'
    if etat2 == 'ok' and cues_tr2:
        cues_fr, ntrad = sc.traduis_cues(cues_tr2, deadline=deadline_ep, src='tr')
        if ntrad >= max(5, len(cues_tr2) // 2) and _valide_fr(cues_fr, cues_tr2):
            return ('ok', 'tr-asr-mt', cues_fr)
        print("  [fabrication] %s ép.%s : traduction ASR turque non validée." % (sid, n), flush=True)
    # 3) Dernier secours : piste FR YouTube convertie en fichier du site
    dest = os.path.join(au._SOUS_DIR, '%s-%s.json' % (sid, n))
    try:
        etat3, _nb3 = au._genere_fichier_fr(str(vid), None, dest)
    except Exception:
        etat3 = 'echec'
    if etat3 == 'ok':
        return ('ok', 'fr-youtube-secours', None)
    return ('audio_echec', '', None)


def _file_a_faire():
    series = au._series_pour_sous_titres()
    diag_global = au._diag_charge()
    file = []
    for sr in series:
        if not isinstance(sr, dict):
            continue
        sid = sr.get('id')
        if not sid:
            continue
        for e in sr.get('episodes') or []:
            if not isinstance(e, dict) or not e.get('id') or e.get('n') is None:
                continue
            if e.get('mode') == 'external':
                continue
            if _file_existe(sid, e.get('n')):
                continue
            d = _diag_ep(diag_global, sid, e.get('n'))
            if d.get('_audio_echec') and d.get('_audio_date') == AUJ:
                continue  # déjà échoué aujourd'hui : réessai demain
            nouveau = 0 if not d.get('_sonde') else 1
            prio = 0 if sid in au._SERIES_ST_PRIORITAIRES else 1
            file.append((nouveau, prio, sid, e.get('n'), e.get('id')))
    file.sort()
    return file, diag_global


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--minutes', type=float, default=60)
    ap.add_argument('--max-episodes', type=int, default=0)
    args = ap.parse_args()
    debut = time.time()
    deadline_globale = debut + max(60.0, args.minutes * 60.0)
    file, diag_global = _file_a_faire()
    print('[fabrication] file : %d épisode(s) sans fichier FR (nouveaux et prioritaires d\'abord).' % len(file), flush=True)
    nb_ok = nb_echec = 0
    for idx, (_nv, _pr, sid, n, vid) in enumerate(file):
        if time.time() >= deadline_globale:
            print('[fabrication] boîte temps écoulée — arrêt propre, suite au prochain passage dédié.', flush=True)
            break
        if args.max_episodes and (nb_ok + nb_echec) >= args.max_episodes:
            print('[fabrication] plafond d\'épisodes atteint.', flush=True)
            break
        deadline_ep = min(deadline_globale, time.time() + 1800)
        print('[fabrication] %s ép.%s : audio direct…' % (sid, n), flush=True)
        etat, source, cues_fr = _fabrique_un(vid, sid, n, deadline_ep)
        entree = dict(_diag_ep(diag_global, sid, n))
        entree['_vu'] = True
        if etat == 'ok':
            if cues_fr is not None:
                dest = os.path.join(au._SOUS_DIR, '%s-%s.json' % (sid, n))
                sc.ecris_fichier(cues_fr, source, dest)
            entree.update({'fr': True, 'fr_kind': 'auto',
                           'fr_label': 'Sous-titres français disponibles',
                           'fr_note': '', '_fichier': True,
                           '_audio_fait': True, '_audio_source': source,
                           '_source_st': source})
            nb_ok += 1
            print('[fabrication] %s ép.%s : fichier FR fabriqué (%s).' % (sid, n, source), flush=True)
        else:
            entree['_audio_echec'] = int(entree.get('_audio_echec') or 0) + 1
            entree['_audio_date'] = AUJ
            nb_echec += 1
            print('[fabrication] %s ép.%s : audio en échec (noté, réessai demain ; secours YouTube au passage principal).' % (sid, n), flush=True)
        diag_global.setdefault(sid, {})[str(n)] = entree
        _sauve_diag(diag_global)
    restants = len(file) - nb_ok - nb_echec
    print('[fabrication] BILAN : %d fabriqué(s), %d échec(s), ~%d restant(s) dans la file.' % (nb_ok, nb_echec, restants), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
