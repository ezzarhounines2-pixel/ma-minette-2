# -*- coding: utf-8 -*-
"""Ma Minette — collecteur automatique des fiches acteurs (usage robot).

À chaque passage du workflow (étape non bloquante « Acteurs », après le
collecteur d'actus), enrichit par petits lots les fiches des acteurs présents
dans le casting du catalogue public et du Prochainement :

- TVmaze (api.tvmaze.com/search/people) : photo, date de naissance, pays —
  correspondance sur le nom exact normalisé uniquement ;
- Wikipédia (API action, intro) : biographie courte sourcée, traduite en
  français quand la traduction automatique répond (sinon texte source
  conservé et signalé comme tel), lien source toujours gardé.

Résultat : donnees/acteurs.json (une entrée par acteur trouvé, champs
uniquement si sourcés — jamais inventés) + donnees/acteurs-state.json
(curseur/retry : un acteur introuvable est retenté après 30 jours, un acteur
trouvé n'est jamais re-demandé). Lot limité par passage pour rester courtois
avec les sources. Sortie toujours 0 : un échec ici ne bloque jamais le site.
"""
import datetime
import json
import os
import re
import unicodedata
import urllib.parse
import urllib.request
import urllib.error

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'donnees')
UA = {'User-Agent': 'MaMinette/1.0 (collecteur fiches acteurs Ma Minette) Mozilla/5.0'}
MAX_PAR_PASSAGE = 20
RETRY_JOURS = 30


def fetch_json(url, timeout=20):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode('utf-8', 'ignore'))
    except urllib.error.HTTPError as e:
        return e.code, None
    except Exception:
        return None, None


