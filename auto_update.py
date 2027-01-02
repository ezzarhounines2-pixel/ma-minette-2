#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mises à jour automatiques du site Ma Minette.

À chaque passage :
1. Pour chaque série en cours suivie (Karakuyu + séries ajoutées automatiquement) :
   détecte les épisodes diffusés (TVMaze), retrouve les vidéos officielles YouTube
   manquantes (intégrabilité vérifiée par oEmbed) et complète les données.
   Règle utilisateur (27/12/2026) : on met TOUT sur le site. Un épisode diffusé
   absent des données, ou présent seulement en lien externe non intégrable,
   reste signalé comme manquant/incomplet sur la page de la série, et sa
   recherche est relancée à chaque passage, indéfiniment, jusqu'à la version
   intégrable. Aucun épisode n'est abandonné.
2. Si quelque chose a changé : régénère le site et le redéploie (ship.page ; en mode CI, commit GitHub -> Cloudflare Pages).
3. À chaque passage (≈ toutes les 6 h) : veille quasi continue et découverte de
   nouvelles séries turques (discover_series.py, 4 évaluations max par passage,
   nouveautés annoncées suivies dans donnees/veille.json).

Lancement unique :  python3 auto_update.py
En boucle (toutes les 6 h) : processus « Ma Minette — Mises à jour auto » lancé par l'assistant.
"""
import json, os, re, shutil, subprocess, sys, time, unicodedata, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'donnees')
LOG = os.path.join(BASE, 'auto_update.log')
DEPLOY_LOG = os.path.join(BASE, 'deployments.jsonl')
STAMP = os.path.join(DATA, 'last-discovery.txt')
CI_MODE = os.environ.get('MA_MINETTE_CI') == '1'  # mode GitHub Actions : pas de ship.page
# Budget de temps pour les recherches d'épisodes par passage (correctif 28/12) :
# un passage ne doit JAMAIS durer des heures sans publier. Passé ce délai, on
# arrête les recherches, on publie ce qui a été trouvé, et la suite est cherchée
# au prochain passage (les épisodes vraiment absents d'abord ; les liens
# externes re-tentés au plus une fois par jour chacun).
SEARCH_BUDGET_SECONDS = 420  # 7 min : plafond dur du job GitHub = 15 min (ubuntu-slim)
SEARCH_DEADLINE = None  # limite (time.time()) fixée par main() à chaque passage

def _budget_depasse():
    """True si le budget de recherche du passage est épuisé."""
    return SEARCH_DEADLINE is not None and time.time() > SEARCH_DEADLINE

# Budget GLOBAL du passage (correctif du 28/12 soir, après diagnostic) : le
# budget de 600 s ci-dessus ne couvrait que les recherches d'épisodes. Les
# étapes suivantes — résumés TR (2 appels, timeout 900 s chacun), sonde
# sous-titres (lot de 40, 45 s chacun), génération de sous-titres maison,
# découverte de séries (timeout 1700 s), veille et fil d'actualité — pouvaient
# ensemble dépasser le temps imparti du job AVANT la publication : le run
# mourait sans jamais committer le site régénéré (site en ligne figé).
# Ici : une seule deadline globale pour TOUT le passage ; chaque étape
# optionnelle vérifie le temps restant, plafonne ses sous-processus, et lève
# le pied proprement pour laisser la publication passer à temps.
PASS_BUDGET_SECONDS = 480  # 8 min max pour les enrichissements : le job ubuntu-slim est tué à 15 min chrono (runs #187/#188 annulés avant publication) — il doit rester ~5 min pour régénérer le site et committer.
PASS_DEADLINE = None  # limite (time.time()) fixée par main() à chaque passage

def _pass_depasse():
    """True si le budget global du passage est épuisé."""
    return PASS_DEADLINE is not None and time.time() > PASS_DEADLINE

def _reste_pass():
    """Secondes restantes du budget global (0 si aucun budget armé)."""
    if PASS_DEADLINE is None:
        return 0
    return max(0, int(PASS_DEADLINE - time.time()))

def now_paris():
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo('Europe/Paris'))
    except Exception:
        return datetime.now()

def log(msg):
    line = f"[{now_paris().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')

def norm(s):
    s = unicodedata.normalize('NFD', s or '')
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn')
    return s.replace('ı', 'i').lower().strip()

def ensure_env():
    env = dict(os.environ)
    if os.path.isdir('/tmp/ytdlp_pkg'):
        env['PYTHONPATH'] = '/tmp/ytdlp_pkg'
    test = subprocess.run([sys.executable, '-m', 'yt_dlp', '--version'],
                          capture_output=True, text=True, env=env, timeout=60)
    if test.returncode != 0:
        log("yt-dlp absent : installation dans /tmp/ytdlp_pkg…")
        subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet',
                        '--target', '/tmp/ytdlp_pkg', 'yt-dlp'],
                       capture_output=True, text=True, timeout=600)
    return env

def oembed_code(vid, env_unused=None):
    u = ('https://www.youtube.com/oembed?url='
         + urllib.parse.quote('https://www.youtube.com/watch?v=' + vid, safe='')
         + '&format=json')
    req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status
    except Exception as e:
        return getattr(e, 'code', 'ERR')

def ytsearch(q, env, n=6):
    r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--flat-playlist', '--no-warnings',
                        '-j', f'ytsearch{n}:{q}'],
                       capture_output=True, text=True, timeout=300, env=env)
    out = []
    for line in r.stdout.splitlines():
        if line.strip().startswith('{'):
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get('id'):
                out.append(d)
    return out

def _parse_stamp(stamp):
    try:
        return datetime.fromisoformat(str(stamp).replace('Z', '+00:00'))
    except Exception:
        return None

def episode_schedule(show_id):
    """[(numéro global, datetime de diffusion UTC ou None, date de diffusion)] pour une série TVMaze.

    Numéro global = celui suivi sur Ma Minette (les titres « N. Bölüm ») :
    mono-saison, c'est le numéro TVMaze tel quel ; si TVMaze renumérote chaque
    saison à partir de 1, on décale des épisodes des saisons précédentes ; si au
    contraire la numérotation TVMaze est déjà globale (elle continue d'une saison
    à l'autre), on la garde telle quelle. Les spéciaux (saison 0) sont ignorés."""
    url = f'https://api.tvmaze.com/shows/{show_id}/episodes'
    req = urllib.request.Request(url, headers={'User-Agent': 'MaMinetteAutoUpdate/1.0'})
    with urllib.request.urlopen(req, timeout=60) as r:
        eps = json.load(r)
    par_saison = {}
    lignes = []
    for e in eps or []:
        try:
            _saison_raw = e.get('season')
            saison = 1 if _saison_raw is None else int(_saison_raw)
            numero = int(e.get('number'))
        except Exception:
            continue
        if saison <= 0:
            continue
        par_saison.setdefault(saison, []).append(numero)
        lignes.append((saison, numero, e))
    decalages = {}
    cumul = 0
    premiere = True
    for saison in sorted(par_saison):
        numeros = par_saison[saison]
        if premiere:
            decalages[saison] = 0
            cumul = max(numeros) if numeros else 0
            premiere = False
        elif min(numeros) == 1:
            decalages[saison] = cumul
            cumul += max(numeros) if numeros else 0
        else:
            decalages[saison] = 0
            cumul = max(cumul, max(numeros) if numeros else 0)
    out = []
    for saison, numero, e in lignes:
        out.append((numero + decalages[saison], _parse_stamp(e.get('airstamp')),
                    e.get('airdate') or ''))
    return out

def aired_numbers(today_iso, show_id, now_utc=None):
    """Épisodes diffusés à l'instant présent : on tient compte de la date ET de l'heure
    de diffusion de chaque épisode (airstamp TVMaze, avec 30 min de marge pour les
    publications en avance) ; repli sur la date seule si l'heure est inconnue."""
    if now_utc is None:
        now_utc = datetime.now(timezone.utc)
    out = set()
    for num, stamp, airdate in episode_schedule(show_id):
        if stamp is not None:
            if stamp <= now_utc + timedelta(minutes=30):
                out.add(num)
        elif airdate and airdate <= today_iso:
            out.add(num)
    return sorted(out)

def episode_queries(title, n, channel=None):
    """Requêtes YouTube pour l'épisode n, de la plus précise (chaîne officielle)
    à la plus large. La recherche s'élargit une requête à la fois."""
    title = (title or '').strip()
    channel = (channel or '').strip()
    out = []
    def add(q):
        q = ' '.join(str(q).split())
        if q and q not in out:
            out.append(q)
    if channel:
        add(f'{channel} {title} {n}. Bölüm')
        add(f'{title} {n}. Bölüm {channel}')
        add(f'{channel} {title} {n} Bölüm')
    add(f'{title} {n}. Bölüm')
    add(f'{title} {n} Bölüm')
    add(f'{title} Bölüm {n}')
    add(f'{title} bolum {n}')
    add(f'{title} episode {n}')
    if channel:
        add(f'{title} {channel} {n}')
    add(f'{title} {n}')
    return out

def _candidate_rank(d, title, n):
    """Classe un résultat YouTube pour l'épisode n de la série title.
    Retourne (pénalité de correspondance, pénalité de durée, -durée, résultat),
    ou None si le résultat ne concerne manifestement pas cet épisode.
    Tri croissant : correspondance au numéro d'abord, puis durée proche d'un
    épisode complet turc (70 à 180 min), puis la plus longue durée."""
    ct = norm(d.get('title') or '')
    tt = norm(title or '')
    # Mot entier seulement : « cukur » ne doit pas valider « cukurova »
    # (Bir Zamanlar Çukurova pris pour Çukur, run #188 du 29/12).
    if not tt or not re.search(r'(?<![0-9a-z])' + re.escape(tt) + r'(?![0-9a-z])', ct):
        return None
    if re.search(r'\[[a-z0-9\-]*\.[a-z]{2,3}\]', ct):
        return None  # domaine spam entre crochets, ex. « Çukur [119.ci] bölüm full izle »
    n = int(n)
    if re.search(r'(?<!\d)%d\.\s*bolum' % n, ct) or re.search(r'bolum\s*%d(?!\d)' % n, ct):
        off = 0
    elif re.search(r'(?:episode|ep\.?)\s*%d(?!\d)' % n, ct):
        off = 1
    elif re.search(r'(?<![\d.])%d(?!\d)' % n, ct):
        off = 2
    else:
        return None
    if 'fragman' in ct or 'teaser' in ct or 'trailer' in ct:
        off += 3
    try:
        dur = int(d.get('duration') or 0)
    except Exception:
        dur = 0
    if 0 < dur < 300:
        return None
    if 70 * 60 <= dur <= 180 * 60:
        ideal = 0
    elif dur:
        ideal = abs(dur - 135 * 60) // 60
    else:
        ideal = 9999
    return (off, ideal, -dur, d)

def find_episode(n, env, title, channel=None):
    """Cherche l'épisode n complet. Retourne (version intégrable ou None,
    meilleure version officielle mais non intégrable ou None).
    Les requêtes sont élargies une à une jusqu'à trouver une version intégrable ;
    si aucune n'est intégrable, le réessai aura lieu au prochain passage."""
    seen = {}
    external = None
    for q in episode_queries(title, n, channel):
        if _budget_depasse():
            log(f"  budget temps du passage épuisé — recherche de « {title} » épisode {n} interrompue, suite au prochain passage.")
            return (None, external)
        try:
            results = ytsearch(q, env, 10)
        except Exception:
            results = []
        for d in results:
            if d.get('id'):
                seen[d['id']] = d
        ranked = []
        for d in seen.values():
            r = _candidate_rank(d, title, n)
            if r:
                ranked.append(r)
        ranked.sort(key=lambda x: (x[0], x[1], x[2]))
        for off, _ideal, _negdur, d in ranked[:8]:
            code = oembed_code(d['id'])
            if code == 200:
                return ({'id': d['id'], 'titre': d.get('title') or f'{title} {n}. Bölüm',
                         'duree': d.get('duration'), 'oembed': 200}, external)
            if external is None and off == 0:
                external = {'id': d['id'], 'titre': d.get('title') or f'{title} {n}. Bölüm',
                            'duree': d.get('duration'),
                            'oembed': code if isinstance(code, int) else 401}
    return (None, external)

def _load_retry():
    try:
        return json.load(open(os.path.join(DATA, 'retry-state.json'), encoding='utf-8'))
    except Exception:
        return {}

def _save_retry(state):
    try:
        with open(os.path.join(DATA, 'retry-state.json'), 'w', encoding='utf-8') as f:
            json.dump(state, f, ensure_ascii=False, indent=1, sort_keys=True)
    except Exception:
        pass

def track_one(title, show_id, path, today_iso, env, channel=None):
    """Complète les épisodes manquants d'une série suivie. Retourne True si modifié.
    Règle utilisateur (27/12/2026) : on met tout sur le site. Tant qu'un épisode
    diffusé n'est pas lisible dans le lecteur (absent des données, ou seulement
    en lien externe non intégrable), la recherche est relancée à chaque passage,
    indéfiniment, avec des requêtes élargies ; en attendant, le site le signale
    dans la liste des épisodes manquants/hors lecteur de la série. Le nombre de
    tentatives est suivi dans donnees/retry-state.json et n'est jamais plafonné."""
    try:
        known = json.load(open(path, encoding='utf-8'))
    except Exception:
        known = {}
    # Nettoyage des mauvaises vidéos déjà commitées (constaté le 29/12, run #188 :
    # « Çukur 119.ci bölüm full izle » = domaine spam collé au numéro d'épisode).
    # L'entrée est retirée des données puis re-cherchée proprement juste après.
    _nettoye = False
    for _nk in list(known.keys()):
        _entree = known.get(_nk)
        if isinstance(_entree, dict) and re.search(r'(?<![0-9a-z])[0-9]+\.[a-z]{2,3}(?![0-9a-z])', norm(_entree.get('titre') or '')):
            log(f"  « {title} » épisode {_nk} : mauvaise vidéo retirée (« {_entree.get('titre')} ») — nouvelle recherche.")
            del known[_nk]
            _nettoye = True
    known_nums = sorted(int(k) for k in known.keys())
    try:
        aired = aired_numbers(today_iso, show_id, datetime.now(timezone.utc))
    except Exception as e:
        log(f"« {title} » : TVMaze inaccessible ({e}) — nouvel essai au prochain passage.")
        return False
    log(f"« {title} » : diffusés selon TVMaze = {aired} ; déjà sur le site = {known_nums}")
    slug = os.path.basename(path).replace('-episodes.json', '')
    retry = _load_retry()
    # Épisodes à (re)chercher : absents des données, ou présents seulement en
    # lien externe non intégrable (oEmbed ni absent ni 200). Ils restent
    # relancés à chaque passage, sans limite de tentatives.
    def _a_completer(n):
        e = known.get(str(n))
        if e is None:
            return True
        return isinstance(e, dict) and e.get('oembed') not in (None, 200)
    missing = [n for n in aired if _a_completer(n)]
    # Priorité : d'abord les épisodes vraiment absents, ensuite les externes
    # non intégrables à re-tenter (au plus une fois par jour chacun).
    missing.sort(key=lambda n: (0 if known.get(str(n)) is None else 1, n))
    changed = _nettoye
    for n in missing:
        if known.get(str(n)) is not None and (retry.get(f"{slug}-{n}") or {}).get('dernier') == today_iso:
            continue  # externe déjà re-tenté aujourd'hui : nouvel essai demain
        if _budget_depasse():
            log(f"  « {title} » : budget temps du passage atteint — les épisodes suivants seront cherchés au prochain passage.")
            break
        key = f"{slug}-{n}"
        st = retry.get(key, {})
        tentatives = int(st.get('tentatives', 0)) + 1
        retry[key] = {'tentatives': tentatives, 'dernier': today_iso}
        _save_retry(retry)
        deja_present = known.get(str(n))
        log(f"  « {title} » épisode {n} détecté (tentative n°{tentatives}) : "
            f"recherche de la vidéo officielle" + (f" sur {channel}…" if channel else "…"))
        try:
            embed, external = find_episode(n, env, title, channel)
        except Exception as e:
            log(f"  épisode {n} : erreur pendant la recherche ({e}) — on passe au suivant, nouvel essai au prochain passage.")
            continue
        if embed:
            known[str(n)] = embed
            changed = True
            retry.pop(key, None); _save_retry(retry)
            log(f"  épisode {n} ajouté : {embed['titre']} ({embed['id']})")
        elif deja_present is not None:
            # Déjà sur le site en lien externe : l'entrée est conservée (la page
            # continue de le signaler hors lecteur) et la recherche repartira
            # au prochain passage pour tenter la version intégrable.
            log(f"  épisode {n} : toujours seulement en lien externe — "
                f"nouvelle recherche de la version intégrable au prochain passage.")
        elif external:
            # On met tout de suite la version officielle sur le site, même en
            # lien externe, et on continue de chercher la version intégrable.
            known[str(n)] = external
            changed = True
            log(f"  épisode {n} : version officielle trouvée mais non intégrable "
                f"(oEmbed {external.get('oembed')}) — ajout en lien YouTube externe ; "
                f"la recherche de la version intégrable sera retentée au plus une fois par jour.")
        else:
            log(f"  épisode {n} : toujours indisponible — nouvel essai automatique "
                f"au prochain passage, recherches élargies.")
    if changed:
        ordered = {str(n): known[str(n)] for n in sorted(known, key=lambda x: int(x))}
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(ordered, f, ensure_ascii=False, indent=1)
        # Date de mise à jour pour le bandeau « Top 10 nouveautés » du site
        try:
            majp = os.path.join(DATA, 'maj.json')
            maj = json.load(open(majp, encoding='utf-8')) if os.path.exists(majp) else {}
            maj[os.path.basename(path).replace('-episodes.json', '')] = today_iso
            with open(majp, 'w', encoding='utf-8') as f:
                json.dump(maj, f, ensure_ascii=False, indent=1)
        except Exception:
            pass
    return changed

def deploy():
    if CI_MODE:
        log("Mode CI : déploiement ship.page sauté — le commit GitHub déclenchera Cloudflare Pages.")
        return {'url': None, 'slug': None, 'expires_at': None}
    import tempfile, zipfile
    site_dir = os.path.join(BASE, 'site')
    names = [n for n in ('index.html', 'manifest.webmanifest', 'sw.js', 'icon-192.png', 'icon-512.png', 'icon-180.png')
             if os.path.exists(os.path.join(site_dir, n))]
    d = None
    if len(names) > 1:
        zip_path = os.path.join(tempfile.gettempdir(), 'ma-minette-bundle.zip')
        try:
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as z:
                for n in names:
                    z.write(os.path.join(site_dir, n), arcname=n)
                _sub_dir = os.path.join(site_dir, 'sous-titres')
                if os.path.isdir(_sub_dir):
                    for _f in sorted(os.listdir(_sub_dir)):
                        if _f.endswith('.json'):
                            z.write(os.path.join(_sub_dir, _f), arcname='sous-titres/' + _f)
            r = subprocess.run(['curl', '-s', '-m', '180', '-X', 'POST', 'https://ship.page/deploy',
                                '-H', 'Content-Type: application/zip', '--data-binary', f'@{zip_path}'],
                               capture_output=True, text=True, timeout=240)
            d = json.loads(r.stdout)
            if not d.get('url'):
                raise ValueError('réponse sans url : ' + r.stdout[:200])
        except Exception as e:
            log(f"Déploiement bundle (zip) refusé ({e}) — repli sur la page unique.")
            d = None
    if d is None:
        site = os.path.join(site_dir, 'index.html')
        r = subprocess.run(['curl', '-s', '-m', '180', '-X', 'POST', 'https://ship.page/deploy',
                            '-H', 'Content-Type: text/html', '--data-binary', f'@{site}'],
                           capture_output=True, text=True, timeout=240)
        try:
            d = json.loads(r.stdout)
        except Exception:
            log(f"Échec du déploiement ship.page : {r.stdout[:200]} {r.stderr[:200]}")
            return None
    try:
        with open(os.path.join(DATA, 'last-deploy.json'), 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
    except Exception:
        pass
    rec = {'date': now_paris().strftime('%Y-%m-%d %H:%M %Z'),
           'url': d.get('url'), 'slug': d.get('slug'),
           'expires_at': d.get('expires_at'), 'plan': d.get('plan')}
    with open(DEPLOY_LOG, 'a', encoding='utf-8') as f:
        f.write(json.dumps(rec, ensure_ascii=False) + '\n')
    return rec

def disk_guard():
    """Priorité espace disque, tant qu'aucune migration vers une solution plus large
    n'a eu lieu : à chaque passage, mesure l'espace libre (principal et temporaire),
    purge les caches régénérables s'ils gonflent, et signale dans le journal.
    Retourne False si l'espace principal tombe sous 1 Go (les tâches lourdes —
    découverte de séries — sont alors suspendues le temps de libérer de la place
    ou de migrer)."""
    ok = True
    for path, label in [(BASE, 'principal'), ('/tmp', 'temporaire')]:
        try:
            u = shutil.disk_usage(path)
            log(f"Espace disque ({label}) : {u.free / 1e9:.2f} Go libres sur {u.total / 1e9:.1f} Go")
            if path == BASE and u.free < 1_000_000_000:
                ok = False
        except Exception as e:
            log(f"Espace disque ({label}) : contrôle impossible ({e})")
    cache = os.path.expanduser('~/.cache')
    try:
        total = sum(os.path.getsize(os.path.join(r, f))
                    for r, _d, fs in os.walk(cache) for f in fs)
        if total > 500_000_000:
            for sub in ('pip', 'tmp'):
                shutil.rmtree(os.path.join(cache, sub), ignore_errors=True)
            log(f"Cache régénérable purgé ({total / 1e9:.2f} Go) — priorité espace disque.")
    except Exception:
        pass
    if not ok:
        log("⚠️ Espace disque principal < 1 Go libre : découverte de nouvelles séries "
            "suspendue jusqu'à libération d'espace ou migration vers une solution plus large.")
    return ok

def maybe_run_discovery():
    due = True
    try:
        t = datetime.fromisoformat(open(STAMP, encoding='utf-8').read().strip())
        due = (now_paris() - t).total_seconds() > 5 * 3600  # veille à chaque passage de 6 h
    except Exception:
        due = True
    if not due:
        return
    if _pass_depasse():
        log("Budget global du passage atteint : découverte sautée ce passage (elle ne doit jamais retarder la publication).")
        return
    log("Passage de découverte de nouvelles séries turques…")
    try:
        r = subprocess.run([sys.executable, os.path.join(BASE, 'discover_series.py')],
                           capture_output=True, text=True, timeout=max(30, min(240, _reste_pass())), cwd=BASE)
        for line in (r.stdout + r.stderr).splitlines()[-6:]:
            log("  [découverte] " + line)
    except Exception as e:
        log(f"Découverte interrompue ({e}) — nouvel essai au prochain passage.")
    try:
        with open(STAMP, 'w', encoding='utf-8') as f:
            f.write(now_paris().isoformat())
    except Exception:
        pass

def _web_scanner(env):
    """Scanner web (web_scanner.py) : lit les sources de titres (TVMaze, DiziLuma,
    Elisa, AHS, actualités), enregistre les séries jamais vues dans
    donnees/nouvelles-series-web.json, enquête (TVMaze + chaîne YouTube
    officielle) sur quelques candidates par passage et ajoute automatiquement
    celles qui sont prêtes. Borné en temps : ne retarde jamais la publication.
    Retourne le nombre de séries ajoutées au site ce passage."""
    path = os.path.join(BASE, 'web_scanner.py')
    if not os.path.exists(path):
        return 0
    reste = _reste_pass()
    if PASS_DEADLINE is not None and reste < 150:
        log("Scanner web sauté ce passage (budget global presque épuisé).")
        return 0
    budget = min(270, reste - 60) if PASS_DEADLINE is not None else 270
    if budget < 45:
        return 0
    ajoutes = 0
    try:
        r = subprocess.run([sys.executable, path, '--write-auto',
                            '--max-investigations', '6',
                            '--budget-seconds', str(int(budget))],
                           capture_output=True, text=True, timeout=int(budget) + 45,
                           cwd=BASE, env=env)
        for ligne in (r.stdout + r.stderr).splitlines():
            if ligne.startswith('SCANNER_'):
                log("  [scanner-web] " + ligne)
                if ligne.startswith('SCANNER_AUTO_AJOUTE'):
                    ajoutes += 1
    except Exception as e:
        log(f"Scanner web interrompu ({e}) — nouvel essai au prochain passage.")
    return ajoutes


def _tvmaze_resout(titre, deadline):
    """Identifiant TVMaze d'une série par nom exact (pays TR si précisé).
    None si introuvable ou délai dépassé — jamais d'exception propagée."""
    if time.time() > deadline:
        return None
    try:
        req = urllib.request.Request(
            'https://api.tvmaze.com/search/shows?q=' + urllib.parse.quote(titre),
            headers={'User-Agent': 'Mozilla/5.0'})
        res = json.load(urllib.request.urlopen(req, timeout=12))
    except Exception:
        return None
    cle = _nom_normalise(titre)
    for item in res or []:
        sh = (item or {}).get('show') or {}
        if _nom_normalise(sh.get('name')) != cle:
            continue
        pays = (((sh.get('network') or {}).get('country') or {}).get('code')
                or (((sh.get('webChannel') or {}).get('country') or {}).get('code')))
        if pays and pays != 'TR':
            continue
        if sh.get('id'):
            return sh.get('id')
    return None


def _tracked_list(env=None, deadline=None):
    """Séries suivies pour les nouveaux épisodes (track_one) :
    Karakuyu (historique), séries auto-ajoutées (Elisa/scanner), ET toutes
    les séries du catalogue de base en cours ou incomplètes (30/12 :
    auparavant, seuls Karakuyu et les ajouts auto étaient suivis — les
    séries du catalogue de base ne recevaient jamais leurs nouveaux
    épisodes). Pour le catalogue de base, l'identifiant TVMaze est résolu
    par nom exact (borné : 5 résolutions/passage, deadline) puis persisté
    (v3-catalogue.json + donnees/tracked-map.json) ; la chaîne YouTube
    officielle est résolue via _elisa_find_channel seulement si absente.
    Les films (type='film') ne sont jamais suivis épisode par épisode."""
    tracked = [('Karakuyu', '96366', os.path.join(DATA, 'karakuyu-episodes.json'), 'Kanal D')]
    vus = {'karakuyu'}
    try:
        auto = json.load(open(os.path.join(DATA, 'auto-series.json'), encoding='utf-8'))
        for a in auto:
            try:
                if a.get('tvmaze_id') and a.get('file') and a.get('type') != 'film':
                    tracked.append((a['titre'], str(a['tvmaze_id']),
                                    os.path.join(DATA, a['file']), a.get('chaine')))
                    vus.add(a.get('slug') or os.path.basename(a['file']).replace('-episodes.json', ''))
            except Exception:
                continue
    except Exception:
        pass
    # --- Catalogue de base : suivi des séries en cours ou incomplètes
    try:
        cat = json.load(open(os.path.join(DATA, 'v3-catalogue.json'), encoding='utf-8'))
        if not isinstance(cat, list):
            cat = []
    except Exception:
        cat = []
    try:
        tmap = json.load(open(os.path.join(DATA, 'tracked-map.json'), encoding='utf-8'))
        if not isinstance(tmap, dict):
            tmap = {}
    except Exception:
        tmap = {}
    try:
        cmap = json.load(open(os.path.join(DATA, 'channel-map.json'), encoding='utf-8'))
        if not isinstance(cmap, dict):
            cmap = {}
    except Exception:
        cmap = {}
    resoudre = env is not None and deadline is not None
    modif_cat = modif_maps = False
    resolutions = 0
    for s in cat:
        if not isinstance(s, dict):
            continue
        slug = s.get('id')
        if not slug or slug in vus or s.get('type') == 'film':
            continue
        statut = norm(s.get('statut') or '')
        if statut not in ('en cours', '') and len(s.get('episodes') or []) >= 5:
            continue  # terminée et complète : aucun nouvel épisode attendu
        titre = s.get('titre') or s.get('titre_fr') or slug
        sid = s.get('tvmaze_id') or (tmap.get(slug) or {}).get('tvmaze_id')
        chaine = s.get('chaine') or ''
        if not sid and resoudre and resolutions < 5 and time.time() < deadline:
            sid = _tvmaze_resout(titre, deadline)
            resolutions += 1
            if sid:
                s['tvmaze_id'] = sid
                tmap[slug] = {'tvmaze_id': sid}
                modif_cat = modif_maps = True
                log(f"  [suivi] « {titre} » lié à TVMaze #{sid} — suivi des nouveaux épisodes activé.")
        if not sid:
            continue
        if (not chaine or norm(chaine).startswith('a annoncer')) and slug not in cmap \
                and resoudre and time.time() < deadline:
            try:
                _cid, _cname = _elisa_find_channel(titre, env, deadline)
            except Exception:
                _cid, _cname = None, ''
            if _cid:
                cmap[slug] = [_cid, _cname]
                modif_maps = True
                if _cname:
                    chaine = _cname
                log(f"  [suivi] « {titre} » : chaîne officielle reliée ({chaine}).")
        vus.add(slug)
        tracked.append((titre, str(sid), os.path.join(DATA, slug + '-episodes.json'), chaine or None))
    if modif_maps:
        try:
            with open(os.path.join(DATA, 'tracked-map.json'), 'w', encoding='utf-8') as f:
                json.dump(tmap, f, ensure_ascii=False, indent=1)
            with open(os.path.join(DATA, 'channel-map.json'), 'w', encoding='utf-8') as f:
                json.dump(cmap, f, ensure_ascii=False, indent=1)
        except Exception:
            pass
    if modif_cat:
        try:
            with open(os.path.join(DATA, 'v3-catalogue.json'), 'w', encoding='utf-8') as f:
                json.dump(cat, f, ensure_ascii=False, indent=1)
        except Exception:
            pass
    return tracked

def _load_site_nums(tracked):
    nums = {}
    for _t, _sid, path, _ch in tracked:
        slug = os.path.basename(path).replace('-episodes.json', '')
        try:
            known = json.load(open(path, encoding='utf-8'))
            nums[slug] = {int(k) for k in known}
        except Exception:
            nums[slug] = set()
    return nums

def compute_sleep_seconds(tracked, now_utc=None):
    """Délai avant le prochain contrôle, piloté par les dates de diffusion des épisodes :
    - jour de diffusion d'un épisode suivi (date d'Istanbul) : contrôle toutes les 30 min,
      pour que l'épisode apparaisse le jour même dès sa publication ;
    - prochaine diffusion dans moins de 6 h : contrôle juste avant l'heure de diffusion ;
    - sinon : rythme normal de 6 h.
    Retourne (secondes, raison affichée au journal)."""
    try:
        from zoneinfo import ZoneInfo
        istanbul = ZoneInfo('Europe/Istanbul')
    except Exception:
        istanbul = timezone.utc
    now = now_utc or datetime.now(timezone.utc)
    today_ist = now.astimezone(istanbul).date()
    site = _load_site_nums(tracked)
    hot_eps = []
    next_future = None
    for title, sid, path, _ch in tracked:
        slug = os.path.basename(path).replace('-episodes.json', '')
        try:
            schedule = episode_schedule(sid)
        except Exception:
            continue
        for num, stamp, airdate in schedule:
            if stamp is not None:
                d_ist = stamp.astimezone(istanbul).date()
                if d_ist == today_ist:
                    hot_eps.append(f"{title} ép.{num} ({stamp.astimezone(istanbul).strftime('%H:%M')})")
                if stamp > now and (next_future is None or stamp < next_future[0]):
                    next_future = (stamp, title, num)
            elif airdate == today_ist.isoformat() and num not in site.get(slug, set()):
                hot_eps.append(f"{title} ép.{num}")
    if hot_eps:
        exemples = ', '.join(hot_eps[:3])
        return 1800, f"jour de diffusion ({exemples}) : contrôles toutes les 30 min jusqu'à publication"
    if next_future:
        secs = (next_future[0] - now).total_seconds()
        if secs < 21600:
            quand = next_future[0].astimezone(istanbul).strftime('%d/%m %H:%M')
            delai = max(600, int(secs - 900)) if secs > 1500 else 600
            return delai, f"prochain épisode : {next_future[1]} ép.{next_future[2]} le {quand} (fuseau d'Istanbul)"
    return 21600, "rythme normal (6 h), prochain épisode plus tard"

_BLOCS_DONNEES = ('SERIES', 'INTRO_AUDIO', 'UPCOMING', 'INTRO_JOUR', 'MESSAGE_PERSO')


def _texte_modele():
    """Texte du modèle complet du site (affiches + page Séries), à protéger.

    Le générateur build_site.py ne produit que la base du site : les affiches
    embarquées, la page Séries en grille et les badges d'épisodes manquants
    n'existent que dans le modèle déposé dans le dépôt (site/index.html).
    On le photographie AVANT chaque régénération, puis on y recolle les
    données fraîches du générateur (voir applique_modele)."""
    for rel in (os.path.join('site', 'index.html'), 'modele.html', 'index.html'):
        try:
            t = open(os.path.join(BASE, rel), encoding='utf-8').read()
        except Exception:
            continue
        if 'function afficheOf' in t and 'mm-sgrid' in t:
            return t
    return None


def _ligne_bloc(txt, nom):
    trouves = re.findall(r'^const ' + nom + r' = .*;$', txt, re.M)
    return trouves[0] if len(trouves) == 1 else None



# ---------- Elisa's Addictions (site de la propriétaire) : enrichissement FR ----------
_ELISA_URL = 'https://www.elisasaddictions.fr'
_ELISA_SKIP = {'', 'aide', 'dizis', 'dramas', 'films'}
_ELISA_ASIAN = {'forest', 'kluencheewit', 'lehlubsalubrarng', 'likitruk', 'missinkiss', 'secretgarden', 'therisingsun', 'mygirl'}
_ELISA_MAP = None


def _elisa_norm(x):
    x = unicodedata.normalize('NFKD', (x or '').lower())
    x = ''.join(c for c in x if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]', '', x)


def _elisa_fetch(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode('utf-8', 'replace')


def _elisa_texte(page):
    import html as _h
    t = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', page, flags=re.S | re.I)
    t = re.sub(r'<[^>]+>', ' ', t)
    return re.sub(r'\s+', ' ', _h.unescape(t)).strip()


def _elisa_parse(slug, url):
    import html as _h
    page = _elisa_fetch(url)
    txt = _elisa_texte(page)

    def champ(debut, fin):
        m = re.search(re.escape(debut) + r'\s*:\s*(.+?)\s*' + re.escape(fin), txt)
        return m.group(1).strip() if m else ''

    og = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', page) or re.search(r'content="([^"]+)"[^>]+property="og:image"', page)
    cover = _h.unescape(og.group(1)) if og else ''
    m_note = re.search(r'(\d+)[,.](\d+)\s*/\s*5', txt)
    m_nb = re.search(r"Nombre d'épisodes\s*:\s*(\d+)", txt)
    m_res = re.search(r'Résumé\s*:\s*(.+?)(?:LES ÉPISODES|Cette série est traduite)', txt)
    casting = []
    m_debut = re.search(r'Avec(?:&nbsp;|&#160;|\s)*:', page)
    segment = ''
    if m_debut:
        m_fin = re.search(r'R(?:&eacute;|&#233;|é)sum', page[m_debut.start():], flags=re.I)
        fin = m_debut.start() + m_fin.start() if m_fin else min(len(page), m_debut.start() + 30000)
        segment = page[m_debut.start():fin]
    for m in re.finditer(r'<li[^>]*>(.*?)</li>', segment, flags=re.S | re.I):
        item = _elisa_texte(m.group(1))
        sep = ' - ' if ' - ' in item else (' : ' if ' : ' in item else None)
        if sep and 3 < len(item) < 120:
            a, r = item.split(sep, 1)
            a, r = a.strip(), r.strip()
            if '(' in a or '(' in r or a.isupper() or 'DIZIS' in item or 'DRAMA' in item:
                continue
            if a and r and not any(c.get('acteur') == a for c in casting):
                casting.append({'acteur': a, 'personnage': r})
    return {
        'slug': slug, 'url': url,
        'titre': champ('Titre', 'Titre Anglais'),
        'titre_en': champ('Titre Anglais', 'Titre Français'),
        'titre_fr': champ('Titre Français', 'Origine'),
        'nb_episodes_annonces': int(m_nb.group(1)) if m_nb else None,
        'casting': casting,
        'resume': m_res.group(1).strip() if m_res else '',
        'note_sur_5': float(m_note.group(1) + '.' + m_note.group(2)) if m_note else None,
        'cover': cover,
    }


def _elisa_collecte():
    """Récupère les pages séries d'elisasaddictions.fr -> donnees/elisa-series.json."""
    global _ELISA_MAP
    debut = time.time()
    try:
        xml = _elisa_fetch(_ELISA_URL + '/pages-sitemap.xml')
    except Exception as e:
        log('[elisa] sitemap illisible : %s' % e)
        return False
    slugs = []
    for loc in re.findall(r'<loc>([^<]+)</loc>', xml):
        path = urllib.parse.urlparse(loc).path.strip('/')
        if not path or '/' in path:
            continue
        slug = urllib.parse.unquote(path)
        if slug in _ELISA_SKIP or slug in _ELISA_ASIAN:
            continue
        slugs.append(slug)
    resultats = []
    for slug in slugs:
        if time.time() - debut > 200 or _budget_depasse():
            break
        url = _ELISA_URL + '/' + urllib.parse.quote(slug, safe='')
        try:
            infos = _elisa_parse(slug, url)
            if infos['titre'] or infos['resume']:
                resultats.append(infos)
        except Exception:
            pass
        time.sleep(0.2)
    if not resultats:
        return False
    chemin = os.path.join(BASE, 'donnees', 'elisa-series.json')
    try:
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        with open(chemin, 'w', encoding='utf-8') as f:
            json.dump(resultats, f, ensure_ascii=False, indent=1)
    except Exception as e:
        log('[elisa] écriture impossible : %s' % e)
        return False
    _ELISA_MAP = None
    log('[elisa] %d séries récupérées depuis elisasaddictions.fr' % len(resultats))
    return True


def _elisa_map():
    global _ELISA_MAP
    if _ELISA_MAP is not None:
        return _ELISA_MAP
    _ELISA_MAP = {}
    try:
        with open(os.path.join(BASE, 'donnees', 'elisa-series.json'), encoding='utf-8') as f:
            data = json.load(f)
        for e in data:
            if isinstance(e, dict):
                for cle in (_elisa_norm(e.get('titre')), _elisa_norm(e.get('slug'))):
                    if cle and cle not in _ELISA_MAP:
                        _ELISA_MAP[cle] = e
    except Exception:
        pass
    return _ELISA_MAP


def _elisa_enrichit(s):
    """Enrichit une série avec les données Elisa : synopsis FR (si générique), casting, titres."""
    try:
        e = _elisa_map().get(_elisa_norm(s.get('titre'))) or _elisa_map().get(_elisa_norm(s.get('id')))
    except Exception:
        return
    if not e:
        return
    tfr = re.split(r'\s+Titre Alternatif\s*:|\s+Autres titres', e.get('titre_fr') or '')[0].strip()
    if tfr and len(tfr) <= 120:
        s['titre_fr'] = tfr
    if e.get('titre_en'):
        s['titre_en'] = e['titre_en']
    if e.get('note_sur_5') is not None:
        s['elisa_note'] = e['note_sur_5']
    if e.get('url'):
        s['elisa_url'] = e['url']
    cur = s.get('synopsis') or ''
    generique = cur.startswith('Nouvelle série turque ajoutée automatiquement') or len(cur) < 80
    res = (e.get('resume') or '').strip()
    if generique and res:
        if len(res) > 1500:
            res = res[:1500]
            coupe = res.rfind('. ')
            if coupe > 800:
                res = res[:coupe + 1]
        s['synopsis'] = res
    casting = e.get('casting') or []
    if len(casting) >= 3 and (generique or not (s.get('casting') or '') or '(' not in (s.get('casting') or '')):
        s['casting'] = ', '.join('%s (%s)' % (c.get('acteur', ''), c.get('personnage', '')) for c in casting[:12])


def _elisa_nouvelles(neuf):
    """Écrit donnees/elisa-nouvelles.json : séries Elisa absentes de Ma Minette."""
    try:
        presentes = set()
        for s in neuf:
            if isinstance(s, dict):
                presentes.add(_elisa_norm(s.get('titre')))
                presentes.add(_elisa_norm(s.get('id')))
        vues = set()
        nouv = []
        for e in _elisa_map().values():
            cle = _elisa_norm(e.get('titre'))
            if not cle or cle in presentes or cle in vues:
                continue
            vues.add(cle)
            nouv.append({'slug': e.get('slug'), 'titre': e.get('titre'), 'titre_fr': e.get('titre_fr'),
                         'nb_episodes_annonces': e.get('nb_episodes_annonces'), 'url': e.get('url')})
        chemin = os.path.join(BASE, 'donnees', 'elisa-nouvelles.json')
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        with open(chemin, 'w', encoding='utf-8') as f:
            json.dump(nouv, f, ensure_ascii=False, indent=1)
    except Exception:
        pass



# ---------- Elisa : ajout direct des séries absentes (vidéos officielles) ----------
# Demande de la propriétaire (30/12) : les séries présentes sur son site
# elisasaddictions.fr mais absentes de Ma Minette doivent être ajoutées
# directement, avec leurs épisodes officiels YouTube dans le lecteur.
# Mécanisme (le même que la découverte automatique) : validation TVMaze
# (nom exact, chaîne turque) -> chaîne YouTube officielle -> cartographie
# des épisodes complets (intégrabilité oEmbed) (episode file + entree dans
# donnees/auto-series.json, comme discover_series.py) -> la série est ensuite
# suivie par track_one a chaque passage (les manquants sont recherches sans
# relache). Plafonds par passage : quelques ajouts, tranche de temps bornee,
# rotation des candidates (les echecs passent en fin de file).
_ELISA_GENRES_FR = {'Drama': 'Drame', 'Romance': 'Romance', 'Comedy': 'Comédie',
                    'Thriller': 'Thriller', 'Crime': 'Policier', 'Action': 'Action',
                    'Horror': 'Horreur', 'Fantasy': 'Fantaisie',
                    'Science-Fiction': 'Science-fiction', 'Mystery': 'Mystère',
                    'Adventure': 'Aventure', 'Family': 'Familial',
                    'History': 'Historique', 'War': 'Guerre'}
_ELISA_HUES = [('#7f1d1d', '#b45309'), ('#881337', '#be185d'), ('#1e3a5f', '#0369a1'),
               ('#065f46', '#059669'), ('#4c1d95', '#9d174d'), ('#111827', '#374151'),
               ('#7c2d12', '#c2410c'), ('#164e63', '#0e7490')]
_ELISA_EXCL_KW = ('Fragman', 'Özet', 'Tanıtım', 'Trailer', 'Tüm Bölümler', 'Saatte',
                  'Filmi', 'Maraton', 'Komple', 'Sahnesi', 'Sahne', 'Özel Bölüm')
_ELISA_NETWORKS = {'kanal d', 'star tv', 'show tv', 'atv', 'now', 'trt 1', 'kanal 7', 'tv8'}
_ELISA_STATE_FILE = os.path.join(DATA, 'elisa-ajouts-state.json')


def _mm_slug(titre, fallback=''):
    s = re.sub(r'[^a-z0-9]+', '-', norm(titre or '')).strip('-')
    return s[:48] or fallback


def _elisa_present():
    present = set()
    try:
        txt = _texte_modele() or ''
        for m in re.findall(r'"titre"\s*:\s*"([^"]+)"', txt):
            present.add(_elisa_norm(m))
        for m in re.findall(r'"id"\s*:\s*"([^"]+)"', txt):
            present.add(_elisa_norm(m))
    except Exception:
        pass
    try:
        auto = json.load(open(os.path.join(DATA, 'auto-series.json'), encoding='utf-8'))
        if isinstance(auto, list):
            for a in auto:
                if isinstance(a, dict):
                    present.add(_elisa_norm(a.get('titre')))
                    present.add(_elisa_norm(a.get('slug')))
    except Exception:
        pass
    present.discard('')
    return present


def _elisa_candidates():
    present = _elisa_present()
    seen, out = set(), []
    for e in _elisa_map().values():
        if not isinstance(e, dict):
            continue
        cle = _elisa_norm(e.get('titre')) or _elisa_norm(e.get('slug'))
        if not cle or cle in seen:
            continue
        seen.add(cle)
        if _elisa_norm(e.get('titre')) in present or _elisa_norm(e.get('slug')) in present:
            continue
        out.append(e)
    return out


def _elisa_load_state():
    try:
        st = json.load(open(_ELISA_STATE_FILE, encoding='utf-8'))
        return st if isinstance(st, dict) else {}
    except Exception:
        return {}


def _elisa_save_state(st):
    try:
        os.makedirs(DATA, exist_ok=True)
        with open(_ELISA_STATE_FILE, 'w', encoding='utf-8') as f:
            json.dump(st, f, ensure_ascii=False, indent=1, sort_keys=True)
    except Exception:
        pass


def _tvmaze_show_exact(title, slug):
    try:
        req = urllib.request.Request('https://api.tvmaze.com/search/shows?q='
                                     + urllib.parse.quote(title),
                                     headers={'User-Agent': 'MaMinetteAutoUpdate/1.0'})
        with urllib.request.urlopen(req, timeout=20) as r:
            res = json.load(r)
    except Exception:
        return None
    cibles = {_elisa_norm(title), _elisa_norm(slug or '')}
    cibles.discard('')
    for item in res or []:
        sh = (item or {}).get('show') or {}
        if _elisa_norm(sh.get('name')) not in cibles:
            continue
        pays = (((sh.get('network') or {}).get('country') or {}).get('code')
                or (((sh.get('webChannel') or {}).get('country') or {}).get('code')))
        if pays and pays != 'TR':
            continue
        return sh
    return None


def _yt_epnum(t):
    for pat in (r'(\d+)\s*\.\s*Bölüm', r'(\d+)\s*-\s*Bölüm', r'Bölüm\s*(\d+)', r'Episode\s+(\d+)'):
        m = re.search(pat, t or '', re.I)
        if m:
            return int(m.group(1))
    return None


def _elisa_find_channel(title, env, deadline):
    fallback = None
    for q in (f'{title} 1. Bölüm', f'{title} Bölüm 1', f'{title} dizisi'):
        if time.time() > deadline:
            break
        scored = []
        try:
            results = ytsearch(q, env, n=6)
        except Exception:
            results = []
        for d in results:
            t = d.get('title') or ''
            dur = d.get('duration') or 0
            if dur < 2400 or dur > 14400 or _yt_epnum(t) is None:
                continue
            if any(k.lower() in t.lower() for k in _ELISA_EXCL_KW):
                continue
            ch = d.get('channel') or ''
            score = 0
            if norm(title) and norm(title) in norm(ch):
                score += 3
            elif any(w in norm(ch) for w in norm(title).split() if len(w) > 3):
                score += 2
            if norm(ch) in _ELISA_NETWORKS:
                score += 1
            scored.append((-score, d))
        scored.sort(key=lambda x: x[0])
        for negscore, d in scored:
            if d.get('channel_id') and oembed_code(d['id']) == 200:
                return d['channel_id'], d.get('channel') or ''
            if fallback is None and d.get('channel_id') and -negscore >= 2:
                fallback = (d['channel_id'], d.get('channel') or '')
    return fallback if fallback else (None, '')


def _elisa_enum_channel(cid, env, deadline):
    reste = max(20, int(deadline - time.time()))
    try:
        r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--flat-playlist', '--no-warnings',
                            '-j', '--playlist-items', '1:3000',
                            f'https://www.youtube.com/channel/{cid}/videos'],
                           capture_output=True, text=True, timeout=min(240, reste), env=env)
    except Exception:
        return []
    items = []
    for line in (r.stdout or '').splitlines():
        if line.strip().startswith('{'):
            try:
                d = json.loads(line)
            except Exception:
                continue
            if d.get('id'):
                items.append(d)
    return items


