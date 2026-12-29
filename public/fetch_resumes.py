#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Récupère les résumés officiels (en turc) de chaque épisode, depuis les sites
des diffuseurs, et les sauvegarde dans donnees/resumes-episodes-tr.json.

Sources couvertes :
  - Kanal D  : karakuyu, susuz-yaz, fatmagul, askimemnu, vatanim-sensin, siyah-beyaz-ask
  - NOW      : omur-usta
  - ATV      : gunesin-dogdugu-yer   (Ezel exclu : la numérotation ATV ne correspond
                                     pas à celle du catalogue, ne pas risquer de mauvais résumés)
Ajoutés le 29/12/2026 (recherche web, pages vérifiées en vrai) :
  - TRT 1    : page officielle par épisode (/diziler/{slug}/ozet/{n}-bolum-ozet,
               texte dans les données __NEXT_DATA__ du site).
  - Show TV  : mini-résumés par épisode sur la page série
               (/dizi/tanitim/{slug}/{id}), récoltés aussi dans les captures
               Wayback Machine de la page (chaque époque = épisodes récents).
  - Star TV  : résumés officiels « X. Bölüm Özeti » sur les pages série, mais
               le site bloque les robots (403 Cloudflare) -> lecture des
               captures Wayback Machine de la page série, fusionnées.
Hors couverture : Ezel (voir ci-dessus).

Complément (règle utilisateur 28/12/2026) : pour toute série suivie absente de
SERIES_SRC — notamment les séries ajoutées automatiquement — la source est déduite
de la chaîne déclarée dans donnees/auto-series.json, et les adresses usuelles du
diffuseur sont essayées (Kanal D : /{slug}/bolumler/{slug}-{n}-bolum etc. ;
ATV : /{slug}/{n}-bolum/izle ; NOW : /{Titre}/bolum/{n}). Ezel reste exclu
(numérotation ATV ≠ catalogue). Les résumés sont ainsi cherchés pour toutes les
séries suivies et pour chaque nouvel épisode, au fur et à mesure des ajouts.

