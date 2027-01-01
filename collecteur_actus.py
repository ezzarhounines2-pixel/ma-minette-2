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
import email.utils
import hashlib
import html as htmlmod
import json
import os
import re
import time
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
    m = re.search(r'\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b', html or '')
    if m:
        d = date_fr('%s-%s-%s' % (m.group(3), m.group(2).zfill(2), m.group(1).zfill(2)))
        if d:
            return d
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


MAX_TEXTE_PAR_PASSAGE = 4
BOILERPLATE = ('©', 'tüm hakları saklıdır', 'tous droits réservés', 'demirören',
               'warner media', 'çerez politikası', 'cookies', 'gizlilik politikası')


class _CollecteurP:
    """Collecte le texte des balises <p> (HTMLParser, bibliothèque standard)."""

    def __init__(self):
        from html.parser import HTMLParser as _HP

        class _P(_HP):
            def __init__(self):
                super().__init__(convert_charrefs=True)
                self.paras = []
                self._buf = None
                self._prof = 0

            def handle_starttag(self, tag, attrs):
                if tag == 'p':
                    self._buf = []
                    self._prof = 1
                elif self._buf is not None:
                    self._prof += 1

            def handle_endtag(self, tag):
                if self._buf is not None:
                    self._prof -= 1
                    if tag == 'p' or self._prof <= 0:
                        self.paras.append(''.join(self._buf))
                        self._buf = None

            def handle_data(self, data):
                if self._buf is not None:
                    self._buf.append(data)

        self._p = _P()

    def feed(self, htmltxt):
        self._p.feed(htmltxt or '')

    @property
    def paras(self):
        return self._p.paras


def extraire_paragraphes_tr(htmltxt):
    """Paragraphes éditoriaux turcs (>=45 car.), dédoublonnés, boilerplate retiré."""
    c = _CollecteurP()
    try:
        c.feed(htmltxt)
    except Exception:
        return []
    out, total = [], 0
    for t in c.paras:
        t2 = re.sub(r'\s+', ' ', t).strip()
        if len(t2) < 45:
            continue
        bas = t2.lower()
        if any(x in bas for x in BOILERPLATE):
            continue
        if t2 in out:
            continue
        out.append(t2)
        total += len(t2)
        if len(out) >= 6 or total >= 5200:
            break
    return out


def traduire_para_fr(paragraphe):
    """Traduit un paragraphe (morceaux <=440 car. pour MyMemory). None si échec."""
    morceaux, cur = [], ''
    for phrase in re.split(r'(?<=[.!?])\s+', paragraphe or ''):
        if cur and len(cur) + 1 + len(phrase) > 440:
            morceaux.append(cur)
            cur = phrase
        else:
            cur = (cur + ' ' + phrase).strip()
    if cur:
        morceaux.append(cur)
    fr = []
    for m in morceaux:
        t = traduire_tr_fr(m)
        if not t or t.strip() == m.strip():
            return None  # repli MyMemory = échec, on réessaiera au passage suivant
        fr.append(t.strip())
        time.sleep(0.4)
    return ' '.join(fr)


def enrichir_actu(a):
    """Remplit a['texteFr'] depuis l'article source. True si texte obtenu."""
    if a.get('texteFr') or not a.get('lien'):
        return False
    page = fetch(a['lien'])
    if not page.get('ok') or mur(page.get('html', '')):
        return False
    paras = extraire_paragraphes_tr(page.get('html', ''))
    if len(paras) < 2:
        return False
    trad = []
    for p in paras:
        t = traduire_para_fr(p)
        if t:
            trad.append(t)
    if len(trad) >= 2:
        a['texteFr'] = trad
        return True
    return False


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


def nettoyer_titre(texte):
    t = re.sub(r'\s+', ' ', htmlmod.unescape(texte or '')).strip()
    # Titre répété à l'identique collé à lui-même (texte + alt, doubles spans…) :
    # si la suite de mots est exactement deux fois la même moitié, garder la première.
    while len(t) >= 24:
        mots_t = t.split()
        mots_n = norm(t).split()
        if len(mots_n) >= 6 and len(mots_n) % 2 == 0:
            h = len(mots_n) // 2
            if mots_n[:h] == mots_n[h:]:
                t = ' '.join(mots_t[:h]).strip()
                continue
        break
    return t