def norm(s):
    s = unicodedata.normalize('NFKD', s or '')
    s = ''.join(c for c in s if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', s.lower().replace('ı', 'i')).strip()


def nettoyer_nom(n):
    n = re.sub(r'\s*\([^)]*\)\s*$', '', str(n or '')).strip()
    return re.sub(r'\s+', ' ', n)


def load_json(path, defaut):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return defaut


def noms_prioritaires(cat, prochainement):
    freq, formes = {}, {}
    def compter(brut):
        vus = set()
        lst = brut if isinstance(brut, list) else (str(brut).split(',') if brut else [])
        for n in lst:
            propre = nettoyer_nom(n)
            if len(propre) < 5:
                continue
            k = norm(propre)
            if k in vus:
                continue
            vus.add(k)
            freq[k] = freq.get(k, 0) + 1
            formes.setdefault(k, propre)
    for s in cat:
        compter(s.get('casting'))
    for t in (prochainement or []):
        if isinstance(t, dict):
            compter(t.get('casting_connu') or [])
    return [formes[k] for k in sorted(freq, key=lambda k: (-freq[k], k))]


def tvmaze_search(nom):
    st, data = fetch_json('https://api.tvmaze.com/search/people?q=' +
                          urllib.parse.quote(nom))
    if st != 200 or not isinstance(data, list):
        return None
    exacts = []
    for it in data:
        p = (it or {}).get('person') or {}
        if norm(p.get('name')) == norm(nom):
            exacts.append(p)
    if not exacts:
        return None
    exacts.sort(key=lambda p: 0 if (p.get('image') or {}).get('original') else 1)
    return exacts[0]


def wiki_intro(nom, langue):
    q = urllib.parse.urlencode({
        'action': 'query', 'prop': 'extracts|pageimages', 'explaintext': 1,
        'exintro': 1, 'pithumbsize': 500, 'format': 'json', 'titles': nom, 'utf8': 1})
    st, data = fetch_json('https://%s.wikipedia.org/w/api.php?%s' % (langue, q))
    if st != 200 or not isinstance(data, dict):
        return None
    pages = ((data.get('query') or {}).get('pages') or {})
    for p in pages.values():
        if 'missing' in p or norm(p.get('title')) != norm(nom):
            continue
        extrait = re.sub(r'\s+', ' ', (p.get('extract') or '')).strip()
        thumb = ((p.get('thumbnail') or {}).get('source') or '')
        if extrait or thumb:
            return {'titre': p.get('title') or nom, 'extrait': extrait, 'thumb': thumb}
    return None


def traduire_tr_fr(texte):
    try:
        q = urllib.parse.urlencode({'q': texte[:450], 'langpair': 'tr|FR'})
        with urllib.request.urlopen(
                'https://api.mymemory.translated.net/get?' + q, timeout=15) as r:
            d = json.loads(r.read().decode('utf-8', 'ignore'))
        if str(d.get('responseStatus')) == '200':
            t = (d.get('responseData') or {}).get('translatedText') or ''
            t = t.strip()
            if t and 'MYMEMORY WARNING' not in t.upper():
                return t
    except Exception:
        pass
    return texte


def raccourcir(texte, lim=560):
    t = re.sub(r'\s+', ' ', texte or '').strip()
    if len(t) <= lim:
        return t
    cut = t[:lim]
    pos = cut.rfind('. ')
    return (cut[:pos + 1] if pos > 200 else cut).strip()


def enrichir(nom, auj):
    entree = {'nom': nom, 'maj': auj}
    tm = tvmaze_search(nom)
    if tm:
        img = tm.get('image') or {}
        if img.get('original') or img.get('medium'):
            entree['photo'] = img.get('original') or img.get('medium')
            entree['photo_source'] = 'TVmaze'
        if tm.get('birthday'):
            entree['naissance'] = tm['birthday']
        pays = (tm.get('country') or {}).get('name')
        if pays:
            entree['pays'] = pays
        if tm.get('url'):
            entree['source_tvmaze'] = tm['url']
    wiki, langue = None, None
    for lg in ('tr', 'fr'):
        wiki = wiki_intro(nom, lg)
        if wiki:
            langue = lg
            break
    if wiki:
        if wiki['extrait']:
            court = raccourcir(wiki['extrait'])
            if langue == 'tr':
                traduit = traduire_tr_fr(court)
                if traduit != court:
                    entree['bio'], entree['bio_langue'] = traduit, 'fr'
                else:
                    entree['bio'], entree['bio_langue'] = court, 'tr'
            else:
                entree['bio'], entree['bio_langue'] = court, 'fr'
            entree['bio_source'] = 'Wikipédia (%s)' % langue
            entree['bio_url'] = 'https://%s.wikipedia.org/wiki/%s' % (
                langue, urllib.parse.quote(wiki['titre'].replace(' ', '_')))
        if wiki['thumb'] and 'photo' not in entree:
            entree['photo'] = wiki['thumb']
            entree['photo_source'] = 'Wikipédia (%s)' % langue
    trouve = any(k in entree for k in ('photo', 'bio', 'naissance'))
    return entree, trouve


def main():
    auj = datetime.date.today().isoformat()
    cat = load_json(os.path.join(DATA, 'v3-catalogue.json'), [])
    if isinstance(cat, dict):
        cat = cat.get('series') or list(cat.values())
    pub = [s for s in cat if isinstance(s, dict)
           and str(s.get('categorie', '')).upper() != 'MANGA' and s.get('type') != 'film']
    pd = load_json(os.path.join(DATA, 'prochainement.json'), {})
    proch = pd.get('titres') if isinstance(pd, dict) else pd
    if not isinstance(proch, list):
        proch = []
    proch = [t for t in proch if isinstance(t, dict)
             and 'film' not in str(t.get('categorie', '')).lower()]

    acteurs_path = os.path.join(DATA, 'acteurs.json')
    state_path = os.path.join(DATA, 'acteurs-state.json')
    acteurs = load_json(acteurs_path, [])
    if isinstance(acteurs, dict):
        acteurs = acteurs.get('acteurs') or []
    par_nom = {norm(a.get('nom')): a for a in acteurs if isinstance(a, dict) and a.get('nom')}
    state = load_json(state_path, {'vus': {}})
    vus = state.get('vus') or {}
    if not isinstance(vus, dict):
        vus = {}

    def a_retenter(k):
        info = vus.get(k) or {}
        d = info.get('date')
        try:
            jours = (datetime.date.today() - datetime.date.fromisoformat(str(d)[:10])).days if d else RETRY_JOURS
        except Exception:
            jours = RETRY_JOURS
        if info.get('trouve'):
            # Trouvé mais sans bio (ex. source limitée ce passage-là) : retenter après 7 jours.
            return not info.get('bio') and jours >= 7
        return jours >= RETRY_JOURS

    candidats = [n for n in noms_prioritaires(pub, proch) if a_retenter(norm(n))]
    lot = candidats[:MAX_PAR_PASSAGE]
    ajoutes = 0
    for nom in lot:
        entree, trouve = enrichir(nom, auj)
        vus[norm(nom)] = {'date': auj, 'trouve': bool(trouve)}
        if trouve:
            par_nom[norm(nom)] = entree
            ajoutes += 1
    acteurs = [par_nom[k] for k in sorted(par_nom)]
    with open(acteurs_path, 'w', encoding='utf-8') as f:
        json.dump(acteurs, f, ensure_ascii=False, indent=1)
    with open(state_path, 'w', encoding='utf-8') as f:
        json.dump({'vus': vus}, f, ensure_ascii=False, indent=1)
    print('[acteurs] lot de %d traité(s), %d fiche(s) ajoutée(s), total %d, restant %d'
          % (len(lot), ajoutes, len(acteurs), max(0, len(candidats) - len(lot))))
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except SystemExit:
        raise
    except Exception as e:  # jamais bloquant pour le build
        print('[acteurs] erreur non bloquante:', str(e)[:200])
        raise SystemExit(0)
