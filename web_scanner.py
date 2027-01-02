#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Scanner web Ma Minette — découverte continue de nouvelles séries.

À chaque passage (borné en temps et en nombre d'enquêtes) :
1. Il relit les sources de titres : grilles TVMaze (TR/KR/TH/TW), base ouverte
   DiziLuma (CC-BY-4.0, attribution diziluma.com), Elisa (sitemap + fiches),
   AHS/Turkish123 (liste des séries, titres TR + alias EN), actualités Birsen
   Altuntaş (séries annoncées). Les sources sont listées dans
   donnees/sources-web.json et peuvent être étendues.
2. Il compare aux séries déjà connues (site, veille, registre scanner) :
   seuls les titres JAMAIS vus deviennent des candidates — fil en aiguille :
   une candidate découverte à un passage peut, au suivant, être enquêtée,
   puis intégrée dès que sa piste vidéo est trouvée.
3. Pour chaque candidate enquêtée : recoupement TVMaze (titre exact ou alias,
   pays TR/KR/TH/TW/JP/CN, nb d'épisodes diffusés), puis recherche de la
   chaîne YouTube officielle de la série (requêtes « 1. Bölüm »/« Episode 1 »,
   durée d'épisode complet, numéro d'épisode dans le titre) et cartographie
   des épisodes (intégrabilité vérifiée par oEmbed).
4. Registre : donnees/nouvelles-series-web.json (chaque série inconnue y est
   enregistrée avec ses sources, même sans vidéo pour l'instant).
   Avec --write-auto : une candidate cartographiée (>= 1 épisode officiel)
   est ajoutée à donnees/auto-series.json + son fichier d'épisodes, comme
   discover_series.py / les ajouts Elisa.
5. Elisa est traitée comme source prioritaire : pour une candidate Elisa, le
   scanner compte les pages d'épisodes liées depuis la fiche série et note
   si un média est directement lisible dans le HTML (sinon, accès par lien
   direct/export de la propriétaire — les pages épisodes connectées ne sont
   pas forcées).

Lancement : python3 web_scanner.py [--max-investigations N] [--budget-seconds S]
                                    [--sources a,b] [--no-youtube] [--dry-run]
Sorties préfixées SCANNER_ (consommées par auto_update.py).
"""
import argparse, csv, hashlib, html, io, json, os, re, subprocess, sys, time
import unicodedata, urllib.request, urllib.parse
from datetime import datetime, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
UA = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36'}
PAYS_SCOPE = {'TR'}  # 02/01 proprio : Ma Minette = séries TURQUES uniquement (fini les animés/K-dramas auto-ajoutés)
EXCL_KW = ('fragman', 'özet', 'tanıtım', 'trailer', 'teaser', 'highlights', 'sahnesi',
           'tüm bölümler', 'saatte', 'bölüm fragman', 'episode.*trailer')
HUES = [[244, 114, 182], [56, 189, 248], [167, 139, 250], [251, 191, 36],
        [52, 211, 153], [248, 113, 113], [96, 165, 250], [163, 230, 53]]
GENRES_FR = {'Drama': 'Drame', 'Romance': 'Romance', 'Comedy': 'Comédie',
             'Thriller': 'Thriller', 'Crime': 'Policier', 'Action': 'Action',
             'Fantasy': 'Fantasy', 'Mystery': 'Mystère', 'History': 'Historique',
             'Family': 'Famille', 'War': 'Guerre', 'Adventure': 'Aventure'}


def now_iso():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo('Europe/Paris')).isoformat()[:19]
    except Exception:
        return datetime.now().isoformat()[:19]


def log(msg):
    print(msg, flush=True)


def norm_key(s):
    """Clé de dédoublonnage : minuscules, sans accents ni ponctuation.
    ('Sen Çal Kapımı', 'sen-cal-kapimi' et 'Sen Cal Kapimi' -> même clé.)"""
    x = unicodedata.normalize('NFKD', (s or '').lower())
    x = ''.join(c for c in x if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]', '', x)


def slugify(t, fallback=''):
    x = unicodedata.normalize('NFKD', (t or '').lower())
    x = ''.join(c for c in x if not unicodedata.combining(c))
    x = x.replace('ı', 'i')
    s = re.sub(r'[^a-z0-9]+', '-', x).strip('-')
    return s[:48] or fallback


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace')


def fetch_json(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': 'MaMinetteScanner/1.0'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def load_json(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, type(default)) else default
    except Exception:
        return default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, path)


def texte_propre(page):
    t = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', page, flags=re.S | re.I)
    t = re.sub(r'<[^>]+>', ' ', t)
    return re.sub(r'\s+', ' ', html.unescape(t)).strip()


# ---------------------------------------------------------------- sources ----
def src_tvmaze_schedules():
    """Séries en diffusion (épisode hier/aujourd'hui/demain) sur TVMaze."""
    out = []
    today = datetime.now().date()
    for pays in ('TR',):
        for delta in (-1, 0, 1):
            d = (today + timedelta(days=delta)).isoformat()
            try:
                rows = fetch_json(f'https://api.tvmaze.com/schedule?country={pays}&date={d}', 30)
            except Exception:
                continue
            for e in rows or []:
                sh = ((e or {}).get('_embedded') or {}).get('show') or (e or {}).get('show') or {}
                if sh.get('name'):
                    out.append({'titre': sh['name'], 'alias': [],
                                'url': sh.get('url') or '', 'pays': pays,
                                'meta': {'tvmaze_id': sh.get('id')}})
    return out


def src_diziluma():
    """Base ouverte DiziLuma (CC-BY-4.0 — attribution : diziluma.com)."""
    url = ('https://huggingface.co/datasets/Jenishkumar88/'
           'turkish-tv-series-dizi-metadata/resolve/main/turkish-series-metadata.csv')
    txt = fetch(url, 40)
    out = []
    for row in csv.DictReader(io.StringIO(txt)):
        titre = (row.get('title') or '').strip()
        if not titre:
            continue
        out.append({'titre': titre, 'alias': [], 'pays': 'TR',
                    'url': row.get('canonicalUrl') or 'https://diziluma.com',
                    'meta': {'annee': row.get('year'), 'reseau': row.get('network'),
                             'nb_episodes': row.get('episodeCount'), 'slug': row.get('slug')}})
    return out


def src_elisa(data_dir):
    """Elisa : fiches déjà collectées (elisa-series.json) + slugs du sitemap
    non encore fichés (titre deviné depuis le slug, confiance faible)."""
    out = []
    fiches = load_json(os.path.join(data_dir, 'elisa-series.json'), [])
    vus = set()
    for e in fiches if isinstance(fiches, list) else []:
        if not isinstance(e, dict) or not (e.get('titre') or e.get('slug')):
            continue
        alias = [a for a in (e.get('titre_en'), e.get('titre_fr')) if a]
        out.append({'titre': (e.get('titre') or '').strip(), 'alias': alias,
                    'url': e.get('url') or '', 'pays': 'TR',
                    'meta': {'slug': e.get('slug'), 'nb_episodes': e.get('nb_episodes_annonces')}})
        vus.add(norm_key(e.get('slug')))
    try:
        xml = fetch('https://www.elisasaddictions.fr/pages-sitemap.xml', 30)
        for loc in re.findall(r'<loc>([^<]+)</loc>', xml):
            path = urllib.parse.urlparse(loc).path.strip('/')
            if not path or '/' in path:
                continue
            slug = urllib.parse.unquote(path)
            if norm_key(slug) in vus:
                continue
            vus.add(norm_key(slug))
            out.append({'titre': slug.replace('-', ' ').strip(), 'alias': [],
                        'url': 'https://www.elisasaddictions.fr/' + urllib.parse.quote(slug, safe=''),
                        'pays': 'TR', 'meta': {'slug': slug, 'titre_devine': True}})
    except Exception:
        pass
    return out


def _ahs_slug_canon(slug):
    s = re.sub(r'-(a{6,}|copy(-\d+)?)$', '', slug or '')
    s = re.sub(r'-{2,}', '-', s)
    return s


def src_ahs():
    """AHS / Turkish123 : page /series-list/ (ancres « Titre (English) »)."""
    page = fetch('https://ahs.turkish123.com/series-list/', 30)
    out, vus = [], set()
    for href, txt in re.findall(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', page, re.S | re.I):
        path = urllib.parse.urlparse(href).path.strip('/')
        if not path or '/' in path or path in ('home', 'series-list', 'episodes-list', 'calendar', 'contact'):
            continue
        slug = _ahs_slug_canon(urllib.parse.unquote(path))
        if norm_key(slug) in vus:
            continue
        vus.add(norm_key(slug))
        t = texte_propre(txt)
        t = re.sub(r'^(FHD|HD|4K|CAM|LQ)\s+', '', t)
        m = re.match(r'(.+?)\s*\(([^()]*)\)\s*$', t)
        titre = m.group(1).strip() if m else t
        alias = [m.group(2).strip()] if m and m.group(2).strip() else []
        out.append({'titre': titre or slug.replace('-', ' '), 'alias': alias,
                    'url': href, 'pays': 'TR', 'meta': {'slug': slug}})
    return out


def src_birsen():
    """Actualités Birsen Altuntaş : titres de séries annoncées/en production."""
    titres = {}
    for url in ('https://www.birsenaltuntas.com/dizi/', 'https://www.birsenaltuntas.com/'):
        try:
            page = fetch(url, 25)
        except Exception:
            continue
        for m in re.finditer(r'<a[^>]+href="(https://www\.birsenaltuntas\.com/dizi/[^"]+)"[^>]*>(.*?)</a>', page, re.S):
            txt = texte_propre(m.group(2))
            for pat in (r'“([^”]{2,40})”\s+dizisi', r'^([^“”:,;()]{2,45}?)\s+dizisinin\b',
                        r'^([^“”:,;()]{2,45}?)\s+dizisi\b'):
                mm = re.search(pat, txt)
                if not mm:
                    continue
                cand = ' '.join(mm.group(1).split()).strip(' “”"\'')
                mots = cand.split()
                if not (1 <= len(mots) <= 5) or len(cand) < 3 or 'dizi' in cand.lower():
                    continue
                if cand.lower().startswith(('yeni ', 'bir ', 'bu ', 'şu ')):
                    continue
                titres.setdefault(norm_key(cand),
                                  {'titre': cand, 'alias': [], 'url': m.group(1),
                                   'pays': 'TR', 'meta': {'media': txt[:220]}})
                break
    return list(titres.values())


FETCHERS = {'tvmaze_schedules': src_tvmaze_schedules, 'diziluma': src_diziluma,
            'elisa': src_elisa, 'ahs': src_ahs, 'birsen': src_birsen}
SOURCE_POIDS = {'tvmaze_schedules': 100, 'birsen': 90, 'elisa': 80, 'ahs': 70, 'diziluma': 40}

REGISTRE_DEFAUT = [
    {'id': 'tvmaze_schedules', 'nom': 'TVMaze — grilles TR/KR/TH/TW', 'type': 'base_api', 'actif': True},
    {'id': 'diziluma', 'nom': 'DiziLuma (CC-BY-4.0, diziluma.com)', 'type': 'base_ouverte', 'actif': True},
    {'id': 'elisa', 'nom': "Elisa's Addictions (site de la propriétaire)", 'type': 'site_proprietaire', 'actif': True},
    {'id': 'ahs', 'nom': 'AHS / Turkish123 (site de la propriétaire)', 'type': 'site_proprietaire', 'actif': True},
    {'id': 'birsen', 'nom': 'Birsen Altuntaş — actualités dizi', 'type': 'actualites', 'actif': True},
]


# ------------------------------------------------------------------ connus ---
def cles_connues(data_dir):
    """Clés normalisées des séries déjà sur le site ou en veille."""
    cles, ids = set(), set()
    auto = load_json(os.path.join(data_dir, 'auto-series.json'), [])
    for a in auto if isinstance(auto, list) else []:
        if not isinstance(a, dict):
            continue
        for v in (a.get('titre'), a.get('titre_en'), a.get('titre_fr'), a.get('slug')):
            if v:
                cles.add(norm_key(v))
        if a.get('tvmaze_id'):
            ids.add(str(a['tvmaze_id']))
    # séries de base du site : tableau SERIES du modèle déposé (site/index.html…)
    for rel in (os.path.join('site', 'index.html'), 'modele.html', 'index.html'):
        try:
            with open(os.path.join(BASE, rel), encoding='utf-8') as f:
                txt = f.read(12_000_000)
        except Exception:
            continue
        i = txt.find('const SERIES = ')
        if i < 0:
            continue
        try:
            arr, _fin = json.JSONDecoder().raw_decode(txt[txt.index('[', i):])
        except Exception:
            arr = []
        for s in arr if isinstance(arr, list) else []:
            if not isinstance(s, dict):
                continue
            for v in (s.get('titre'), s.get('titre_en'), s.get('titre_fr'), s.get('id'), s.get('slug')):
                if v:
                    cles.add(norm_key(v))
            if s.get('tvmaze_id'):
                ids.add(str(s['tvmaze_id']))
            if s.get('id') and str(s['id']).isdigit():
                ids.add(str(s['id']))
        if arr:
            break
    for vf in (os.path.join(data_dir, 'veille.json'), os.path.join(BASE, 'veille.json')):
        veille = load_json(vf, {})
        vals = veille.values() if isinstance(veille, dict) else (veille if isinstance(veille, list) else [])
        for v in vals:
            if isinstance(v, dict):
                if v.get('titre'):
                    cles.add(norm_key(v['titre']))
                if v.get('tvmaze_id'):
                    ids.add(str(v['tvmaze_id']))
    cles.discard('')
    return cles, ids


# ------------------------------------------------------------------ enquête --
def tvmaze_recherche(cand):
    """Retourne (show, score) du meilleur candidat TVMaze, ou (None, 0)."""
    titres = [cand.get('titre') or ''] + list(cand.get('alias') or [])
    meilleur, meilleur_score = None, 0
    vus_ids = set()
    for t in titres:
        if not t:
            continue
        try:
            res = fetch_json('https://api.tvmaze.com/search/shows?q=' + urllib.parse.quote(t), 20)
        except Exception:
            continue
        cibles = {norm_key(t)}
        for item in res or []:
            sh = (item or {}).get('show') or {}
            sid = sh.get('id')
            if not sid or sid in vus_ids:
                continue
            vus_ids.add(sid)
            score = 0
            if norm_key(sh.get('name')) in cibles:
                score = 100
            else:
                toks_c = {norm_key(w) for w in re.split(r'\W+', t) if len(w) > 2}
                toks_s = {norm_key(w) for w in re.split(r'\W+', sh.get('name') or '') if len(w) > 2}
                if toks_c and toks_s:
                    score = int(70 * len(toks_c & toks_s) / max(len(toks_c), len(toks_s)))
            pays = (((sh.get('network') or {}).get('country') or {}).get('code')
                    or (((sh.get('webChannel') or {}).get('country') or {}).get('code')) or '')
            if pays in PAYS_SCOPE:
                score += 10
            elif pays:
                score -= 40
            if score > meilleur_score:
                meilleur, meilleur_score = sh, score
    if meilleur and meilleur_score >= 60:
        # alias officiels pour confirmer (titre EN de AHS, etc.)
        try:
            als = fetch_json(f"https://api.tvmaze.com/shows/{meilleur['id']}/aliases", 20)
            cle_alias = {norm_key(a.get('name')) for a in als or [] if a.get('name')}
            for t in titres:
                if norm_key(t) in cle_alias:
                    meilleur_score = max(meilleur_score, 100)
                    break
        except Exception:
            pass
        return meilleur, meilleur_score
    return None, meilleur_score


def tvmaze_episodes(sid):
    """(total_sans_speciaux, diffusés_à_ce_jour, max_numéro_global_approx)."""
    try:
        eps = fetch_json(f'https://api.tvmaze.com/shows/{sid}/episodes', 30)
    except Exception:
        return 0, 0, 0
    today = datetime.now().date().isoformat()
    total = aired = 0
    for e in eps or []:
        if (e or {}).get('season') in (None, 0) or e.get('number') is None:
            continue
        total += 1
        if (e.get('airdate') or '9999') <= today:
            aired += 1
    return total, aired, total


RE_NUM = [r'(\d+)\s*\.\s*Bölüm', r'Bölüm\s*(\d+)', r'(\d+)\s*-\s*Bölüm',
          r'Episode\s*(\d+)', r'Ep\.?\s*(\d+)', r'(\d+)\s*-\s*Episode',
          r'第\s*(\d+)\s*集', r'ตอนที่\s*(\d+)', r'(\d+)\s*\.\s*Bölüm @']


def ep_number(titre):
    for pat in RE_NUM:
        m = re.search(pat, titre or '', re.I)
        if m:
            return int(m.group(1))
    return None


def _yt(env, requete, n=6):
    r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--flat-playlist', '--no-warnings',
                        '-j', f'ytsearch{n}:{requete}'],
                       capture_output=True, text=True, timeout=120, env=env)
    out = []
    for line in (r.stdout or '').splitlines():
        if line.strip().startswith('{'):
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get('id'):
                out.append(d)
    return out


def oembed_ok(vid):
    u = ('https://www.youtube.com/oembed?url='
         + urllib.parse.quote('https://www.youtube.com/watch?v=' + vid, safe='') + '&format=json')
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=15) as r:
            return r.status == 200
    except Exception as e:
        return getattr(e, 'code', None) == 200


def trouve_chaine_officielle(titre, pays, reseau, env, deadline):
    requetes = []
    if pays == 'TR':
        requetes += [f'{titre} 1. Bölüm', f'{titre} Bölüm 1']
    requetes += [f'{titre} Episode 1', f'{titre} Ep 1']
    if reseau:
        requetes.append(f'{titre} {reseau} Episode 1')
    meilleur = None
    for q in requetes:
        if time.time() > deadline:
            break
        try:
            resultats = _yt(env, q, 6)
        except Exception:
            resultats = []
        for d in resultats:
            t = d.get('title') or ''
            dur = d.get('duration') or 0
            if not (1500 <= dur <= 14400) or ep_number(t) is None:
                continue
            if any(k in t.lower() for k in EXCL_KW):
                continue
            ch = d.get('channel') or ''
            score = 0
            if norm_key(titre) and norm_key(titre) in norm_key(ch):
                score += 6
            else:
                toks = [norm_key(w) for w in re.split(r'\W+', titre) if len(norm_key(w)) > 3]
                if toks:
                    hits = sum(1 for w in toks if w in norm_key(ch))
                    score += int(4 * hits / len(toks))
            if reseau and norm_key(reseau) and norm_key(reseau) in norm_key(ch):
                score += 2
            if not d.get('channel_id'):
                continue
            if meilleur is None or score > meilleur[0]:
                meilleur = (score, d['channel_id'], ch, d['id'])
        if meilleur and meilleur[0] >= 6 and oembed_ok(meilleur[3]):
            return meilleur[1], meilleur[2]
    if meilleur and meilleur[0] >= 4:
        return meilleur[1], meilleur[2]
    return None, ''


def cartographie(cid, env, max_ep, deadline, max_checks=40):
    """Mappe les numéros d'épisodes sur la chaîne ; vérifie l'embed (plafonné)."""
    try:
        r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--flat-playlist', '--no-warnings', '-j',
                            '--playlist-items', '1:800',
                            f'https://www.youtube.com/channel/{cid}/videos'],
                           capture_output=True, text=True, timeout=max(30, int(deadline - time.time())), env=env)
    except Exception:
        return {}, 0
    cand = {}
    for line in (r.stdout or '').splitlines():
        if not line.strip().startswith('{'):
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        t = d.get('title') or ''
        dur = d.get('duration') or 0
        if not (1500 <= dur <= 14400) or any(k in t.lower() for k in EXCL_KW):
            continue
        n = ep_number(t)
        if n and (not max_ep or 1 <= n <= max_ep + 2):
            cand.setdefault(n, []).append(d)
    chosen, checks = {}, 0
    for n in sorted(cand):
        if time.time() > deadline or checks >= max_checks:
            break
        pick = None
        for d in cand[n][:3]:
            if checks < max_checks:
                checks += 1
                if oembed_ok(d['id']):
                    pick = d
                    break
        d0 = pick or sorted(cand[n], key=lambda x: x.get('duration') or 0, reverse=True)[0]
        chosen[str(n)] = {'id': d0['id'], 'titre': d0.get('title') or '',
                          'duree': d0.get('duration'), 'oembed': 200 if pick else 0}
    emb = sum(1 for v in chosen.values() if v.get('oembed') == 200)
    return chosen, emb