def relever(html, url_base):
    par_lien = {}
    for href, inner in ANCHOR_RE.findall(html or ''):
        lien = urllib.parse.urljoin(url_base, href)
        if any(x in lien for x in LIENS_EXCLUS) or '#' in lien.split('/')[-1]:
            continue
        texte_plain = htmlmod.unescape(re.sub(r'\s+', ' ', TAG_RE.sub(' ', inner)).strip())
        candidats = [texte_plain] + [htmlmod.unescape(a) for a in ALT_RE.findall(inner)]
        candidats = [nettoyer_titre(c) for c in candidats]
        candidats = [c for c in candidats if len(c) >= 14]
        if not candidats:
            continue
        candidats = [c for c in candidats if not (c.endswith('…') or c.endswith('...'))]
        if not candidats:
            continue
        texte = None
        for c in candidats:
            nc = norm(c)
            if nc and any(norm(o).startswith(nc) and len(o) > len(c) for o in candidats):
                texte = c  # titre seul (alt) plutôt que titre + bout de résumé
                break
        if texte is None:
            texte = max(candidats, key=len)
        if 'function' in texte.lower() or '{' in texte[:25] or texte.startswith('#'):
            continue
        par_lien.setdefault(lien, []).append(texte)
    out = {}
    for lien, cands in par_lien.items():
        choix = None
        for c in sorted(cands, key=len):
            nc = norm(c)
            if nc and any(norm(o).startswith(nc) and len(o) > len(c) for o in cands):
                choix = c
                break
        out[lien] = choix if choix is not None else max(cands, key=len)
    return out


def titre_article(html):
    """Titre propre de l'article lui-même (og:title), quand il est récupérable."""
    m = re.search(r'property="og:title" content="([^"]+)"', html or '')
    if not m:
        return None
    t = nettoyer_titre(htmlmod.unescape(m.group(1)))
    for _ in range(3):  # suffixes du site ("- Sözcü Gazetesi", "| Video"…), parfois empilés
        t2 = re.sub(r'\s+[-|]\s+[^-|]{2,32}$', '', t).strip()
        if t2 == t:
            break
        t = t2
    return t if len(t) >= 14 else None


