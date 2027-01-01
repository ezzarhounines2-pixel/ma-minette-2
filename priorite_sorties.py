# -*- coding: utf-8 -*-
"""Ma Minette — PRIORITÉ SORTIES (étape n°1 du robot, avant tout le reste).

Règle absolue de la propriétaire (01/01/2027) : le robot vérifie d'abord les
sorties — nouveaux épisodes des séries en cours et nouvelles séries pas encore
au catalogue — pour que le site soit toujours à jour. Les actus, les acteurs
et les sous-titres quotidiens passent APRÈS.

À chaque passage (~30 min) :
 1. Séries en cours : épisodes **diffusés** (TVmaze, date + heure de diffusion)
    absents du catalogue -> recherche officielle immédiate sur la chaîne du
    diffuseur (yt-dlp), vérification numéro d'épisode dans le titre, durée et
    disponibilité (oEmbed) avant ajout au catalogue. Échec = on laisse le
    moteur principal (`auto_update.py`) retenter avec des recherches élargies.
 2. Disponibilité du dernier épisode catalogue de chaque série en cours
    (oEmbed) -> alertes persistantes dans donnees/priorite-state.json.
 3. Nouvelles séries : balayage quotidien des premières turques récentes
    (TVmaze schedule, appels espacés, fenêtre glissante) -> candidates hors
    catalogue écrites en coulisses dans donnees/nouvelles-candidates.json
    (jamais publiées automatiquement : vérification diffuseur/producteur/
    plateforme maillon par maillon par le moteur de découverte existant).

Jamais bloquant : toute erreur est journalisée et la sortie reste 0.
Aucun contenu inventé, aucune date devinée, aucune vidéo hébergée.
"""
import datetime
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'donnees')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36'}
DRY_RUN = '--dry-run' in sys.argv
PASSAGE_BUDGET_S = 360  # plafond doux de l'étape prioritaire (~6 min)
DEBUT = time.time()


def _budget_depasse():
    return (time.time() - DEBUT) > PASSAGE_BUDGET_S


def log(m):
    print('[priorite] ' + m, flush=True)


def norm(s):
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', s.lower().replace('ı', 'i')).strip()


def load_json(path, defaut):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return defaut