Relancer après l'ajout d'épisodes : python3 fetch_resumes.py [slug ...]
Les résumés français (traduits/rédigés) vivent dans donnees/resumes-episodes.json ;
ce script ne produit que la matière première turque.
"""
import html as H
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'donnees', '')
OUT = os.path.join(BASE, 'resumes-episodes-tr.json')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36'}

# slug -> (fichier d'épisodes, type de source)
SERIES_SRC = {
    'karakuyu': ('karakuyu-episodes.json', 'kanald'),
    'susuz-yaz': ('susuz-yaz-episodes.json', 'kanald'),
    'fatmagul': ('fatmagul-episodes.json', 'kanald'),
    'askimemnu': ('askmemnu-episodes.json', 'kanald'),
    'vatanim-sensin': ('vatanim-sensin-episodes.json', 'kanald'),
    'siyah-beyaz-ask': ('siyah-beyaz-ask-episodes.json', 'kanald'),
    'omur-usta': ('omur-usta-episodes.json', 'now'),
    'gunesin-dogdugu-yer': ('gunesin-dogdugu-yer-episodes.json', 'atv'),
    'alti-ustu-istanbul': ('alti-ustu-istanbul-episodes.json', 'atv'),
    'guller-ve-gunahlar': ('guller-ve-gunahlar-episodes.json', 'kanald'),
}


def episode_numbers(fname):
    with open(os.path.join(BASE, fname), encoding='utf-8') as f:
        return sorted(int(k) for k in json.load(f))


def kanald_urls(slug, n, mx):
    """Adresses candidates, de la plus probable à la moins probable."""
    b = 'https://www.kanald.com.tr'
    out = []
    if slug == 'karakuyu':
        if n == 1:
            out.append(f'{b}/karakuyu-ilk-bolum')
        out.append(f'{b}/karakuyu/bolumler/karakuyu-{n}-bolum')
        out.append(f'{b}/karakuyu-{n}-bolum')
        if n == mx:
            out.append(f'{b}/karakuyu/bolumler/karakuyu-son-bolum')
    elif slug == 'susuz-yaz':
        if n == 1:
            out.append(f'{b}/susuz-yaz/bolumler/susuz-yaz-ilk-bolum')
        out.append(f'{b}/susuz-yaz/bolumler/susuz-yaz-{n}-bolum')
        if n == mx:
            out.append(f'{b}/susuz-yaz/bolumler/susuz-yaz-son-bolum')
    elif slug == 'fatmagul':
        if n == 7:
            out.append(f'{b}/diziler/guncel/fatmagulun-sucu-ne/bolum/fatmagulun-sucu-ne-7-bolum')
        if n == mx:
            out.append(f'{b}/fatmagulun-sucu-ne/bolum/{n}-bolum-final')
        out.append(f'{b}/fatmagulun-sucu-ne/bolum/{n}-bolum')
    elif slug == 'askimemnu':
        out.append(f'{b}/ask-i-memnu/bolum/{n}-bolum')
        out.append(f'{b}/askimemnu/bolumler/{n}-bolum')
    elif slug == 'vatanim-sensin':
        if n == 1:
            out.append(f'{b}/vatanim-sensin/bolumler/vatanim-sensin-ilk-bolum')
        if n == mx:
            out.append(f'{b}/vatanim-sensin/bolumler/vatanim-sensin-final-bolumu')
        out.append(f'{b}/vatanim-sensin/bolumler/vatanim-sensin-{n}-bolum')
    elif slug == 'guller-ve-gunahlar':
        if n == 1:
            out.append(f'{b}/guller-ve-gunahlar/bolumler/guller-ve-gunahlar-ilk-bolum')
        out.append(f'{b}/guller-ve-gunahlar/bolumler/guller-ve-gunahlar-{n}-bolum')
        if n == mx:
            out.append(f'{b}/guller-ve-gunahlar/bolumler/guller-ve-gunahlar-son-bolum')
    elif slug == 'siyah-beyaz-ask':
        if n == mx:
            out.append(f'{b}/siyah-beyaz-ask/bolumler/siyah-beyaz-ask-final-bolumu')
        out.append(f'{b}/siyah-beyaz-ask/bolumler/siyah-beyaz-ask-{n}-bolum')
    else:
        # Série Kanal D hors liste (ex. ajoutée automatiquement) : adresses usuelles.
        if n == 1:
            out.append(f'{b}/{slug}/bolumler/{slug}-ilk-bolum')
        out.append(f'{b}/{slug}/bolumler/{slug}-{n}-bolum')
        out.append(f'{b}/{slug}-{n}-bolum')
        if n == mx:
            out.append(f'{b}/{slug}/bolumler/{slug}-son-bolum')
    return out


def clean(x):
    return re.sub(r'\s+', ' ', H.unescape(re.sub(r'<[^>]+>', ' ', x))).strip()


_CACHE = {}


def _fetch_once(url, ua=None):
    req = urllib.request.Request(url, headers={'User-Agent': ua or UA['User-Agent']})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode('utf-8', 'ignore')
    except Exception:
        return ''


def _fetch_archive(url):
    """GET sur web.archive.org, tolérant aux 503 intermittents de l'archive
    (observé le 29/12 : https + UA longue -> 503 ; http ou UA simple -> 200)."""
    variantes = [url]
    if url.startswith('https://web.archive.org/'):
        variantes.append('http://' + url[len('https://'):])
    for u in variantes:
        txt = _fetch_once(u)
        if txt:
            return txt
        time.sleep(0.4)
    for u in variantes:
        txt = _fetch_once(u, ua='Mozilla/5.0')
        if txt:
            return txt
        time.sleep(0.4)
    return ''


def _wayback_closest_ts(url):
    """Horodatage de la capture Wayback la plus proche d'une URL, ou ''."""
    q = ('https://archive.org/wayback/available?url='
         + urllib.parse.quote(url, safe='') + '&timestamp=20261231')
    try:
        req = urllib.request.Request(q, headers=UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read().decode('utf-8', 'ignore'))
        return str(d['archived_snapshots']['closest']['timestamp'])
    except Exception:
        return ''