def relever_rss(xml):
    """Items d'un flux RSS (titre, lien, date publiée) — dates du flux, jamais devinées."""
    out = []
    for bloc in re.findall(r'<item>(.*?)</item>', xml or '', re.S | re.I):
        def champ(tag):
            mm = re.search(r'<%s>(.*?)</%s>' % (tag, tag), bloc, re.S | re.I)
            if not mm:
                return ''
            v = re.sub(r'<!\[CDATA\[|\]\]>', '', mm.group(1))
            return htmlmod.unescape(re.sub(r'\s+', ' ', TAG_RE.sub(' ', v)).strip())
        titre = nettoyer_titre(champ('title'))
        lien = champ('link')
        date = None
        pub = champ('pubDate')
        if pub:
            try:
                dt = email.utils.parsedate_to_datetime(pub)
                date = date_fr(dt.date().isoformat()) if dt else None
            except Exception:
                date = None
        if titre and lien.startswith('http'):
            out.append((titre, lien, date))
    return out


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

    def ajouter(source, texte, lien, serie_id=None, serie_titre=None, acts=None, date_connue=None):
        if lien in vus or len(nouvelles) >= 8:
            return
        vus.add(lien)
        serie_id2, serie_titre2, acts2 = matcher(texte)
        serie_id = serie_id or serie_id2
        serie_titre = serie_titre or serie_titre2
        acts = acts if acts is not None else acts2
        if not serie_id and not acts:
            return
        if serie_titre and norm(texte) == norm(serie_titre):
            return  # simple lien de fiche série (menus officiels), pas un article
        cle = norm(texte)
        if len(cle) >= 20:
            for a0 in list(actu_list) + list(nouvelles):
                for champ0 in ('titre', 'titreFr'):
                    cle0 = norm(a0.get(champ0) or '')
                    if cle0 and (cle == cle0 or (len(cle0) >= 20 and (cle in cle0 or cle0 in cle))):
                        return  # même info déjà présente (autre source), pas de doublon
        if not serie_id and acts:
            # Acteur seul : uniquement du contenu "carrière" (pas de vie privée/famille).
            marqueurs = ('dizi', 'film', 'bolum', 'bölüm', 'sezon', 'cekim', 'çekim', 'kadro',
                         'reyting', 'rekor', 'yayin', 'yayın', 'ertelendi', 'basrol', 'başrol')
            if not any(m in norm(texte) for m in marqueurs):
                return
        if date_connue:
            d = date_connue
        else:
            page = fetch(lien)
            html_page = page.get('html', '') if page.get('ok') and not mur(page.get('html', '')) else ''
            d = extraire_date_article(html_page)
            if d:
                t_art = titre_article(html_page)
                if t_art:
                    texte = t_art  # titre propre de l'article plutôt que l'extrait de la liste
        if not d:
            return  # date introuvable dans la source : on ignore, jamais de date devinée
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
    # 2a) Flux RSS Birsen Altuntaş : passe là où le site HTML est souvent bloqué.
    r_rss = fetch('https://www.birsenaltuntas.com/category/dizi/feed/')
    if r_rss.get('ok') and not mur(r_rss.get('html', '')):
        for titre_r, lien_r, date_r in relever_rss(r_rss.get('html', '')):
            ajouter('Birsen Altuntaş', titre_r, lien_r, date_connue=date_r)

    sections = [
        ('Birsen Altuntaş', 'https://www.birsenaltuntas.com/category/dizi/'),
        ('Birsen Altuntaş', 'https://www.birsenaltuntas.com/'),
        ('Milliyet Magazin', 'https://www.milliyet.com.tr/magazin/'),
        ('Hürriyet Kelebek', 'https://www.hurriyet.com.tr/kelebek-magazin/'),
        ('Sabah Günaydın', 'https://www.sabah.com.tr/gunaydin'),
        ('Posta Magazin', 'https://www.posta.com.tr/magazin'),
        ('Takvim Magazin', 'https://www.takvim.com.tr/magazin'),
        ('Sözcü Magazin', 'https://www.sozcu.com.tr/magazin/'),
        ('CNN Türk Magazin', 'https://www.cnnturk.com/magazin'),
        ('atv (officiel)', 'https://www.atv.com.tr/haberler'),
        ('NOW (officiel)', 'https://www.nowtv.com.tr/haberler'),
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

    merged = nouvelles + [a for a in actu_list if a not in nouvelles]

    # 3) Texte FR des actus (lecture sur le site) : enrichissement doux, plus
    #    récentes d'abord, échecs laissés en attente pour le passage suivant.
    enrichies = 0
    for a in merged:
        if enrichies >= MAX_TEXTE_PAR_PASSAGE:
            break
        if a.get('texteFr') or not a.get('lien'):
            continue
        try:
            if a.get('resume') and not a.get('auto'):
                a['texteFr'] = [a['resume']]
                enrichies += 1
                continue
            if enrichir_actu(a):
                enrichies += 1
                print('[collecteur] texte FR ajouté:', (a.get('titreFr') or '')[:60], flush=True)
        except Exception:
            pass

    # 4) Écriture : nouveautés en tête, entrées curatées préservées, état sauvegardé.
    with open(actus_path, 'w', encoding='utf-8') as f:
        json.dump(merged, f, ensure_ascii=False, indent=1)
    with open(state_path, 'w', encoding='utf-8') as f:
        json.dump({'vus': sorted(vus)}, f, ensure_ascii=False, indent=1)
    print('[collecteur] %d nouvelle(s) actu(s) ajoutée(s), %d texte(s) FR enrichi(s), total %d, URLs vues %d'
          % (len(nouvelles), enrichies, len(merged), len(vus)))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as e:  # jamais bloquant pour le build
        print('[collecteur] erreur non bloquante:', str(e)[:200])
        raise SystemExit(0)
