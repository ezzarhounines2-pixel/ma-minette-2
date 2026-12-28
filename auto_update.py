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
    """[(numéro, datetime de diffusion UTC ou None, date de diffusion)] pour une série TVMaze."""
    url = f'https://api.tvmaze.com/shows/{show_id}/episodes'
    req = urllib.request.Request(url, headers={'User-Agent': 'MaMinetteAutoUpdate/1.0'})
    with urllib.request.urlopen(req, timeout=60) as r:
        eps = json.load(r)
    out = []
    for e in eps:
        if e.get('number'):
            out.append((int(e['number']), _parse_stamp(e.get('airstamp')),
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

def find_episode(n, env, title, channel=None):
    """Cherche l'épisode n complet. Retourne (version intégrable ou None,
    meilleure version officielle mais non intégrable ou None).
    Les requêtes sont élargies une à une jusqu'à trouver une version intégrable ;
    si aucune n'est intégrable, le réessai aura lieu au prochain passage."""
    seen = {}
    external = None
    for q in episode_queries(title, n, channel):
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
    changed = False
    for n in missing:
        key = f"{slug}-{n}"
        st = retry.get(key, {})
        tentatives = int(st.get('tentatives', 0)) + 1
        retry[key] = {'tentatives': tentatives, 'dernier': today_iso}
        _save_retry(retry)
        deja_present = known.get(str(n))
        log(f"  « {title} » épisode {n} détecté (tentative n°{tentatives}) : "
            f"recherche de la vidéo officielle" + (f" sur {channel}…" if channel else "…"))
        embed, external = find_episode(n, env, title, channel)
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
                f"la recherche de la version intégrable continue à chaque passage.")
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
    log("Passage de découverte de nouvelles séries turques…")
    try:
        r = subprocess.run([sys.executable, os.path.join(BASE, 'discover_series.py')],
                           capture_output=True, text=True, timeout=1700, cwd=BASE)
        for line in (r.stdout + r.stderr).splitlines()[-6:]:
            log("  [découverte] " + line)
    except Exception as e:
        log(f"Découverte interrompue ({e}) — nouvel essai au prochain passage.")
    try:
        with open(STAMP, 'w', encoding='utf-8') as f:
            f.write(now_paris().isoformat())
    except Exception:
        pass

def _tracked_list():
    tracked = [('Karakuyu', '96366', os.path.join(DATA, 'karakuyu-episodes.json'), 'Kanal D')]
    try:
        auto = json.load(open(os.path.join(DATA, 'auto-series.json'), encoding='utf-8'))
        for a in auto:
            if a.get('tvmaze_id'):
                tracked.append((a['titre'], str(a['tvmaze_id']),
                                os.path.join(DATA, a['file']), a.get('chaine')))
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

    ids_neuf = {s.get('id') for s in neuf if isinstance(s, dict)}
    for o in vieux:
        if isinstance(o, dict) and o.get('id') and o.get('id') not in ids_neuf:
            neuf.append(o)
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
PROBE_MAX = int(os.environ.get('MA_MINETTE_PROBE_MAX', '40') or '40')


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


def sonde_langues(env, max_n=None):
    """Sonde un lot d'épisodes sans diagnostic de sous-titres encore.

    Retourne le nombre de nouvelles pistes FR/SQ positives détectées.
    Le lot tourne dans la liste des épisodes en attente (rotation selon
    l'heure), pour ne jamais bloquer toujours sur les mêmes épisodes
    si le fichier de diagnostic ne peut pas être conservé d'un passage
    à l'autre.
    """
    if max_n is None:
        max_n = PROBE_MAX
    if max_n <= 0:
        return 0
    txt = _texte_modele()
    if not txt:
        return 0
    lg = _ligne_bloc(txt, 'SERIES')
    if not lg:
        return 0
    try:
        series = json.loads(lg.split(' = ', 1)[1][:-1])
    except Exception:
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
# ---------------------------------------------------------------------------
GEN_MAX = int(os.environ.get('MA_MINETTE_GEN_MAX', '25') or '25')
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
        for fmt in ('json3', 'vtt'):
            try:
                r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--skip-download',
                                    '--no-warnings', '--no-playlist',
                                    '--write-auto-subs', '--write-subs',
                                    '--sub-format', fmt, '--sub-langs', 'fr',
                                    '-o', gabarit, url],
                                   capture_output=True, text=True, timeout=120, env=env)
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


def genere_sous_titres(env, max_n=None):
    """Génère les fichiers FR maison manquants, par lot, à chaque passage.

    Couvre tous les épisodes du site (intégrés) et, automatiquement, les
    épisodes ajoutés ensuite. Retourne le nombre de fichiers générés.
    """
    if max_n is None:
        max_n = GEN_MAX
    if max_n <= 0:
        return 0
    txt = _texte_modele()
    if not txt:
        return 0
    lg = _ligne_bloc(txt, 'SERIES')
    if not lg:
        return 0
    try:
        series = json.loads(lg.split(' = ', 1)[1][:-1])
    except Exception:
        return 0
    diag_global = _diag_charge()
    il_y_a_30j = (now_paris().date() - timedelta(days=30)).isoformat()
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
            if diag is None:
                priorite = 0       # jamais diagnostiqué (nouvel épisode...)
            elif diag.get('fr'):
                priorite = 1       # piste FR connue, fichier à générer
            elif not diag.get('_sonde') or str(diag.get('_sonde')) < il_y_a_30j:
                priorite = 2       # négatif ancien : réessayer doucement
            else:
                continue
            a_faire.append((priorite, sid, e.get('n'), e.get('id'), diag))
    if not a_faire:
        log("Sous-titres maison : aucun fichier à générer (file vide).")
        return 0
    a_faire.sort(key=lambda x: x[0])
    selection = a_faire[:max_n]
    fichiers = 0
    modifies = False
    aujourdhui = now_paris().date().isoformat()
    for _prio, sid, n, vid, diag in selection:
        dest = os.path.join(_SOUS_DIR, '%s-%s.json' % (sid, n))
        etat, nb = _genere_fichier_fr(vid, env, dest)
        if etat == 'echec':
            log("  [sous-titres maison] %s ép.%s : YouTube a refusé — réessai au prochain passage." % (sid, n))
            continue
        entree = dict(diag or {})
        entree['_vu'] = True
        entree['_sonde'] = aujourdhui
        if etat == 'ok':
            entree.update({'fr': True, 'fr_kind': 'auto',
                           'fr_label': 'Sous-titres français automatiques disponibles',
                           'fr_note': '', '_fichier': True})
            fichiers += 1
            log("  [sous-titres maison] %s ép.%s : fichier FR généré (%d cues)." % (sid, n, nb))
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