def _wayback_fallback_txt(url):
    """Meilleure capture Wayback d'une URL bloquée, par époque.

    Les pages récentes (après refonte du site) n'ont plus les résumés : on
    essaie la capture la plus récente, puis un échantillon réparti vers le
    passé, en gardant la première qui contient les marqueurs des anciennes
    pages (« Bölüm Özeti » / « bolumler/ »), sinon la plus longue.
    """
    snaps = _cdx_snapshots(url, limit=200)
    if not snaps:
        ts = _wayback_closest_ts(url)
        return _fetch_archive(f'https://web.archive.org/web/{ts}id_/{url}') if ts else ''
    essais = []
    for ts in [snaps[-1]] + _echantillonne(list(reversed(snaps)), 3):
        if ts not in essais:
            essais.append(ts)
    best = ''
    repli = ''
    for ts in essais:
        h = _fetch_archive(f'https://web.archive.org/web/{ts}id_/{url}')
        if not h:
            continue
        if 'Bölüm Özeti' in h:
            return h
        if not repli and 'bolumler/' in h:
            repli = h
        if len(h) > len(best):
            best = h
        time.sleep(0.15)
    return repli or best


def fetch(url):
    """GET en texte, avec cache mémoire (les pages série sont relues en boucle).

    Repli automatique Wayback pour startv.com.tr (403 Cloudflare systématique
    côté robots) : si le direct échoue, on lit la meilleure capture archivée.
    """
    if url in _CACHE:
        return _CACHE[url]
    txt = _fetch_once(url)
    if not txt and 'startv.com.tr' in url:
        txt = _wayback_fallback_txt(url)
    _CACHE[url] = txt
    return txt


def jsonld_description(h):
    """Description complète dans les données structurées (secours Kanal D)."""
    best = ''
    for m in re.finditer(r'"description"\s*:\s*"((?:[^"\\]|\\.)*)"', h):
        try:
            txt = json.loads('"' + m.group(1) + '"')
        except Exception:
            txt = H.unescape(m.group(1))
        txt = re.sub(r'\s+', ' ', txt).strip()
        if len(txt) > len(best) and len(txt) > 150:
            best = txt
    return best


def extract_kanald(h, n=None):
    paras = []
    for p in re.findall(r'<p[^>]*>(.*?)</p>', h, re.S | re.I):
        c = clean(p)
        if len(c) > 70 and '©' not in c and not c.startswith('KANAL D'):
            paras.append(c)
    txt = ' '.join(paras).strip()
    if len(txt) < 200:
        alt = jsonld_description(h)
        if len(alt) > len(txt):
            txt = alt
    return txt


def extract_now(h, n=None):
    best = ''
    for p in re.findall(r'<p[^>]*>(.*?)</p>', h, re.S | re.I):
        c = clean(p)
        if len(c) > len(best) and len(c) > 120 and '{' not in c and '©' not in c:
            best = c
    return best


def extract_atv(h, n=None):
    m = re.search(r'class="detail-text"[^>]*>(.*?)</div>', h, re.S | re.I)
    return clean(m.group(1)) if m else ''


def _next_data(h):
    """JSON __NEXT_DATA__ des sites Next.js (TRT 1), ou {} si absent."""
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h or '', re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(1))
    except Exception:
        return {}


def extract_trt1(h, n=None):
    """Résumé TRT 1 (/diziler/{slug}/ozet/{n}-bolum-ozet).

    Le corps du résumé vit dans les données Next.js, champ 'detail'
    (HTML avec <strong>/<br/>). Les champs 'description' voisins décrivent
    d'AUTRES épisodes (carrousel) : on ne prend jamais ceux-là.
    """
    trouves = []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == 'detail' and isinstance(v, str) and len(v) > 250:
                    trouves.append(v)
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(_next_data(h))
    best = ''
    for v in trouves:
        t = clean(v)
        if len(t) > len(best):
            best = t
    if len(best) >= 200:
        return best
    alt = jsonld_description(h)
    return alt if len(alt) > len(best) else best