def _elisa_cartography(cid, env, max_ep, deadline):
    cand = {}
    for d in _elisa_enum_channel(cid, env, deadline):
        t = d.get('title') or ''
        if any(k.lower() in t.lower() for k in _ELISA_EXCL_KW):
            continue
        dur = d.get('duration') or 0
        if dur < 2400 or dur > 14400:
            continue
        n = _yt_epnum(t)
        if n and 1 <= n <= max_ep:
            cand.setdefault(n, []).append(d)
    chosen, emb = {}, 0
    for n in sorted(cand.keys()):
        if time.time() > deadline:
            break
        lst = sorted(cand[n], key=lambda d: (('4K' in (d.get('title') or '')
                                               or 'ULTRA' in (d.get('title') or '')),
                                              d.get('duration') or 0), reverse=True)
        seen, uniq = set(), []
        for d in lst:
            if d['id'] not in seen:
                seen.add(d['id'])
                uniq.append(d)
        pick, code = None, None
        for d in uniq[:5]:
            if time.time() > deadline:
                break
            code = oembed_code(d['id'])
            if code == 200:
                pick = d
                break
        if pick:
            chosen[str(n)] = {'id': pick['id'], 'titre': pick.get('title') or '',
                              'duree': pick.get('duration'), 'oembed': 200}
            emb += 1
        elif uniq:
            d0 = uniq[0]
            chosen[str(n)] = {'id': d0['id'], 'titre': d0.get('title') or '',
                              'duree': d0.get('duration'), 'oembed': code}
    return chosen, sorted(int(k) for k in chosen.keys()), emb


