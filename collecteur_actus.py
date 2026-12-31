# -*- coding: utf-8 -*-
"""Ma Minette — collecteur automatique d'actualités (Lot 2, usage robot).

À chaque passage (~30 min, dans le workflow existant) :
 1. Lit les pages officielles des séries (Kanal D) et les sections magazines
    (Milliyet Magazin, Hürriyet Kelebek, Birsen Altuntaş catégorie Dizi).
 2. Ne retient QUE les articles dont le titre correspond vraiment au catalogue
    (bornes de mots ; les titres d'un mot court/générique exigent "dizi" après).
 3. Déduplique grâce à donnees/actualites-state.json (URLs déjà vues), puis
    ajoute les nouveautés à donnees/actualites.json (entrées curatées préservées).
 4. Présentation « Actu Ma Minette » : titre traduit en français (MyMemory, repli =
    titre original), source + date TOUJOURS affichées, lien source conservé.
    Badge RUMEUR si le titre source contient des marqueurs d'allégation
    (iddia, söylenti, kulis...). Une source bloquée est ignorée proprement :
    AUCUN contenu n'est jamais inventé. Sortie toujours 0 (étape non bloquante).
"""
import datetime
import hashlib
import html as htmlmod
import json
import os
import re
import unicodedata
import urllib.parse
import urllib.request
import urllib.error

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'donnees')
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36'}
SLUG_KANALD = {'fatmagul': 'fatmagulun-sucu-ne'}  # l'id catalogue n'est pas toujours le slug public
MOIS_FR = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet',
           'août', 'septembre', 'octobre', 'novembre', 'décembre']
PALETTE = ['linear-gradient(150deg,#6b1428,#170a10)', 'linear-gradient(150deg,#173a5e,#0a1220)',
           'linear-gradient(150deg,#4a2a6b,#170d24)', 'linear-gradient(150deg,#14532d,#0a1a10)',
           'linear-gradient(150deg,#7c2d12,#1a0d08)', 'linear-gradient(150deg,#26303f,#11141a)']
MARQUEURS_RUMEUR = ['iddia', 'iddiaları', 'söylenti', 'söylentiler', 'kulislere',
                    'kulisten', 'konuşuluyor', 'sızan bilgiler', 'sızan bilgilere']
LIENS_EXCLUS = ['/haberleri/', '/tag/', 'kategori', '/etiket']
MOIS_RE = r'(ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık)'


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return {'ok': True, 'status': r.status, 'url': r.geturl(),
                    'html': r.read().decode('utf-8', 'ignore')}
    except urllib.error.HTTPError as e:
        return {'ok': False, 'status': e.code}
    except Exception:
        return {'ok': False, 'status': None}


def mur(html):
    return 'one moment, please' in (html or '')[:4000].lower()


def norm(s):
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', s.lower().replace('ı', 'i')).strip()


def contient_mot(nt, motif, generique=False):
    pat = r'(?<![a-z0-9])' + re.escape(motif) + r'(?![a-z0-9])'
    if generique:
        pat += r'\s+(dizi|dizisi|series)\b'
    return re.search(pat, nt) is not None


def date_fr(iso):
    try:
        d = datetime.date.fromisoformat(str(iso)[:10])
        return '%d %s %d' % (d.day, MOIS_FR[d.month - 1], d.year)
    except Exception:
        return None


def extraire_date_article(html):
    m = re.search(r'property="article:published_time" content="([^"]+)"', html or '')
    if not m:
        m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', html or '')
    if m:
        return date_fr(m.group(1))
    m = re.search(r'\b(\d{1,2})\s+' + MOIS_RE + r'\s+(\d{4})\b', html or '', re.I)
    if m:
        mois = norm(m.group(2))
        noms = [norm(x) for x in ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran',
                                  'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık']]
        if mois in noms:
            return '%s %s %s' % (m.group(1), MOIS_FR[noms.index(mois)], m.group(3))
    return None


def traduire_tr_fr(texte):
    try:
        q = urllib.parse.urlencode({'q': texte[:450], 'langpair': 'tr|FR'})
        with urllib.request.urlopen(
                'https://api.mymemory.translated.net/get?' + q, timeout=15) as r:
            d = json.load(r)
        if str(d.get('responseStatus')) == '200':
            t = (d.get('responseData') or {}).get('translatedText') or ''
            t = t.strip()
            if t and 'MYMEMORY WARNING' not in t.upper():
                return t
    except Exception:
        pass
    return texte


def load_json(path, defaut):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return defaut


def noms_acteurs_catalogue(cat):
    vues, out = set(), []
    for s in cat:
        c = s.get('casting')
        brut = c if isinstance(c, list) else (str(c).split(',') if c else [])
        for n in brut:
            n = re.sub(r'\s*\([^)]*\)\s*$', '', str(n)).strip()
            n = re.sub(r'\s+', ' ', n)
            if n and n not in vues:
                vues.add(n)
                out.append(n)
    return out


ANCHOR_RE = re.compile(r'href="([^"]+)"[^>]*>(.*?)</a>', re.S | re.I)
TAG_RE = re.compile(r'<[^>]+>')
ALT_RE = re.compile(r'alt="([^"]+)"', re.I)


def relever(html, url_base):
    par_lien = {}
    for href, inner in ANCHOR_RE.findall(html or ''):
        lien = urllib.parse.urljoin(url_base, href)
        if any(x in lien for x in LIENS_EXCLUS) or '#' in lien.split('/')[-1]:
            continue
        texte = htmlmod.unescape(re.sub(r'\s+', ' ', TAG_RE.sub(
            ' ', inner + ' ' + ' '.join(ALT_RE.findall(inner)))).strip())
        if len(texte) < 14 or 'function' in texte.lower() or '{' in texte[:25] or texte.startswith('#'):
            continue
        if lien not in par_lien or len(texte) > len(par_lien[lien]):
            par_lien[lien] = texte
    return par_lien