def parse_showtv_blocks(h):
    """{n_episode: texte} depuis une page série Show TV (tanitim).

    Chaque carte d'épisode contient « {n}. Bölümünde; {texte} » dans un
    conteneur ; on capture jusqu'à la fin du conteneur, puis on nettoie.
    """
    out = {}
    if not h:
        return out
    for m in re.finditer(r'(\d{1,3})\. Bölümünde;\s*(.*?)</div>', h, re.S | re.I):
        n = int(m.group(1))
        t = clean(m.group(2))
        t = re.split(r'\.\.\.|…', t)[0].strip()
        if len(t) >= 55 and (n not in out or len(t) > len(out[n])):
            out[n] = t
    if not out:
        # Repli : texte pleine page découpé aux bornes d'épisodes.
        txt = clean(h)
        for m in re.finditer(r'(\d{1,3})\. Bölümünde;\s*(.+?)(?=\d{1,3}\. Bölüm\b|$)', txt):
            n = int(m.group(1))
            t = re.split(r'\.\.\.|…', m.group(2))[0].strip()
            t = re.sub(r'\s*[A-ZÇĞİÖŞÜ][\w\'’-]*(?:\s+[\w\'’-]+){0,3}\s*$', '', t).strip() \
                if '. ' not in t[-40:] else t
            if len(t) >= 55 and (n not in out or len(t) > len(out[n])):
                out[n] = t
    return out


def parse_startv_blocks(h):
    """{n_episode: texte} depuis une page série Star TV (« {n}. Bölüm Özeti; … »)."""
    out = {}
    if not h:
        return out
    txt = clean(h)
    for m in re.finditer(r'(\d{1,3})\. Bölüm Özeti;\s*(.+?)(?=\d{1,3}\. (?:BÖLÜM|Bölüm)\b|$)', txt):
        n = int(m.group(1))
        # Sur la page série, le texte est un teaser tronqué (« ... ») : on ne
        # garde que les phrases complètes.
        t = re.split(r'\.\.\.|…', re.split(r'\s+Fragman', m.group(2))[0])[0].strip()
        if t and t[-1] not in '.!?':
            coupe = t.rfind('. ')
            if coupe >= 60:
                t = t[:coupe + 1]
        if len(t) >= 80 and (n not in out or len(t) > len(out[n])):
            out[n] = t
    return out


def extract_showtv(h, n=None):
    return parse_showtv_blocks(h).get(n, '') if n else ''


def extract_startv(h, n=None):
    """Page épisode Star TV : le résumé complet est le plus long <p> (>200 car.,
    hors mentions cookies). Sur la page série : repli sur les teasers parsés."""
    ps = []
    for p in re.findall(r'<p[^>]*>(.*?)</p>', h or '', re.S | re.I):
        c = clean(p)
        if len(c) <= 200 or 'çerez' in c.lower() or 'cookie' in c.lower():
            continue
        if 'dataLayer' in c or 'window.' in c or 'CANLI İZLE' in c or '{' in c[:80]:
            continue  # blocs menu/scripts des nouvelles maquettes
        if c.count('. ') < 2:
            continue  # vraie prose : plusieurs phrases
        ps.append(c)
    if ps:
        return max(ps, key=len)
    return parse_startv_blocks(h).get(n, '') if n else ''


EXTRACT = {'kanald': extract_kanald, 'now': extract_now, 'atv': extract_atv,
           'trt1': extract_trt1, 'showtv': extract_showtv, 'startv': extract_startv}


# Slugs propres aux sites des chaînes, quand ils diffèrent des nôtres
# (à compléter au fil des découvertes ; défaut = notre slug).
TRT_SLUG = {}
# Show TV : id numérique de la page tanitim par série (découvert via sitemap
# quand c'est possible, sinon complété à la main ici — ex. İçerde : 1681).
SHOW_TANITIM_ID = {'icerde': '1681'}
MINLEN = {'showtv': 55, 'startv': 80}  # Show TV : mini-résumés ; Star TV : teasers en repli


