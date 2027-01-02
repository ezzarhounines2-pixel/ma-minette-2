#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Recherche élargie d'informations pour les fiches séries (02/01, proprio).

Principe (demande proprio) : les vidéos regardables restent celles des
chaînes YouTube officielles (auto_update) ; mais pour S'INFORMER — résumé,
casting, chaîne, affiche, années, genres — on ne se limite pas à une seule
source. Ce robot complète les champs vides ou faibles du catalogue depuis
plusieurs sources publiques, dans cet ordre, sans jamais écraser une
donnée déjà correcte :

1. TVMaze (résumé, casting, chaîne, affiche, années, genres, tvmaze_id) ;
2. Wikipédia FR, puis EN, puis TR (paragraphe d'introduction = résumé) ;
3. pages officielles des diffuseurs (méta-description publique) ;
4. chaîne YouTube officielle (nom du diffuseur si la chaîne est inconnue).

Les résumés EN/TR sont traduits en FR (MyMemory) quand le service répond,
sinon conservés tels quels. Aucun identifiant de réseau social n'est
inventé : seules les pages publiques répondant sans connexion sont lues.
Contrôle annexe à chaque passage : épisodes visiblement rangés dans la
mauvaise série (titre « Autre série N. Bölüm ») réparés depuis la chaîne
officielle ou retirés, et inventaire par série (diffusés TVMaze vs disponibles réels) écrit dans
la fiche : dispo_classe/dispo_label pour le badge discret ✅/🟢/⚠️ de la
page série — fini les gros blocs avec listes d'épisodes manquants.
Borné : --max N fiches par passage (défaut 25), slugs en arguments pour
forcer certaines fiches.
"""
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'donnees')
CAT = os.path.join(DATA, 'v3-catalogue.json')
UA = {'User-Agent': 'Mozilla/5.0 (MaMinette RechercheElargie/1.0)'}
GENRE_FR = {'Drama': 'Drame', 'Comedy': 'Comédie', 'Romance': 'Romance',
            'Action': 'Action', 'Crime': 'Policier', 'Thriller': 'Thriller',
            'Family': 'Familial', 'Adventure': 'Aventure',
            'History': 'Historique', 'War': 'Guerre', 'Fantasy': 'Fantasy',
            'Mystery': 'Mystère', 'Science-Fiction': 'Science-fiction',
            'Horror': 'Horreur', 'Music': 'Musical'}
DIFFUSEUR_URLS = {
    'kanal d': ['https://www.kanald.com.tr/{s}', 'https://www.kanald.com.tr/diziler/{s}'],
    'atv': ['https://www.atv.com.tr/{s}', 'https://www.atv.com.tr/diziler/{s}'],
    'show tv': ['https://www.showtv.com.tr/{s}'],
    'now': ['https://www.nowtv.com.tr/{s}'],
    'star tv': ['https://www.startv.com.tr/{s}', 'https://www.startv.com.tr/dizi/{s}'],
    'trt 1': ['https://www.trt1.com.tr/diziler/{s}'],
    'trt': ['https://www.trt1.com.tr/diziler/{s}'],
}
CHAINES_YT = ('kanal d', 'atv', 'show tv', 'star tv', 'trt', 'now tv')


def fold(s):
    s = unicodedata.normalize('NFKD', str(s or '')).lower()
    s = ''.join(ch for ch in s if not unicodedata.combining(ch))
    s = s.replace('ı', 'i').replace('ş', 's').replace('ğ', 'g').replace('ß', 'ss')
    return '-'.join(re.findall(r'[a-z0-9]+', s))


def cle(s):
    return fold(s).replace('-', ' ')


def fetch_json(url, timeout=15):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def fetch_text(url, timeout=15):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode('utf-8', 'ignore')
    except Exception:
        return ''


def enleve_html(t):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t or '')).strip()


def traduis(txt, src):
    """EN/TR -> FR via MyMemory, par morceaux. Échec -> texte d'origine."""
    if not txt or src == 'fr':
        return txt
    morceaux, courant = [], ''
    for phrase in re.split(r'(?<=[.!?])\s+', txt):
        if courant and len(courant) + 1 + len(phrase) > 350:
            morceaux.append(courant)
            courant = phrase
        else:
            courant = (courant + ' ' + phrase).strip()
    if courant:
        morceaux.append(courant)
    out = []
    for m in morceaux:
        try:
            u = ('https://api.mymemory.translated.net/get?q='
                 + urllib.parse.quote(m[:480])
                 + '&langpair=' + src + '|fr')
            d = fetch_json(u, timeout=20)
            tr = ((d or {}).get('responseData') or {}).get('translatedText') or ''
            if not tr or 'MYMEMORY WARNING' in tr.upper():
                raise ValueError('traduction refusée')
            out.append(tr)
        except Exception:
            out.append(m)
        time.sleep(0.3)
    return ' '.join(out)


def synopsis_faible(entree):
    syn = str(entree.get('synopsis') or '').strip()
    return (not syn or len(syn) < 100
            or syn.startswith('Nouvelle série turque ajoutée automatiquement'))


def chaine_inconnue(entree):
    ch = str(entree.get('chaine') or '').strip()
    return not ch or ch.lower().startswith('a annoncer') or ch.lower() == 'a annoncer'


def besoin(entree):
    return (synopsis_faible(entree) or not str(entree.get('casting') or '').strip()
            or chaine_inconnue(entree) or not entree.get('affiche')
            or not entree.get('tvmaze_id') or not entree.get('annees')
            or not entree.get('genre')
            or bool(NOTE_RE.search(str(entree.get('note') or ''))))



NOTE_RE = re.compile(r"⚠️ Série incomplète pour le moment : \d+ épisode\(s\) sur \d+ diffusés sont disponibles dans le lecteur intégré ; épisode\(s\) manquant\(s\) : [\d,\s]+(?:…)?\. Les (?:nouveaux épisodes officiels|épisodes officiels manquants) seront ajoutés au fur et à mesure\.\s*")


def _episodes_fichier(slug):
    try:
        with open(os.path.join(DATA, f'{slug}-episodes.json'), encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}



COMPLETE_RE = re.compile(r"✅ Série complète : les \d+ épisodes diffusés sont disponibles dans le lecteur intégré\.\s*")


def _aired(entree, deadline):
    """Épisodes réellement diffusés : vérité TVMaze (comptés à l'airdate),
    en cache dans la fiche (1 jour si série en cours, 7 jours si terminée) ;
    repli local = plus grand numéro présent (catalogue + fichier épisodes)."""
    import datetime as _dt
    auj = _dt.date.today()
    sid = entree.get('tvmaze_id')
    cache = entree.get('diffuses_tv')
    le = str(entree.get('diffuses_le') or '')
    en_cours = str(entree.get('statut') or '').lower().startswith('en cours')
    if cache and le:
        try:
            age = (auj - _dt.date.fromisoformat(le[:10])).days
            if age < (1 if en_cours else 7):
                return cache
        except Exception:
            pass
    if sid and time.time() < deadline:
        try:
            eps = fetch_json(f'https://api.tvmaze.com/shows/{sid}/episodes', timeout=20)
            maintenant = time.time()
            n = sum(1 for e in (eps or []) if (e.get('season') or 0) >= 1
                    and not (e.get('airstamp') and e['airstamp'] > maintenant))
            if n:
                entree['diffuses_tv'] = n
                entree['diffuses_le'] = auj.isoformat()
                return n
        except Exception:
            pass
    if cache:
        return cache
    nums = [e.get('n') for e in (entree.get('episodes') or [])
            if isinstance(e, dict) and isinstance(e.get('n'), int)]
    nums += [int(k) for k in _episodes_fichier(entree.get('id') or '') if str(k).isdigit()]
    return max(nums or [0])


def inventaire(cat, deadline, max_resolutions=8):
    """Inventaire fiable par série : diffusés (TVmaze) vs disponibles réels
    (épisodes intégrés valides, hors suspects déjà corrigés au-dessus).
    Écrit dispo_classe/dispo_label/dispo_total/dispo_nb_manquants et nettoie
    les anciennes phrases « lecteur intégré » des notes (le badge discret
    de la fiche les remplace). Résolutions TVMaze bornées par passage."""
    compte = {'complet': 0, 'encours': 0, 'incomplet': 0}
    resolutions = 0
    for entree in cat:
        if not isinstance(entree, dict):
            continue
        if (not entree.get('tvmaze_id') and resolutions < max_resolutions
                and time.time() < deadline):
            sh = tvmaze_recherche(entree.get('titre') or entree.get('id') or '')
            if sh and sh.get('id'):
                entree['tvmaze_id'] = sh['id']
                resolutions += 1
        eps = [e for e in (entree.get('episodes') or []) if isinstance(e, dict)]
        dispo = sorted(e['n'] for e in eps if isinstance(e.get('n'), int)
                       and e.get('id') and e.get('oembed') != 404)
        aired = _aired(entree, deadline)
        manquants = [n for n in range(1, aired + 1) if n not in dispo] if aired else []
        en_cours = str(entree.get('statut') or '').lower().startswith('en cours')
        if aired == 0:
            classe, label = 'incomplet', '⚠️ Épisodes pas encore branchés'
        elif not manquants and en_cours:
            classe = 'encours'
            label = f"🟢 En cours · à jour ({len(dispo)}/{aired} diffusés)"
        elif not manquants:
            classe = 'complet'
            label = f"✅ Complète · {len(dispo)}/{aired} épisodes"
        else:
            classe = 'incomplet'
            label = f"⚠️ Incomplète · {len(dispo)}/{aired} épisodes ({len(manquants)} manquant(s))"
        entree['dispo_classe'] = classe
        entree['dispo_label'] = label
        entree['dispo_total'] = aired
        entree['dispo_nb_manquants'] = len(manquants)
        compte[classe] = compte.get(classe, 0) + 1
        note = str(entree.get('note') or '')
        if 'lecteur intégré' in note or 'Série complète' in note:
            reste = NOTE_RE.sub('', COMPLETE_RE.sub('', note)).strip()
            if reste:
                entree['note'] = reste
            else:
                entree.pop('note', None)
    return compte


def episode_suspect(entree, ep):
    """Épisode complet officiel dont le titre désigne une AUTRE série
    (ex. « Yaban Çiçekleri 1. Bölüm » rangé dans Yabani). Conservateur :
    seuls les titres « X N. Bölüm » sans le titre de la série sont visés."""
    if not isinstance(ep, dict) or not ep.get('id'):
        return False
    if (ep.get('duree') or 0) < 2400:
        return False
    m = re.match(r'(.+?)\s+\d+\s*\.\s*Bölüm', str(ep.get('titre') or ''), re.I)
    if not m:
        return False
    avant = cle(m.group(1))
    nom = cle(entree.get('titre') or '')
    return bool(nom and avant and nom not in avant)


def repare_episode(entree, ep):
    """Cherche l'épisode officiel correct sur la chaîne de la série."""
    try:
        from yt_dlp import YoutubeDL
    except Exception:
        return None
    titre = entree.get('titre') or ''
    n = ep.get('n')
    opts = {'quiet': True, 'no_warnings': True, 'skip_download': True, 'noplaylist': True}
    for q in (f'{titre} {n}. Bölüm', f'{titre} {n}. Bölüm FULL'):
        try:
            with YoutubeDL(opts) as ydl:
                info = ydl.extract_info(f'ytsearch6:{q}', download=False)
        except Exception:
            continue
        for e in (info or {}).get('entries') or []:
            if (e.get('duration') or 0) < 2400:
                continue
            if cle(titre) not in cle(e.get('title') or ''):
                continue
            if e.get('id'):
                return e['id'], e.get('title') or ep.get('titre') or ''
    return None


def corrige_suspects(cat, deadline, max_rep=12):
    """Répare (ou retire) les épisodes visiblement rangés dans la mauvaise
    série. Borné : max_rep corrections par passage, respect du deadline."""
    repares = retires = 0
    fichiers = {}
    for entree in cat:
        if repares + retires >= max_rep or time.time() > deadline:
            break
        suspects = [e for e in (entree.get('episodes') or []) if episode_suspect(entree, e)]
        if not suspects:
            continue
        slug = entree.get('id') or ''
        if slug not in fichiers:
            fichiers[slug] = _episodes_fichier(slug)
        fichier = fichiers[slug]
        for ep in suspects:
            if repares + retires >= max_rep or time.time() > deadline:
                break
            n = ep.get('n')
            rep = repare_episode(entree, ep)
            if rep:
                ep['id'], ep['titre'] = rep
                if str(n) in fichier:
                    fichier[str(n)] = dict(fichier[str(n)], id=rep[0], titre=rep[1])
                repares += 1
                print(f"[{slug}] épisode {n} réparé (mauvaise série détectée) -> {rep[1][:60]}", flush=True)
            else:
                entree['episodes'] = [e for e in entree['episodes'] if e is not ep]
                if str(n) in fichier:
                    del fichier[str(n)]
                retires += 1
                print(f"[{slug}] épisode {n} retiré (mauvaise série détectée, aucun officiel trouvé pour l'instant) : {str(ep.get('titre'))[:60]}", flush=True)
    for slug, fichier in fichiers.items():
        chemin = os.path.join(DATA, f'{slug}-episodes.json')
        if os.path.exists(chemin):
            try:
                with open(chemin, 'w', encoding='utf-8') as f:
                    json.dump(fichier, f, ensure_ascii=False, indent=1)
            except Exception:
                pass
    return repares, retires


def pays_show(sh):
    return (((sh.get('network') or {}).get('country') or {}).get('code')
            or ((sh.get('webChannel') or {}).get('country') or {}).get('code') or '')


def tvmaze_recherche(titre):
    try:
        res = fetch_json('https://api.tvmaze.com/search/shows?q='
                         + urllib.parse.quote(titre))
    except Exception:
        return None
    cibles = {cle(titre)}
    choix = []
    for item in res or []:
        sh = (item or {}).get('show') or {}
        if not sh.get('id'):
            continue
        score = 0
        if cle(sh.get('name')) in cibles:
            score += 100
        if pays_show(sh) == 'TR':
            score += 10
        elif pays_show(sh):
            score -= 40
        choix.append((score, sh))
    choix.sort(key=lambda x: -x[0])
    return choix[0][1] if choix and choix[0][0] > 0 else None


def wiki_intro(titre, langue):
    base = f'https://{langue}.wikipedia.org/w/api.php'
    essais = [titre]
    try:
        sr = fetch_json(base + '?action=query&list=search&srsearch='
                        + urllib.parse.quote(titre) + '&srlimit=3&format=json')
        for hit in ((sr or {}).get('query') or {}).get('search') or []:
            if hit.get('title'):
                essais.append(hit['title'])
    except Exception:
        pass
    for t in essais:
        try:
            d = fetch_json(base + '?action=query&prop=extracts&explaintext=1'
                                 '&exintro=1&redirects=1&titles='
                                 + urllib.parse.quote(t) + '&format=json')
        except Exception:
            continue
        for page in ((d or {}).get('query') or {}).get('pages', {}).values():
            txt = enleve_html(page.get('extract') or '')
            if len(txt) >= 150:
                return txt
    return ''


def diffuseur_resume(chaine, titre):
    urls = DIFFUSEUR_URLS.get(str(chaine or '').strip().lower()) or []
    s = fold(titre)
    for patron in urls:
        page = fetch_text(patron.format(s=s))
        m = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)',
                      page, re.I) or re.search(
                r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:description',
                page, re.I)
        if m:
            desc = enleve_html(m.group(1))
            if len(desc) >= 80:
                return desc
    return ''