def _elisa_ajoute_series(env, max_ajouts=4, max_eval=8, budget_s=240):
    """Ajoute directement les séries Elisa absentes de Ma Minette : pour
    chacune, validation TVMaze, chaîne YouTube officielle, cartographie des
    épisodes complets -> donnes/<slug>-episodes.json + entree auto-series.json
    (meme format que discover_series.py). Retourne le nombre de séries ajoutées."""
    debut = time.time()
    deadline = debut + budget_s
    if PASS_DEADLINE is not None:
        deadline = min(deadline, PASS_DEADLINE - 120)
    if time.time() >= deadline:
        return 0
    if not _elisa_map():
        try:
            if deadline - time.time() > 170:
                _elisa_collecte()
        except Exception:
            pass
    cands = _elisa_candidates()
    if not cands:
        return 0
    st = _elisa_load_state()
    cands.sort(key=lambda e: (st.get(e.get('slug') or '', {}) or {}).get('quand', ''))
    auto_path = os.path.join(DATA, 'auto-series.json')
    try:
        auto = json.load(open(auto_path, encoding='utf-8'))
        if not isinstance(auto, list):
            auto = []
    except Exception:
        auto = []
    auto_ids = {str(a.get('tvmaze_id')) for a in auto if isinstance(a, dict)}
    auto_slugs = {a.get('slug') for a in auto if isinstance(a, dict)}
    today_iso = now_paris().date().isoformat()
    stamp = now_paris().isoformat()[:19]
    added = evaluated = 0

    def marque(slug, resultat):
        if slug:
            st[slug] = {'resultat': resultat, 'quand': stamp}
            _elisa_save_state(st)

    for e in cands:
        if added >= max_ajouts or evaluated >= max_eval or time.time() >= deadline:
            break
        slug_e = e.get('slug') or ''
        title = (e.get('titre') or '').strip() or (slug_e or '').replace('-', ' ').strip()
        if not title:
            continue
        evaluated += 1
        show = _tvmaze_show_exact(title, slug_e)
        if not show or not show.get('id'):
            marque(slug_e, 'sans_tvmaze')
            log(f"[elisa-ajouts] « {title} » : pas de fiche TVMaze exacte — candidate réévaluée plus tard.")
            continue
        sid = str(show['id'])
        if sid in auto_ids:
            marque(slug_e, 'deja_presente')
            continue
        try:
            aired = aired_numbers(today_iso, sid)
        except Exception:
            aired = []
        max_ep = max(aired) if aired else (e.get('nb_episodes_annonces') or 0)
        try:
            max_ep = int(max_ep)
        except Exception:
            max_ep = 0
        if not max_ep:
            marque(slug_e, 'sans_episodes_diffuses')
            continue
        canon = show.get('name') or title
        cid, chname = _elisa_find_channel(canon, env, deadline)
        if not cid:
            marque(slug_e, 'sans_chaine_officielle')
            log(f"[elisa-ajouts] « {canon} » : aucune chaîne officielle YouTube trouvée pour l'instant.")
            continue
        chosen, mapped, emb = _elisa_cartography(cid, env, max_ep, deadline)
        if not mapped:
            marque(slug_e, 'sans_episodes_officiels')
            log(f"[elisa-ajouts] « {canon} » : chaîne {chname} trouvée mais aucun épisode complet cartographié.")
            continue
        slug = _mm_slug(canon, f"serie-{sid}")
        if slug in auto_slugs:
            marque(slug_e, 'deja_presente')
            continue
        ordered = {str(n): chosen[str(n)] for n in sorted(chosen, key=lambda x: int(x))}
        os.makedirs(DATA, exist_ok=True)
        with open(os.path.join(DATA, f'{slug}-episodes.json'), 'w', encoding='utf-8') as f:
            json.dump(ordered, f, ensure_ascii=False, indent=1)
        manquants = [n for n in aired if chosen.get(str(n), {}).get('oembed') != 200] if aired else []
        complet = not manquants
        casting_e = []
        for c in (e.get('casting') or [])[:3]:
            if isinstance(c, dict) and c.get('acteur'):
                casting_e.append('%s (%s)' % (c.get('acteur'), c.get('personnage', '')) if c.get('personnage') else c.get('acteur'))
        if not casting_e:
            try:
                req = urllib.request.Request(f'https://api.tvmaze.com/shows/{sid}/cast',
                                             headers={'User-Agent': 'MaMinetteAutoUpdate/1.0'})
                with urllib.request.urlopen(req, timeout=20) as r:
                    cast = json.load(r)
                casting_e = [((c.get('person') or {}).get('name') or '') for c in (cast or [])[:3]]
                casting_e = [c for c in casting_e if c]
            except Exception:
                pass
        res = (e.get('resume') or '').strip()
        if len(res) > 800:
            res = res[:800]
            coupe = res.rfind('. ')
            if coupe > 300:
                res = res[:coupe + 1]
        if not res:
            import html as _h
            res = re.sub(r'\s+', ' ', _h.unescape(re.sub(r'<[^>]+>', ' ', show.get('summary') or ''))).strip()[:400]
        genres_fr = [_ELISA_GENRES_FR.get(g, g) for g in (show.get('genres') or [])][:3] or ['Drame']
        prem = (show.get('premiered') or '')[:4]
        endy = (show.get('ended') or '')[:4]
        annees = f'{prem}–{endy}' if (prem and endy) else (f'{prem}–' if prem else '')
        statut = 'Terminée' if show.get('status') == 'Ended' else 'En cours'
        hue = _ELISA_HUES[len(auto) % len(_ELISA_HUES)]
        if manquants:
            note = (f"⚠️ Série incomplète pour le moment : {emb} épisode(s) sur {len(aired)} diffusés sont "
                    f"disponibles dans le lecteur intégré ; épisode(s) manquant(s) : {', '.join(map(str, manquants))}. "
                    "Les épisodes officiels manquants seront ajoutés au fur et à mesure.")
        else:
            note = 'Ajoutée automatiquement : les nouveaux épisodes officiels sont intégrés au fur et à mesure.'
        entry = {
            'slug': slug, 'titre': canon, 'annees': annees,
            'chaine': ((show.get('network') or {}).get('name')
                       or (show.get('webChannel') or {}).get('name') or ''),
            'genre': genres_fr,
            'casting': ', '.join(casting_e) or 'Casting en cours de référencement',
            'synopsis': res, 'statut': statut, 'hue': list(hue),
            'file': f'{slug}-episodes.json', 'badge': 'Nouveau',
            'affiche': ((show.get('image') or {}).get('original')
                        or (show.get('image') or {}).get('medium') or ''),
            'affiche_focale': '50% 25%', 'note': note,
            'complet': complet, 'nouvelle': bool(aired and len(aired) <= 4),
            'episodes_manquants': manquants, 'diffuses': len(aired),
            'tvmaze_id': sid, 'added': today_iso, 'maj': today_iso,
            'elisa_slug': slug_e, 'elisa_url': e.get('url') or '',
            'titre_fr': e.get('titre_fr') or '', 'titre_en': e.get('titre_en') or '',
        }
        auto.append(entry)
        auto_ids.add(sid)
        auto_slugs.add(slug)
        with open(auto_path, 'w', encoding='utf-8') as f:
            json.dump(auto, f, ensure_ascii=False, indent=1)
        marque(slug_e, 'ajoutee')
        added += 1
        log(f"[elisa-ajouts] « {canon} » AJOUTÉE au site : {len(mapped)} épisode(s) officiel(s) cartographié(s), "
            f"{emb} dans le lecteur intégré (chaîne : {chname}).")
    return added



def _fusionne_series(frais_json, ancien_json):
    """Données fraîches du générateur + clés ajoutées à la main dans le modèle
    (_tv_diffuses, _manquants_tv, dispo_nb_manquants, dispo_total, annulee)
    préservées série par série et épisode par épisode quand elles manquent."""
    try:
        neuf = json.loads(frais_json)
        vieux = json.loads(ancien_json)
    except Exception:
        return frais_json
    by_id = {s.get('id'): s for s in vieux if isinstance(s, dict)}
    for s in neuf:
        if not isinstance(s, dict):
            continue
        o = by_id.get(s.get('id'))
        if not o:
            continue
        for k, v in o.items():
            if k not in s:
                s[k] = v
        anciens_eps = {e.get('n'): e for e in o.get('episodes', []) if isinstance(e, dict)}
        for e in s.get('episodes', []):
            if isinstance(e, dict) and e.get('n') in anciens_eps:
                for k, v in anciens_eps[e['n']].items():
                    if k not in e:
                        e[k] = v

        # Sécurité anti-troncature : les épisodes présents seulement dans
        # le modèle sont réinjectés — une régénération fraîche incomplète
        # ne doit jamais faire disparaître des épisodes du site.
        presents = {e.get('n') for e in (s.get('episodes') or []) if isinstance(e, dict)}
        rajoutes = [e for n, e in anciens_eps.items() if n not in presents]
        if rajoutes:
            s['episodes'] = sorted(list(s.get('episodes') or []) + rajoutes,
                                    key=lambda e: e.get('n') or 0)
        # Cohérence de l'étiquette de disponibilité avec les épisodes réels
        eps_reels = [e for e in (s.get('episodes') or []) if isinstance(e, dict)]
        if eps_reels:
            ns = {e.get('n') for e in eps_reels if isinstance(e.get('n'), int)}
            absents = [n for n in range(1, max(ns) + 1) if n not in ns] if ns else []
            externes = sorted(e.get('n') for e in eps_reels if e.get('mode') != 'embed')
            diffusion = 'En cours de réalisation' if s.get('statut') == 'En cours' else 'Terminée'
            if absents or externes:
                det = []
                if externes:
                    det.append('épisode(s) ' + ', '.join(str(x) for x in externes) + ' sur YouTube')
                if absents:
                    det.append('épisode(s) ' + ', '.join(str(x) for x in absents) + ' absent(s)')
                s['dispo_label'] = f"{diffusion} · Incomplète ({'; '.join(det)})"
                s['dispo_classe'] = 'incomplet'
            elif s.get('statut') == 'En cours':
                s['dispo_label'] = f"{diffusion} · Complète pour le moment"
                s['dispo_classe'] = 'encours'
            else:
                s['dispo_label'] = f"{diffusion} · Complète"
                s['dispo_classe'] = 'complet'
            s['dispo_total'] = len(eps_reels)
            s['dispo_nb_manquants'] = len(absents)

        # Correctifs données : durées aberrantes (« 79:04 » lu comme 79 h, ex. Çukur ép. 2)
        # ramenées à un ordre plausible, et note « lecteur intégré » périmée
        # (recopiée de l'ancien modèle) recalculée depuis les modes réels des épisodes.
        for e in eps_reels:
            d = e.get('duree')
            if isinstance(d, (int, float)) and d > 20000:
                while d > 20000:
                    d = d // 60
                e['duree'] = int(d)
        _note = s.get('note')
        if isinstance(_note, str) and 'lecteur intégré' in _note:
            _total = len(eps_reels)
            _embed = sum(1 for e in eps_reels if e.get('mode') == 'embed')
            _ext = sorted(e.get('n') for e in eps_reels if isinstance(e.get('n'), int) and e.get('mode') != 'embed')
            _motif = re.compile(r"⚠️ Série incomplète pour le moment : \d+ épisode\(s\) sur \d+ diffusés sont disponibles dans le lecteur intégré ; épisode\(s\) manquant\(s\) : [\d,\s]+(?:…)?\. Les (?:nouveaux épisodes officiels|épisodes officiels manquants) seront ajoutés au fur et à mesure\.\s*")
            if not _ext:
                _note2 = _motif.sub('', _note).strip()
                if _note2:
                    s['note'] = _note2
                elif 'note' in s:
                    del s['note']
            elif _motif.search(_note):
                _rempl = ("⚠️ Série incomplète pour le moment : " + str(_embed) + " épisode(s) sur " + str(_total)
                          + " diffusés sont disponibles dans le lecteur intégré ; épisode(s) manquant(s) : "
                          + ', '.join(map(str, _ext))
                          + ". Les nouveaux épisodes officiels seront ajoutés au fur et à mesure. ")
                s['note'] = _motif.sub(_rempl, _note)
        _elisa_enrichit(s)

    ids_neuf = {s.get('id') for s in neuf if isinstance(s, dict)}
    for o in vieux:
        if isinstance(o, dict) and o.get('id') and o.get('id') not in ids_neuf:
            neuf.append(o)
    _elisa_nouvelles(neuf)
    return json.dumps(neuf, ensure_ascii=False).replace('</', '<\\/')


def applique_modele(modele_txt):
    """Recoud les données fraîches (sortie de build_site.py) dans le modèle complet.

    modele_txt : texte photographié avant régénération (voir _texte_modele).
    Retourne True si le site a été réécrit avec le modèle + données fraîches.
    Sans modèle détecté, ne touche à rien (le site reste tel que régénéré)."""
    if not modele_txt:
        log("Modèle complet introuvable — le site régénéré est laissé tel quel.")
        return False
    site = os.path.join(BASE, 'site', 'index.html')
    try:
        frais = open(site, encoding='utf-8').read()
    except Exception:
        return False
    sortie = modele_txt
    faits = []
    for nom in _BLOCS_DONNEES:
        lg = _ligne_bloc(sortie, nom)
        lf = _ligne_bloc(frais, nom)
        if not lg or not lf:
            continue
        if nom == 'SERIES':
            prefixe = lg.split(' = ', 1)[0] + ' = '
            neuf = prefixe + _fusionne_series(lf.split(' = ', 1)[1][:-1],
                                              lg.split(' = ', 1)[1][:-1]) + ';'
        else:
            neuf = lf
        if neuf != lg:
            sortie = sortie.replace(lg, neuf, 1)
            faits.append(nom)
    if sortie != modele_txt:
        with open(site, 'w', encoding='utf-8') as f:
            f.write(sortie)
        log("Modèle complet restauré avec les données fraîches (" + ", ".join(faits) + ").")
        return True
    return False


def _affiches_auto():
    """Affiches des séries ajoutées automatiquement : slug -> URL (champ 'affiche')."""
    urls = {}
    try:
        auto = json.load(open(os.path.join(DATA, 'auto-series.json'), encoding='utf-8'))
    except Exception:
        return urls
    for a in auto:
        slug, url = a.get('slug'), a.get('affiche')
        if slug and url and url.startswith('http'):
            urls[slug] = url
    return urls


def inject_affiches():
    """Injecte les affiches dans site/index.html régénéré.

    Conserve le bloc AFFICHES existant (affiches embarquées des séries actuelles,
    avec leurs focales pour les visages) et y ajoute les affiches des séries
    automatiques qui n'y figurent pas encore. Ajoute une focale par défaut
    ("50% 25%") aux séries qui n'en ont pas. Sans effet (retour False) si le
    modèle du site n'a pas de fonction afficheOf — le site reste inchangé.
    Retourne True si le fichier a été modifié."""
    site = os.path.join(BASE, 'site', 'index.html')
    try:
        txt = open(site, encoding='utf-8').read()
    except Exception:
        return False
    if 'function afficheOf' not in txt:
        log("Affiches auto : modèle sans afficheOf — injection sautée (rien de cassé).")
        return False
    changed = False
    # --- AFFICHES : bloc existant préservé, ajouts automatiques insérés ---
    m = re.search(r'var AFFICHES = \{.*?\};', txt, re.S)
    anciennes = set(re.findall(r'"([^"]+)":', m.group(0))) if m else set()
    ajout_urls = {k: v for k, v in _affiches_auto().items() if k not in anciennes}
    toutes_cles = anciennes | set(ajout_urls)
    if m and ajout_urls:
        bloc = m.group(0)
        ins = ','.join(json.dumps(k) + ':' + json.dumps(v, ensure_ascii=False)
                       for k, v in sorted(ajout_urls.items()))
        if '={};' in bloc:
            nouveau = bloc.replace('={}', '={' + ins + '}')
        else:
            nouveau = bloc.replace('{', '{' + ins + ',', 1)
        txt = txt[:m.start()] + nouveau + txt[m.end():]
        changed = True
    elif not m and ajout_urls:
        ins = ','.join(json.dumps(k) + ':' + json.dumps(v, ensure_ascii=False)
                       for k, v in sorted(ajout_urls.items()))
        bloc = 'var AFFICHES = {' + ins + '};\n'
        i = txt.index('function afficheOf')
        txt = txt[:i] + bloc + txt[i:]
        toutes_cles = set(ajout_urls)
        changed = True
    # --- AFFICHES_FOCALE : une focale visage par défaut pour chaque série sans ---
    mf = re.search(r'var AFFICHES_FOCALE = \{.*?\};', txt, re.S)
    if mf:
        fcles = set(re.findall(r'"([^"]+)":', mf.group(0)))
        manquantes = sorted(toutes_cles - fcles)
        if manquantes:
            bloc = mf.group(0)
            ins = ','.join(json.dumps(k) + ':"50% 25%"' for k in manquantes)
            if '={};' in bloc:
                nouveau = bloc.replace('={}', '={' + ins + '}')
            else:
                nouveau = bloc.replace('{', '{' + ins + ',', 1)
            txt = txt[:mf.start()] + nouveau + txt[mf.end():]
            changed = True
    elif toutes_cles:
        ins = ','.join(json.dumps(k) + ':"50% 25%"' for k in sorted(toutes_cles))
        bloc = 'var AFFICHES_FOCALE = {' + ins + '};\n'
        i = txt.index('function afficheOf')
        txt = txt[:i] + bloc + txt[i:]
        changed = True
    if changed:
        with open(site, 'w', encoding='utf-8') as f:
            f.write(txt)
    return changed


# ---------------------------------------------------------------------------
# Sous-titres : sonde progressive des pistes YouTube de chaque épisode.
# Règle utilisateur (28/12/2026) : chercher les sous-titres de TOUS les
# épisodes, par tous les moyens raisonnables. À chaque passage, un lot
# d'épisodes encore non sondés est interrogé via yt-dlp (pistes manuelles
# et automatiques de YouTube) : français d'abord, albanais en secours.
# Les résultats vont dans langues-episodes.json (lu par build_site.py) ;
# le positif est aussi recopié dans le modèle du site, donc jamais perdu.
# ---------------------------------------------------------------------------
LANGUES_FILE = os.path.join(BASE, 'donnees', 'langues-episodes.json')
LANGUES_SEED = os.path.join(BASE, 'langues-episodes.json')  # amorce éventuelle à la racine
PROBE_MAX = int(os.environ.get('MA_MINETTE_PROBE_MAX', '20') or '20')