def elisa_piste_episodes(url_serie):
    """Compte les pages d'épisodes liées depuis la fiche Elisa et cherche un
    média lisible dans le HTML brut (découvertes seulement — aucun contournement)."""
    res = {'url_serie': url_serie, 'pages_episodes': 0, 'media_direct': False}
    try:
        page = fetch(url_serie, 25)
    except Exception as e:
        res['erreur'] = str(e)[:120]
        return res
    liens = set()
    for href in re.findall(r'href=["\']([^"\']+)["\']', page):
        if re.search(r'épisode|episode|bolum|bölüm', href, re.I):
            liens.add(href)
    res['pages_episodes'] = len(liens)
    res['media_direct'] = bool(re.search(r'\.(mp4|m3u8|srt|vtt)(\?|"|$)|<track', page, re.I))
    return res


def enquete(cand, env, deadline, avec_youtube):
    """Enquête sur UNE candidate : TVMaze puis (option) chaîne officielle."""
    show, score = tvmaze_recherche(cand)
    if not show:
        cand['statut'] = 'referencee_sans_tvmaze'
        cand['enquete'] = {'quand': now_iso(), 'resultat': 'aucune fiche TVMaze sûre'}
        return cand
    sid = show.get('id')
    pays = (((show.get('network') or {}).get('country') or {}).get('code')
            or (((show.get('webChannel') or {}).get('country') or {}).get('code')) or '')
    total, aired, _mx = tvmaze_episodes(sid)
    reseau = (show.get('network') or {}).get('name') or (show.get('webChannel') or {}).get('name') or ''
    cand['tvmaze'] = {'id': sid, 'nom': show.get('name') or cand.get('titre'),
                      'pays': pays, 'reseau': reseau, 'statut': show.get('status') or '',
                      'premiere': show.get('premiered') or '', 'fin': show.get('ended') or '',
                      'genres': show.get('genres') or [], 'episodes_total': total,
                      'episodes_diffuses': aired, 'score': score,
                      'affiche': ((show.get('image') or {}).get('original')
                                  or (show.get('image') or {}).get('medium') or ''),
                      'resume': texte_propre(show.get('summary') or '')[:500]}
    if pays and pays not in PAYS_SCOPE:
        cand['statut'] = 'hors_perimetre'
        cand['enquete'] = {'quand': now_iso(), 'resultat': f'pays {pays} hors périmètre Ma Minette'}
        return cand
    if not avec_youtube or time.time() > deadline:
        cand['statut'] = 'en_attente_chaine'
        return cand
    cid, chname = trouve_chaine_officielle(cand['tvmaze']['nom'], pays or 'TR', reseau, env, deadline)
    if not cid:
        cand['statut'] = 'sans_chaine_officielle'
        cand['enquete'] = {'quand': now_iso(), 'resultat': 'aucune chaîne YouTube officielle trouvée'}
        return cand
    cand['chaine_officielle'] = {'channel_id': cid, 'nom': chname}
    chosen, emb = cartographie(cid, env, aired or total, deadline)
    cand['cartographie'] = {'episodes_trouves': len(chosen), 'embed_ok': emb, 'episodes': chosen}
    if emb >= 1:
        cand['statut'] = 'prete_a_integrer'
    elif chosen:
        cand['statut'] = 'referencee_lien_externe'
    else:
        cand['statut'] = 'sans_episodes_officiels'
    cand['enquete'] = {'quand': now_iso(), 'resultat': cand['statut']}
    return cand


