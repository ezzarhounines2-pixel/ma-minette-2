#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Découverte automatique de nouvelles séries turques pour Ma Minette.

À chaque passage — veille quasi continue, toutes les 6 h (limité à 4 nouvelles séries évaluées par passage, voir plus bas) :
1. Repère les séries turques en cours sur les diffuseurs principaux (grille TVMaze pays TR, hier–aujourd'hui) ET les nouveautés annoncées (grille des 30 prochains jours : premières à venir suivies dans donnees/veille.json jusqu'à leur éligibilité).
2. Pour les candidates jamais évaluées : cherche la chaîne YouTube officielle/distributeur,
   cartographie les épisodes complets et teste leur intégrabilité (oEmbed).
3. **Règle utilisateur (27/12/2026) : on met TOUT.** Une série en cours est ajoutée dès qu'au moins
   un épisode officiel est cartographié — même si elle vient de sortir avec 1 seul épisode, même si
   des épisodes manquent ou ne sont que en lien externe. Plus aucun seuil de pourcentage ni de
   cartographie minimale ne refuse une série. Les épisodes manquants ou hors lecteur sont signalés
   « incomplets » sur le site (liste dans la fiche) et leur recherche est relancée sans relâche par
   auto_update.py à chaque passage. Une candidate sans chaîne officielle ni cartographie n'est pas
   abandonnée : elle est réévaluée à chaque passage.
4. Régénère le site et le redéploie (ship.page) si au moins une série est ajoutée.