def _maj_grille_series():
    """Reconstruit la grille statique de la page Séries (#mmSeriesGrid) depuis
    les données fraîches SERIES.

    Pourquoi : le modèle complet contient une grille figée (28 affiches
    manuelles au départ) que applique_modele() préserve telle quelle — les
    séries ajoutées automatiquement (auto-series, puis Elisa) étaient donc
    dans les données du site mais INVISIBLES sur la page Séries (capture
    propriétaire : « 28 séries turques » alors que SERIES en compte 40).
    Ici, on régénère les cartes depuis SERIES (titre, nb d'épisodes) avec
    les affiches déjà injectées dans AFFICHES (data URIs du modèle pour les
    anciennes, URLs pour les auto), l'ancien statut d'affichage conservé
    pour les séries déjà présentes, et les compteurs de filtres recalculés.
    Retourne True si le fichier a été modifié."""
    import html as _h
    site = os.path.join(BASE, 'site', 'index.html')
    try:
        txt = open(site, encoding='utf-8').read()
    except Exception:
        return False
    if 'id="mmSeriesGrid"' not in txt or 'const SERIES' not in txt:
        return False
    i = txt.find('const SERIES = ')
    if i < 0:
        return False
    try:
        arr, _fin = json.JSONDecoder().raw_decode(txt[txt.index('[', i):])
    except Exception:
        return False
    if not isinstance(arr, list) or not arr:
        return False

    def _bloc_var(nom):
        m = re.search(r'var ' + nom + r'\s*=\s*', txt)
        if not m:
            return {}
        try:
            obj, _e = json.JSONDecoder().raw_decode(txt[txt.index('{', m.end()):])
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}

    affiches = _bloc_var('AFFICHES')
    focales = _bloc_var('AFFICHES_FOCALE')
    old_src, old_dispo = {}, {}
    for m in re.finditer(r'<a class="mm-sg-card" data-mmdispo="([^"]+)" href="#/serie/([^"]+)"(.*?)</a>', txt, re.S):
        dispo, sid, inner = m.group(1), m.group(2), m.group(3)
        old_dispo[sid] = dispo
        im = re.search(r'<img data-aff="[^"]+" src="([^"]+)"', inner)
        if im:
            old_src[sid] = im.group(1)

    def _dispo(s, sid):
        if sid in old_dispo:
            return old_dispo[sid]
        try:
            manq = int(s.get('dispo_nb_manquants') or 0)
        except Exception:
            manq = 0
        em = s.get('episodes_manquants')
        if manq > 0 or (isinstance(em, list) and em):
            return 'incomplet'
        return 'complet' if s.get('statut') == 'Terminée' else 'encours'

    cartes = []
    comptes = {'complet': 0, 'encours': 0, 'incomplet': 0}
    for s in arr:
        if not isinstance(s, dict):
            continue
        sid = (s.get('id') or s.get('slug') or '').strip()
        if not sid:
            continue
        titre = (s.get('titre') or sid).strip()
        nb = len(s.get('episodes') or [])
        dispo = _dispo(s, sid)
        comptes[dispo] = comptes.get(dispo, 0) + 1
        src = old_src.get(sid) or affiches.get(sid) or ''
        if not isinstance(src, str):
            src = ''
        if not src and isinstance(s.get('affiche'), str) and s['affiche'].startswith(('http', 'data:')):
            src = s['affiche']
        style = ''
        if isinstance(focales.get(sid), str) and focales[sid]:
            style = f' style="object-position:{_h.escape(focales[sid], quote=True)}"'
        cartes.append((_elisa_norm(titre),
                       f'<a class="mm-sg-card" data-mmdispo="{dispo}" href="#/serie/{_h.escape(sid, quote=True)}">'
                       f'<span class="mm-sg-poster"><img data-aff="{_h.escape(sid, quote=True)}" '
                       f'src="{_h.escape(src, quote=True)}"{style} alt="" decoding="async" onerror="this.remove()"></span>'
                       f'<span class="mm-sg-t">{_h.escape(titre)}</span>'
                       f'<span class="mm-sg-m">{nb} épisode{"s" if nb != 1 else ""}</span></a>'))
    if not cartes:
        return False
    cartes.sort(key=lambda x: x[0])
    total = len(cartes)
    inner = ('<div class="mm-sg-head"><h2>Séries</h2></div>'
             f'<p class="mm-sg-sub">{total} séries — touche une affiche pour ouvrir la fiche</p>'
             '<div id="mmSeriesFilters" role="group" aria-label="Filtrer les séries">'
             f'<button type="button" class="mm-sf-chip is-on" data-mmfilter="all">Toutes ({total})</button>'
             f'<button type="button" class="mm-sf-chip" data-mmfilter="complet">Complètes ({comptes["complet"]})</button>'
             f'<button type="button" class="mm-sf-chip" data-mmfilter="encours">En production ({comptes["encours"]})</button>'
             f'<button type="button" class="mm-sf-chip" data-mmfilter="incomplet">Incomplètes ({comptes["incomplet"]})</button>'
             '</div><div class="mm-sgrid">' + ''.join(c for _k, c in cartes) + '</div>')
    racine = '<div id="mmSeriesGrid">'
    debut = txt.find(racine)
    if debut < 0:
        return False
    debut_contenu = debut + len(racine)
    sgrid = txt.find('<div class="mm-sgrid">', debut_contenu)
    if sgrid < 0:
        return False
    fin_sgrid = txt.find('</div></div>', sgrid)
    if fin_sgrid < 0:
        return False
    nouveau = txt[:debut_contenu] + inner + txt[fin_sgrid + len('</div>'):]
    if nouveau == txt:
        return False
    with open(site, 'w', encoding='utf-8') as f:
        f.write(nouveau)
    log(f"Page Séries régénérée : {total} affiches (complètes {comptes['complet']}, "
        f"en production {comptes['encours']}, incomplètes {comptes['incomplet']}).")
    return True


def _detecte_langues(info):
    """Pistes FR/SQ d'une vidéo d'après le JSON yt-dlp (manuelles + auto)."""
    subs = info.get('subtitles') or {}
    auto = info.get('automatic_captions') or {}

    def present(d, *codes):
        return any(k in codes or any(k.startswith(c + '-') for c in codes) for k in d)

    manuel_fr = present(subs, 'fr')
    auto_fr = present(auto, 'fr')
    manuel_sq = present(subs, 'sq', 'aln')
    auto_sq = present(auto, 'sq', 'aln')
    return {
        'fr': manuel_fr or auto_fr,
        'fr_kind': 'cc' if manuel_fr else ('auto' if auto_fr else ''),
        'fr_label': ('Sous-titres français disponibles' if manuel_fr else
                     'Sous-titres français automatiques disponibles' if auto_fr else ''),
        'fr_note': '',
        'sq': manuel_sq or auto_sq,
        'sq_kind': 'cc' if manuel_sq else ('auto' if auto_sq else ''),
        'sq_label': ('Sous-titres albanais disponibles' if manuel_sq else
                     'Sous-titres albanais automatiques disponibles' if auto_sq else ''),
        'sq_note': '',
    }


def _sonde_episode(vid, env):
    """Interroge YouTube (yt-dlp JSON) pour un épisode ; None si échec."""
    try:
        r = subprocess.run([sys.executable, '-m', 'yt_dlp', '-j', '--no-warnings',
                            '--skip-download', '--no-playlist',
                            'https://www.youtube.com/watch?v=' + str(vid)],
                           capture_output=True, text=True, timeout=45, env=env)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    lignes = [ln for ln in r.stdout.splitlines() if ln.strip().startswith('{')]
    if not lignes:
        return None
    try:
        return _detecte_langues(json.loads(lignes[-1]))
    except Exception:
        return None


def _diag_charge():
    """Diagnostic des sous-titres (donnees/langues-episodes.json).

    Fusionne au passage l'amorce éventuelle déposée à la racine
    (langues-episodes.json racine) dans le fichier réel de donnees/,
    pour qu'un dépôt à la racine ne soit jamais perdu.
    """
    os.makedirs(os.path.dirname(LANGUES_FILE), exist_ok=True)
    diag = {}
    try:
        d = json.load(open(LANGUES_FILE, encoding='utf-8'))
        if isinstance(d, dict):
            diag = d
    except Exception:
        pass
    try:
        amorce = json.load(open(LANGUES_SEED, encoding='utf-8'))
    except Exception:
        amorce = {}
    if isinstance(amorce, dict):
        for sid, eps in amorce.items():
            if not isinstance(eps, dict):
                continue
            cible = diag.setdefault(sid, {})
            for n, entree in eps.items():
                if n not in cible:
                    cible[n] = entree
    return diag


def _series_pour_sous_titres():
    """Séries pour la sonde et la génération de sous-titres.

    Ancien modèle : bloc SERIES du modèle complet. v3 : catalogue
    donnees/v3-catalogue.json, sinon tableau SERIES3 du site généré.
    (Sans ce repli, _texte_modele() renvoie None sur la v3 et la sonde
    comme la génération retournent 0 en silence — panne constatée 27/12.)
    """
    def _complete_auto(series):
        """Complète la liste des séries pour la sonde/ST : épisodes frais
        des fichiers de suivi (futurs épisodes de track_one) et ajouts
        automatiques pas encore fondus au catalogue (films et séries
        Elisa/scanner/découverte du passage en cours)."""
        par_id = {}
        for s in series:
            if isinstance(s, dict) and s.get('id'):
                par_id[s['id']] = s
                _f = os.path.join(BASE, 'donnees', '%s-episodes.json' % s['id'])
                try:
                    _eps = json.load(open(_f, encoding='utf-8'))
                except Exception:
                    _eps = None
                if isinstance(_eps, dict) and _eps:
                    _liste = []
                    for _k in sorted(_eps, key=lambda x: int(x) if str(x).isdigit() else 9999):
                        _e = _eps[_k] or {}
                        if _e.get('id'):
                            _liste.append({'n': int(_k) if str(_k).isdigit() else (_e.get('n') or 0),
                                           'id': _e['id']})
                    if _liste:
                        s['episodes'] = _liste
        try:
            _auto = json.load(open(os.path.join(BASE, 'donnees', 'auto-series.json'), encoding='utf-8'))
        except Exception:
            _auto = []
        if isinstance(_auto, list):
            for _a in _auto:
                if not isinstance(_a, dict) or not _a.get('slug') or _a['slug'] in par_id:
                    continue
                _ent = {'id': _a['slug'], 'titre': _a.get('titre') or _a['slug'], 'episodes': []}
                _f = os.path.join(BASE, 'donnees', _a.get('file') or ('%s-episodes.json' % _a['slug']))
                try:
                    _eps = json.load(open(_f, encoding='utf-8'))
                    if isinstance(_eps, dict):
                        for _k in sorted(_eps, key=lambda x: int(x) if str(x).isdigit() else 9999):
                            _e = _eps[_k] or {}
                            if _e.get('id'):
                                _ent['episodes'].append({'n': int(_k) if str(_k).isdigit() else (_e.get('n') or 0),
                                                         'id': _e['id']})
                except Exception:
                    pass
                series.append(_ent)
                par_id[_a['slug']] = _ent
        series = [s for s in series if not (isinstance(s, dict) and s.get('categorie') == 'FR')]
        return series

    txt = _texte_modele()
    if txt:
        lg = _ligne_bloc(txt, 'SERIES')
        if lg:
            try:
                return _complete_auto(json.loads(lg.split(' = ', 1)[1][:-1]))
            except Exception:
                pass
    try:
        cat = json.load(open(os.path.join(BASE, 'donnees', 'v3-catalogue.json'), encoding='utf-8'))
        if isinstance(cat, list) and cat:
            return _complete_auto(cat)
    except Exception:
        pass
    try:
        txt2 = open(os.path.join(BASE, 'site', 'index.html'), encoding='utf-8').read()
    except Exception:
        return []
    i = txt2.find('const SERIES3 = ')
    if i < 0:
        return []
    try:
        arr, _e = json.JSONDecoder().raw_decode(txt2[txt2.index('[', i):])
        return _complete_auto(arr) if isinstance(arr, list) else []
    except Exception:
        return []


def sonde_langues(env, max_n=None):
    """Sonde un lot d'épisodes sans diagnostic de sous-titres encore.

    Retourne le nombre de nouvelles pistes FR/SQ positives détectées.
    Le lot tourne dans la liste des épisodes en attente (rotation selon
    l'heure), pour ne jamais bloquer toujours sur les mêmes épisodes
    si le fichier de diagnostic ne peut pas être conservé d'un passage
    à l'autre.
    """
    if _pass_depasse():
        log("Budget global du passage atteint : sonde sous-titres sautée ce passage.")
        return 0
    if max_n is None:
        max_n = PROBE_MAX
    if max_n <= 0:
        return 0
    series = _series_pour_sous_titres()
    if not series:
        return 0
    existant = _diag_charge()
    a_faire = []
    for sr in series:
        if not isinstance(sr, dict):
            continue
        sid = sr.get('id')
        deja = existant.get(sid) or {}
        for e in sr.get('episodes', []) or []:
            if not isinstance(e, dict) or not e.get('id'):
                continue
            diag = deja.get(str(e.get('n')))
            if diag and diag.get('_vu'):
                continue
            a_faire.append((sid, e.get('n'), e.get('id'), diag))
    if not a_faire:
        log("Sous-titres : tous les épisodes ont déjà été sondés.")
        return 0
    if len(a_faire) > max_n:
        now = now_paris()
        dec = ((now.toordinal() * 48 + now.hour * 2 + now.minute // 30) * max_n) % len(a_faire)
        tournante = a_faire[dec:] + a_faire[:dec]
        a_faire = tournante[:max_n]
    else:
        a_faire = a_faire[:max_n]
    nouvelles = 0
    sondes = 0
    aujourdhui = now_paris().date().isoformat()
    for sid, n, vid, diag in a_faire:
        if _pass_depasse():
            log("Budget global atteint en cours de sonde : arrêt propre, le reste au prochain passage.")
            break
        entree = _sonde_episode(vid, env)
        if entree is None:
            continue
        entree['_vu'] = True
        entree['_sonde'] = aujourdhui
        existant.setdefault(sid, {})[str(n)] = entree
        sondes += 1
        if (entree.get('fr') or entree.get('sq')) and not (diag and (diag.get('fr') or diag.get('sq'))):
            nouvelles += 1
        log("  [sous-titres] %s ép.%s : FR=%s SQ=%s" % (sid, n, bool(entree.get('fr')), bool(entree.get('sq'))))
    if sondes:
        with open(LANGUES_FILE, 'w', encoding='utf-8') as f:
            json.dump(existant, f, ensure_ascii=False, indent=1)
        log("Sonde sous-titres : %d épisode(s) interrogé(s), %d nouvelle(s) piste(s) FR/SQ." % (sondes, nouvelles))
    return nouvelles


# ---------------------------------------------------------------------------
# Sous-titres maison : génération automatique des fichiers FR pour chaque
# épisode (présents ET futurs). À chaque passage, un lot d'épisodes sans
# fichier est traité : la piste française automatique de YouTube est
# téléchargée (yt-dlp) puis convertie au format léger du site
# (site/sous-titres/<serie>-<n>.json = {"cues": [[debut, fin, texte], ...]}),
# que build_site.py relie ensuite à l'épisode (champ subfr). Les nouveaux
# épisodes ajoutés par track_one la veille entrent automatiquement dans
# la file au passage suivant, sans aucune action manuelle. En cas d'échec
# (YouTube refuse, pas de piste FR...), l'épisode reste dans la file et
# sera réessayé aux passages suivants.
# Lot 1 (29/12/2026) : quand la piste FR directe est absente, repli sur
# subtitles_collector.py (même format de fichier) : OpenSubtitles si clé
# présente, piste existante en autre langue (anglais d'abord) traduite en FR,
# piste ASR turque traduite ; Whisper seulement si MA_MINETTE_ALLOW_WHISPER=1.
# Plafonné par MA_MINETTE_COLLECTOR_MAX (240 s/épisode) et la deadline globale.
# ---------------------------------------------------------------------------
GEN_MAX = int(os.environ.get('MA_MINETTE_GEN_MAX', '36') or '36')
_SERIES_ST_PRIORITAIRES = ('zumruduanka', 'ask-laftan-anlamaz', 'ask-mantik-intikam', 'carpisma', 'atesbocegi', 'uyanis-buyuk-selcuklu')
_SOUS_DIR = os.path.join(BASE, 'site', 'sous-titres')
_EMBARQUES_ST = ('karakuyu-1', 'karakuyu-2')  # déjà écrits par build_site.py


def _nettoie_texte_st(txt):
    txt = re.sub(r'<[^>]+>', '', txt or '')
    return ' '.join(txt.split())


def _cues_depuis_json3(data):
    cues = []
    for ev in (data or {}).get('events', []) or []:
        txt = _nettoie_texte_st(''.join(sg.get('utf8', '') for sg in (ev.get('segs') or [])))
        if not txt:
            continue
        debut = (ev.get('tStartMs') or 0) / 1000.0
        fin = debut + (ev.get('dDurationMs') or 0) / 1000.0
        cues.append([round(debut, 2), round(fin, 2), txt])
    return _cues_triees(cues)


def _parse_temps_vtt(vol):
    parties = []
    for morceau in vol.strip().split(':'):
        try:
            parties.append(float(morceau))
        except Exception:
            return None
    if len(parties) == 2:
        return parties[0] * 60 + parties[1]
    if len(parties) == 3:
        return parties[0] * 3600 + parties[1] * 60 + parties[2]
    return None


def _cues_depuis_vtt(txt):
    cues = []
    for bloc in re.split(r'\n\s*\n', txt or ''):
        lignes = bloc.strip().splitlines()
        hor = None
        for i, ligne in enumerate(lignes):
            if '-->' in ligne:
                hor = i
                morceaux = ligne.split('-->')
                debut = _parse_temps_vtt(morceaux[0])
                fin = _parse_temps_vtt(morceaux[1].strip().split()[0]) if len(morceaux) > 1 else None
                texte = _nettoie_texte_st(' '.join(lignes[i + 1:]))
                if debut is not None and fin is not None and texte:
                    cues.append([round(debut, 2), round(fin, 2), texte])
                break
    return _cues_triees(cues)


def _cues_triees(cues):
    cues = [c for c in cues if c[1] > c[0]]
    cues.sort(key=lambda c: (c[0], c[1]))
    sortie = []
    for debut, fin, txt in cues:
        if sortie and debut < sortie[-1][1]:
            debut = sortie[-1][1]
        if fin <= debut:
            fin = debut + 0.5
        sortie.append([round(debut, 2), round(fin, 2), txt])
    return sortie


def _genere_fichier_fr(vid, env, dest):
    """Télécharge la piste FR (auto ou manuelle) et écrit le fichier maison.

    Retourne (etat, nb_cues) : etat = 'ok', 'absent' (pas de piste FR,
    à réessayer plus tard) ou 'echec' (YouTube a refusé la requête).
    """
    import tempfile
    tmp = tempfile.mkdtemp(prefix='mmst_')
    try:
        gabarit = os.path.join(tmp, 'cap.%(ext)s')
        url = 'https://www.youtube.com/watch?v=' + str(vid)
        dernier_rc = 1
        _dl_rep = 120
        if PASS_DEADLINE is not None:
            _dl_rep = max(30, min(120, _reste_pass() - 60))
        for fmt in ('json3', 'vtt'):
            if fmt == 'vtt' and PASS_DEADLINE is not None and _reste_pass() < 180:
                break
            try:
                r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--skip-download',
                                    '--no-warnings', '--no-playlist',
                                    '--write-auto-subs', '--write-subs',
                                    '--sub-format', fmt, '--sub-langs', 'fr',
                                    '-o', gabarit, url],
                                   capture_output=True, text=True, timeout=_dl_rep, env=env)
            except Exception:
                return ('echec', 0)
            dernier_rc = r.returncode
            err = (r.stderr or '')
            if r.returncode != 0 and ('Sign in to confirm' in err or 'not a bot' in err):
                return ('echec', 0)
            trouves = [os.path.join(tmp, f) for f in os.listdir(tmp)
                       if f.startswith('cap.') and f.endswith('.' + fmt)]
            if not trouves:
                continue
            try:
                if fmt == 'json3':
                    cues = _cues_depuis_json3(json.load(open(trouves[0], encoding='utf-8')))
                else:
                    cues = _cues_depuis_vtt(open(trouves[0], encoding='utf-8').read())
            except Exception:
                return ('absent', 0)
            if len(cues) < 5:
                return ('absent', 0)
            # Garde-fou langue réelle (30/12) : une piste libellée FR peut
            # contenir du turc — on ne l'écrit jamais si le texte lu est
            # turc. Les auto-traductions YouTube, elles, sont bien du
            # français (vérifié ici) et deviennent nos fichiers maison.
            try:
                import subtitles_collector as _scv
                if _scv.verdict_langue_cues(cues) == 'turc':
                    return ('absent', 0)
            except Exception:
                pass
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, 'w', encoding='utf-8') as f:
                json.dump({'cues': cues}, f, ensure_ascii=False, separators=(',', ':'))
            dest_pub = dest.replace(os.path.join(BASE, 'site'), os.path.join(BASE, 'public'), 1)
            if os.path.isdir(os.path.join(BASE, 'public', 'sous-titres')) and dest_pub != dest:
                try:
                    os.makedirs(os.path.dirname(dest_pub), exist_ok=True)
                    shutil.copyfile(dest, dest_pub)
                except Exception:
                    pass
            return ('ok', len(cues))
        return ('absent', 0) if dernier_rc == 0 else ('echec', 0)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _genere_via_collecteur(vid, titre, n, env, dest):
    """Lot 1 (29/12/2026) : repli quand la piste FR YouTube directe est absente.

    Appelle subtitles_collector.collecte_episode (piste FR -> collecte web
    OpenSubtitles si clé présente -> piste existante en autre langue traduite
    en FR -> piste ASR turque traduite ; Whisper seulement si
    MA_MINETTE_ALLOW_WHISPER=1). Plafonné en temps et par la deadline globale
    du passage. Retourne (etat, nb_cues, source). Ne lève jamais.
    """
    try:
        import subtitles_collector as _sc
    except Exception as e:
        log("Collecteur de sous-titres indisponible (%s) — repli sauté ce passage." % e)
        return ('indisponible', 0, '')
    try:
        cap = int(os.environ.get('MA_MINETTE_COLLECTOR_MAX', '1800') or '1800')
    except Exception:
        cap = 90
    deadline = time.time() + max(30, cap)
    if PASS_DEADLINE:
        # Ne jamais manger la marge de publication (240 s) : un seul
        # épisode collecté ne doit pas affamer tout le reste du passage.
        deadline = min(deadline, PASS_DEADLINE - 240)
    if time.time() >= deadline:
        return ('delai', 0, '')
    try:
        res = _sc.collecte_episode(str(vid), titre=titre or '', n_episode=n, env=env,
                                   deadline=deadline,
                                   autorise_generateur=os.environ.get('MA_MINETTE_ALLOW_WHISPER') == '1')
    except Exception as e:
        log("Collecteur sous-titres en erreur (%s) — épisode sauté, réessai au prochain passage." % e)
        return ('erreur', 0, '')
    if not isinstance(res, dict) or res.get('etat') != 'ok' or not res.get('cues'):
        return ((res or {}).get('etat') or 'absent', 0, '')
    try:
        _sc.ecris_fichier(res['cues'], res.get('source') or 'collecteur', dest)
    except Exception as e:
        log("Collecteur sous-titres : écriture du fichier impossible (%s)." % e)
        return ('erreur', 0, '')
    return ('ok', len(res['cues']), res.get('source') or 'collecteur')