def chaine_youtube(titre):
    """Nom du diffuseur d'après la chaîne YouTube officielle (infos seulement)."""
    try:
        from yt_dlp import YoutubeDL
    except Exception:
        return ''
    for q in (f'{titre} resmi kanal', f'{titre} 1. Bölüm'):
        try:
            with YoutubeDL({'quiet': True, 'no_warnings': True,
                            'skip_download': True, 'noplaylist': True}) as ydl:
                info = ydl.extract_info(f'ytsearch3:{q}', download=False)
            for e in (info or {}).get('entries') or []:
                nom = str(e.get('channel') or '')
                if any(c in nom.lower() for c in CHAINES_YT):
                    return nom
        except Exception:
            continue
    return ''


def enrichis(entree, deadline):
    """Remplit les champs vides/faibles. Retourne la liste des sources utilisées."""
    sources = []
    titre = entree.get('titre') or entree.get('titre_fr') or entree.get('id') or ''
    resume_tv = ''
    # 1) TVMaze
    show = None
    if entree.get('tvmaze_id'):
        try:
            show = fetch_json(f"https://api.tvmaze.com/shows/{entree['tvmaze_id']}")
        except Exception:
            show = None
    if not show and time.time() < deadline:
        show = tvmaze_recherche(titre)
    if show:
        if not entree.get('tvmaze_id') and show.get('id'):
            entree['tvmaze_id'] = show['id']
            sources.append('TVmaze (identifiant)')
        if chaine_inconnue(entree):
            nom_ch = ((show.get('network') or {}).get('name')
                      or (show.get('webChannel') or {}).get('name') or '')
            if nom_ch:
                entree['chaine'] = nom_ch
                sources.append('TVmaze (chaîne)')
        if not entree.get('affiche') and (show.get('image') or {}).get('original'):
            entree['affiche'] = show['image']['original']
            sources.append('TVmaze (affiche)')
        if not entree.get('annees') and show.get('premiered'):
            p = str(show['premiered'])[:4]
            e = str(show.get('ended') or '')[:4]
            entree['annees'] = (f'{p}–' if show.get('status') in ('Running', 'To Be Determined')
                                else (f'{p}–{e}' if e and e != p else p))
            sources.append('TVmaze (années)')
        if not entree.get('genre') and show.get('genres'):
            genres = []
            for g in show['genres']:
                fr = GENRE_FR.get(g, g)
                if fr not in genres:
                    genres.append(fr)
            if genres:
                entree['genre'] = genres
                sources.append('TVmaze (genres)')
        if not str(entree.get('casting') or '').strip() and time.time() < deadline:
            try:
                cast = fetch_json(f"https://api.tvmaze.com/shows/{show['id']}/cast")
                noms = [((c.get('person') or {}).get('name') or '') for c in (cast or [])[:5]]
                noms = [n for n in noms if n]
                if noms:
                    entree['casting'] = ', '.join(noms)
                    sources.append('TVmaze (casting)')
            except Exception:
                pass
        resume_tv = enleve_html(show.get('summary') or '')
    # 2) Résumé : Wikipédia FR d'abord (français natif), puis TVMaze traduit,
    # puis Wikipédia EN/TR, puis diffuseur officiel (bloc suivant).
    if synopsis_faible(entree) and time.time() < deadline:
        txt_fr = wiki_intro(titre, 'fr')
        if txt_fr:
            entree['synopsis'] = txt_fr
            sources.append('Wikipédia FR (résumé)')
    if synopsis_faible(entree) and len(resume_tv) >= 100 and time.time() < deadline:
        trad = traduis(resume_tv, 'en')
        entree['synopsis'] = trad
        sources.append('TVmaze (résumé traduit)' if trad != resume_tv
                       else 'TVmaze (résumé EN — traduction indisponible)')
    if synopsis_faible(entree) and time.time() < deadline:
        for langue in ('en', 'tr'):
            txt = wiki_intro(titre, langue)
            if txt:
                entree['synopsis'] = traduis(txt, langue)
                sources.append(f'Wikipédia {langue.upper()} (résumé)')
                break
    # 3) Diffuseur officiel (méta publique)
    if synopsis_faible(entree) and time.time() < deadline:
        desc = diffuseur_resume(entree.get('chaine'), titre)
        if desc:
            entree['synopsis'] = desc
            sources.append('diffuseur officiel (résumé)')
    # 4) Chaîne YouTube officielle : nom du diffuseur si inconnu
    if chaine_inconnue(entree) and time.time() < deadline:
        nom = chaine_youtube(titre)
        if nom:
            entree['chaine'] = nom
            sources.append('YouTube officiel (chaîne)')
    return sources