def _cdx_snapshots(url, limit=400):
    """Horodatages des captures Wayback d'une URL (robots.txt exclus par l'API)."""
    q = ('https://web.archive.org/cdx/search/cdx?url='
         + urllib.parse.quote(url, safe='')
         + f'&output=json&filter=statuscode:200&collapse=timestamp:8&limit={limit}')
    rows = []
    for _tentative in range(3):
        try:
            req = urllib.request.Request(q, headers=UA)
            with urllib.request.urlopen(req, timeout=45) as r:
                rows = json.loads(r.read().decode('utf-8', 'ignore'))
            break
        except Exception:
            time.sleep(1.0 + _tentative)
    if not rows:
        return []
    out = []
    for row in rows[1:] if rows else []:
        if row and len(row) > 1 and str(row[1]).isdigit():
            out.append(str(row[1]))
    return out


def _wb_raw(url, ts):
    """Contenu brut (id_) d'une capture Wayback."""
    return _fetch_archive(f'https://web.archive.org/web/{ts}id_/{url}')


def _echantillonne(lst, cap):
    """Au plus `cap` éléments répartis sur toute la liste (époques couvertes)."""
    if len(lst) <= cap:
        return lst
    pas = len(lst) / float(cap)
    return [lst[int(i * pas)] for i in range(cap)]


def _fusionne(out, bloc):
    for n, t in bloc.items():
        if n not in out or len(t) > len(out[n]):
            out[n] = t
    return out


def _harvest_snapshots(page_url, parseur, cap_snaps=25):
    """Page live + captures Wayback échantillonnées sur toute la durée de vie."""
    out = {}
    h = fetch(page_url)
    if h:
        _fusionne(out, parseur(h))
    try:
        cap_snaps = int(os.environ.get('MA_MINETTE_WB_MAX', str(cap_snaps)) or cap_snaps)
    except Exception:
        pass
    for ts in _echantillonne(_cdx_snapshots(page_url), max(0, cap_snaps)):
        h = _wb_raw(page_url, ts)
        if h:
            _fusionne(out, parseur(h))
        time.sleep(0.2)
    return out


def harvest_startv(slug):
    """Résumés Star TV : le site bloque (403) -> captures Wayback de la page série."""
    return _harvest_snapshots(f'https://www.startv.com.tr/dizi/{slug}', parse_startv_blocks)


def _showtv_tanitim_url(slug):
    sid = SHOW_TANITIM_ID.get(slug)
    if not sid:
        # Découverte best-effort via le sitemap du site.
        sm = fetch('https://www.showtv.com.tr/sitemap.xml')
        m = re.search(r'tanitim/' + re.escape(slug) + r'/(\d+)', sm or '')
        if m:
            sid = m.group(1)
            SHOW_TANITIM_ID[slug] = sid
    if not sid:
        return ''
    return f'https://www.showtv.com.tr/dizi/tanitim/{slug}/{sid}'


def harvest_showtv(slug):
    """Mini-résumés Show TV : page live + captures Wayback de la page tanitim."""
    url = _showtv_tanitim_url(slug)
    if not url:
        print(f'{slug} : page Show TV introuvable (id tanitim inconnu) — ignoré')
        return {}
    return _harvest_snapshots(url, parse_showtv_blocks)


HARVEST = {'showtv': harvest_showtv, 'startv': harvest_startv}


def candidates(slug, kind, n, mx):
    if kind == 'kanald':
        return kanald_urls(slug, n, mx)
    if kind == 'now':
        titre = '-'.join(p[:1].upper() + p[1:] for p in slug.split('-'))
        return [f'https://www.nowtv.com.tr/{titre}/bolum/{n}']
    if kind == 'atv':
        return [f'https://www.atv.com.tr/{slug}/{n}-bolum/izle']
    if kind == 'trt1':
        tslug = TRT_SLUG.get(slug, slug)
        return [f'https://www.trt1.com.tr/diziler/{tslug}/ozet/{n}-bolum-ozet']
    if kind == 'showtv':
        url = _showtv_tanitim_url(slug)
        return [url] if url else []
    if kind == 'startv':
        # Page épisode officielle (résumé complet) ; l'épisode final a sa
        # propre adresse. Le fetch bascule seul sur Wayback si direct bloqué.
        b = f'https://www.startv.com.tr/dizi/{slug}/bolumler'
        if n == mx:
            return [f'{b}/{n}-bolum-final', f'{b}/{n}-bolum']
        return [f'{b}/{n}-bolum']
    return []