def genere_sous_titres(env, max_n=None):
    """Génère les fichiers FR maison manquants, par lot, à chaque passage.

    Couvre tous les épisodes du site (intégrés) et, automatiquement, les
    épisodes ajoutés ensuite. Retourne le nombre de fichiers générés.
    """
    if _pass_depasse():
        log("Budget global du passage atteint : génération de sous-titres sautée ce passage.")
        return 0
    if max_n is None:
        max_n = GEN_MAX
    if max_n <= 0:
        return 0
    series = _series_pour_sous_titres()
    if not series:
        return 0
    diag_global = _diag_charge()
    il_y_a_30j = (now_paris().date() - timedelta(days=2)).isoformat()  # réessai à 2 jours
    a_faire = []
    for sr in series:
        if not isinstance(sr, dict):
            continue
        sid = sr.get('id')
        diag_s = diag_global.get(sid) or {}
        for e in sr.get('episodes', []) or []:
            if not isinstance(e, dict) or not e.get('id') or e.get('subfr'):
                continue
            if e.get('mode') == 'external':
                continue  # lecture sur YouTube : le fichier maison n'y sert pas
            cle = '%s-%s' % (sid, e.get('n'))
            if cle in _EMBARQUES_ST:
                continue
            if os.path.exists(os.path.join(_SOUS_DIR, cle + '.json')):
                continue
            diag = diag_s.get(str(e.get('n')))
            if not (diag or {}).get('_audio_echec'):
                continue  # mission audio dédiée : fabrication hors passage principal
            if diag is None:
                priorite = 0       # jamais diagnostiqué (nouvel épisode...)
            elif diag.get('fr'):
                priorite = 1       # piste FR connue, fichier à générer
            elif not diag.get('_sonde') or str(diag.get('_sonde')) < il_y_a_30j:
                priorite = 2       # négatif ancien : réessayer doucement
            else:
                continue
            if sid in _SERIES_ST_PRIORITAIRES:
                priorite = -10
            a_faire.append((priorite, sid, e.get('n'), e.get('id'), diag,
                            sr.get('title') or sr.get('name') or sid))
    if not a_faire:
        log("Sous-titres maison : aucun épisode en secours audio à traiter ce passage (la fabrication audio tourne dans son workflow dédié).")
        return 0
    a_faire.sort(key=lambda x: x[0])
    fichiers = 0
    modifies = False
    aujourdhui = now_paris().date().isoformat()
    # Phase rapide (30/12) : les épisodes dont la sonde connaît déjà une
    # piste FR — le plus souvent la FR auto-traduite de YouTube — sont
    # convertis en fichiers maison EN PREMIER, sans traduction lente.
    # Avant, ils attendaient derrière les épisodes à traduire par le
    # collecteur (borné par le budget du passage) et n'étaient presque
    # jamais atteints : d'où les badges FR sans aucun sous-titre visible
    # dans le lecteur (les pistes auto-traduites ne sont pas
    # sélectionnables via l'API YouTube embarquée). Le français réel du
    # texte est vérifié dans _genere_fichier_fr avant écriture. Les
    # échecs précédents passent en dernier pour laisser la place aux
    # conversions qui réussissent.
    # Phase rapide généralisée (30/12, demande proprio : toutes les
    # séries, les films et les futurs) : TOUS les candidats passent par
    # la conversion directe en premier — piste FR connue d'abord, puis
    # les autres (jamais diagnostiqués, futurs épisodes, films) par
    # priorité ; les échecs précédents en dernier de leur groupe. Le
    # collecteur (traductions lentes) ne traite ensuite que les absents
    # de cette phase directe.
    _resultats_A = {}
    _rapides = list(a_faire)
    _rapides.sort(key=lambda x: (0 if (x[4] or {}).get('fr') else 1,
                                 1 if (x[4] or {}).get('_fichier') is False else 0,
                                 x[0], x[1], x[2]))
    _rapides = _rapides[:max_n]
    if _rapides:
        log("Sous-titres maison (phase rapide) : %d épisode(s) en conversion directe (piste FR connue d'abord)." % len(_rapides))
    for _prio, sid, n, vid, diag, titre in _rapides:
        if PASS_DEADLINE is not None and _reste_pass() < 120:
            log("Marge de publication atteinte (phase rapide ST) : arrêt propre, suite au prochain passage.")
            break
        _resultats_A[(sid, str(n))] = 'en_cours'
        dest = os.path.join(_SOUS_DIR, '%s-%s.json' % (sid, n))
        etat, nb = _genere_fichier_fr(vid, env, dest)
        _resultats_A[(sid, str(n))] = etat
        entree = dict(diag or {})
        entree['_vu'] = True
        entree['_sonde'] = aujourdhui
        if etat == 'ok':
            entree.update({'fr': True, 'fr_kind': 'auto',
                           'fr_label': 'Sous-titres français disponibles',
                           'fr_note': '', '_fichier': True,
                           '_source_st': 'fr-youtube-auto'})
            fichiers += 1
            log("  [sous-titres maison] %s ép.%s : fichier FR généré (%d cues, piste FR automatique YouTube convertie)." % (sid, n, nb))
        elif etat == 'echec':
            entree.update({'_fichier': False, '_echec': True})
            log("  [sous-titres maison] %s ép.%s : YouTube a refusé — noté, nouvel essai au prochain passage." % (sid, n))
        else:
            entree['_fichier'] = False
            log("  [sous-titres maison] %s ép.%s : piste FR introuvable au téléchargement — noté, nouvel essai au prochain passage." % (sid, n))
        diag_global.setdefault(sid, {})[str(n)] = entree
        modifies = True
    selection = [x for x in a_faire if _resultats_A.get((x[1], str(x[2]))) in (None, 'absent')][:max_n]
    for _prio, sid, n, vid, diag, titre in selection:
        if PASS_DEADLINE is not None and _reste_pass() < 240:
            log("Marge de publication atteinte en génération ST : arrêt propre (reste au prochain passage), le site sera régénéré.")
            break
        dest = os.path.join(_SOUS_DIR, '%s-%s.json' % (sid, n))
        if _resultats_A.get((sid, str(n))) == 'absent':
            etat, nb = 'absent', 0  # déjà tenté en phase rapide : au collecteur
        else:
            etat, nb = _genere_fichier_fr(vid, env, dest)
        if etat == 'echec':
            log("  [sous-titres maison] %s ép.%s : YouTube a refusé — noté, réessai dans 2 jours." % (sid, n))
            _ent_echec = dict(diag or {})
            _ent_echec.update({'_vu': True, '_sonde': aujourdhui, '_fichier': False, '_echec': True})
            diag_global.setdefault(sid, {})[str(n)] = _ent_echec
            modifies = True
            continue
        source_st = ''
        if etat == 'absent':
            # Lot 1 (29/12) : pas de piste FR directe -> chaîne collecteur
            # (autre langue traduite en FR, turc ASR traduit, web si clé).
            etat_c, nb_c, source_c = _genere_via_collecteur(vid, titre, n, env, dest)
            if etat_c == 'ok':
                etat, nb, source_st = 'ok', nb_c, source_c
            else:
                log("  [sous-titres maison] %s ép.%s : collecteur (%s) sans fichier FR pour l'instant." % (sid, n, etat_c))
        entree = dict(diag or {})
        entree['_vu'] = True
        entree['_sonde'] = aujourdhui
        if etat == 'ok':
            entree.update({'fr': True, 'fr_kind': 'auto',
                           'fr_label': ('Sous-titres français disponibles' if source_st else
                                        'Sous-titres français automatiques disponibles'),
                           'fr_note': '', '_fichier': True,
                           '_source_st': source_st or 'fr-youtube'})
            fichiers += 1
            log("  [sous-titres maison] %s ép.%s : fichier FR généré (%d cues, source %s)." % (sid, n, nb, source_st or 'fr-youtube'))
        else:
            entree['_fichier'] = False
            log("  [sous-titres maison] %s ép.%s : pas de piste FR pour l'instant." % (sid, n))
        diag_global.setdefault(sid, {})[str(n)] = entree
        modifies = True
    if modifies:
        with open(LANGUES_FILE, 'w', encoding='utf-8') as f:
            json.dump(diag_global, f, ensure_ascii=False, indent=1)
    if fichiers:
        log("Sous-titres maison : %d fichier(s) FR généré(s) ce passage." % fichiers)
    return fichiers


# ---------------------------------------------------------------------------
# Prochainement automatique : pour chaque série annoncée (veille.json) sans
# affiche ou sans résumé, récupération depuis TVMaze (affiche + résumé),
# résumé traduit en français (MyMemory, un essai par jour et par série).
# Les futures séries annoncées par la veille sont enrichies de la même
# façon, automatiquement, sans aucune action manuelle.
# ---------------------------------------------------------------------------
VEILLE_FILE = os.path.join(BASE, 'donnees', 'veille.json')
VEILLE_SEED = os.path.join(BASE, 'veille.json')  # amorce éventuelle à la racine


def _tvmaze_show(sid):
    try:
        req = urllib.request.Request('https://api.tvmaze.com/shows/%s' % sid,
                                       headers={'User-Agent': 'Mozilla/5.0'})
        return json.load(urllib.request.urlopen(req, timeout=20))
    except Exception:
        return None


def _traduit_fr(texte):
    """Traduit un résumé TVMaze (EN ou TR) en français ; '' si échec."""
    src = 'tr' if any(c in texte for c in 'şğışİ') else 'en'
    try:
        url = ('https://api.mymemory.translated.net/get?q='
               + urllib.parse.quote(texte[:480]) + '&langpair=%s|fr' % src)
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        d = json.load(urllib.request.urlopen(req, timeout=25))
        trad = str((d.get('responseData') or {}).get('translatedText') or '').strip()
        if trad and 'MYMEMORY WARNING' not in trad and 'INVALID' not in trad and len(trad) >= 15:
            return trad
    except Exception:
        pass
    return ''



def _actu_ajoute(v, date_iso, titre, texte='', source='', url=''):
    """Ajoute une entrée au fil d'actualité de la fiche (dédupliqué par titre)."""
    titre = ' '.join(str(titre or '').split()).strip()[:160]
    if not titre:
        return False
    actu = v.get('actu') if isinstance(v.get('actu'), list) else []
    cle = _nom_normalise(titre)
    for a in actu:
        if isinstance(a, dict) and _nom_normalise(a.get('titre')) == cle:
            return False
    _url = str(url or '').strip()[:300]
    actu.append({'date': str(date_iso or '')[:10], 'titre': titre,
                 'texte': ' '.join(str(texte or '').split()).strip()[:300],
                 'source': str(source or '').strip()[:60],
                 'url': _url if _url.startswith('https://') else ''})
    actu.sort(key=lambda a: str(a.get('date') or ''), reverse=True)
    v['actu'] = actu[:30]
    return True


def _actu_fusionne(v, autres):
    """Fusionne un fil d'actualité dans l'entrée v (sans doublons)."""
    n = 0
    for a in autres or []:
        if isinstance(a, dict) and _actu_ajoute(v, a.get('date'), a.get('titre'), a.get('texte'), a.get('source'), a.get('url')):
            n += 1
    return n


def _tvmaze_cast(tid):
    """Casting TVMaze ([{person, character}]) d'une série, [] si échec."""
    try:
        req = urllib.request.Request('https://api.tvmaze.com/shows/%s/cast' % tid,
                                       headers={'User-Agent': 'Mozilla/5.0'})
        d = json.load(urllib.request.urlopen(req, timeout=20))
        return d if isinstance(d, list) else []
    except Exception:
        return []


def enrichit_veille():
    """Complète veille.json (affiche, résumé FR, première) via TVMaze.

    Retourne le nombre d'enrichissements effectués.
    """
    if _pass_depasse():
        return 0
    try:
        veille = json.load(open(VEILLE_FILE, encoding='utf-8'))
        if not isinstance(veille, dict):
            return 0
    except Exception:
        return 0
    changes = 0
    # Fusion de l'amorce éventuelle déposée à la racine (veille.json racine)
    # dans le vrai fichier de donnees/ : les titres nouveaux sont ajoutés,
    # les champs manquants (affiche, résumé...) sont complétés.
    try:
        amorce = json.load(open(VEILLE_SEED, encoding='utf-8'))
    except Exception:
        amorce = {}
    if isinstance(amorce, dict):
        titres_connus = {str(v.get('titre') or '').strip().lower(): v
                         for v in veille.values() if isinstance(v, dict)}
        for sid_seed, v_seed in amorce.items():
            if not isinstance(v_seed, dict):
                continue
            cle = str(v_seed.get('titre') or '').strip().lower()
            if cle and cle in titres_connus:
                existante = titres_connus[cle]
                for champ in ('affiche', 'synopsis', 'premiere', 'chaine', 'tvmaze_id', 'production', 'casting'):
                    if not existante.get(champ) and v_seed.get(champ):
                        existante[champ] = v_seed[champ]
                        changes += 1
                if not existante.get('genres') and v_seed.get('genres'):
                    existante['genres'] = v_seed['genres']
                    changes += 1
                if v_seed.get('actu') and _actu_fusionne(existante, v_seed['actu']):
                    changes += 1
            elif sid_seed not in veille:
                veille[sid_seed] = v_seed
                changes += 1
    os.makedirs(os.path.dirname(VEILLE_FILE), exist_ok=True)
    # Déduplication par titre : garder l'entrée la plus riche.
    vus = {}
    for sid, v in list(veille.items()):
        if not isinstance(v, dict):
            continue
        cle = str(v.get('titre') or '').strip().lower()
        if cle and cle in vus:
            ancien_sid, ancien_v = vus[cle]
            if (v.get('affiche') and not ancien_v.get('affiche')) or (v.get('synopsis') and not ancien_v.get('synopsis')):
                _actu_fusionne(v, ancien_v.get('actu'))
                veille[cle] = v
                del veille[ancien_sid]
                vus[cle] = (sid, v)
                changes += 1
            else:
                _actu_fusionne(ancien_v, v.get('actu'))
                del veille[sid]
                changes += 1
        elif cle:
            vus[cle] = (sid, v)
    aujourdhui = now_paris().date().isoformat()
    for sid, v in veille.items():
        if not isinstance(v, dict):
            continue
        tid = v.get('tvmaze_id') or (sid if str(sid).isdigit() else None)
        if not tid and v.get('_tv_le') != aujourdhui and v.get('titre'):
            # Pas encore de fiche TVMaze (série découverte dans les médias) :
            # un essai par jour de la retrouver par recherche de titre.
            v['_tv_le'] = aujourdhui
            try:
                _req = urllib.request.Request('https://api.tvmaze.com/search/shows?q=' + urllib.parse.quote(v['titre']), headers={'User-Agent': 'Mozilla/5.0'})
                for _item in json.load(urllib.request.urlopen(_req, timeout=20)) or []:
                    _sh = (_item or {}).get('show') or {}
                    if _nom_normalise(_sh.get('name')) == _nom_normalise(v.get('titre')) and _sh.get('id'):
                        v['tvmaze_id'] = _sh.get('id')
                        tid = _sh.get('id')
                        changes += 1
                        break
            except Exception:
                pass
        show = _tvmaze_show(tid) if tid else None
        if not show:
            continue
        if not v.get('affiche'):
            img = (show.get('image') or {}).get('original')
            if img:
                v['affiche'] = img
                changes += 1
                _actu_ajoute(v, aujourdhui, "L'affiche officielle est dévoilée", '', 'TVMaze', '')
        if not v.get('premiere') and show.get('premiered'):
            v['premiere'] = show.get('premiered')
            changes += 1
            _actu_ajoute(v, aujourdhui, 'Première prévue annoncée', 'Date prévue : %s (confirmation officielle attendue).' % show.get('premiered'), 'TVMaze', '')
        if not v.get('synopsis') and v.get('_synopsis_le') != aujourdhui:
            resume = re.sub('<[^>]+>', '', show.get('summary') or '').strip()
            resume = ' '.join(resume.split())
            v['_synopsis_le'] = aujourdhui  # un essai par jour, puis on retente demain
            if resume:
                fr = _traduit_fr(resume)
                if fr:
                    v['synopsis'] = fr[:600]
                    changes += 1
        # Casting TVMaze : noms + personnages ; les nouveaux visages
        # (par rapport à l'historique) deviennent une entrée du fil d'actualité.
        if tid and v.get('_cast_le') != aujourdhui:
            v['_cast_le'] = aujourdhui
            _noms = []
            for _c in _tvmaze_cast(tid)[:8]:
                _nom = ((_c.get('person') or {}).get('name') or '').strip()
                _pers = ((_c.get('character') or {}).get('name') or '').strip()
                if _nom:
                    _noms.append({'nom': _nom[:60], 'personnage': _pers[:60]})
            if _noms:
                _anciens = {c.get('nom') for c in (v.get('casting') or []) if isinstance(c, dict)}
                _nouveaux = [c['nom'] for c in _noms if c['nom'] not in _anciens]
                v['casting'] = _noms
                changes += 1
                if _anciens and _nouveaux:
                    _actu_ajoute(v, aujourdhui, "Nouveau au casting : %s" % ', '.join(_nouveaux[:3]), '', 'TVMaze', '')
    if changes:
        with open(VEILLE_FILE, 'w', encoding='utf-8') as f:
            json.dump(veille, f, ensure_ascii=False, indent=1)
        log("Veille enrichie : %d complément(s) (affiches/résumés Prochainement)." % changes)
    return changes


def decouvre_series_media(max_ajouts=2):
    """Découverte de nouvelles séries en production via les médias :
    les titres repérés dans les actualités (Birsen Altuntaş) sont validés
    sur TVMaze (nom exact, chaîne turque, pas encore diffusée), puis
    ajoutés à la veille — ils apparaissent dans « Bientôt en production »
    et leur fil d'actualité démarre aussitôt (enrichi ensuite par
    enrichit_veille + enrichit_actu, au même passage).
    Retourne le nombre de séries ajoutées (plafond par passage)."""
    if _pass_depasse():
        return 0
    from datetime import date as _date, timedelta as _td
    import html as _html
    try:
        veille = json.load(open(VEILLE_FILE, encoding='utf-8'))
        if not isinstance(veille, dict):
            return 0
    except Exception:
        return 0
    titres_veille = {_nom_normalise(v.get('titre')) for v in veille.values() if isinstance(v, dict)}
    try:
        _auto = json.load(open(os.path.join(BASE, 'donnees', 'auto-series.json'), encoding='utf-8'))
        titres_veille |= {_nom_normalise(a.get('titre')) for a in _auto if isinstance(a, dict)}
    except Exception:
        pass
    try:
        titres_veille |= {_nom_normalise(t) for t in re.findall(r'"titre":\s*"([^"]+)"', _texte_modele() or '')}
    except Exception:
        pass
    candidats = {}
    _pages_b = []
    for _u in ('https://www.birsenaltuntas.com/dizi/', 'https://www.birsenaltuntas.com/'):
        try:
            req = urllib.request.Request(_u, headers={'User-Agent': 'Mozilla/5.0'})
            _pages_b.append(urllib.request.urlopen(req, timeout=25).read().decode('utf-8', 'replace'))
        except Exception:
            pass
    try:
        html_b = '\n'.join(_pages_b)
        for m in re.finditer(r'<a[^>]+href="(https://www\.birsenaltuntas\.com/dizi/[^"]+)"[^>]*>(.*?)</a>', html_b, re.S):
            txt = _html.unescape(' '.join(re.sub('<[^>]+>', ' ', m.group(2)).split()))
            for pat in (r'“([^”]{2,40})”\s+dizisi', r'^([^“”:,;()]{2,45}?)\s+dizisinin\b', r'^([^“”:,;()]{2,45}?)\s+dizisi\b'):
                mm = re.search(pat, txt)
                if not mm:
                    continue
                cand = ' '.join(mm.group(1).split()).strip(' “”"\'')
                mots = cand.split()
                if not (1 <= len(mots) <= 5) or len(cand) < 3 or 'dizi' in cand.lower():
                    continue
                if cand.lower().startswith(('yeni ', 'bir ', 'bu ', 'şu ')):
                    continue
                cle = _nom_normalise(cand)
                if cle and cle not in titres_veille and cle not in candidats:
                    candidats[cle] = (cand, txt, m.group(1))
                break
            if len(candidats) >= 12:
                break
    except Exception:
        return 0
    if not candidats:
        return 0
    aujourdhui = now_paris().date().isoformat()
    ajouts = 0
    for cle, (cand, titre_actu, lien) in candidats.items():
        if ajouts >= max_ajouts:
            break
        try:
            req = urllib.request.Request('https://api.tvmaze.com/search/shows?q=' + urllib.parse.quote(cand), headers={'User-Agent': 'Mozilla/5.0'})
            res = json.load(urllib.request.urlopen(req, timeout=20))
        except Exception:
            continue
        show = None
        for item in res or []:
            sh = (item or {}).get('show') or {}
            if _nom_normalise(sh.get('name')) != cle:
                continue
            pays = (((sh.get('network') or {}).get('country') or {}).get('code')
                    or (((sh.get('webChannel') or {}).get('country') or {}).get('code')))
            if pays and pays != 'TR':
                continue
            if sh.get('status') == 'Ended':
                continue
            prem = sh.get('premiered') or ''
            if prem:
                try:
                    if _date.fromisoformat(prem) < _date.fromisoformat(aujourdhui) - _td(days=2):
                        continue
                except Exception:
                    continue
            show = sh
            break
        if not show:
            # Pas (encore) sur TVMaze : entrée « médias seulement » si l'article
            # signale un démarrage concret (lecture du scénario, tournage,
            # date annoncée…). enrichit_veille retrouvera la fiche TVMaze
            # dès qu'elle existera.
            _signaux = ('okuma provası', 'çekimlerine başlandı', 'yayın tarihi belli oldu',
                        'kadroya katıldı', 'kadrosuna katıldı', 'başrol')
            if not any(_sg in titre_actu.lower() for _sg in _signaux):
                continue
            _cm = re.search(r'\b(TRT\s?1|ATV|NOW|Kanal D|Show TV|Star TV|TV8|tabii|Netflix|Prime Video)\b', titre_actu, re.I)
            _chaine = (_cm.group(1) if _cm else '')
            if _chaine.lower().replace(' ', '') == 'trt1':
                _chaine = 'TRT 1'
            _cle_media = 'media-' + cle.replace(' ', '-')[:40]
            if _cle_media in veille:
                continue
            veille[_cle_media] = {'titre': cand, 'chaine': _chaine, 'premiere': '',
                                   'genres': [], 'affiche': '', 'synopsis': '',
                                   '_decouvert_le': aujourdhui, '_media_seul': aujourdhui,
                                   'actu': []}
            _actu_ajoute(veille[_cle_media], aujourdhui, titre_actu, '', 'Birsen Altuntaş', lien)
            ajouts += 1
            log("Nouvelle série en production repérée dans les médias (en attente TVMaze) : %s." % cand)
            continue
        sid = str(show.get('id'))
        veille[sid] = {'titre': show.get('name') or cand, 'tvmaze_id': show.get('id'),
                       'chaine': ((show.get('network') or {}).get('name')
                                  or (show.get('webChannel') or {}).get('name') or ''),
                       'premiere': show.get('premiered') or '', 'genres': [],
                       'affiche': '', 'synopsis': '', '_decouvert_le': aujourdhui,
                       'actu': []}
        _actu_ajoute(veille[sid], aujourdhui, titre_actu, '', 'Birsen Altuntaş', lien)
        ajouts += 1
        log("Nouvelle série en production découverte dans les médias : %s (TVMaze #%s)." % (veille[sid]['titre'], sid))
    if ajouts:
        os.makedirs(os.path.dirname(VEILLE_FILE), exist_ok=True)
        with open(VEILLE_FILE, 'w', encoding='utf-8') as f:
            json.dump(veille, f, ensure_ascii=False, indent=1)
    return ajouts