def enrichit_veille():
    """Complète veille.json (affiche, résumé FR, première) via TVMaze.

    Retourne le nombre d'enrichissements effectués.
    """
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
                for champ in ('affiche', 'synopsis', 'premiere', 'chaine', 'tvmaze_id'):
                    if not existante.get(champ) and v_seed.get(champ):
                        existante[champ] = v_seed[champ]
                        changes += 1
                if not existante.get('genres') and v_seed.get('genres'):
                    existante['genres'] = v_seed['genres']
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
            riche = vus[cle]
            if (v.get('affiche') and not riche.get('affiche')) or (v.get('synopsis') and not riche.get('synopsis')):
                veille[cle] = v
                del veille[riche[0]]
                vus[cle] = (sid, v)
                changes += 1
            else:
                del veille[sid]
                changes += 1
        elif cle:
            vus[cle] = (sid, v)
    aujourdhui = now_paris().date().isoformat()
    for sid, v in veille.items():
        if not isinstance(v, dict):
            continue
        tid = v.get('tvmaze_id') or (sid if str(sid).isdigit() else None)
        show = _tvmaze_show(tid) if tid else None
        if not show:
            continue
        if not v.get('affiche'):
            img = (show.get('image') or {}).get('original')
            if img:
                v['affiche'] = img
                changes += 1
        if not v.get('premiere') and show.get('premiered'):
            v['premiere'] = show.get('premiered')
            changes += 1
        if not v.get('synopsis') and v.get('_synopsis_le') != aujourdhui:
            resume = re.sub('<[^>]+>', '', show.get('summary') or '').strip()
            resume = ' '.join(resume.split())
            v['_synopsis_le'] = aujourdhui  # un essai par jour, puis on retente demain
            if resume:
                fr = _traduit_fr(resume)
                if fr:
                    v['synopsis'] = fr[:600]
                    changes += 1
    if changes:
        with open(VEILLE_FILE, 'w', encoding='utf-8') as f:
            json.dump(veille, f, ensure_ascii=False, indent=1)
        log("Veille enrichie : %d complément(s) (affiches/résumés Prochainement)." % changes)
    return changes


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


def main():
    espace_ok = disk_guard()
    env = ensure_env()
    today_iso = now_paris().date().isoformat()
    tracked = _tracked_list()
    changed = False
    for title, show_id, path, channel in tracked:
        if track_one(title, show_id, path, today_iso, env, channel):
            changed = True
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
            r = subprocess.run([sys.executable, os.path.join(BASE, 'fetch_resumes.py'), *sl],
                               capture_output=True, text=True, timeout=900, cwd=BASE)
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
    # Sous-titres maison : génération des fichiers FR pour les épisodes
    # qui n'en ont pas encore — présents et futurs, automatiquement.
    try:
        _fichiers_st = genere_sous_titres(env)
        if _fichiers_st:
            changed = True
            log("Sous-titres maison : %d nouveau(x) fichier(s) — le site sera mis à jour." % _fichiers_st)
    except Exception as e:
        log("Génération des sous-titres maison interrompue (%s) — nouvel essai au prochain passage." % e)
    # Prochainement : affiches + résumés FR des séries annoncées (auto).
    try:
        if enrichit_veille():
            changed = True
    except Exception as e:
        log("Enrichissement de la veille interrompu (%s) — nouvel essai au prochain passage." % e)
    # Reconstruire à chaque passage : un changement de build_site.py doit être
    # publié même sans nouvel épisode (sinon le site en ligne reste figé).
    # Le modèle complet est photographié AVANT régénération : le générateur ne
    # produit que la base du site, le modèle réinjecte affiches + page Séries.
    modele_txt = _texte_modele()
    b = subprocess.run([sys.executable, os.path.join(BASE, 'build_site.py')],
                       capture_output=True, text=True, cwd=BASE, timeout=300)
    log("Site régénéré : " + (b.stdout.strip().splitlines() or ['(sans sortie)'])[-1])
    if b.returncode != 0:
        log(f"ERREUR build_site.py : {b.stderr[:400]}")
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
    # Modules d'accueil (Nouveautés / Prochainement) synchronisés avec
    # les données fraîches du site, à chaque passage.
    try:
        if maj_modules_accueil():
            changed = True
    except Exception as e:
        log("Synchronisation des modules d'accueil interrompue (%s) — nouvel essai au prochain passage." % e)
    if changed:
        rec = deploy()
        if rec and rec.get('url'):
            log(f"Site redéployé automatiquement : {rec['url']} (expire le {rec.get('expires_at')})")
    else:
        log("Aucun nouvel épisode — site régénéré à l'identique.")
    if espace_ok:
        maybe_run_discovery()
    else:
        log("Découverte sautée ce passage (garde-fou espace disque).")
    return 0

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