def _chaine_de(slug):
    """Chaîne déclarée d'une série suivie automatiquement (auto-series.json)."""
    try:
        auto = json.load(open(os.path.join(BASE, 'auto-series.json'), encoding='utf-8'))
    except Exception:
        return ''
    for a in auto:
        if a.get('slug') == slug:
            return (a.get('chaine') or '').strip().lower()
    return ''


def _resoudre_source(slug):
    """Source de résumés pour une série hors SERIES_SRC, déduite de sa chaîne.

    Retourne (fichier, type) ou None si la chaîne n'est pas couverte.
    Règle utilisateur (28/12/2026) : chercher les résumés de toutes les séries
    suivies, y compris les séries ajoutées automatiquement."""
    if slug == 'ezel':
        return None  # numérotation ATV ≠ catalogue : ne pas risquer de mauvais résumés
    fname = slug + '-episodes.json'
    if not os.path.exists(os.path.join(BASE, fname)):
        return None
    chaine = _chaine_de(slug)
    if 'kanal d' in chaine:
        return (fname, 'kanald')
    if chaine == 'atv' or chaine.startswith('atv'):
        return (fname, 'atv')
    if chaine == 'now':
        return (fname, 'now')
    if 'trt' in chaine:
        return (fname, 'trt1')
    if 'show' in chaine:
        return (fname, 'showtv')
    if 'star' in chaine:
        return (fname, 'startv')
    return None


def main():
    wanted = sys.argv[1:] or list(SERIES_SRC)
    result = {}
    if os.path.exists(OUT):
        try:
            result = json.load(open(OUT, encoding='utf-8'))
        except Exception:
            result = {}

    def _sauve():
        # Sauvegarde intermédiaire : le robot plafonne ce script à 300 s par
        # appel ; sans écrite régulière, un timeout perdrait tout le passage
        # (les récoltes Wayback Star TV sont lentes, surtout par série).
        with open(OUT, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=1, sort_keys=True)
    for slug in wanted:
        if slug not in SERIES_SRC:
            src = _resoudre_source(slug)
            if src:
                SERIES_SRC[slug] = src
                print(f"{slug} : source déduite ({src[1]}) — résumés cherchés aussi pour cette série")
            else:
                print('slug sans source couverte (ignoré):', slug); continue
        fname, kind = SERIES_SRC[slug]
        try:
            nums = episode_numbers(fname)
        except Exception as e:
            print(f"{slug} : fichier d'épisodes illisible ({e}) — ignoré"); continue
        if not nums:
            print(f"{slug} : aucun épisode — ignoré"); continue
        mx = max(nums)
        got = result.setdefault(slug, {})
        missing = []
        minlen = MINLEN.get(kind, 100)
        recolte = {}
        if kind in HARVEST:
            # Show TV / Star TV : la page série porte les résumés de plusieurs
            # épisodes (live + captures Wayback) — récolte unique avant la boucle.
            try:
                recolte = HARVEST[kind](slug)
            except Exception as e:
                print(f'{slug} : récolte {kind} en erreur ({e}) — poursuite page par page')
                recolte = {}
        nouveaux = 0
        for n in nums:
            if str(n) in got and len(got[str(n)]) >= minlen:
                continue
            txt = ''
            for url in candidates(slug, kind, n, mx):
                h = fetch(url)
                if not h:
                    continue
                t2 = EXTRACT[kind](h, n)
                if len(t2) > len(txt):
                    txt = t2
                if len(txt) >= 180:
                    break  # texte complet trouvé, inutile de continuer
                time.sleep(0.1)
            if len(txt) < minlen:
                txt = recolte.get(n, '')  # repli récolte (Wayback / teasers)
            if len(txt) >= minlen:
                got[str(n)] = txt
                nouveaux += 1
                if nouveaux % 10 == 0:
                    _sauve()
            else:
                missing.append(n)
            time.sleep(0.12)
        print(f"{slug:22s} {len(got)}/{len(nums)} résumés TR" + (f" — manquants : {missing}" if missing else ""))
        _sauve()
    print('Écrit', OUT)


if __name__ == '__main__':
    main()