def _decouvre_films_media(env, max_ajouts=1):
    """Découverte de films turcs récents (30/12) : titres repérés dans les
    actualités cinéma (Birsen Altuntaş), validés sur YouTube par une vidéo
    COMPLÈTE officielle (chaîne réseau/producteur reconnue, intégrée,
    ≥ 1 h) — jamais un simple fragman. Le film est ajouté au catalogue
    comme type='film' avec donnees/<slug>-episodes.json {'1': …}, donc
    publié dès le passage suivant avec les épisodes trouvés. Borné :
    3 candidates au plus, deadline courte, n'ajoute jamais rien de douteux.
    Retourne le nombre de films ajoutés."""
    if _pass_depasse():
        return 0
    import html as _html
    deadline = time.time() + 180
    if PASS_DEADLINE is not None:
        deadline = min(deadline, PASS_DEADLINE - 60)
    titres_connus = set()
    for _f in ('v3-catalogue.json', 'auto-series.json'):
        try:
            _d = json.load(open(os.path.join(DATA, _f), encoding='utf-8'))
        except Exception:
            continue
        for _s in (_d if isinstance(_d, list) else []):
            if isinstance(_s, dict):
                for _k in ('titre', 'titre_fr', 'titre_en'):
                    if _s.get(_k):
                        titres_connus.add(_nom_normalise(_s[_k]))
                if _s.get('slug'):
                    titres_connus.add(_nom_normalise(_s['slug'].replace('-', ' ')))
    candidats = {}
    _pages = []
    for _u in ('https://www.birsenaltuntas.com/dizi/', 'https://www.birsenaltuntas.com/'):
        if time.time() > deadline:
            break
        try:
            req = urllib.request.Request(_u, headers={'User-Agent': 'Mozilla/5.0'})
            _pages.append(urllib.request.urlopen(req, timeout=25).read().decode('utf-8', 'replace'))
        except Exception:
            pass
    try:
        for m in re.finditer(r'<a[^>]+href="(https://www\.birsenaltuntas\.com/[^"]+)"[^>]*>(.*?)</a>', '\n'.join(_pages), re.S):
            txt = _html.unescape(' '.join(re.sub('<[^>]+>', ' ', m.group(2)).split()))
            for pat in (r'^“([^”]{2,45})”\s+filmi', r'^([^“”:,;()]{2,45}?)\s+filminin\b',
                        r'^([^“”:,;()]{2,45}?)\s+filmiyle\b', r'^([^“”:,;()]{2,45}?)\s+filmi\b',
                        r'^([^“”:,;()]{2,45}?)\s+adlı filminin?\b'):
                mm = re.search(pat, txt)
                if not mm:
                    continue
                cand = ' '.join(mm.group(1).split()).strip(' “”"\'')
                mots = cand.split()
                if not (1 <= len(mots) <= 5) or len(cand) < 3:
                    continue
                if cand.lower().startswith(('yeni ', 'bir ', 'bu ', 'şu ')) or 'dizi' in cand.lower():
                    continue
                cle = _nom_normalise(cand)
                if cle and cle not in titres_connus and cle not in candidats:
                    candidats[cle] = cand
                break
            if len(candidats) >= 3:
                break
    except Exception:
        return 0
    if not candidats:
        return 0
    aujourdhui = now_paris().date().isoformat()
    auto_path = os.path.join(DATA, 'auto-series.json')
    try:
        auto = json.load(open(auto_path, encoding='utf-8'))
        if not isinstance(auto, list):
            auto = []
    except Exception:
        auto = []
    ajouts = 0
    for cle, cand in candidats.items():
        if ajouts >= max_ajouts or time.time() > deadline:
            break
        mots = [w for w in cle.split() if len(w) > 2]
        meilleur = None
        for q in (f'{cand} filmi full izle', f'{cand} full film'):
            if time.time() > deadline:
                break
            try:
                _res = ytsearch(q, env, n=6)
            except Exception:
                _res = []
            for d in _res:
                t = d.get('title') or ''
                dur = d.get('duration') or 0
                if dur < 3600 or dur > 14400:
                    continue  # film complet seulement (pas de fragman)
                if any(k.lower() in t.lower() for k in _ELISA_EXCL_KW):
                    continue
                nt = norm(t)
                if mots and sum(1 for w in mots if w in nt) < max(1, len(mots) // 2):
                    continue
                ch = d.get('channel') or ''
                nch = norm(ch)
                score = 0
                if nch in _ELISA_NETWORKS:
                    score += 2
                if 'resmi' in nch or 'official' in nch:
                    score += 2
                if 'yapim' in nch:
                    score += 1
                if score >= 2:
                    meilleur = (d, ch)
                    break
            if meilleur:
                break
        if not meilleur:
            log(f"[films-auto] « {cand} » : aucun film complet officiel intégré trouvé — rien ajouté, on essaiera un autre titre.")
            continue
        d, ch = meilleur
        if oembed_code(d['id']) != 200:
            log(f"[films-auto] « {cand} » : vidéo complète non intégrable — rien ajouté.")
            continue
        slug = _mm_slug(cand) or 'film-auto'
        if os.path.exists(os.path.join(DATA, slug + '-episodes.json')) or any(isinstance(a, dict) and a.get('slug') == slug for a in auto):
            slug = slug + '-film'
        ep = {'1': {'id': d['id'], 'titre': f'{cand} — Film complet', 'oembed': 200}}
        with open(os.path.join(DATA, slug + '-episodes.json'), 'w', encoding='utf-8') as f:
            json.dump(ep, f, ensure_ascii=False, indent=1)
        auto.append({'slug': slug, 'titre': cand, 'titre_fr': cand, 'titre_en': cand,
                     'type': 'film', 'pays': 'Turquie', 'categorie': 'Film',
                     'chaine': ch, 'genre': [], 'casting': [], 'synopsis': '',
                     'statut': 'Film', 'note': '', 'affiche': '', 'annees': '',
                     'added': aujourdhui, 'maj': aujourdhui, 'badge': 'NOUVEAU',
                     'file': slug + '-episodes.json'})
        with open(auto_path, 'w', encoding='utf-8') as f:
            json.dump(auto, f, ensure_ascii=False, indent=1)
        ajouts += 1
        log(f"[films-auto] Film ajouté au catalogue : « {cand} » ({ch}) — vidéo complète officielle intégrée.")
    return ajouts

def enrichit_actu():
    """Fil d'actualité des séries annoncées : les pages d'actualité (Dizilah,
    Birsen Altuntaş) sont relues à chaque passage ; les nouveautés sont
    ajoutées au fil de chaque série (dédupliqué par titre), datées, avec
    leur source. Retourne le nombre d'entrées ajoutées."""
    if _pass_depasse():
        return 0
    import html as _html
    try:
        veille = json.load(open(VEILLE_FILE, encoding='utf-8'))
        if not isinstance(veille, dict):
            return 0
    except Exception:
        return 0
    ajouts = 0
    aujourdhui = now_paris().date().isoformat()
    _mois = {'january': 1, 'february': 2, 'march': 3, 'april': 4, 'may': 5,
             'june': 6, 'july': 7, 'august': 8, 'september': 9, 'october': 10,
             'november': 11, 'december': 12, 'jan': 1, 'feb': 2, 'mar': 3,
             'apr': 4, 'jun': 6, 'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10,
             'nov': 11, 'dec': 12}

    def _date_en(txt):
        txt = txt or ''
        m = re.search(r'(January|February|March|April|May|June|July|August|September|October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.?\s+(\d{1,2}),\s+(\d{4})', txt, re.I)
        if m:
            mm = _mois.get(m.group(1).lower().rstrip('.'))
            if mm:
                return '%04d-%02d-%02d' % (int(m.group(3)), mm, int(m.group(2)))
        _mois_tr = {'ocak': 1, 'şubat': 2, 'mart': 3, 'nisan': 4, 'mayıs': 5,
                    'haziran': 6, 'temmuz': 7, 'ağustos': 8, 'eylül': 9,
                    'ekim': 10, 'kasım': 11, 'aralık': 12}
        m = re.search(r'(\d{1,2})\s+(Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık)\s+(\d{4})', txt, re.I)
        if m:
            return '%04d-%02d-%02d' % (int(m.group(3)), _mois_tr[m.group(2).lower()], int(m.group(1)))
        return None

    dizilah_html = ''
    try:
        req = urllib.request.Request('https://dizilah.com/news', headers={'User-Agent': 'Mozilla/5.0'})
        dizilah_html = urllib.request.urlopen(req, timeout=25).read().decode('utf-8', 'replace')
    except Exception:
        dizilah_html = ''
    for sid, v in veille.items():
        if not isinstance(v, dict):
            continue
        titre = str(v.get('titre') or '').strip()
        if not titre:
            continue
        cle = _nom_normalise(titre)
        trouvees = []
        if dizilah_html:
            for m in re.finditer(r'<a[^>]+href="(https://dizilah\.com/article/[^"]+)"[^>]*>(.*?)</a>', dizilah_html, re.S):
                txt = _html.unescape(' '.join(re.sub('<[^>]+>', ' ', m.group(2)).split()))
                if len(txt) < 8 or cle not in _nom_normalise(txt):
                    continue
                date_iso = (_date_en(dizilah_html[max(0, m.start() - 200):m.end() + 400])
                            or aujourdhui)
                trouvees.append((date_iso, txt, 'Dizilah', m.group(1)))
                if len(trouvees) >= 5:
                    break
        try:
            url_b = 'https://www.birsenaltuntas.com/?s=' + urllib.parse.quote(titre)
            req = urllib.request.Request(url_b, headers={'User-Agent': 'Mozilla/5.0'})
            html_b = urllib.request.urlopen(req, timeout=25).read().decode('utf-8', 'replace')
            _vus_url = set()
            for m in re.finditer(r'<a[^>]+href="(https://www\.birsenaltuntas\.com/dizi/[^"]+)"[^>]*>(.*?)</a>', html_b, re.S):
                if m.group(1) in _vus_url:
                    continue
                txt = _html.unescape(' '.join(re.sub('<[^>]+>', ' ', m.group(2)).split()))
                if len(txt) < 8 or cle not in _nom_normalise(txt):
                    continue
                _vus_url.add(m.group(1))
                _fen = html_b[max(0, m.start() - 200):m.end() + 500]
                date_iso = _date_en(_fen)
                if not date_iso:
                    _dm = re.search(r'(\d{4}-\d{2}-\d{2})', _fen)
                    date_iso = _dm.group(1) if _dm else aujourdhui
                trouvees.append((date_iso, txt, 'Birsen Altuntaş', m.group(1)))
                if len(trouvees) >= 8:
                    break
        except Exception:
            pass
        for date_iso, txt, source, lien in trouvees[:8]:
            if _actu_ajoute(v, date_iso, txt, '', source, lien):
                ajouts += 1
    if ajouts:
        os.makedirs(os.path.dirname(VEILLE_FILE), exist_ok=True)
        with open(VEILLE_FILE, 'w', encoding='utf-8') as f:
            json.dump(veille, f, ensure_ascii=False, indent=1)
        log("Fil d'actualité : %d entrée(s) ajoutée(s) (séries annoncées)." % ajouts)
    return ajouts



# ---------------------------------------------------------------------------
# Modules de la page d'accueil synchronisés à chaque passage.
# Nouveautés : les séries les plus récemment mises à jour/ajoutées au site
# (dernier épisode). Prochainement : prochain épisode des séries en cours,
# d'après le programme TVMaze (Turquie). Sans ce bloc, les modules restaient
# figés dans le modèle alors que le catalogue, lui, évoluait.
# ---------------------------------------------------------------------------
_TR_TABLE = str.maketrans({'ı': 'i', 'İ': 'I', 'ş': 's', 'ğ': 'g', 'ç': 'c', 'ö': 'o', 'ü': 'u'})


def _nom_normalise(t):
    t = str(t or '').translate(_TR_TABLE)
    t = unicodedata.normalize('NFKD', t)
    t = ''.join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r'[^a-z0-9]+', ' ', t)
    return ' '.join(t.split())


def _prochain_dates(max_jours=10):
    """Prochaines diffusions TVMaze : nom normalisé -> (airstamp, S1E27)."""
    propres = {}
    aujourdhui = now_paris().date()
    for decal in range(max_jours):
        jour = (aujourdhui + timedelta(days=decal)).isoformat()
        try:
            req = urllib.request.Request(
                'https://api.tvmaze.com/schedule?country=TR&date=' + jour,
                headers={'User-Agent': 'Mozilla/5.0'})
            entrees = json.load(urllib.request.urlopen(req, timeout=25))
        except Exception:
            continue
        for e in entrees or []:
            show = (e.get('_embedded') or {}).get('show') or {}
            nom = _nom_normalise(show.get('name'))
            if not nom or nom in propres:
                continue
            s_num, e_num = e.get('season'), e.get('number')
            ep_tvm = ('S%sE%s' % (s_num, e_num)) if s_num and e_num else ''
            propres[nom] = (e.get('airstamp') or '', ep_tvm)
    return propres


def maj_modules_accueil():
    """Régénère MM_NOUVEAUTES et MM_PROCHAINEMENT dans la page du site."""
    page = os.path.join(BASE, 'site', 'index.html')
    try:
        txt = open(page, encoding='utf-8').read()
    except Exception:
        return 0
    m = re.search(r'^const SERIES = (.*);$', txt, re.M)
    if not m:
        return 0
    try:
        series = json.loads(m.group(1))
    except Exception:
        return 0
    aujourdhui = now_paris().date()

    def recence(s):
        return max(str(s.get('maj') or ''), str(s.get('added') or ''))

    def ajoute_recemment(s):
        try:
            return (aujourdhui - datetime.fromisoformat(str(s.get('added') or '')[:10]).date()).days <= 30
        except Exception:
            return False

    candidats = []
    for s in series:
        if not isinstance(s, dict):
            continue
        eps = [e for e in (s.get('episodes') or []) if isinstance(e, dict) and e.get('id')]
        if not eps:
            continue
        dernier = max(eps, key=lambda e: e.get('n') or 0)
        candidats.append((recence(s), s, dernier))
    candidats.sort(key=lambda x: x[0], reverse=True)
    nouveautes = []
    for _d, s, dernier in candidats[:10]:
        entree = {'id': s.get('id'), 'titre': s.get('titre'), 'chaine': s.get('chaine'),
                  'n': dernier.get('n'), 'vid': dernier.get('id')}
        if ajoute_recemment(s):
            entree['badge'] = 'Nouvelle série'
        nouveautes.append(entree)

    prochainement = []
    try:
        dates = _prochain_dates()
    except Exception:
        dates = {}
    if dates:
        for s in series:
            if not isinstance(s, dict) or s.get('statut') != 'En cours':
                continue
            cle = _nom_normalise(s.get('titre'))
            if cle not in dates:
                continue
            airstamp, ep_tvm = dates[cle]
            if not airstamp:
                continue
            max_n = max([e.get('n') or 0 for e in (s.get('episodes') or []) if isinstance(e, dict)] or [0])
            prochainement.append({'slug': s.get('id'), 'titre': s.get('titre'),
                                   'chaine': s.get('chaine'), 'ep_global': max_n + 1,
                                   'ep_tvmaze': ep_tvm, 'date': airstamp})
        prochainement.sort(key=lambda x: x['date'])
        prochainement = prochainement[:6]

    changes = 0
    for nom, donnees in (('MM_NOUVEAUTES', nouveautes), ('MM_PROCHAINEMENT', prochainement)):
        if not donnees:
            continue
        motif = re.compile(r'^((?:const|let|var)\s+' + nom + r'\s*=\s*)(\[.*\]);\s*$', re.M)
        trouves = list(motif.finditer(txt))
        if len(trouves) != 1:
            continue
        nouvelle = json.dumps(donnees, ensure_ascii=False)
        if trouves[0].group(2) == nouvelle:
            continue
        txt = txt[:trouves[0].start(2)] + nouvelle + txt[trouves[0].end(2):]
        changes += 1
    if changes:
        with open(page, 'w', encoding='utf-8') as f:
            f.write(txt)
        log("Modules d'accueil synchronisés : %d bloc(s) régénéré(s)." % changes)
    return changes


# --- Thème v42 intégré au robot (29/12) : le CSS/JS noir/blanc validé est
# appliqué au site régénéré à CHAQUE passage (après modèle/affiches/modules),
# pour ne plus être écrasé par la régénération. Payloads repris tels quels du
# builder v42 validé (build_v42_theme.py). Idempotent, jamais bloquant.
_THEME_V42_CSS = '\n<style id="mmV42Css">\n/* v42 — Liquid Glass monochrome (noir/blanc, validé 29/12) */\n:root{--gold:#e9e9ee!important}\n#epResume{background:linear-gradient(180deg,rgba(255,255,255,.10),rgba(255,255,255,.03) 45%,rgba(12,12,14,.72))!important;border:1px solid rgba(255,255,255,.16)!important;border-left:1px solid rgba(255,255,255,.16)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.35),0 10px 30px rgba(0,0,0,.35)!important;backdrop-filter:blur(22px) saturate(140%)!important;-webkit-backdrop-filter:blur(22px) saturate(140%)!important}\n#epResume::before,#epResume .mm-resume-body::before{background:none!important}\n#epResume h3{display:none!important}\n.mm-v42-pills{display:flex;flex-wrap:wrap;gap:8px;margin:2px 2px 12px}\n.mm-v42-pill{position:relative;display:inline-flex;align-items:center;gap:6px;padding:8px 13px;border-radius:999px;font-size:12.5px;font-weight:600;color:#f5f5f7;background:linear-gradient(180deg,rgba(52,52,60,.92),rgba(20,20,25,.90));border:1px solid rgba(255,255,255,.28);box-shadow:inset 0 1px 0 rgba(255,255,255,.45),inset 0 -1px 1px rgba(0,0,0,.5),0 6px 16px rgba(0,0,0,.35);backdrop-filter:blur(14px) saturate(140%);-webkit-backdrop-filter:blur(14px) saturate(140%);overflow:hidden}\n.mm-v42-pill::after{content:"";position:absolute;inset:0;background:linear-gradient(115deg,rgba(255,255,255,.20),transparent 42%);pointer-events:none}\n.mm-v42-pill.fr{background:#fff;color:#0a0a0b;border-color:#fff;font-weight:800}\n.jpill{border-radius:999px!important;background:linear-gradient(180deg,rgba(52,52,60,.92),rgba(20,20,25,.90))!important;color:#f5f5f7!important;border:1px solid rgba(255,255,255,.28)!important;box-shadow:inset 0 1px 0 rgba(255,255,255,.45),0 5px 14px rgba(0,0,0,.35)!important;backdrop-filter:blur(14px) saturate(140%)!important;-webkit-backdrop-filter:blur(14px) saturate(140%)!important}\n#mmLinkGo{background:#fff!important;color:#0a0a0b!important;border-color:#fff!important}\n.mm-badgeA{background:#fff!important;color:#0a0a0b!important}\n#mmCcBar .lang-choice[aria-pressed="true"],#mmCcBtn[aria-pressed="true"] .mm-cc-state,.epbtn.current,#mmEpsSheetV19 .epbtn.current{background:#fff!important;color:#0a0a0b!important;border-color:#fff!important}\n#mmUniCcBtn .dot{background:#fff!important;box-shadow:0 0 0 2px rgba(255,255,255,.25)!important}\n.mm-bottomnav a.mm-nav-on{background:#fff!important;color:#0a0a0b!important}\n::selection{background:#fff;color:#000}\n</style>\n'
_THEME_V42_JS = "\ntry{var _p42=document.getElementById('mmV42Pills');if(_p42)_p42.remove();var _host42=$('epResume');if(_host42&&_host42.parentNode){var _a42=((s.annees||'').match(/\\d{4}/)||[])[0];var _ps42=[];if(_a42)_ps42.push(_a42);if(s.chaine)_ps42.push(s.chaine);if(ep.duree){var _dh42=Math.floor(ep.duree/3600),_dm42=Math.round(ep.duree%3600/60);_ps42.push(_dh42?(_dh42+' h '+String(_dm42).padStart(2,'0')):(_dm42+' min'));}var _row42=document.createElement('div');_row42.id='mmV42Pills';_row42.className='mm-v42-pills';_ps42.forEach(function(x42){var _sp42=document.createElement('span');_sp42.className='mm-v42-pill';_sp42.textContent=x42;_row42.appendChild(_sp42);});if(ep.subfr||(ep.lang&&ep.lang.fr&&ep.lang.fr_kind!=='audio-fr')){var _sf42=document.createElement('span');_sf42.className='mm-v42-pill fr';_sf42.textContent='\\u2713 Sous-titr\\u00e9 FR';_row42.appendChild(_sf42);}if(_row42.children.length)_host42.parentNode.insertBefore(_row42,_host42);}}catch(e42){}\n"
_THEME_V42_ANCHOR = "const resBox = $('epResume'), resTxt = $('epResumeText'), resSrc = $('epResumeSrc');"