def save_json(path, obj):
    if DRY_RUN:
        return
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def getj(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def oembed_code(vid):
    if not vid:
        return None
    u = 'https://www.youtube.com/oembed?' + urllib.parse.urlencode(
        {'url': 'https://www.youtube.com/watch?v=' + vid, 'format': 'json'})
    try:
        with urllib.request.urlopen(u, timeout=15) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return None


def ytsearch(q, n=6, timeout=60):
    """Recherche YouTube via yt-dlp (même principe que auto_update.find_episode)."""
    try:
        p = subprocess.run(
            [sys.executable, '-m', 'yt_dlp', '--skip-download', '-j',
             f'ytsearch{n}:{q}'],
            capture_output=True, text=True, timeout=timeout)
    except Exception:
        return []
    out = []
    for line in (p.stdout or '').splitlines():
        line = line.strip()
        if not line.startswith('{'):
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            pass
    return out


def titres_catalogue(series):
    noms = set()
    for s in series:
        vals = [s.get('titre')]
        for k in ('titre_original', 'original_title', 'titre_vo', 'nom_original'):
            if s.get(k):
                vals.append(s.get(k))
        for v in vals:
            n = norm(v)
            if n:
                noms.add(n)
    return noms


def diffuser_de(s, channel_map):
    ch = (s.get('chaine') or '').strip()
    if ch:
        return ch
    m = channel_map.get(str(s.get('id')) or '')
    if isinstance(m, dict):
        return (m.get('nom') or m.get('channel') or m.get('youtube') or '').strip()
    return (str(m).strip() if m else '')


def chercher_episode_officiel(titre, n, chaine):
    """Cherche la publication officielle de l'épisode n. Retourne un dict
    {id,titre,duree} vérifié (numéro dans le titre, durée d'épisode, oEmbed 200)
    ou None. Aucune vidéo non officielle n'est jamais retenue."""
    requetes = []
    if chaine:
        requetes.append(f'{chaine} {titre} {n}. Bölüm')
    requetes.append(f'{titre} {n}. Bölüm tek parça')
    if chaine:
        requetes.append(f'{titre} {n}. Bölüm {chaine}')
    pat = re.compile(r'(?<![0-9])' + re.escape(str(n)) + r'\s*\.\s*Bölüm|'
                     r'(?<![0-9])' + re.escape(str(n)) + r'\s+Bölüm', re.I)
    for q in requetes:
        if _budget_depasse():
            break
        for d in ytsearch(q, n=6):
            vid = d.get('id')
            t = d.get('title') or ''
            dur = d.get('duration') or 0
            if not vid or not pat.search(t):
                continue
            bas = t.lower()
            if any(x in bas for x in ('fragman', 'tanıtım', 'özet', 'sneak')):
                continue
            if dur and dur < 2400:
                continue  # trop court pour un épisode complet
            if oembed_code(vid) != 200:
                continue  # lecture intégrée refusée : on n'ajoute pas un mort
            return {'id': vid, 'titre': t, 'duree': int(dur or 0)}
    return None


def main():
    cat_path = os.path.join(DATA, 'v3-catalogue.json')
    cat = load_json(cat_path, [])
    series = cat.get('series', cat) if isinstance(cat, dict) else cat
    if not isinstance(series, list):
        log('catalogue illisible, abandon propre.')
        return 0
    statuts = load_json(os.path.join(DATA, 'statuts.json'), {})
    channel_map = load_json(os.path.join(DATA, 'channel-map.json'), {})
    state_path = os.path.join(DATA, 'priorite-state.json')
    state = load_json(state_path, {'alertes': {}, 'vues_candidates': [], 'dernier_scan_premieres': ''})
    if not isinstance(state.get('alertes'), dict):
        state['alertes'] = {}
    byid = {str(s.get('id')): s for s in series if isinstance(s, dict)}
    noms_cat = titres_catalogue(series)
    _proch = load_json(os.path.join(DATA, 'prochainement.json'), {})
    _items_proch = _proch if isinstance(_proch, list) else []
    if isinstance(_proch, dict):
        for _v in _proch.values():
            if isinstance(_v, list):
                _items_proch = _items_proch + _v
    for _it in _items_proch:
        if isinstance(_it, dict) and _it.get('titre'):
            noms_cat.add(norm(_it.get('titre')))
    maintenant = datetime.datetime.now(datetime.timezone.utc)
    ajouts = 0

    # --- 1) Séries en cours : écarts de diffusion -> recherche officielle immédiate
    for sid, v in list(statuts.items()):
        if _budget_depasse():
            log('budget de passage épuisé : suite au prochain passage.')
            break
        if not isinstance(v, dict) or v.get('statut') != 'En cours':
            continue
        s = byid.get(str(sid))
        tid = v.get('tvmaze_id')
        if not s or not tid:
            continue
        try:
            eplist = getj(f'https://api.tvmaze.com/shows/{tid}/episodes')
        except Exception as e:
            log(f'{sid}: TVmaze illisible ({type(e).__name__}), on passe.')
            continue
        time.sleep(1.2)
        # Numérotation globale : ordre (saison, numéro), hors specials saison 0.
        ordered = sorted([e for e in eplist if e.get('season', 0) >= 1 and e.get('number')],
                         key=lambda e: (e.get('season', 0), e.get('number', 0)))
        presents = {e.get('n') for e in (s.get('episodes') or [])}
        for idx, e in enumerate(ordered, 1):
            airstamp = e.get('airstamp') or ''
            try:
                dt = datetime.datetime.fromisoformat(airstamp.replace('Z', '+00:00'))
            except Exception:
                continue
            if dt > maintenant:
                continue  # pas encore diffusé (date + heure, jamais devinées)
            if idx in presents:
                continue
            titre_s = s.get('titre') or v.get('titre') or sid
            chaine = diffuser_de(s, channel_map) or v.get('chaine') or ''
            log(f'{sid} épisode {idx} diffusé (' + dt.strftime('%d/%m %H:%M') +
                ' UTC) absent du catalogue -> recherche officielle' +
                (f' sur {chaine}…' if chaine else '…'))
            trouve = chercher_episode_officiel(titre_s, idx, chaine)
            if trouve:
                s.setdefault('episodes', []).append({
                    'n': idx, 'id': trouve['id'], 'titre': trouve['titre'],
                    'duree': trouve['duree'], 'resume': '', 'subfr': None, 'lang': None})
                s['episodes'].sort(key=lambda x: x.get('n', 0))
                presents.add(idx)
                ajouts += 1
                log(f'  AJOUTÉ {sid} épisode {idx} : {trouve["id"]} — "{trouve["titre"][:70]}"')
            else:
                log(f'  non trouvé/vérifié ce passage — auto_update retentera élargi.')
        # Disponibilité du dernier épisode catalogue (oEmbed)
        eps = s.get('episodes') or []
        if eps:
            dernier = max(eps, key=lambda x: x.get('n', 0))
            code = oembed_code(dernier.get('id'))
            cle = f"{sid}-{dernier.get('n')}"
            if code != 200:
                state['alertes'][cle] = {'code': code, 'videoId': dernier.get('id'),
                                          'date': maintenant.date().isoformat()}
                log(f'alerte disponibilité {cle} {dernier.get("id")} -> oEmbed {code}')
            elif cle in state['alertes']:
                del state['alertes'][cle]
                log(f'disponibilité rétablie {cle}')

    if ajouts and not DRY_RUN:
        save_json(cat_path, cat)
        log(f'{ajouts} épisode(s) ajouté(s) au catalogue ce passage.')

    # --- 2) Nouvelles séries : balayage quotidien des premières TR récentes
    aujourdhui = maintenant.date()
    if state.get('dernier_scan_premieres') != aujourdhui.isoformat() and not _budget_depasse():
        vus_cand = set(state.get('vues_candidates') or [])
        cand_path = os.path.join(DATA, 'nouvelles-candidates.json')
        cand_exist = load_json(cand_path, [])
        connues = {c.get('tvmaze_id') for c in cand_exist if isinstance(c, dict)}
        nouvelles_cand = []
        # Première exécution : 7 jours ; ensuite fenêtre glissante de 2 jours/jour.
        nb_jours = 7 if not state.get('dernier_scan_premieres') else 2
        erreurs = 0
        for delta in range(nb_jours):
            if _budget_depasse() or erreurs >= 3:
                break
            jour = (aujourdhui - datetime.timedelta(days=delta)).isoformat()
            try:
                sched = getj(f'https://api.tvmaze.com/schedule?country=TR&date={jour}')
            except Exception as e:
                erreurs += 1
                log(f'premieres {jour}: TVmaze illisible ({type(e).__name__})')
                time.sleep(2)
                continue
            erreurs = 0
            for e in sched:
                if e.get('season') != 1 or e.get('number') != 1:
                    continue
                show = e.get('show') or (e.get('_embedded', {}).get('show', {}) if isinstance(e.get('_embedded'), dict) else {})
                nom = show.get('name') or ''
                if not nom or show.get('id') in vus_cand or show.get('id') in connues:
                    continue
                if norm(nom) in noms_cat:
                    continue
                vus_cand.add(show.get('id'))
                nouvelles_cand.append({
                    'titre': nom, 'tvmaze_id': show.get('id'),
                    'premiere': (e.get('airdate') or jour),
                    'chaine': ((show.get('network') or show.get('webChannel') or {}).get('name') or ''),
                    'statut': show.get('status') or '', 'source': 'TVmaze schedule TR',
                    'decouvert_le': aujourdhui.isoformat()})
            time.sleep(1.5)
        if nouvelles_cand:
            merged_cand = nouvelles_cand + [c for c in cand_exist if c not in nouvelles_cand]
            save_json(cand_path, merged_cand[:200])
            log(f'{len(nouvelles_cand)} nouvelle(s) candidate(s) en coulisses.')
        state['dernier_scan_premieres'] = aujourdhui.isoformat()
        state['vues_candidates'] = sorted(v for v in vus_cand if v)
    save_json(state_path, state)
    log(f'terminée (dry-run={DRY_RUN}) : {ajouts} ajout(s), {len(state["alertes"])} alerte(s) active(s).')
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as e:
        print('[priorite] erreur non bloquante:', str(e)[:200], flush=True)
        raise SystemExit(0)