# --------------------------------------------------------- intégration auto --
def _slug_site(titre, sid):
    return slugify(_texte_sans_suffixe(titre), f'serie-{sid}')


def _texte_sans_suffixe(t):
    return re.sub(r'\s*\([^()]*\)\s*$', '', t or '').strip()


def integre_auto(cand, data_dir):
    """Ajoute une candidate prête à auto-series.json + fichier d'épisodes."""
    tv = cand.get('tvmaze') or {}
    sid = str(tv.get('id') or '')
    if not sid:
        return False
    auto_path = os.path.join(data_dir, 'auto-series.json')
    auto = load_json(auto_path, [])
    if not isinstance(auto, list):
        auto = []
    if any(str(a.get('tvmaze_id')) == sid for a in auto if isinstance(a, dict)):
        cand['statut'] = 'deja_sur_site'
        return False
    slug = _slug_site(tv.get('nom') or cand.get('titre'), sid)
    if any(a.get('slug') == slug for a in auto if isinstance(a, dict)):
        cand['statut'] = 'deja_sur_site'
        return False
    chosen = (cand.get('cartographie') or {}).get('episodes') or {}
    if not chosen:
        return False
    os.makedirs(data_dir, exist_ok=True)
    with open(os.path.join(data_dir, f'{slug}-episodes.json'), 'w', encoding='utf-8') as f:
        json.dump(chosen, f, ensure_ascii=False, indent=1)
    aired = tv.get('episodes_diffuses') or 0
    emb = sum(1 for v in chosen.values() if v.get('oembed') == 200)
    manquants = [n for n in range(1, aired + 1) if str(n) not in chosen] if aired else []
    casting = []
    try:
        cast = fetch_json(f'https://api.tvmaze.com/shows/{sid}/cast', 20)
        casting = [((c.get('person') or {}).get('name') or '') for c in (cast or [])[:3]]
        casting = [c for c in casting if c]
    except Exception:
        pass
    prem = (tv.get('premiere') or '')[:4]
    endy = (tv.get('fin') or '')[:4]
    entry = {
        'slug': slug, 'titre': tv.get('nom') or cand.get('titre'),
        'annees': f'{prem}–{endy}' if prem and endy else (f'{prem}–' if prem else ''),
        'chaine': tv.get('reseau') or '',
        'genre': [GENRES_FR.get(g, g) for g in (tv.get('genres') or [])][:3] or ['Drame'],
        'casting': ', '.join(casting) or 'Casting en cours de référencement',
        'synopsis': (tv.get('resume') or '')[:400], 'statut': 'Terminée' if tv.get('statut') == 'Ended' else 'En cours',
        'hue': list(HUES[len(auto) % len(HUES)]), 'file': f'{slug}-episodes.json',
        'badge': 'Nouveau', 'affiche': tv.get('affiche') or '', 'affiche_focale': '50% 25%',
        'note': (f"Ajoutée automatiquement (scanner web) : {emb} épisode(s) officiel(s) dans le "
                 f"lecteur intégré, {len(chosen)} épisode(s) repérés sur la chaîne officielle."),
        'complet': not manquants, 'episodes_manquants': manquants, 'diffuses': aired,
        'tvmaze_id': sid, 'added': now_iso()[:10], 'maj': now_iso()[:10],
        'sources_web': [s.get('source') for s in cand.get('sources') or []],
    }
    auto.append(entry)
    save_json(auto_path, auto)
    cand['statut'] = 'integree_auto'
    cand['site_slug'] = slug
    return True