def applique_theme_v42(path):
    """Injecte le thème v42 dans le site généré (CSS avant </head>, pastilles
    épisode après l'ancre resBox). Retourne True si le fichier a changé."""
    try:
        html = open(path, encoding='utf-8').read()
        if 'id="mmV42Css"' in html and 'mmV42Pills' in html:
            return False
        _chg = False
        if 'id="mmV42Css"' not in html and html.count('</head>') == 1:
            html = html.replace('</head>', _THEME_V42_CSS + '</head>', 1)
            _chg = True
        if 'mmV42Pills' not in html and html.count(_THEME_V42_ANCHOR) == 1:
            html = html.replace(_THEME_V42_ANCHOR, _THEME_V42_ANCHOR + _THEME_V42_JS, 1)
            _chg = True
        if _chg:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(html)
            log("Thème v42 (Liquid Glass noir/blanc + pastilles épisode) appliqué au site régénéré.")
        return _chg
    except Exception as e:
        log(f"Thème v42 ignoré ({e}) — le site reste tel que régénéré.")
        return False

# --- Refonte navigation v2 intégrée au robot (29/12, maquettes validées) ---
# Appliquée au site régénéré APRÈS le thème v42 : accueil épurée (hero dernier
# épisode + rangée classiques, modules Top10/Collections/accueilJour masqués),
# fiche série et épisodes restylés, boutons retour unifiés avec origine
# (retour = la section d'où l'on vient), onglet bas actif = section parente.
# Tout est gardé par des ancres vérifiées : en cas d'absence, on saute la partie.
_REFONTE_V2_CSS = r"""
<style id="mmV2Css">
/* v2 — accueil épurée : on masque les modules empilés (le contenu reste accessible via les onglets) */
#mmTop10,#mmCollections,#accueilJour,#dailyZone,#heroZone,#mmSurpriseBar{display:none!important}
body:not([data-mmscr="home"]) .mmv2-homeonly{display:none!important}
.mmv2-hero{position:relative;margin:14px 12px 0;height:452px;border-radius:26px;overflow:hidden;color:#fff;background:#151518}
.mmv2-bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;object-position:top center}
.mmv2-shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.18),rgba(0,0,0,0) 38%,rgba(0,0,0,.55) 68%,rgba(4,4,6,.94))}
.mmv2-hbadge{position:absolute;top:14px;left:14px;display:inline-flex;align-items:center;gap:7px;padding:8px 13px;border-radius:999px;background:rgba(12,12,14,.55);border:1px solid rgba(255,255,255,.28);backdrop-filter:blur(12px);font-size:11.5px;font-weight:700;letter-spacing:.4px}
.mmv2-hbadge i{width:7px;height:7px;border-radius:50%;background:#fff}
.mmv2-hbot{position:absolute;left:18px;right:18px;bottom:18px}
.mmv2-htitre{font-size:37px;font-weight:900;letter-spacing:-.5px;text-shadow:0 2px 18px rgba(0,0,0,.6)}
.mmv2-hmeta{margin-top:6px;font-size:14px;color:rgba(255,255,255,.88);font-weight:600}
.mmv2-hctas{display:flex;gap:10px;margin-top:16px;align-items:center;flex-wrap:wrap}
.mmv2-playbtn{display:inline-flex;align-items:center;gap:9px;background:#fff;color:#000;border:none;border-radius:999px;padding:13px 24px;font-size:15.5px;font-weight:800;cursor:pointer}
.mmv2-glassbtn{display:inline-flex;align-items:center;gap:8px;background:rgba(255,255,255,.14)!important;color:#fff!important;border:1px solid rgba(255,255,255,.30)!important;border-radius:999px!important;padding:13px 20px!important;font-size:15px;font-weight:700;backdrop-filter:blur(12px);width:auto!important;cursor:pointer;text-decoration:none}
.mmv2-herofav{display:inline-flex!important;align-items:center;gap:8px;white-space:nowrap;position:static!important;top:auto!important;right:auto!important;width:auto!important;height:auto!important;min-width:52px;padding:13px 20px!important;border-radius:999px!important;background:rgba(255,255,255,.14)!important;color:#fff!important;border:1px solid rgba(255,255,255,.30)!important;font-size:15px!important;font-weight:700;backdrop-filter:blur(12px)}
.mmv2-herofav::after{content:' Ma liste';position:static!important;inset:auto!important}
.mmv2-herofav.on{background:#fff!important;color:#000!important}
.mmv2-herofav.on::after{content:' Dans ma liste';position:static!important;inset:auto!important}
.mmv2-sech{display:flex;align-items:baseline;padding:22px 16px 0}
.mmv2-sect{font-size:19px;font-weight:800}
.mmv2-row{display:flex;gap:12px;overflow-x:auto;padding:12px 16px 6px;scrollbar-width:none}
.mmv2-row::-webkit-scrollbar{display:none}
.mmv2-card{flex:0 0 118px;background:none;border:none;padding:0;text-align:left;color:inherit;cursor:pointer;text-decoration:none;display:block}
.mmv2-card .poster{display:block;position:relative;width:118px;height:164px;border-radius:15px;overflow:hidden}
.mmv2-card .poster img{width:100%;height:100%;object-fit:cover;display:block}
.mmv2-ct{display:block;margin-top:8px;font-size:13.5px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.mmv2-cs{display:block;margin-top:2px;font-size:11.5px;color:#9a9aa2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
/* boutons retour unifiés (fiche, lecteur, prochainement, communauté) */
#seriesBack,#watchBack,.mm-soon-back,.mm-com-retour{display:inline-flex!important;align-items:center;gap:8px;width:auto!important;align-self:flex-start!important;padding:10px 16px!important;border-radius:999px!important;background:rgba(128,128,138,.16)!important;border:1px solid rgba(128,128,138,.38)!important;color:inherit!important;font-weight:700!important;min-height:44px!important}
/* fiche série : épisodes en cartes défilantes avec vignettes */
.eps-grid{display:flex!important;overflow-x:auto!important;gap:12px!important;padding-bottom:8px}
.epbtn{flex:0 0 176px!important;min-height:0!important;padding:0!important;overflow:hidden;text-align:left!important}
.epbtn .mmv2-epimg{width:100%;height:100px;object-fit:cover;display:block}
.epbtn .num{font-size:15px!important;padding:9px 10px 0!important}
.epbtn .dur{padding:0 10px 11px!important}
.mmv2-shero{background-size:cover!important;background-position:top center!important;position:relative!important}
.mmv2-shero::before{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.30),rgba(0,0,0,0) 42%,rgba(0,0,0,.72));pointer-events:none}
.mmv2-shero>*{position:relative;z-index:1}
#view-watch .player-wrap{border-radius:22px;overflow:hidden}
</style>
"""

_REFONTE_V2_JS = r"""
<script id="mmV2Js">
/* v2 navigation : origine des retours, favori hero, vignettes épisodes, onglet actif */
(function(){
"use strict";
function mmV2Play(sid, n){
  /* Le site navigue par routeur hash : #/voir/<serie>/<episode> ouvre le lecteur. */
  try{ location.hash = '#/voir/' + sid + '/' + n; }catch(e){}
}
function mmV2SetNav(key){
  /* La barre du bas du site est pilotée par un module fermé : on reproduit
     son marquage d'onglet actif (classe mm-nav-on + aria-current). */
  try{
    document.querySelectorAll('#mmBottomNav a[data-mm2-nav]').forEach(function(a){
      var on = a.getAttribute('data-mm2-nav') === key;
      a.classList.toggle('mm-nav-on', on);
      if (on) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
  }catch(e){}
}
function mmV2Fav(btn, sid){
  try{
    var other = document.querySelector('.mm-watch-btn[data-mm-watch="' + sid + '"]:not(.mmv2-herofav)');
    if (other) other.click();
    else if (typeof mmToggleWatch === 'function') mmToggleWatch(sid);
    setTimeout(function(){
      try{
        var on = other ? other.classList.contains('on') : btn.classList.contains('on');
        btn.classList.toggle('on', on);
      }catch(e){}
    }, 80);
  }catch(e){}
}
window.mmV2Play = mmV2Play;
function mmV2DecorateSeries(s){
  try{
    var det = document.getElementById('seriesDetail');
    if (!det || !s) return;
    var byN = {};
    (s.episodes || []).forEach(function(e){ byN[e.n] = e; });
    det.querySelectorAll('[data-ep]').forEach(function(btn){
      if (btn.querySelector('img.mmv2-epimg')) return;
      var ep = byN[parseInt(btn.getAttribute('data-ep'), 10)];
      if (ep && ep.id){
        var im = document.createElement('img');
        im.className = 'mmv2-epimg'; im.loading = 'lazy'; im.alt = '';
        im.src = 'https://i.ytimg.com/vi/' + ep.id + '/hqdefault.jpg';
        btn.insertBefore(im, btn.firstChild);
      }
    });
    var aff = document.querySelector('img[data-aff="' + s.id + '"]');
    var headEl = det.querySelector('.series-hero,.serie-hero,.series-head,.serie-head') || det.firstElementChild;
    if (aff && aff.src && headEl){
      headEl.classList.add('mmv2-shero');
      headEl.style.backgroundImage = 'url("' + aff.src + '")';
    }
  }catch(e){}
}
try{
  if (typeof renderSeries === 'function'){
    var _mmV2RS = renderSeries;
    renderSeries = function(s){ var r = _mmV2RS.apply(this, arguments); mmV2DecorateSeries(s);
      setTimeout(function(){ mmV2SetNav('series'); }, 0);
      setTimeout(function(){ mmV2SetNav('series'); }, 250);
      return r; };
  }
}catch(e){}
try{
  if (typeof renderWatch === 'function'){
    var _mmV2RW = renderWatch;
    renderWatch = function(){ var r = _mmV2RW.apply(this, arguments);
      setTimeout(function(){ mmV2SetNav('series'); }, 0);
      setTimeout(function(){ mmV2SetNav('series'); }, 250);
      return r; };
  }
}catch(e){}
var mmV2Origin = 'home';
document.addEventListener('click', function(e){
  try{
    var card = e.target.closest && e.target.closest('[data-serie], a[href^="#/serie/"]');
    if (!card) return;
    var vs = document.getElementById('view-series'), vw = document.getElementById('view-watch');
    var inDetail = (vs && !vs.classList.contains('hidden')) || (vw && !vw.classList.contains('hidden'));
    if (inDetail) return;
    var vsearch = document.getElementById('view-search');
    if (vsearch && !vsearch.classList.contains('hidden')) mmV2Origin = 'recherche';
    else mmV2Origin = (typeof mmEcrantCourant === 'string' && mmEcrantCourant) || document.body.getAttribute('data-mmscr') || 'home';
  }catch(e){}
}, true);
document.addEventListener('click', function(e){
  /* Retour fiche : le handler d'origine du site renvoie toujours au catalogue.
     On force ensuite (en douceur, plusieurs essais) le retour vers la section
     d'où l'on vient : accueil, catalogue ou recherche. */
  try{
    if (!(e.target.closest && e.target.closest('#seriesBack'))) return;
    var origin = mmV2Origin, tries = 0;
    var iv = setInterval(function(){
      tries++;
      try{
        try{ history.replaceState(null, '', origin === 'recherche' ? '#/recherche' : '#/'); }catch(err){}
        var vs = document.getElementById('view-series'); if (vs) vs.classList.add('hidden');
        var vw = document.getElementById('view-watch'); if (vw) vw.classList.add('hidden');
        var vc = document.getElementById('view-cat'); if (vc) vc.classList.add('hidden');
        document.body.style.overflow = '';
        if (origin === 'recherche'){
          var v = document.getElementById('view-search'); if (v) v.classList.remove('hidden');
        }
        var navA = document.querySelector('#mmBottomNav a[data-mm2-nav="' + origin + '"]');
        if (navA) navA.click();
        mmV2SetNav(origin);
      }catch(err){}
      if (tries >= 8) clearInterval(iv);
    }, 70);
  }catch(e){}
}, true);
})();
</script>
"""


def _refonte_duree(sec):
    try:
        sec = int(sec)
    except Exception:
        return ''
    if not sec:
        return ''
    h, r = divmod(sec, 3600)
    m = round(r / 60)
    return ('%d h %02d' % (h, m)) if h else ('%d min' % m)


def applique_refonte_v2(path):
    """Accueil épurée (hero dernier épisode + rangée classiques, modules
    empilés masqués) + navigation unifiée. Idempotent, jamais bloquant."""
    import html as _htmlmod
    try:
        html = open(path, encoding='utf-8').read()
        if 'id="mmV2Css"' in html:
            return False
        changed = False
        # --- données du site régénéré (même parsing que les autres étapes) ---
        series = []
        try:
            _txt = '\n'.join(_l for _l in html.splitlines() if 'SERIES =' in _l or 'const SERIES' in _l)
            _m = re.search(r'(?:const )?SERIES = (\[.*?\]);?\s*$', _txt, re.M)
            if not _m:
                _m = re.search(r'(?:const )?SERIES = (\[.*?\]);', html, re.S)
            if _m:
                series = [s for s in json.loads(_m.group(1)) if isinstance(s, dict) and s.get('id')]
        except Exception as e:
            log("Refonte v2 : SERIES illisible (%s) — hero/rangée sautés." % e)
        affiches = {}
        try:
            for _m in re.finditer(r'<img data-aff="([^"]+)" src="([^"]+)"', html):
                affiches.setdefault(_m.group(1), _m.group(2))
        except Exception:
            pass
        by_id = {s['id']: s for s in series}
        # --- hero accueil : dernier épisode ajouté (maj la plus récente) ---
        try:
            if series and html.count('id="mmNouveautes"') == 1 and 'id="mmV2Hero"' not in html:
                hero_s = max(series, key=lambda s: str(s.get('maj') or ''))
                hero_eps = [e for e in (hero_s.get('episodes') or []) if isinstance(e, dict) and e.get('id')]
                if hero_eps:
                    he = max(hero_eps, key=lambda e: e.get('n') or 0)
                    _titre = _htmlmod.escape(str(hero_s.get('titre') or ''))
                    _meta = 'Épisode %s · %s · %s' % (he.get('n'), _htmlmod.escape(str(hero_s.get('chaine') or '')), _refonte_duree(he.get('duree')))
                    hero_html = (
                        '<div class="mmv2-hero mmv2-homeonly" id="mmV2Hero">'
                        '<img class="mmv2-bg" src="https://i.ytimg.com/vi/%s/maxresdefault.jpg" alt="">'
                        '<div class="mmv2-shade"></div>'
                        '<span class="mmv2-hbadge"><i></i>DERNIER ÉPISODE AJOUTÉ</span>'
                        '<div class="mmv2-hbot"><div class="mmv2-htitre">%s</div>'
                        '<div class="mmv2-hmeta">%s</div>'
                        '<div class="mmv2-hctas">'
                        '<button type="button" class="mmv2-playbtn" onclick="mmV2Play(\'%s\',%s)">▶ Lire l\'épisode</button>'
                        '<button type="button" class="mm-watch-btn mmv2-herofav" data-mm-watch="%s" onclick="mmV2Fav(this,\'%s\')" aria-label="Ajouter à À regarder">+</button>'
                        '<a class="mmv2-glassbtn" data-serie="%s" href="#/serie/%s">La série</a>'
                        '</div></div></div>'
                    ) % (he.get('id'), _titre, _meta, hero_s.get('id'), he.get('n'), hero_s.get('id'), hero_s.get('id'), hero_s.get('id'), hero_s.get('id'))
                    html = html.replace('<section id="mmNouveautes"', hero_html + '\n    <section id="mmNouveautes"', 1)
                    changed = True
        except Exception as e:
            log("Refonte v2 : hero accueil sauté (%s)." % e)
        # --- rangée classiques (après la section Nouveautés) ---
        try:
            if series and 'id="mmV2Classiques"' not in html:
                _ordre = ['yargi', 'sen-cal-kapimi', 'kurulus-osman', 'karakuyu', 'gunesin-dogdugu-yer', 'omur-usta']
                _cards = []
                for _sid in _ordre:
                    _s = by_id.get(_sid)
                    if not _s:
                        continue
                    _eps = [e for e in (_s.get('episodes') or []) if isinstance(e, dict)]
                    _mx = max([e.get('n') or 0 for e in _eps], default=0)
                    _hue = _s.get('hue')
                    if isinstance(_hue, (list, tuple)) and len(_hue) >= 2:
                        _bg = 'background:linear-gradient(135deg,%s,%s)' % (_hue[0], _hue[1])
                    else:
                        _bg = 'background:linear-gradient(135deg,#3a3f4a,#14161c)'
                    _img = ''
                    if affiches.get(_sid):
                        _img = '<img src="%s" alt="" loading="lazy">' % affiches[_sid]
                    _cards.append(
                        '<a class="mmv2-card" data-serie="%s" href="#/serie/%s">'
                        '<span class="poster" style="%s">%s</span>'
                        '<span class="mmv2-ct">%s</span>'
                        '<span class="mmv2-cs">Épisode %s · %s</span></a>'
                        % (_sid, _sid, _bg, _img, _htmlmod.escape(str(_s.get('titre') or '')), _mx, _htmlmod.escape(str(_s.get('chaine') or '')))
                    )
                if _cards:
                    _row = ('<div class="mmv2-homeonly" id="mmV2Classiques">'
                            '<div class="mmv2-sech"><span class="mmv2-sect">Les classiques cultes</span></div>'
                            '<div class="mmv2-row">%s</div></div>') % ''.join(_cards)
                    _pos = html.find('<section id="mmNouveautes"')
                    _end = html.find('</section>', _pos) if _pos >= 0 else -1
                    if _end > 0:
                        _end += len('</section>')
                        html = html[:_end] + '\n    ' + _row + html[_end:]
                        changed = True
        except Exception as e:
            log("Refonte v2 : rangée classiques sautée (%s)." % e)
        # --- CSS + JS (toujours, même si hero/rangée sautés) ---
        try:
            if html.count('</head>') == 1:
                html = html.replace('</head>', _REFONTE_V2_CSS + '</head>', 1)
                changed = True
            _bp = html.rfind('</body>')
            if _bp > 0 and 'id="mmV2Js"' not in html:
                html = html[:_bp] + _REFONTE_V2_JS + html[_bp:]
                changed = True
        except Exception as e:
            log("Refonte v2 : CSS/JS ignorés (%s)." % e)
        if changed:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(html)
            log("Refonte v2 appliquée (accueil épurée : hero dernier épisode + classiques en rangée ; navigation unifiée).")
        return changed
    except Exception as e:
        log(f"Refonte v2 ignorée ({e}) — le site reste tel que régénéré.")
        return False


# ================= VEILLE FRANÇAISE AUTONOME (30/12) =================
# Objectif propriétaire : recherches et mises à jour automatiques, sans
# validation préalable. Sources : uniquement des plateformes gratuites
# officielles (France TV, Arte, TF1+, M6+, TV5MONDE+, JustWatch TV) via
# CinéLibre pour les FILMS en langue originale française, et des chaînes
# YouTube OFFICIELLES suivies ci-dessous pour les séries/courts-métrages.
# Langue vérifiée avant écriture (« langue originale » de la fiche) ;
# dates de retrait relevées sur la fiche, jamais inventées. Hebdomadaire
# (daté dans donnees/fr-veille.json), borné en temps, échec = passage ignoré.
_FR_LANG = {'fr': True, 'fr_kind': 'audio-fr',
            'fr_label': 'Audio français (version originale)',
            'fr_note': 'Version originale en français : aucun sous-titre nécessaire.',
            'sq': False, 'sq_kind': '', 'sq_label': '', 'sq_note': ''}
_FR_YT_WATCH = [
    ('bref', 'https://www.youtube.com/@Bref/videos', 'bref'),
    ('leffondrement', 'https://www.youtube.com/playlist?list=PLG1EIf_YK_xpkEuspfdW-E9YIR-lBraQu', 'parasites'),
    ('nikon-film-festival', 'https://www.youtube.com/@nikonfilmfest/videos', 'nikon'),
]
_FR_EFF_TITRES = {1: 'Le Supermarché', 2: 'La Station-service', 3: "L'Aérodrome",
                  4: 'Le Hameau', 5: 'La Centrale', 6: 'La Maison de retraite',
                  7: "L'Île", 8: "L'Émission"}
_FR_GENRES_CL = {'drame': 'Drame', 'comedie': 'Comédie', 'animation': 'Animation',
                 'policier': 'Policier', 'thriller': 'Thriller', 'aventure': 'Aventure',
                 'romance': 'Romance', 'western': 'Western', 'documentaire': 'Documentaire',
                 'action': 'Action', 'horreur': 'Horreur', 'fantastique': 'Fantastique',
                 'familial': 'Familial', 'guerre': 'Guerre', 'mystere': 'Mystère',
                 'science-fiction': 'Science-fiction', 'historique': 'Historique'}
_FR_PLATEFORMES = (('france.tv', 'France TV'), ('arte.tv', 'Arte'),
                   ('tv5mondeplus.com', 'TV5MONDE+'), ('tf1.fr', 'TF1+'),
                   ('m6.fr', 'M6+'), ('justwatch.com', 'JustWatch TV'))

def _fr_lit():
    try:
        cat = json.load(open(os.path.join(BASE, 'catalogue-fr.json'), encoding='utf-8'))
        return cat if isinstance(cat, list) else []
    except Exception:
        return []