def main():
    cat = load_json(os.path.join(DATA, 'v3-catalogue.json'), [])
    if isinstance(cat, dict):
        cat = cat.get('series') or list(cat.values())
    pub = [s for s in cat if isinstance(s, dict)
           and str(s.get('categorie', '')).upper() != 'MANGA' and s.get('type') != 'film']
    titres = []
    for s in pub:
        tn = norm(s.get('titre'))
        if tn:
            generique = (len(tn.split()) == 1 and len(tn.replace(' ', '')) <= 6)
            titres.append((s.get('titre'), tn, s.get('id'), generique))
    acteurs = [(n, norm(n)) for n in noms_acteurs_catalogue(pub) if len(n) >= 5]

    def matcher(texte):
        nt = norm(texte)
        serie_id, serie_titre = None, None
        for t, tn, sid, gen in titres:
            if contient_mot(nt, tn, gen):
                serie_id, serie_titre = sid, t
                break
        acts = [n for n, nn in acteurs if contient_mot(nt, nn)][:3]
        return serie_id, serie_titre, acts

    actus_path = os.path.join(DATA, 'actualites.json')
    state_path = os.path.join(DATA, 'actualites-state.json')
    actus = load_json(actus_path, [])
    if isinstance(actus, dict):
        actu_list = actus.get('actus') or []
    else:
        actu_list = actus
    state = load_json(state_path, {'vus': []})
    vus = set(state.get('vus') or [])
    for a in actu_list:
        if a.get('lien'):
            vus.add(a['lien'])

    nouvelles = []

    def ajouter(source, texte, lien, serie_id=None, serie_titre=None, acts=None):
        if lien in vus or len(nouvelles) >= 8:
            return
        vus.add(lien)
        serie_id2, serie_titre2, acts2 = matcher(texte)
        serie_id = serie_id or serie_id2
        serie_titre = serie_titre or serie_titre2
        acts = acts if acts is not None else acts2
        if not serie_id and not acts:
            return
        if not serie_id and acts:
            # Acteur seul : uniquement du contenu "carrière" (pas de vie privée/famille).
            marqueurs = ('dizi', 'film', 'bolum', 'bölüm', 'sezon', 'cekim', 'çekim', 'kadro',
                         'reyting', 'rekor', 'yayin', 'yayın', 'ertelendi', 'basrol', 'başrol')
            if not any(m in norm(texte) for m in marqueurs):
                return
        page = fetch(lien)
        d = extraire_date_article(page.get('html', '')) if page.get('ok') and not mur(page.get('html', '')) else None
        if not d:
            auj = datetime.date.today()
            d = '%d %s %d' % (auj.day, MOIS_FR[auj.month - 1], auj.year)
        bas = texte.lower()
        cat_u = 'rumeur' if any(m in bas for m in MARQUEURS_RUMEUR) else 'actu'
        nouvelles.append({
            'titreFr': traduire_tr_fr(texte),
            'titre': texte,
            'categorie': cat_u,
            'source': source,
            'date': d,
            'lien': lien,
            'series': serie_id or '',
            'serie_titre': serie_titre or '',
            'acteurs': acts or [],
            'couleur': PALETTE[int(hashlib.md5(lien.encode('utf-8')).hexdigest(), 16) % len(PALETTE)],
            'auto': True,
        })

    # 1) Pages officielles Kanal D des séries du catalogue (existence + identité).
    for s in pub:
        if 'kanal d' not in norm(s.get('chaine')):
            continue
        slug = SLUG_KANALD.get(str(s.get('id')), str(s.get('id')))
        url = 'https://www.kanald.com.tr/' + slug
        if url in vus:
            continue
        r = fetch(url)
        if r.get('ok') and not mur(r.get('html', '')):
            vus.add(url)
            # La page série n'est pas une actu datée en soi : on marque l'URL vue,
            # les actus datées viennent des sections magazines ci-dessous.

    # 2) Sections magazines / spécialisées.
    sections = [
        ('Milliyet Magazin', 'https://www.milliyet.com.tr/magazin/'),
        ('Hürriyet Kelebek', 'https://www.hurriyet.com.tr/kelebek-magazin/'),
        ('Birsen Altuntaş', 'https://www.birsenaltuntas.com/category/dizi/'),
        ('Birsen Altuntaş', 'https://www.birsenaltuntas.com/'),
    ]
    for nom, url in sections:
        r = fetch(url)
        if not r.get('ok') or mur(r.get('html', '')):
            print('[collecteur] source ignorée proprement (échec/mur):', nom, url)
            continue
        html = r['html']
        low = html.lower()
        if '<main' in low:  # Birsen : limiter au contenu principal quand il existe
            i, j = low.index('<main'), low.rindex('</main>')
            if j > i + 2000:
                html = html[i:j]
        for lien, texte in relever(html, r['url']).items():
            ajouter(nom, texte, lien)

    # 3) Écriture : nouveautés en tête, entrées curatées préservées, état sauvegardé.
    merged = nouvelles + [a for a in actu_list if a not in nouvelles]
    with open(actus_path, 'w', encoding='utf-8') as f:
        json.dump(merged, f, ensure_ascii=False, indent=1)
    with open(state_path, 'w', encoding='utf-8') as f:
        json.dump({'vus': sorted(vus)}, f, ensure_ascii=False, indent=1)
    print('[collecteur] %d nouvelle(s) actu(s) ajoutée(s), total %d, URLs vues %d'
          % (len(nouvelles), len(merged), len(vus)))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as e:  # jamais bloquant pour le build
        print('[collecteur] erreur non bloquante:', str(e)[:200])
        raise SystemExit(0)