# -------------------------------------------------------------------- main ---
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max-investigations', type=int, default=4)
    ap.add_argument('--budget-seconds', type=int, default=240)
    ap.add_argument('--sources', default='', help='ids séparés par des virgules (défaut : registre actif)')
    ap.add_argument('--no-youtube', action='store_true')
    ap.add_argument('--write-auto', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--data-dir', default=os.path.join(BASE, 'donnees'))
    args = ap.parse_args()

    debut = time.time()
    deadline = debut + max(30, args.budget_seconds)
    data_dir = args.data_dir
    os.makedirs(data_dir, exist_ok=True)
    registre_path = os.path.join(data_dir, 'sources-web.json')
    registre = load_json(registre_path, [])
    if not registre:
        registre = REGISTRE_DEFAUT
        if not args.dry_run:
            save_json(registre_path, registre)
    ids_sources = [s.strip() for s in args.sources.split(',') if s.strip()] or \
                  [s['id'] for s in registre if isinstance(s, dict) and s.get('actif', True) and s.get('id') in FETCHERS]

    state_path = os.path.join(data_dir, 'web-scanner-state.json')
    etat = load_json(state_path, {'vus': {}, 'dernier_passage': ''})
    if not isinstance(etat, dict):
        etat = {'vus': {}, 'dernier_passage': ''}
    etat.setdefault('vus', {})
    cand_path = os.path.join(data_dir, 'nouvelles-series-web.json')
    candidates = load_json(cand_path, [])
    if not isinstance(candidates, list):
        candidates = []
    par_cle = {}
    for c in candidates:
        if isinstance(c, dict) and c.get('cle'):
            par_cle[c['cle']] = c
    cles_site, ids_site = cles_connues(data_dir)
    # les candidates déjà intégrées au site ne sont plus à enquêter
    for c in candidates:
        if isinstance(c, dict) and (norm_key(c.get('titre')) in cles_site
                                    or str((c.get('tvmaze') or {}).get('id') or '') in ids_site and (c.get('tvmaze') or {}).get('id')):
            c['statut'] = 'deja_sur_site'

    # 1) lecture des sources -> vues nouvelles par rapport à l'état précédent
    nouvelles = 0
    titres_vus = 0
    for sid_src in ids_sources:
        fn = FETCHERS.get(sid_src)
        if not fn:
            continue
        try:
            lignes = fn(data_dir) if sid_src == 'elisa' else fn()
        except TypeError:
            lignes = fn()
        except Exception as e:
            log(f'SCANNER_SOURCE_ERREUR {sid_src} : {str(e)[:120]}')
            continue
        titres_vus += len(lignes or [])
        for ligne in lignes or []:
            titre = (ligne.get('titre') or '').strip()
            if not titre:
                continue
            cle = norm_key(_texte_sans_suffixe(titre)) or norm_key(ligne.get('meta', {}).get('slug') or '')
            if not cle:
                continue
            alias = [a for a in (ligne.get('alias') or []) if a and norm_key(a) != cle]
            # fusion par alias : AHS "(English Title)" = titre TVMaze d'une candidate existante
            cle_cible = cle
            for a in alias:
                if norm_key(a) in par_cle:
                    cle_cible = norm_key(a)
                    break
            vu = etat['vus'].get(cle_cible)
            if vu is None and cle_cible not in par_cle and cle_cible not in cles_site:
                # première apparition mondiale (pour ce scanner) : candidate
                cand = {'cle': cle_cible, 'titre': _texte_sans_suffixe(titre),
                        'alias': alias, 'slug_guess': (_texte_sans_suffixe(titre)).lower().replace(' ', '-'),
                        'sources': [], 'statut': 'decouverte', 'decouverte_le': now_iso()[:10],
                        'poids': 0}
                par_cle[cle_cible] = cand
                candidates.append(cand)
                nouvelles += 1
                log(f'SCANNER_NOUVEAU [{sid_src}] {cand["titre"]}')
            cand = par_cle.get(cle_cible)
            etat['vus'][cle_cible] = {'titre': titre, 'source': sid_src, 'vu_le': now_iso()[:10]}
            if cand is not None:
                srcs = cand.setdefault('sources', [])
                if not any(s.get('source') == sid_src and s.get('url') == ligne.get('url') for s in srcs):
                    srcs.append({'source': sid_src, 'url': ligne.get('url') or '',
                                 'vu_le': now_iso()[:10], 'meta': ligne.get('meta') or {}})
                for a in alias:
                    if a not in cand.setdefault('alias', []):
                        cand['alias'].append(a)
                if ligne.get('pays') and not cand.get('pays'):
                    cand['pays'] = ligne['pays']
                if sid_src == 'elisa' and ligne.get('url') and not cand.get('elisa_url'):
                    cand['elisa_url'] = ligne['url']
    log(f'SCANNER_SOURCES titres_vus={titres_vus} nouveaux={nouvelles}')

    # 2) enquêtes bornées : nouvelles d'abord (poids), puis en attente ancienne
    def poids(c):
        p = max([SOURCE_POIDS.get(s.get('source'), 0) for s in c.get('sources') or []] or [0])
        p += 15 * max(0, len(c.get('sources') or []) - 1)
        annee = 0
        for s in c.get('sources') or []:
            try:
                annee = max(annee, int((s.get('meta') or {}).get('annee') or 0))
            except Exception:
                pass
        if annee >= 2026:
            p += 20
        elif annee == 2025:
            p += 12
        return p

    en_attente = [c for c in candidates if isinstance(c, dict)
                  and c.get('statut') in ('decouverte', 'en_attente_chaine', 'sans_chaine_officielle',
                                          'referencee_sans_tvmaze', 'sans_episodes_officiels')]
    en_attente.sort(key=lambda c: (-poids(c), c.get('decouverte_le') or ''))
    env = None
    enquetes = pretes = auto_ajouts = 0
    if not args.no_youtube:
        env = dict(os.environ)
        if os.path.isdir('/tmp/ytdlp_pkg'):
            env['PYTHONPATH'] = '/tmp/ytdlp_pkg'
        test = subprocess.run([sys.executable, '-m', 'yt_dlp', '--version'],
                              capture_output=True, text=True, timeout=60, env=env)
        if test.returncode != 0:
            try:
                subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet',
                                '--target', '/tmp/ytdlp_pkg', 'yt-dlp'],
                               capture_output=True, text=True, timeout=300)
                if os.path.isdir('/tmp/ytdlp_pkg'):
                    env['PYTHONPATH'] = '/tmp/ytdlp_pkg'
                test = subprocess.run([sys.executable, '-m', 'yt_dlp', '--version'],
                                      capture_output=True, text=True, timeout=60, env=env)
            except Exception:
                pass
        if test.returncode != 0:
            env = None
            log('SCANNER_YOUTUBE indisponible (yt-dlp absent) — enquêtes TVMaze seulement.')
    else:
        log('SCANNER_YOUTUBE désactivé (--no-youtube) — enquêtes TVMaze seulement.')

    for cand in en_attente:
        if enquetes >= args.max_investigations or time.time() > deadline - 20:
            break
        c = dict(cand)
        c['alias'] = cand.get('alias') or []
        enquete(c, env, deadline, avec_youtube=env is not None)
        cand.update(c)
        enquetes += 1
        tv = cand.get('tvmaze') or {}
        log(f"SCANNER_ENQUETE « {cand.get('titre')} » -> {cand.get('statut')}"
            + (f" (TVMaze #{tv.get('id')}, {tv.get('episodes_diffuses')} ép. diffusés)" if tv else ''))
        # piste Elisa épisodes (candidates issues d'Elisa, borné)
        if cand.get('elisa_url') and time.time() < deadline - 30 and 'elisa_piste' not in cand:
            cand['elisa_piste'] = elisa_piste_episodes(cand['elisa_url'])
        if cand.get('statut') == 'prete_a_integrer':
            pretes += 1
            if args.write_auto and not args.dry_run:
                try:
                    if integre_auto(cand, data_dir):
                        auto_ajouts += 1
                        log(f"SCANNER_AUTO_AJOUTE « {tv.get('nom')} » slug={cand.get('site_slug')}")
                except Exception as e:
                    log(f"SCANNER_INT_AJOUT_ERREUR « {cand.get('titre')} » : {str(e)[:120]}")
        # ré-enquête différée : ne pas retenter la même candidate à chaque passage
        cand['prochaine_reverification'] = (datetime.now() + timedelta(hours=24)).isoformat()[:16]

    if not args.dry_run:
        save_json(cand_path, candidates)
        etat['dernier_passage'] = now_iso()
        etat['empreinte'] = hashlib.sha256(
            json.dumps(sorted(etat['vus'].keys()), ensure_ascii=False).encode('utf-8')).hexdigest()[:16]
        save_json(state_path, etat)
    restantes = sum(1 for c in candidates if isinstance(c, dict)
                    and c.get('statut') in ('decouverte', 'en_attente_chaine', 'sans_chaine_officielle'))
    log(f'SCANNER_RESUME nouveaux={nouvelles} enquetes={enquetes} pretes={pretes} '
        f'auto_ajoutes={auto_ajouts} candidates_total={len(candidates)} en_attente={restantes}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