def _fr_sauve(cat):
    try:
        json.dump(cat, open(os.path.join(BASE, 'catalogue-fr.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    except Exception as e:
        log('Veille FR : sauvegarde catalogue-fr.json impossible (%s)' % e)

def _fr_flat(url):
    try:
        r = subprocess.run(['yt-dlp', '--flat-playlist', '-J', url],
                           capture_output=True, text=True, timeout=120)
        d = json.loads(r.stdout or '{}')
        return [e for e in (d.get('entries') or []) if e and e.get('id')]
    except Exception:
        return []

def _fr_watchlist(cat):
    """Nouvelles vidéos des chaînes officielles suivies -> épisodes ajoutés."""
    par_id = {s.get('id'): s for s in cat if isinstance(s, dict)}
    ajout = 0
    for sid, url, kind in _FR_YT_WATCH:
        s = par_id.get(sid)
        if s is None or _reste_pass() < 90:
            continue
        eps = s.get('episodes') or []
        ids = {e.get('id') for e in eps}
        ns = {e.get('n') for e in eps}
        nxt = (max([e.get('n') or 0 for e in eps]) or 0) + 1
        for e in _fr_flat(url):
            vid = e.get('id'); titre = (e.get('title') or '').strip()
            dur = int(e.get('duration') or 0)
            if not vid or vid in ids:
                continue
            n = None; t = titre
            if kind == 'bref':
                m = re.match(r'^(\d{1,3})\s*-\s*Bref\.\s*(.*)$', titre)
                if not m:
                    continue
                n = int(m.group(1)); t = m.group(2).strip()
            elif kind == 'parasites':
                if dur < 300 or ('EFFONDREMENT' not in titre.upper() and 'COLLAPSE' not in titre.upper()):
                    continue
                m = re.search(r'EP(?:ISODE)?\s*(\d+)', titre, re.I)
                if not m:
                    continue
                n = int(m.group(1)); t = _FR_EFF_TITRES.get(n, titre)
            elif kind == 'nikon':
                if 'Nikon Film Festival [' not in titre or not (30 <= dur <= 300):
                    continue
                t = titre.split(' | Nikon')[0].strip()
            if n is not None and n in ns:
                continue
            if n is None:
                n = nxt; nxt += 1
            eps.append({'n': n, 'id': vid, 'titre': t, 'duree': dur, 'resume': '',
                        'subfr': None, 'lang': dict(_FR_LANG)})
            ids.add(vid); ns.add(n); ajout += 1
            log('Veille FR : nouvel épisode %s #%s — %s' % (sid, n, t[:60]))
        s['episodes'] = eps
    return ajout

def _fr_fetch(url):
    req = urllib.request.Request(url, headers={
        'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36',
        'Accept-Language': 'fr-FR,fr;q=0.9'})
    return urllib.request.urlopen(req, timeout=25).read().decode('utf-8', 'replace')

def _fr_slug(titre):
    t = unicodedata.normalize('NFKD', titre or '')
    t = ''.join(c for c in t if not unicodedata.combining(c)).lower()
    t = re.sub(r'[^a-z0-9]+', '-', t).strip('-')
    return (t or 'film')[:48].strip('-')

def _fr_cinelibre(cat, etat):
    """Films FR gratuits officiels relevés sur CinéLibre -> fiches films.
    Best-effort : si CinéLibre bloque l'accès robot (anti-bot), on saute."""
    try:
        html = _fr_fetch('https://cinelibre.fr/')
    except Exception as e:
        log('Veille FR CinéLibre : accès impossible (%s) — sauté.' % e); return 0
    if 'Security Checkpoint' in html or '/movies/' not in html:
        log('Veille FR CinéLibre : page bloquée (anti-robot) — sauté ce passage.'); return 0
    slugs = []
    for m in re.finditer(r'href="/?movies/([a-z0-9][a-z0-9\-]*)"', html):
        if m.group(1) not in slugs:
            slugs.append(m.group(1))
    vus = set(etat.get('vus') or [])
    ids = {s.get('id') for s in cat if isinstance(s, dict)}
    ajout = 0
    for slug in slugs:
        if ajout >= 25 or _reste_pass() < 90:
            break
        if slug in vus:
            continue
        try:
            fh = _fr_fetch('https://cinelibre.fr/movies/' + slug)
        except Exception:
            continue
        if 'Security Checkpoint' in fh:
            log('Veille FR CinéLibre : fiche bloquée — sauté.'); break
        vus.add(slug)
        texte = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', fh))
        import html as _unescape_mod
        texte = _unescape_mod.unescape(texte)
        m = re.search(r'Langue originale\s*[:\s]*([A-Za-zÀ-ÿ\- ]{3,30})', texte)
        if not m or 'français' not in m.group(1).lower():
            continue
        mt = re.search(r'<h1[^>]*>(.*?)</h1>', fh, re.S)
        titre = re.sub(r'<[^>]+>', '', mt.group(1)).strip() if mt else ''
        if not titre:
            continue
        lien = label = ''
        for href in re.findall(r'href="(https://[^"]+)"', fh):
            for dom, lab in _FR_PLATEFORMES:
                if dom in href and ('/films/' in href or '/videos/' in href or 'film' in href):
                    lien, label = href, lab; break
            if lien:
                break
        if not lien:
            continue
        mp = re.search(r'property="og:image" content="([^"]+)"', fh) or \
            re.search(r'(https://image\.tmdb\.org/t/p/w780/[^"\s]+)', fh)
        poster = mp.group(1) if mp else ''
        md = re.search(r'\b(\d{1,2})h(\d{2})\b', texte)
        duree = (int(md.group(1)) * 3600 + int(md.group(2)) * 60) if md else 0
        if not duree:
            md = re.search(r'\b(\d+)\s*min\b', texte)
            duree = int(md.group(1)) * 60 if md else 0
        ma = re.search(r'Sortie\D{0,25}?((?:19|20)\d{2})', texte)
        annees = ma.group(1) if ma else ''
        genres = []
        for g in re.findall(r'href="/?genres/([a-z\-]+)"', fh):
            if _FR_GENRES_CL.get(g) and _FR_GENRES_CL[g] not in genres:
                genres.append(_FR_GENRES_CL[g])
        casting = ', '.join(re.findall(r'href="/?acteurs/[^"]+">([^<]{2,60})<', fh)[:3])
        mdisp = re.search(r"Disponible jusqu'au ([0-9]{2}/[0-9]{2}/[0-9]{4})", texte)
        mplus = re.search(r'Plus que (\d+) jours', texte)
        if mdisp:
            note = 'Disponible sur %s jusqu’au %s (à vérifier après cette date).' % (label, mdisp.group(1))
        elif mplus:
            note = 'Disponible sur %s — plus que %s jours au relevé du %s (à vérifier ensuite).' % (label, mplus.group(1), time.strftime('%d/%m/%Y'))
        else:
            note = 'Disponible sur %s (fenêtre tournante, à vérifier).' % label
        msyn = re.search(r'property="og:description" content="([^"]+)"', fh)
        synopsis = _unescape_mod.unescape(msyn.group(1))[:400] if msyn else ''
        fid = _fr_slug(titre); base_id = fid; k = 2
        while fid in ids:
            fid = '%s-%d' % (base_id, k); k += 1
        cat.append({'id': fid, 'titre': titre, 'titre_fr': titre, 'titre_en': None,
                    'annees': annees, 'chaine': label, 'genre': genres or ['Drame'],
                    'casting': casting, 'statut': 'Film', 'synopsis': synopsis,
                    'note': note, 'affiche': poster, 'type': 'film', 'pays': 'France',
                    'categorie': 'FR', 'added': time.strftime('%Y-%m-%d'),
                    'episodes': [{'n': 1, 'titre': 'Film complet', 'duree': duree,
                                  'resume': '', 'subfr': None, 'lang': dict(_FR_LANG),
                                  'lien': lien, 'lien_label': label}]})
        ids.add(fid); ajout += 1
        log('Veille FR CinéLibre : film ajouté — %s (%s)' % (titre, label))
    etat['vus'] = sorted(vus)
    return ajout

def _fr_miroir(cat):
    """Double sauvegarde dans donnees/ (fichiers que le robot persiste à
    chaque passage) : meta dans auto-series.json + épisodes par fiche."""
    try:
        ap = os.path.join(BASE, 'donnees', 'auto-series.json')
        try:
            auto = json.load(open(ap, encoding='utf-8'))
        except Exception:
            auto = []
        if not isinstance(auto, list):
            auto = []
        par_slug = {a.get('slug'): a for a in auto if isinstance(a, dict)}
        for s in cat:
            if not isinstance(s, dict) or not s.get('id'):
                continue
            a = par_slug.get(s['id'])
            if a is None:
                a = {'slug': s['id']}; auto.append(a); par_slug[s['id']] = a
            for kk in ('titre', 'titre_fr', 'titre_en', 'annees', 'chaine', 'genre',
                       'casting', 'synopsis', 'statut', 'note', 'type', 'pays',
                       'categorie', 'affiche', 'added'):
                if s.get(kk):
                    a[kk] = s[kk]
            try:
                json.dump(s.get('episodes') or [],
                          open(os.path.join(BASE, 'donnees', '%s-episodes.json' % s['id']), 'w', encoding='utf-8'),
                          ensure_ascii=False)
            except Exception:
                pass
        json.dump(auto, open(ap, 'w', encoding='utf-8'), ensure_ascii=False)
    except Exception as e:
        log('Veille FR : miroir donnees/ impossible (%s)' % e)

def veille_fr():
    """Veille française hebdomadaire autonome (films + chaînes suivies)."""
    vf = os.path.join(BASE, 'donnees', 'fr-veille.json')
    try:
        etat = json.load(open(vf, encoding='utf-8'))
    except Exception:
        etat = {}
    if not isinstance(etat, dict):
        etat = {}
    auj = time.strftime('%Y-%m-%d')
    dernier = etat.get('dernier') or ''
    if dernier:
        try:
            ecart = (time.mktime(time.strptime(auj, '%Y-%m-%d')) -
                     time.mktime(time.strptime(dernier, '%Y-%m-%d'))) / 86400.0
            if ecart < 6:
                return False
        except Exception:
            pass
    cat = _fr_lit()
    if not cat:
        return False
    n1 = _fr_watchlist(cat)
    n2 = _fr_cinelibre(cat, etat)
    if n1 or n2:
        _fr_sauve(cat)
    _fr_miroir(cat)
    etat['dernier'] = auj
    try:
        json.dump(etat, open(vf, 'w', encoding='utf-8'), ensure_ascii=False)
    except Exception:
        pass
    log('Veille FR : +%d vidéo(s) officielle(s), +%d film(s) — catalogue français : %d entrées.' % (n1, n2, len(cat)))
    return bool(n1 or n2)


def main():
    espace_ok = disk_guard()
    env = ensure_env()
    today_iso = now_paris().date().isoformat()
    tracked = _tracked_list(env, time.time() + 150)
    changed = False
    global SEARCH_DEADLINE, PASS_DEADLINE
    SEARCH_DEADLINE = time.time() + SEARCH_BUDGET_SECONDS
    PASS_DEADLINE = time.time() + PASS_BUDGET_SECONDS
    log(f"Budget recherches du passage : {SEARCH_BUDGET_SECONDS // 60} minutes — passé ce délai, on publie le travail fait et la suite est cherchée au prochain passage.")
    log(f"Budget global du passage : {PASS_BUDGET_SECONDS // 60} minutes au total — les enrichissements optionnels (résumés, sous-titres, découverte, veille, actu) sont sautés passé ce délai pour toujours publier à temps.")
    # Séries Elisa absentes (demande propriétaire 30/12) : ajout direct avec les
    # épisodes officiels YouTube dans le lecteur, avant le suivi habituel.
    try:
        _aj_elisa = _elisa_ajoute_series(env)
        if _aj_elisa:
            log(f"[elisa-ajouts] {_aj_elisa} série(s) Elisa ajoutée(s) au catalogue ce passage.")
    except Exception as e:
        log(f"Ajout des séries Elisa interrompu ({e}) — nouvel essai au prochain passage.")
    # Découverte hebdomadaire (30/12) : lancée maintenant, en début de
    # passage. Auparavant elle tournait en toute fin, après les
    # sous-titres : le budget global (480 s) était déjà épuisé et elle
    # était presque toujours sautée — d'où l'impression de catalogue figé.
    if espace_ok:
        try:
            maybe_run_discovery()
        except Exception as e:
            log(f"Découverte hebdomadaire interrompue ({e}) — nouvel essai au prochain passage.")
    for title, show_id, path, channel in tracked:
        if _budget_depasse():
            log("Budget temps du passage atteint : on arrête les recherches et on publie le travail fait.")
            break
        if _reste_pass() < 300:
            # Réserve sous-titres (30/12) : le suivi élargi à tout le
            # catalogue consommait tout le budget avant la génération ST,
            # qui ne créait jamais rien. On garde 300 s pour la suite du
            # passage (génération ST d'abord, voir plus bas).
            log("Réserve de fin de passage : on arrête les recherches d'épisodes ici pour laisser le temps aux sous-titres.")
            break
        try:
            if track_one(title, show_id, path, today_iso, env, channel):
                changed = True
        except Exception as e:
            log(f"« {title} » : erreur inattendue ({e}) — on passe à la série suivante, nouvel essai au prochain passage.")
    # Sous-titres maison : génération des fichiers FR pour les épisodes
    # qui n'en ont pas encore — présents et futurs, automatiquement.
    try:
        _fichiers_st = genere_sous_titres(env)
        if _fichiers_st:
            changed = True
            log("Sous-titres maison : %d nouveau(x) fichier(s) — le site sera mis à jour." % _fichiers_st)
    except Exception as e:
        log("Génération des sous-titres maison interrompue (%s) — nouvel essai au prochain passage." % e)
    # Résumés officiels (turc) des séries suivies : récupération légère réessayée
    # à chaque passage tant que la page de l'épisode n'est pas encore en ligne.
    try:
        try:
            sys.path.insert(0, BASE)
            import fetch_resumes as _fr
            _allowed = set(_fr.SERIES_SRC)
        except Exception:
            _allowed = {'karakuyu', 'susuz-yaz', 'omur-usta', 'gunesin-dogdugu-yer'}
        slugs_connues = []
        slugs_toutes = []
        for _t, _sid, _path, _ch in tracked:
            _slug = os.path.basename(_path).replace('-episodes.json', '')
            slugs_toutes.append(_slug)
            if _slug in _allowed:
                slugs_connues.append(_slug)
        def _run_resumes(sl):
            reste = _reste_pass()
            if reste < 60:
                log("  [résumés TR] budget global épuisé — résumés sautés ce passage.")
                return
            r = subprocess.run([sys.executable, os.path.join(BASE, 'fetch_resumes.py'), *sl],
                               capture_output=True, text=True, timeout=min(300, reste), cwd=BASE)
            for line in (r.stdout + r.stderr).splitlines():
                if 'résumés TR' in line:
                    log("  [résumés TR] " + line.strip())
        if slugs_connues:
            _run_resumes(slugs_connues)
        # Règle utilisateur (27/12/2026) : chercher les résumés de TOUTES les
        # séries suivies, et de chaque nouvel épisode — y compris les séries
        # ajoutées automatiquement après coup. fetch_resumes.py ignore les
        # slugs qu'il ne connaît pas encore ; l'appel reste sans danger.
        slugs_nouvelles = [x for x in slugs_toutes if x not in slugs_connues]
        if slugs_nouvelles:
            log("Résumés TR étendus aux autres séries suivies : " + ", ".join(slugs_nouvelles))
            _run_resumes(slugs_nouvelles)
    except Exception as e:
        log(f"Récupération des résumés TR interrompue ({e}) — nouvel essai au prochain passage.")
    # Sous-titres : sonde progressive des pistes YouTube (fr d'abord, sq
    # en secours) pour les épisodes pas encore diagnostiqués.
    try:
        _nouvelles_pistes = sonde_langues(env)
        if _nouvelles_pistes:
            changed = True
            log("Sous-titres : %d nouvelle(s) piste(s) détectée(s) — le site sera mis à jour." % _nouvelles_pistes)
    except Exception as e:
        log("Sonde sous-titres interrompue (%s) — nouvel essai au prochain passage." % e)
    # Nouvelles séries en production repérées dans les médias (auto) :
    # validées sur TVMaze puis ajoutées à la veille avant enrichissement.
    # Placé AVANT les sous-titres maison (30/12) : auparavant il tournait
    # après eux et le budget du passage était déjà consommé.
    try:
        if _reste_pass() > 150 and decouvre_series_media():
            changed = True
    except Exception as e:
        log("Découverte média interrompue (%s) — nouvel essai au prochain passage." % e)
    # Films turcs récents repérés dans les médias (auto, 30/12) : ajoutés au
    # catalogue seulement si le film complet officiel est sur YouTube.
    try:
        if _reste_pass() > 150 and _decouvre_films_media(env):
            changed = True
    except Exception as e:
        log("Découverte de films interrompue (%s) — nouvel essai au prochain passage." % e)
    # Veille française autonome (30/12) : films FR gratuits officiels + nouvelles
    # vidéos des chaînes YouTube officielles suivies. Hebdomadaire, borné, sans validation.
    try:
        if _reste_pass() > 150 and veille_fr():
            log("Veille FR : catalogue français mis à jour.")
    except Exception as e:
        log("Veille FR interrompue (%s) — nouvel essai au prochain passage." % e)
    # Extras (mission 29/12 : maximum d'infos par série/épisode) : récolte
    # bornée des vidéos officielles autour des épisodes (making-of, fragmans,
    # best-of, scènes, interviews…) dans donnees/extras.json. L'affichage sur
    # le site viendra après aperçu validé ; ici, seule la matière est prise.
    try:
        _extras_py = os.path.join(BASE, 'extras_collector.py')
        if os.path.exists(_extras_py):
            _reste = _reste_pass()
            if _reste > 90:
                _r = subprocess.run([sys.executable, _extras_py], capture_output=True,
                                    text=True, timeout=min(240, _reste), cwd=BASE)
                for _ligne in (_r.stdout + _r.stderr).splitlines():
                    if 'extras' in _ligne or 'EXTRAS_' in _ligne:
                        log("  [extras] " + _ligne.strip())
                    if _ligne.startswith('EXTRAS_NOUVEAU'):
                        try:
                            if int(_ligne.split()[-1]) > 0:
                                changed = True
                        except Exception:
                            pass
    except Exception as e:
        log("Récolte extras interrompue (%s) — nouvel essai au prochain passage." % e)
    # Elisa's Addictions (site de la propriétaire) : fiches séries FR — synopsis,
    # casting et titres pour enrichir les fiches existantes (borné en temps).
    try:
        if _reste_pass() > 120 and _elisa_collecte():
            changed = True
    except Exception as e:
        log("Récupération Elisa interrompue (%s) — nouvel essai au prochain passage." % e)
    # Scanner web : découverte de nouvelles séries sur les sources du web
    # (TVMaze, DiziLuma, Elisa, AHS, actualités) — enregistrement des inconnues,
    # enquête TVMaze + chaîne officielle, ajout auto si prête. Borné (4 enquêtes).
    try:
        if _reste_pass() > 150:
            _aj_scan = _web_scanner(env)
            if _aj_scan:
                changed = True
                log(f"[scanner-web] {_aj_scan} nouvelle(s) série(s) ajoutée(s) au catalogue ce passage.")
    except Exception as e:
        log("Scanner web interrompu (%s) — nouvel essai au prochain passage." % e)
    # Bientôt en production : affiches + résumés FR des séries annoncées (auto).
    try:
        if _reste_pass() > 90 and enrichit_veille():
            changed = True
    except Exception as e:
        log("Enrichissement de la veille interrompu (%s) — nouvel essai au prochain passage." % e)
    # Fil d'actualité des séries annoncées : TVMaze (casting/affiche/première)
    # + pages d'actualité (Dizilah, Birsen Altuntaş), dédupliqué, à chaque passage.
    try:
        if _reste_pass() > 90 and enrichit_actu():
            changed = True
    except Exception as e:
        log("Fil d'actualité interrompu (%s) — nouvel essai au prochain passage." % e)
    # Reconstruire à chaque passage : un changement de build_site.py doit être
    # publié même sans nouvel épisode (sinon le site en ligne reste figé).
    # Le modèle complet est photographié AVANT régénération : le générateur ne
    # produit que la base du site, le modèle réinjecte affiches + page Séries.
    _builder_v3 = os.path.join(BASE, 'build_site_v3.py')
    _mode_v3 = os.path.exists(_builder_v3)
    modele_txt = None if _mode_v3 else _texte_modele()
    _builder = _builder_v3 if _mode_v3 else os.path.join(BASE, 'build_site.py')
    b = subprocess.run([sys.executable, _builder],
                       capture_output=True, text=True, cwd=BASE, timeout=240)
    log("Site régénéré (" + ("v3" if _mode_v3 else "classique") + ") : " + (b.stdout.strip().splitlines() or ['(sans sortie)'])[-1])
    if b.returncode != 0:
        log(f"ERREUR générateur ({os.path.basename(_builder)}) : {b.stderr[-2000:]}")
        return 1
    # Modèle complet : recoudre les données fraîches dans le modèle (affiches,
    # page Séries, badges manquants) pour ne jamais les perdre.
    try:
        applique_modele(modele_txt)
    except Exception as e:
        log(f"Restauration du modèle ignorée ({e}) — le site reste tel que régénéré.")
    # Affiches : préserver celles du site précédent et ajouter celles des
    # séries automatiques (champ 'affiche'), pour que chaque série garde sa
    # belle affiche, bien placée, partout sur le site, passage après passage.
    try:
        if inject_affiches():
            changed = True
            log("Affiches automatiques injectées dans le site régénéré.")
    except Exception as e:
        log(f"Injection des affiches ignorée ({e}) — le site reste tel que régénéré.")
    # Page Séries : la grille statique du modèle (28 affiches figées) est
    # reconstruite depuis les données fraîches — sinon les séries ajoutées
    # automatiquement restent invisibles sur cette page (capture 27/12).
    try:
        if _maj_grille_series():
            changed = True
    except Exception as e:
        log(f"Régénération de la page Séries ignorée ({e}) — la grille reste telle quelle.")
    # Modules d'accueil (Nouveautés / Prochainement) synchronisés avec
    # les données fraîches du site, à chaque passage.
    try:
        if maj_modules_accueil():
            changed = True
    except Exception as e:
        log("Synchronisation des modules d'accueil interrompue (%s) — nouvel essai au prochain passage." % e)
    # Thème v42 (29/12) : appliqué au site régénéré à chaque passage pour ne
    # plus être écrasé par la régénération (le dépôt manuel dans public/ l'était).
    try:
        if not _mode_v3 and applique_theme_v42(os.path.join(BASE, 'site', 'index.html')):
            changed = True
    except Exception as e:
        log(f"Thème v42 ignoré ({e}) — le site reste tel que régénéré.")
    # Refonte v2 (29/12) : accueil épurée + navigation unifiée, après le thème.
    try:
        if not _mode_v3 and applique_refonte_v2(os.path.join(BASE, 'site', 'index.html')):
            changed = True
    except Exception as e:
        log(f"Refonte v2 ignorée ({e}) — le site reste tel que régénéré.")
    if changed:
        rec = deploy()
        if rec and rec.get('url'):
            log(f"Site redéployé automatiquement : {rec['url']} (expire le {rec.get('expires_at')})")
    else:
        log("Aucun nouvel épisode — site régénéré à l'identique.")
    # Découverte hebdomadaire : lancée en début de passage (voir plus haut).    return 0

def run_loop():
    """Boucle de veille : un passage, puis attente jusqu'au prochain contrôle,
    calculée d'après les dates de diffusion des épisodes suivis (voir
    compute_sleep_seconds) — contrôles toutes les 30 min le jour de diffusion."""
    log("Boucle de veille démarrée : les recherches suivent les dates de diffusion des épisodes.")
    while True:
        try:
            main()
        except Exception as e:
            log(f"Passage interrompu ({e}) — reprise automatique au prochain contrôle.")
        try:
            secs, raison = compute_sleep_seconds(_tracked_list())
        except Exception:
            secs, raison = 21600, "rythme normal (6 h)"
        log(f"Prochain contrôle dans {max(1, secs // 60)} min — {raison}.")
        time.sleep(secs)

if __name__ == '__main__':
    if '--ci' in sys.argv:
        CI_MODE = True
        os.environ['MA_MINETTE_CI'] = '1'
        sys.exit(main())
    elif '--loop' in sys.argv:
        run_loop()
    else:
        sys.exit(main())