Les séries déjà terminées ne sont pas découvertes ici (elles restent validées au cas par cas).
"""
import html, json, os, re, subprocess, sys, unicodedata, urllib.request
from datetime import date, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
from auto_update import log, ensure_env, oembed_code, ytsearch, deploy, inject_affiches, _texte_modele, applique_modele  # noqa: E402

DATA = os.path.join(BASE, 'donnees')
AUTO_FILE = os.path.join(DATA, 'auto-series.json')
EXCL_FILE = os.path.join(DATA, 'discovery-exclusions.json')
VEILLE_FILE = os.path.join(DATA, 'veille.json')
MAX_PER_RUN = 4
MIN_PREMIERE = '2025-01-01'
# « Nouvelle série » (≤ 4 épisodes diffusés ou première ≤ 60 jours) : sert seulement
# à signaler la série comme nouvelle sur le site ; ce n'est plus un seuil d'acceptation
# (règle utilisateur du 27/12/2026 : on met tout, voir la docstring).
NEW_MAX_EPISODES = 4
NEW_MAX_DAYS = 60
NETWORKS = {'kanal d', 'star tv', 'show tv', 'atv', 'now', 'trt 1', 'trt', 'kanal 7', 'tv8', 'trt1'}
GENRE_EXCLU = {'reality', 'talk', 'news', 'sport', 'game show', 'variety', 'music', 'documentary'}
GENRE_FR = {'Drama': 'Drame', 'Romance': 'Romance', 'Comedy': 'Comédie', 'Thriller': 'Thriller',
            'Crime': 'Policier', 'Action': 'Action', 'Horror': 'Horreur', 'Fantasy': 'Fantaisie',
            'Science-Fiction': 'Science-fiction', 'Mystery': 'Mystère', 'Adventure': 'Aventure',
            'Family': 'Familial', 'History': 'Historique', 'War': 'Guerre'}
HUES = [('#7f1d1d', '#b45309'), ('#881337', '#be185d'), ('#1e3a5f', '#0369a1'),
        ('#065f46', '#059669'), ('#4c1d95', '#9d174d'), ('#111827', '#374151'),
        ('#7c2d12', '#c2410c'), ('#164e63', '#0e7490')]
KNOWN_TITLES = ['Karakuyu', 'Fatmagül’ün Suçu Ne ?', 'Aşk-ı Memnu', 'Kara Sevda', 'Erkenci Kuş',
                'Kiralık Aşk', 'İstanbullu Gelin', 'Ezel', 'Vatanım Sensin', 'Anne',
                'Siyah Beyaz Aşk', 'İçerde', 'Dolunay', 'Uzak Şehir']
# Catalogue « contenu » (28/12/2026, demande utilisateur : plus de séries à regarder) :
# grandes séries turques célèbres, y compris terminées/anciennes, que la découverte
# par grille (séries en cours depuis MIN_PREMIERE) ne voyait jamais. Évaluées en
# priorité, avec la même règle « on met tout » (au moins 1 épisode officiel cartographié).
CATALOGUE = ['Yargı', 'Çukur', 'Sen Çal Kapımı', 'Kuruluş: Osman', 'Teşkilat', 'Gönül Dağı',
             'Hercai', 'Camdaki Kız', 'Sadakatsiz', 'Üç Kız Kardeş', 'Aile', 'Kadın',
             'Mucize Doktor', 'Muhteşem Yüzyıl', 'Diriliş Ertuğrul', 'Arka Sokaklar']

def catalogue_candidates(today):
    """Séries du catalogue ci-dessus, retrouvées sur TVMaze (nom exact), même terminées."""
    from urllib.parse import quote as urlquote
    out = []
    for title in CATALOGUE:
        try:
            res = fetch_json('https://api.tvmaze.com/search/shows?q=' + urlquote(title))
        except Exception:
            continue
        show = None
        for r in res or []:
            s = r.get('show') or {}
            if norm(s.get('name') or '') == norm(title):
                show = s
                break
        if not show or show.get('language') != 'Turkish':
            continue
        net = ((show.get('network') or show.get('webChannel') or {}).get('name') or '')
        if norm(net) not in NETWORKS:
            continue
        genres = show.get('genres') or []
        if any(norm(g) in GENRE_EXCLU for g in genres):
            continue
        try:
            eps = fetch_json(f"https://api.tvmaze.com/shows/{show['id']}/episodes")
        except Exception:
            continue
        _aired_eps = [e for e in eps if e.get('airdate') and e['airdate'] <= today.isoformat() and (e.get('season') or 0) >= 1]
        _aired_eps.sort(key=lambda e: (e.get('airdate') or '', e.get('season') or 0, e.get('number') or 0))
        aired = list(range(1, len(_aired_eps) + 1))
        if not aired:
            continue
        out.append({'show': show, 'aired': aired, 'network': net, 'catalogue': True})
    return out

EXCL_KW = ('Fragman', 'Özet', 'Tanıtım', 'Trailer', 'Tüm Bölümler', 'Saatte', 'Filmi',
           'Maraton', 'Komple', 'Sahnesi', 'Sahne', 'Özel Bölüm')

def norm(s):
    s = unicodedata.normalize('NFD', s or '')
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    return s.replace('ı', 'i').lower().strip()

def slugify(t, fallback):
    s = norm(t)
    s = re.sub(r"[^a-z0-9]+", '-', s).strip('-')
    return s[:48] or fallback

def fetch_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'MaMinetteDiscover/1.0'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)

def load_json(path, default):
    try:
        return json.load(open(path, encoding='utf-8'))
    except Exception:
        return default

def save_json(path, data):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)

def enum_channel(cid, env):
    r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--flat-playlist', '--no-warnings', '-j',
                        f'https://www.youtube.com/channel/{cid}/videos'],
                       capture_output=True, text=True, timeout=900, env=env)
    items = []
    for line in r.stdout.splitlines():
        if line.strip().startswith('{'):
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get('id'):
                items.append(d)
    return items

def epnum(t):
    for pat in (r'(\d+)\s*\.\s*Bölüm', r'(\d+)\s*-\s*Bölüm', r'Bölüm\s*(\d+)', r'Episode\s+(\d+)'):
        m = re.search(pat, t, re.I)
        if m:
            return int(m.group(1))
    return None

def find_official_channel(title, env):
    """Première chaîne (officielle présumée) ayant un épisode complet intégrable.
    Plusieurs formulations de recherche (la recherche YouTube échoue parfois à vide).
    Repli « on met tout » (27/12/2026) : si aucun épisode intégrable n'est trouvé,
    retourne quand même la meilleure chaîne candidate (score ≥ 2 : le nom de la
    chaîne rappelle la série ou un diffuseur principal), pour cartographier les
    épisodes en lien externe ; auto_update.py cherchera ensuite la version
    intégrable à chaque passage."""
    fallback = None
    for q in (f'{title} 1. Bölüm', f'{title} Bölüm 1', f'{title} dizisi'):
        scored = []
        for d in ytsearch(q, env, n=6):
            t = d.get('title') or ''
            dur = d.get('duration') or 0
            if dur < 2400 or dur > 14400 or epnum(t) is None:
                continue
            if any(k.lower() in t.lower() for k in EXCL_KW):
                continue
            ch = d.get('channel') or ''
            score = 0
            if norm(title) and norm(title) in norm(ch):
                score += 3
            elif any(w in norm(ch) for w in norm(title).split() if len(w) > 3):
                score += 2
            if norm(ch) in NETWORKS:
                score += 1
            scored.append((-score, d))
        scored.sort(key=lambda x: x[0])
        for negscore, d in scored:
            if d.get('channel_id') and oembed_code(d['id']) == 200:
                return d['channel_id'], d.get('channel') or ''
            if fallback is None and d.get('channel_id') and -negscore >= 2:
                fallback = (d['channel_id'], d.get('channel') or '')
    return fallback if fallback else (None, '')

def cartography(cid, env, max_ep):
    items = enum_channel(cid, env)
    cand = {}
    for d in items:
        t = d.get('title') or ''
        if any(k.lower() in t.lower() for k in EXCL_KW):
            continue
        dur = d.get('duration') or 0
        if dur < 2400 or dur > 14400:
            continue
        n = epnum(t)
        if n and 1 <= n <= max_ep:
            cand.setdefault(n, []).append(d)
    # Règle utilisateur (27/12/2026) : on prend tous les épisodes trouvés, même
    # avec des trous (ex. épisode 1 introuvable pour l'instant) ; les absents
    # seront signalés manquants sur le site et recherchés sans relâche.
    mapped = sorted(cand.keys())
    chosen = {}
    embeddable = 0
    for n in mapped:
        lst = sorted(cand[n], key=lambda d: (('4K' in (d.get('title') or '') or 'ULTRA' in (d.get('title') or '')), d.get('duration') or 0), reverse=True)
        seen, uniq = set(), []
        for d in lst:
            if d['id'] not in seen:
                seen.add(d['id']); uniq.append(d)
        pick, code = None, None
        for d in uniq[:5]:
            code = oembed_code(d['id'])
            if code == 200:
                pick = d; break
        if pick:
            chosen[str(n)] = {'id': pick['id'], 'titre': pick.get('title') or '', 'duree': pick.get('duration'), 'oembed': 200}
            embeddable += 1
        else:
            d0 = uniq[0]
            chosen[str(n)] = {'id': d0['id'], 'titre': d0.get('title') or '', 'duree': d0.get('duration'), 'oembed': code}
    return chosen, mapped, embeddable

def discover_candidates(today):
    """Séries turques en cours (éligibles à l'évaluation) + séries annoncées/à venir (veille)."""
    ids, forward_ids = [], []
    for back in range(10):
        d = (today - timedelta(days=back)).isoformat()
        try:
            sched = fetch_json(f'https://api.tvmaze.com/schedule?country=TR&date={d}')
        except Exception:
            continue
        for e in sched or []:
            sid = (e.get('_links', {}).get('show', {}) or {}).get('href', '').rstrip('/').split('/')[-1]
            if sid and sid.isdigit():
                ids.append(int(sid))
    for ahead in range(1, 31):
        d = (today + timedelta(days=ahead)).isoformat()
        try:
            sched = fetch_json(f'https://api.tvmaze.com/schedule?country=TR&date={d}')
        except Exception:
            continue
        for e in sched or []:
            sid = (e.get('_links', {}).get('show', {}) or {}).get('href', '').rstrip('/').split('/')[-1]
            if sid and sid.isdigit():
                forward_ids.append(int(sid))
    out, veille = [], []
    for sid in sorted(set(ids) | set(forward_ids)):
        try:
            show = fetch_json(f'https://api.tvmaze.com/shows/{sid}')
        except Exception:
            continue
        if show.get('language') != 'Turkish':
            continue
        net = ((show.get('network') or show.get('webChannel') or {}).get('name') or '')
        if norm(net) not in NETWORKS:
            continue
        genres = show.get('genres') or []
        if any(norm(g) in GENRE_EXCLU for g in genres):
            continue
        prem = show.get('premiered') or ''
        status = show.get('status') or ''
        try:
            eps = fetch_json(f'https://api.tvmaze.com/shows/{sid}/episodes')
        except Exception:
            continue
        aired = sorted({int(e['number']) for e in eps if e.get('number') and e.get('airdate') and e['airdate'] <= today.isoformat()})
        is_upcoming = bool(prem and prem >= today.isoformat()) or \
            (not aired and status in ('Running', 'To Be Determined', 'In Development'))
        if is_upcoming:
            veille.append({'tvmaze_id': sid, 'titre': show.get('name') or '',
                           'chaine': net, 'premiere': prem, 'statut': status,
                           'genres': genres})
            if not aired:
                continue
        if status not in ('Running', 'To Be Determined'):
            continue
        if prem < MIN_PREMIERE:
            continue
        if not aired:
            continue
        out.append({'show': show, 'aired': aired, 'network': net})
    out.sort(key=lambda x: x['show'].get('premiered') or '', reverse=True)
    veille.sort(key=lambda x: x.get('premiere') or '')
    return out, veille

def main():
    env = ensure_env()
    today = date.today()
    auto = load_json(AUTO_FILE, [])
    excl = load_json(EXCL_FILE, {})
    known_norm = {norm(t) for t in KNOWN_TITLES} | {norm(a.get('titre', '')) for a in auto}
    cands, veille = discover_candidates(today)
    try:
        catalogue = catalogue_candidates(today)
    except Exception as e:
        catalogue = []
        log(f"Catalogue contenu : recherche ignorée ({e})")
    if catalogue:
        ids_cat = {str(c['show'].get('id')) for c in catalogue}
        cands = catalogue + [c for c in cands if str(c['show'].get('id')) not in ids_cat]
        log(f"Catalogue contenu : {len(catalogue)} grande(s) série(s) célèbre(s) proposée(s) en priorité (terminées comprises).")
    # Carnet de veille : nouveautés annoncées pas encore répertoriées, suivies jusqu'à éligibilité
    existing_veille = load_json(VEILLE_FILE, {})
    auto_ids = {str(a.get('tvmaze_id')) for a in auto}
    for v in veille:
        vsid = str(v['tvmaze_id'])
        if vsid in auto_ids:
            continue
        rec = existing_veille.get(vsid, {})
        rec.update(v)
        rec.setdefault('vu_premier', today.isoformat())
        rec['vu_le'] = today.isoformat()
        existing_veille[vsid] = rec
    for vsid in list(existing_veille):
        prem = existing_veille[vsid].get('premiere') or ''
        if prem and prem < (today - timedelta(days=60)).isoformat() and existing_veille[vsid].get('statut') == 'Ended':
            del existing_veille[vsid]
    save_json(VEILLE_FILE, existing_veille)
    log(f"Veille : {len(existing_veille)} série(s) annoncée(s)/à venir suivie(s), pas encore répertoriées (donnees/veille.json).")
    log(f"Découverte : {len(cands)} série(s) turque(s) en cours candidates (diffuseurs principaux, depuis {MIN_PREMIERE}).")
    evaluated = added = 0
    for c in cands:
        if evaluated >= MAX_PER_RUN:
            break
        show = c['show']
        sid = str(show['id'])
        title = show.get('name') or ''
        if norm(title) in known_norm and not c.get('catalogue'):
            continue
        if c.get('catalogue') and norm(title) in {norm(a.get('titre', '')) for a in auto}:
            continue
        if sid in excl:
            # Jamais abandonnée : une candidate sans chaîne ni cartographie
            # est réévaluée à chaque passage (règle utilisateur, 27/12/2026).
            del excl[sid]
        evaluated += 1
        log(f"Évaluation de « {title} » ({c['network']}, {len(c['aired'])} épisode(s) diffusés)…")
        cid, chname = find_official_channel(title, env)
        if not cid:
            excl[sid] = {'titre': title, 'motif': 'aucune chaîne officielle intégrable trouvée', 'date': today.isoformat()}
            log(f"  ✗ « {title} » écartée : pas de chaîne officielle intégrable trouvée.")
            continue
        chosen, mapped, emb = cartography(cid, env, max(c['aired']))
        ratio = (emb / len(mapped)) if mapped else 0
        manquants = [n for n in c['aired'] if chosen.get(str(n), {}).get('oembed') != 200]
        complet = not manquants
        # « Nouvelle série » : uniquement pour signaler la série comme nouvelle
        # (note/badge sur le site), plus comme seuil d'acceptation.
        try:
            age_jours = (today - date.fromisoformat(show.get('premiered') or '')).days
        except Exception:
            age_jours = 9999
        is_new = len(c['aired']) <= NEW_MAX_EPISODES or age_jours <= NEW_MAX_DAYS
        # Règle utilisateur (27/12/2026) : on met TOUT. Dès qu'au moins un épisode
        # officiel est cartographié (même 1 seul, même incomplet ou seulement en
        # lien externe), la série est ajoutée ; les manquants sont signalés sur
        # sa page (complet/episodes_manquants ci-dessous) et auto_update.py
        # relancera leur recherche à chaque passage, indéfiniment.
        if not mapped:
            excl[sid] = {'titre': title,
                         'motif': 'aucun épisode officiel cartographié pour le moment',
                         'date': today.isoformat()}
            log(f"  ✗ « {title} » pas encore ajoutée : aucun épisode officiel cartographié "
                f"— réévaluée au prochain passage.")
            continue
        slug = slugify(title, f"serie-{sid}")
        save_json(os.path.join(DATA, f'{slug}-episodes.json'), chosen)
        casting = ''
        try:
            cast = fetch_json(f'https://api.tvmaze.com/shows/{sid}/cast')
            casting = ', '.join((c.get('person') or {}).get('name', '') for c in cast[:3] if (c.get('person') or {}).get('name'))
        except Exception:
            pass
        summary = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', show.get('summary') or ''))).strip()
        genres_fr = [GENRE_FR.get(g, g) for g in (show.get('genres') or [])][:3] or ['Drame']
        hue = HUES[len(auto) % len(HUES)]
        if manquants:
            debut = "Nouvelle série ajoutée dès ses premiers épisodes : " if is_new else ""
            note = (f"{debut}⚠️ Série incomplète pour le moment : {emb} épisode(s) sur {len(c['aired'])} diffusés sont "
                    f"disponibles dans le lecteur intégré ; épisode(s) manquant(s) : {', '.join(map(str, manquants))}. "
                    "Les nouveaux épisodes officiels seront ajoutés au fur et à mesure.")
        else:
            note = 'Ajoutée automatiquement : les nouveaux épisodes officiels sont intégrés au fur et à mesure.'
        entry = {
            'slug': slug, 'titre': title, 'annees': ((show.get('premiered') or '')[:4] + ('–' + (show.get('ended') or '')[:4] if show.get('status') == 'Ended' and show.get('ended') else '–')),
            'chaine': c['network'], 'genre': genres_fr,
            'casting': casting or 'Casting en cours de référencement',
            'synopsis': ('Nouvelle série turque ajoutée automatiquement dès ses premiers épisodes officiels. '
                         + (summary[:240] if summary else '')),
            'statut': ('Terminée' if show.get('status') == 'Ended' else 'En cours'), 'hue': list(hue), 'file': f'{slug}-episodes.json',
            'badge': 'Nouveau',
            # Affiche officielle (grande image portrait TVMaze) : injectee dans
            # le site par auto_update.inject_affiches() apres chaque regeneration,
            # pour que la serie ait sa belle affiche partout, visages bien places.
            'affiche': ((show.get('image') or {}).get('original') or (show.get('image') or {}).get('medium') or ''),
            'affiche_focale': '50% 25%',
            'note': note,
            'complet': complet, 'nouvelle': bool(is_new), 'episodes_manquants': manquants, 'diffuses': len(c['aired']),
            'tvmaze_id': sid, 'added': today.isoformat(), 'maj': today.isoformat(),
        }
        auto.append(entry)
        known_norm.add(norm(title))
        added += 1
        extra = '' if complet else f" (INCOMPLÈTE : épisode(s) manquant(s) {', '.join(map(str, manquants))})"
        tag_new = ' [nouvelle série]' if (is_new and not complet) else ''
        log(f"  ✓ « {title} » AJOUTÉE au site : {len(mapped)} épisodes cartographiés, {emb} intégrables{extra}{tag_new} (chaîne : {chname}).")
    save_json(AUTO_FILE, auto)
    save_json(EXCL_FILE, excl)
    log(f"Découverte terminée : {evaluated} évaluée(s), {added} ajoutée(s).")
    if added:
        modele_txt = _texte_modele()
        b = subprocess.run([sys.executable, os.path.join(BASE, 'build_site.py')],
                           capture_output=True, text=True, cwd=BASE, timeout=300)
        log('Site régénéré : ' + (b.stdout.strip().splitlines() or ['(sans sortie)'])[-1])
        if b.returncode == 0:
            try:
                applique_modele(modele_txt)
            except Exception as e:
                log(f"Restauration du modèle ignorée ({e})")
            try:
                inject_affiches()
            except Exception as e:
                log(f"Injection des affiches ignorée ({e})")
            rec = deploy()
            if rec and rec.get('url'):
                log(f"Site redéployé automatiquement : {rec['url']} (expire le {rec.get('expires_at')})")
    return 0

if __name__ == '__main__':
    sys.exit(main())