def main():
    args = sys.argv[1:]
    max_n, wanted = 25, []
    i = 0
    while i < len(args):
        tok = args[i]
        if tok == '--max' and i + 1 < len(args):
            try:
                max_n = int(args[i + 1])
            except Exception:
                pass
            i += 1
        elif tok.startswith('--max='):
            try:
                max_n = int(tok.split('=', 1)[1])
            except Exception:
                pass
        elif not tok.startswith('--'):
            wanted.append(tok)
        i += 1
    try:
        with open(CAT, encoding='utf-8') as f:
            cat = json.load(f)
        if not isinstance(cat, list):
            cat = []
    except Exception:
        print('v3-catalogue.json illisible, abandon.')
        return
    deadline = time.time() + 900
    _rep, _ret = corrige_suspects(cat, deadline)
    _inv = inventaire(cat, deadline)
    print(f"Contrôle épisodes : {_rep} réparé(s), {_ret} retiré(s). Inventaire : {_inv.get('complet', 0)} complète(s), {_inv.get('encours', 0)} en cours à jour, {_inv.get('incomplet', 0)} incomplète(s).", flush=True)
    traitees = remplies = 0
    for entree in cat:
        if traitees >= max_n and not wanted:
            break
        if time.time() > deadline:
            print('Budget temps de la recherche élargie atteint.')
            break
        slug = entree.get('id')
        if wanted and slug not in wanted:
            continue
        if slug in wanted or besoin(entree):
            avant = json.dumps(entree, ensure_ascii=False, sort_keys=True)
            try:
                sources = enrichis(entree, deadline)
            except Exception as e:
                print(f"[{slug}] recherche élargie en échec ({type(e).__name__}) — fiche inchangée.")
                continue
            traitees += 1
            if json.dumps(entree, ensure_ascii=False, sort_keys=True) != avant:
                remplies += 1
                print(f"[{slug}] complétée depuis : {', '.join(sources) or 'sources muettes'}", flush=True)
            else:
                print(f"[{slug}] aucune source n'a rien ajouté (fiche déjà complète ou sources silencieuses).", flush=True)
    # Les séries auto-ajoutées vivent aussi dans auto-series.json : le
    # builder y reprend notes et champs d'inventaire — on synchronise les
    # deux fichiers, sinon la génération finale réimporterait l'ancien état.
    try:
        _par_id = {e.get('id'): e for e in cat if isinstance(e, dict) and e.get('id')}
        _chemin_auto = os.path.join(DATA, 'auto-series.json')
        with open(_chemin_auto, encoding='utf-8') as f:
            _auto = json.load(f)
        _CHAMPS = ('note', 'dispo_classe', 'dispo_label', 'dispo_total',
                   'dispo_nb_manquants', 'diffuses_tv', 'diffuses_le', 'tvmaze_id')
        _maj = 0
        for _a in _auto if isinstance(_auto, list) else []:
            _src = _par_id.get(_a.get('slug'))
            if not _src:
                continue
            _chg = False
            for _ch in _CHAMPS:
                if _ch == 'note' and 'note' not in _src:
                    if 'note' in _a:
                        del _a['note']
                        _chg = True
                elif _src.get(_ch) is not None and _a.get(_ch) != _src.get(_ch):
                    _a[_ch] = _src[_ch]
                    _chg = True
            _maj += 1 if _chg else 0
        if _maj:
            with open(_chemin_auto, 'w', encoding='utf-8') as f:
                json.dump(_auto, f, ensure_ascii=False, indent=1)
            print(f"auto-series.json : {_maj} fiche(s) synchronisée(s) (notes + inventaire).", flush=True)
    except Exception:
        pass
    with open(CAT, 'w', encoding='utf-8') as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)
    print(f"Recherche élargie terminée : {traitees} fiches examinées, {remplies} complétées "
          f"(TVmaze, Wikipédia FR/EN/TR, diffuseurs, YouTube officiel).")


if __name__ == '__main__':
    main()
