#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Génère le site statique « Ma Minette » (site/index.html) à partir des cartographies vérifiées.
Relancer ce script après chaque mise à jour de donnees/*.json : python3 build_site.py"""
import json, os, re, hashlib, shutil, glob, subprocess, sys
from datetime import datetime, date, timedelta

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'donnees', '')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'site', 'index.html')
SW_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'site', 'sw.js')
# Environnement : 'test' uniquement sur la branche GitHub test (ou MA_MINETTE_ENV=test en local).
# Sur main / en local : comportement production inchangé, aucun bandeau.
ENVI_TEST = (os.environ.get('MA_MINETTE_ENV','').strip().lower() == 'test' or os.environ.get('GITHUB_REF_NAME','').strip().lower() == 'test')
def _lot_dezip():
    """Lot déposé en une fois : si lot-a-deposer.zip est à la racine du dépôt, le robot le dézippe
    lui-même dans donnees/ (mêmes noms de fichiers = écrasement), une seule fois par version du lot
    (marqueur donnees/.lot-applique, commité par le workflow avec donnees/). Sans ce fichier :
    aucun effet, build inchangé. build_site.py dans le lot est ignoré (déjà déposé à la racine)."""
    try:
        racine = os.path.dirname(os.path.abspath(__file__))
        lot = os.path.join(racine, 'lot-a-deposer.zip')
        if not os.path.isfile(lot):
            return
        with open(lot, 'rb') as _f:
            empreinte = hashlib.sha256(_f.read()).hexdigest()
        marqueur = os.path.join(racine, 'donnees', '.lot-applique')
        if os.path.isfile(marqueur):
            try:
                with open(marqueur, encoding='utf-8') as _f:
                    if _f.read().strip() == empreinte:
                        print(f"Lot déjà appliqué ({empreinte[:12]}…) : données inchangées.")
                        return
            except Exception:
                pass
        import zipfile
        applique = []
        os.makedirs(os.path.join(racine, 'donnees'), exist_ok=True)
        with zipfile.ZipFile(lot) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                nom = info.filename.replace('\\', '/')
                if nom == 'build_site.py':
                    continue
                if not (nom.startswith('donnees/') and nom.endswith('.json') and '/' not in nom[8:]):
                    continue
                dest = os.path.join(racine, 'donnees', os.path.basename(nom))
                with z.open(info) as src, open(dest, 'wb') as dst:
                    shutil.copyfileobj(src, dst)
                applique.append(os.path.basename(nom))
        with open(marqueur, 'w', encoding='utf-8') as _f:
            _f.write(empreinte + '\n')
        try:
            os.remove(lot)
        except OSError:
            pass
        print(f"Lot appliqué ({empreinte[:12]}…) : {', '.join(applique)}")
    except Exception as _e:
        print(f"Avertissement lot : {_e} (build continue avec les données actuelles)")
_lot_dezip()
SW_CONTENT = r'''/* Ma Minette — service worker : page en réseau d'abord, repli cache hors-ligne.
   Les vidéos YouTube (autre origine) ne sont jamais interceptées.
   v2 : purge de l'ancien cache v1 (anciennes versions bloquées sur les téléphones). */
const CACHE = 'ma-minette-v2';
const ASSETS = ['./', 'index.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-180.png'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});
self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (req.mode === 'navigate') {
    e.respondWith(
      fetch(req)
        .then(res => {
          const copy = res.clone();
          caches.open(CACHE).then(c => c.put('index.html', copy));
          return res;
        })
        .catch(() => caches.match('index.html'))
    );
    return;
  }
  e.respondWith(
    caches.match(req, { ignoreSearch: true }).then(hit =>
      hit || fetch(req).then(res => {
        const copy = res.clone();
        caches.open(CACHE).then(c => c.put(req, copy));
        return res;
      })
    )
  );
});
'''

def load(name):
    with open(BASE + name, encoding='utf-8') as f:
        return json.load(f)

def eps_from_dict(d):
    eps = []
    for k in sorted(d, key=lambda x: int(x)):
        v = d[k]
        mode = 'embed' if v.get('oembed') == 200 else 'external'
        eps.append({'n': int(k), 'id': v.get('id'), 'titre': v.get('titre') or '',
                    'duree': v.get('duree'), 'mode': mode})
    return eps

def S(id, titre, annees, chaine, genre, casting, synopsis, statut, c1, c2, episodes, badge=None, note=None, maj='2020-01-01', added=None):
    s = {'id': id, 'titre': titre, 'annees': annees, 'chaine': chaine, 'genre': genre,
         'casting': casting, 'synopsis': synopsis, 'statut': statut,
         'hue': [c1, c2], 'episodes': episodes, 'maj': maj}
    if badge: s['badge'] = badge
    if note: s['note'] = note
    if added: s['added'] = added
    return s

SERIES = [
    S('karakuyu', 'Karakuyu', '2026–', 'Kanal D', ['Drame', 'Romance'],
      'Özge Törer, Onur Tuna, Sermiyan Midyat',
      "Ferda, enseignante à Istanbul, hérite mystérieusement de terres dans le village de Karakuyu. "
      "Treize ans après avoir fui son village, elle doit y revenir affronter son passé et la famille Maranoğlu.",
      'En cours', '#7f1d1d', '#b45309',
      eps_from_dict(load('karakuyu-episodes.json')),
      badge='Nouveau', note="La suite chaque jeudi, dès la mise en ligne officielle.", maj='2026-12-24', added='2026-12-24'),
    S('fatmagul', 'Fatmagül’ün Suçu Ne ?', '2010–2012', 'Kanal D', ['Drame'],
      'Beren Saat, Engin Akyürek',
      "Jeune fiancée, Fatmagül est victime d’un crime terrible. Kerim, témoin innocent, est désigné coupable à sa place. "
      "Leur mariage forcé va lentement se transformer en une histoire d’amour et de réparation.",
      'Terminée', '#881337', '#be185d', eps_from_dict(load('fatmagul-episodes.json'))),
    S('askimemnu', 'Aşk-ı Memnu', '2008–2010', 'Kanal D', ['Drame', 'Romance'],
      'Beren Saat, Kıvanç Tatlıtuğ, Nebahat Çehre',
      "Bihter épouse Adnan, riche patriarche d’Istanbul. Mais son cœur la pousse vers Behlül, le neveu d’Adnan : "
      "un amour interdit et dévastateur se noue dans la maison des Ziyagil.",
      'Terminée', '#4c1d95', '#9d174d', eps_from_dict(load('askmemnu-episodes.json')),
      note="Épisodes 77 et 78 : ouverture sur la vidéo officielle YouTube (l’intégration y est bloquée par la chaîne)."),
    S('kara-sevda', 'Kara Sevda', '2015–2017', 'Star TV', ['Drame', 'Romance'],
      'Burak Özçivit, Neslihan Atagül',
      "Kemal, fils modeste d’un coiffeur, et Nihan, fille d’une riche famille, vivent un amour impossible. "
      "Cinq ans plus tard, Kemal revient fortune faite pour accomplir sa vengeance — et retrouver Nihan.",
      'Terminée', '#1e3a5f', '#0369a1', eps_from_dict(load('kara-sevda-episodes.json'))),
    S('erkenci-kus', 'Erkenci Kuş', '2018–2019', 'Star TV', ['Comédie romantique'],
      'Demet Özdemir, Can Yaman',
      "Sanem, plume pleine de rêves, est forcée de trouver un travail dans l’agence de publicité de Can, "
      "photographe aventurier. Entre quiproquos et étincelles, l’amour s’invite au bureau.",
      'Terminée', '#9d174d', '#db2777', eps_from_dict(load('erkenci-episodes.json')),
      note="Épisodes 1 à 25 en turc (chaîne officielle) ; épisodes 26 à 51 sous-titrés anglais (chaîne internationale officielle)."),
    S('kiralik-ask', 'Kiralık Aşk', '2015–2017', 'Star TV', ['Comédie romantique'],
      'Elçin Sangu, Barış Arduç',
      "Defne, chanteuse dans un café, accepte une mission impossible : séduire Ömer, héritier d’une marque de chaussures, "
      "pour sauver son frère endetté. Le faux amour devient très vite… vrai.",
      'Terminée', '#b45309', '#d97706', eps_from_dict(load('kiralik-ask-episodes.json')),
      note="Version internationale officielle, sous-titres anglais."),
    S('istanbullu-gelin', 'İstanbullu Gelin', '2017–2019', 'Star TV', ['Drame', 'Romance'],
      'Özcan Deniz, Aslı Enver',
      "Süreyya, chanteuse sans le sou, rencontre Faruk, héritier d’une puissante famille de Bursa. "
      "Leur mariage va se heurter aux traditions, aux secrets de famille et à une belle-mère redoutable.",
      'Terminée', '#065f46', '#059669', eps_from_dict(load('istanbullu-gelin-episodes.json'))),
    S('ezel', 'Ezel', '2009–2011', 'ATV', ['Drame', 'Thriller'],
      'Kenan İmirzalıoğlu, Cansu Dere, Yiğit Özşener',
      "Trahi par ses meilleurs amis, Ömer ressort de prison sous un nouveau visage et une nouvelle identité : Ezel. "
      "Son plan de vengeance est d’une précision diabolique.",
      'Terminée', '#111827', '#374151', eps_from_dict(load('ezel-episodes.json'))),
    S('vatanim-sensin', 'Vatanım Sensin', '2016–2018', 'Kanal D', ['Drame', 'Historique'],
      'Halit Ergenç, Bergüzar Korel',
      "Pendant la guerre d’indépendance turque, le commandant Cevdet, infiltré chez l’occupant grec, doit cacher la vérité "
      "à sa propre famille. Un destin familial bouleversant sur fond d’histoire.",
      'Terminée', '#7c2d12', '#c2410c', eps_from_dict(load('vatanim-sensin-episodes.json'))),
    S('anne', 'Anne', '2016–2017', 'Star TV', ['Drame'],
      'Cansu Dere, Vahide Perçin',
      "Zeynep, institutrice nouvellement arrivée dans un petit village, remarque les blessures de sa petite élève Melek. "
      "Elle décide de la sauver… et Melek devient sa fille de cœur.",
      'Terminée', '#831843', '#c026d3', eps_from_dict(load('anne-episodes.json'))),
    S('siyah-beyaz-ask', 'Siyah Beyaz Aşk', '2017–2018', 'Kanal D', ['Drame', 'Romance'],
      'İbrahim Çelikkol, Birce Akalay',
      "Aslı, jeune chirurgienne, est contrainte d’épouser Ferhat, un tueur au service d’un milieu criminel. "
      "Du noir et blanc du destin naît une passion inattendue.",
      'Terminée', '#312e81', '#6d28d9', eps_from_dict(load('siyah-beyaz-ask-episodes.json'))),
    S('icerde', 'İçerde', '2016–2017', 'Show TV', ['Policier', 'Drame'],
      'Çağatay Ulusoy, Aras Bulut İynemli',
      "Séparés enfants, deux frères sont devenus ennemis sans le savoir : Sarp infiltré dans la mafia, "
      "Mert infiltré dans la police. Leurs missions les mèneront face à face.",
      'Terminée', '#164e63', '#0e7490', eps_from_dict(load('icerde-episodes.json'))),
    S('dolunay', 'Dolunay', '2017', 'Star TV', ['Comédie romantique'],
      'Özge Gürel, Can Yaman',
      "Nazlı, jeune chef cuisinière pleine de caractère, est engagée par Ferhat, homme d’affaires inflexible et riche. "
      "Leur cohabitation forcée tourne vite à la comédie… puis aux sentiments.",
      'Terminée', '#7e22ce', '#a21caf', eps_from_dict(load('dolunay-episodes.json'))),
]

# --- Séries ajoutées automatiquement (discover_series.py -> donnees/auto-series.json) ---
AUTO_FILE = os.path.join(BASE, 'auto-series.json')
if os.path.exists(AUTO_FILE):
    try:
        _auto = json.load(open(AUTO_FILE, encoding='utf-8'))
        _new = []
        for _a in _auto:
            _eps = eps_from_dict(load(_a['file']))
            _note = _a.get('note')
            if _eps:
                _by = {e['n']: e for e in _eps}
                _manq = [n for n in range(1, max(_by) + 1)
                         if n not in _by or _by[n]['mode'] != 'embed']
                if _manq and not (_note and 'incomplète' in _note):
                    _stip = ("⚠️ Attention : série incomplète — épisode(s) "
                             + ', '.join(map(str, _manq))
                             + " non disponible(s) dans le lecteur intégré.")
                    _note = _stip + (' ' + _note if _note else '')
            _new.append(S(_a['slug'], _a['titre'], _a['annees'], _a['chaine'], _a['genre'],
                          _a['casting'], _a['synopsis'], _a['statut'], _a['hue'][0], _a['hue'][1],
                          _eps, badge=_a.get('badge'), note=_note,
                          maj=_a.get('maj') or _a.get('added') or '2026-12-24', added=_a.get('added')))
        SERIES[1:1] = _new
    except Exception as _e:
        print('(auto-series ignoré :', _e, ')')

TEMPLATE = r"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#141414">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Ma Minette">
<meta name="description" content="Ma Minette — séries turques, épisodes en français quand ils sont disponibles, sous-titres français et résumés en français.">
<meta property="og:locale" content="fr_FR">
<meta property="og:title" content="Ma Minette — Séries turques">
<meta property="og:description" content="Séries turques en français sous-titré quand c’est disponible, avec résumés en français.">
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" href="icon-192.png" sizes="192x192" type="image/png">
<link rel="apple-touch-icon" href="icon-180.png">
<title>Ma Minette — Séries turques</title>
<style>
:root{
  --bg:#141414; --card:#1f1f1f; --ink:#ffffff; --muted:#b3b3b3;
  --accent:#8e3b46; --accent-dark:#6f2b35; --accent-soft:#2b1a1f;
  --border:#2e2e2e; --radius:8px; --shadow:0 8px 26px rgba(0,0,0,.45);
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
  background:radial-gradient(1200px 520px at 50% -140px,#f9e3ec 0%,var(--bg) 58%);color:var(--ink);font-size:18px;line-height:1.5}
button{font:inherit;cursor:pointer}
button,a{-webkit-tap-highlight-color:transparent}
button{touch-action:manipulation}
::selection{background:var(--accent-soft)}
.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px;border-radius:8px}
header.top{position:sticky;top:0;z-index:20;background:rgba(255,255,255,.92);backdrop-filter:blur(8px);
  border-bottom:1px solid var(--border)}
.top-in{max-width:1120px;margin:auto;padding:10px 16px;display:flex;align-items:center;gap:14px;flex-wrap:wrap}
.logo{display:flex;align-items:center;gap:10px;background:none;border:none;padding:0;color:var(--ink);text-align:left}
.logo .heart{width:44px;height:44px;border-radius:14px;background:linear-gradient(135deg,var(--accent),#590d22);
  color:#fff;display:grid;place-items:center;font-size:24px;flex:none}
.logo b{font-size:26px;letter-spacing:-.02em;display:block;line-height:1.05}
.logo small{color:var(--muted);font-size:14px;display:block}
.search{flex:0 1 230px;max-width:230px;position:relative}
.search input{width:100%;height:46px;border-radius:999px;border:2px solid var(--border);background:#fff;
  padding:0 14px 0 40px;font-size:17px;color:var(--ink)}
.search input:focus{border-color:var(--accent);outline:none;box-shadow:0 0 0 4px rgba(164,19,60,.16)}
.search span{position:absolute;left:14px;top:50%;transform:translateY(-50%);font-size:20px;pointer-events:none}
main{max-width:1120px;margin:auto;padding:22px 18px 60px}
h1{font-size:clamp(28px,4.5vw,40px);margin:6px 0 4px;letter-spacing:-.02em}
h2{font-size:clamp(24px,3.5vw,32px);margin:4px 0 6px;letter-spacing:-.01em}
.lead{color:var(--muted);margin:0 0 20px;font-size:18px}
.hidden{display:none!important}
.section-title{font-size:24px;margin:28px 0 12px}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:10px;min-height:56px;padding:12px 26px;
  border-radius:999px;border:2px solid var(--accent);background:var(--accent);color:#fff;font-weight:700;
  font-size:18px;text-decoration:none}
.btn:hover{background:var(--accent-dark)}
.btn.ghost{background:#fff;color:var(--accent)}
.btn.ghost:hover{background:var(--accent-soft)}
.btn:disabled{opacity:.55;cursor:default}
.btn:disabled:hover{background:var(--accent)}
.btn.ghost:disabled:hover{background:#fff}
.resume{width:100%;text-align:left;display:flex;align-items:center;gap:16px;background:linear-gradient(120deg,var(--accent),#590d22);
  color:#fff;border:none;border-radius:var(--radius);padding:18px 22px;margin-bottom:22px;box-shadow:var(--shadow);min-height:72px}
.resume b{font-size:20px;display:block}
.resume small{opacity:.85;display:block;font-size:15px}
.resume .play{width:52px;height:52px;flex:none;border-radius:50%;background:#fff;color:var(--accent);
  display:grid;place-items:center;font-size:22px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:20px}
.card{background:var(--card);border:1px solid var(--border);border-radius:var(--radius);overflow:hidden;
  text-align:left;padding:0;box-shadow:var(--shadow);color:var(--ink);width:100%;transition:transform .18s ease,box-shadow .18s ease}
.poster{aspect-ratio:16/9;position:relative;display:grid;place-items:center;color:#fff;overflow:hidden}
.poster .initial{font-size:64px;font-weight:800;opacity:.9;text-shadow:0 2px 18px rgba(0,0,0,.35)}
.poster img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;transition:transform .35s ease}
.badge{position:absolute;top:12px;left:12px;background:rgba(255,255,255,.95);color:var(--accent-dark);
  font-weight:800;font-size:14px;padding:5px 12px;border-radius:999px;z-index:2;box-shadow:0 2px 8px rgba(0,0,0,.18)}
.badge.encours{background:#fff;color:#92400e}
.card .body{padding:16px 18px 18px}
.card h3,.card .card-title{margin:0 0 4px;font-size:22px;line-height:1.2;display:block}
.card .meta{color:var(--muted);font-size:15px;margin:0}
.card .resumechip{margin-top:10px;display:inline-block;background:var(--accent-soft);color:var(--accent-dark);
  font-weight:700;font-size:14px;padding:5px 12px;border-radius:999px}
.noresult{background:#fff;border:1px dashed var(--border);border-radius:var(--radius);padding:34px 22px;text-align:center;color:var(--muted)}
.series-head{display:flex;gap:22px;flex-wrap:wrap;align-items:flex-start;margin-top:16px}
.series-poster{width:min(340px,100%);aspect-ratio:16/10;border-radius:var(--radius);position:relative;overflow:hidden;
  display:grid;place-items:center;color:#fff;flex:none;box-shadow:var(--shadow)}
.series-poster .initial{font-size:84px;font-weight:800;opacity:.9;text-shadow:0 2px 18px rgba(0,0,0,.35)}
.series-poster img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.series-info{flex:1 1 320px;min-width:260px}
.tags{display:flex;gap:8px;flex-wrap:wrap;margin:8px 0 12px}
.tag{background:var(--accent-soft);color:var(--accent-dark);font-weight:700;font-size:14px;padding:5px 13px;border-radius:999px}
.tag.ok{background:#e7f6ec;color:#166534}
.tag.complet{background:#e7f6ec;color:#166534}
.tag.encours{background:#fef3c7;color:#92400e}
.tag.incomplet{background:#fde8e8;color:#991b1b}
.card .dispo{margin:8px 0 0;font-weight:700;font-size:14px}
.card .dispo.complet{color:#166534}
.card .dispo.encours{color:#92400e}
.card .dispo.incomplet{color:#991b1b}
.catnav{border-top:1px solid var(--border)}
.catnav-in{max-width:1120px;margin:auto;padding:8px 16px;display:flex;align-items:center;gap:10px}
.catmenu{display:flex;gap:6px;overflow-x:auto;flex:1 1 auto;min-width:0;scrollbar-width:none}
.catmenu::-webkit-scrollbar{display:none}
.catbtn{flex:none;border:2px solid var(--border);background:#fff;color:var(--ink);border-radius:999px;padding:8px 14px;font-weight:700;font-size:15px;min-height:44px;white-space:nowrap}
.catbtn:hover{border-color:var(--accent)}
.catbtn.active{background:var(--accent);border-color:var(--accent);color:#fff}
.top10bar{background:linear-gradient(90deg,var(--accent-dark),var(--accent));color:#fff;padding:8px 10px}
.top10-window{overflow-x:auto;overflow-y:hidden;scroll-snap-type:x proximity;cursor:grab;scrollbar-width:none;-webkit-mask-image:linear-gradient(90deg,transparent,#000 18px,#000 calc(100% - 18px),transparent);mask-image:linear-gradient(90deg,transparent,#000 18px,#000 calc(100% - 18px),transparent)}
.top10-window::-webkit-scrollbar{display:none}
.top10-window.dragging{cursor:grabbing;scroll-snap-type:none}
.majbar{background:rgba(0,0,0,.30);border-top:1px solid rgba(255,255,255,.25);padding:6px 12px;font-size:13.5px;text-align:center}
.majbar:empty{display:none}
.majbar b{color:#ffe08a}
.top10-track{display:flex;align-items:center;width:max-content}
.top10-item{flex:none;width:132px;margin-right:10px;background:none;border:none;padding:0;cursor:pointer;color:#fff;font:inherit;scroll-snap-align:start;user-select:none;-webkit-user-select:none}
.t10-imgwrap{position:relative;display:block;width:132px;height:76px;border-radius:12px;overflow:hidden;background:#3a2430;box-shadow:0 3px 10px rgba(0,0,0,.35)}
.top10-item img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;pointer-events:none}
.t10-init{position:absolute;inset:0;display:grid;place-items:center;font-size:36px;font-weight:800;color:#fff;opacity:.9}
.top10-cap{display:block;padding:5px 2px 1px;text-align:center}
.top10-cap b{display:block;font-size:13px;font-weight:700;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
@media (max-width:620px){
  .top10-item{width:112px}
  .t10-imgwrap{width:112px;height:64px}
}
.cattiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;margin:22px 0 8px}
.cattile{text-align:left;background:var(--card);border:2px solid var(--border);border-radius:var(--radius);padding:20px;color:var(--ink);box-shadow:var(--shadow);display:flex;flex-direction:column;gap:6px;min-height:128px}
.cattile:hover{border-color:var(--accent)}
.cattile .t-ic{font-size:30px}
.cattile b{font-size:22px}
.cattile small{color:var(--muted);font-size:15px;line-height:1.45}
.cattile .t-count{margin-top:auto;font-weight:800;color:var(--accent-dark);font-size:15px}
.upcard{background:var(--card);border:2px dashed var(--border);border-radius:var(--radius);overflow:hidden;color:var(--ink)}
.upcard .body{padding:16px 18px 18px}
.upcard .card-title{margin:0 0 4px;font-size:22px;line-height:1.2;display:block}
.upcard .soondate{color:var(--accent-dark);font-weight:800;font-size:15px;margin:8px 0 0}
.upcard .note2{color:var(--muted);font-size:14px;margin:6px 0 0}
.synopsis{font-size:19px;line-height:1.55;max-width:68ch}
.infolist{display:grid;grid-template-columns:max-content 1fr;gap:6px 18px;margin:14px 0 18px;font-size:16px}
.infolist dt{color:var(--muted);font-weight:700}
.infolist dd{margin:0}
.note{background:#fff;border:1px solid var(--border);border-left:6px solid var(--accent);border-radius:12px;
  padding:12px 16px;font-size:15px;color:var(--muted);margin:14px 0}
.eps-head{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap;margin:26px 0 12px}
.eps-head h3{margin:0;font-size:24px}
.eps-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(98px,1fr));gap:12px}
.epbtn{background:#fff;border:2px solid var(--border);border-radius:16px;min-height:88px;padding:12px 6px;
  display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;color:var(--ink);position:relative}
.epbtn:hover{border-color:var(--accent)}
.epbtn .num{font-size:28px;font-weight:800;line-height:1}
.epbtn .dur{font-size:14px;color:var(--muted)}
.epbtn .tick{position:absolute;top:7px;right:10px;color:var(--accent);font-weight:900;font-size:15px}
.epbtn.external{border-style:dashed;background:var(--accent-soft)}
.epbtn.external .dur{color:var(--accent-dark);font-weight:700}
.epbtn.current{border-color:var(--accent);background:var(--accent-soft);box-shadow:inset 0 0 0 2px var(--accent)}
.epbtn.current .num{color:var(--accent-dark)}
.watch-title{margin-top:14px}
.watch-title .orig{color:var(--muted);font-size:15px;margin:2px 0 0;word-break:break-word}
.ep-resume{background:#fff;border:1px solid var(--border);border-left:6px solid var(--accent);border-radius:var(--radius);padding:18px 20px;margin-top:16px;box-shadow:var(--shadow)}
.ep-resume h3{margin:0 0 8px;font-size:20px}
.ep-resume p{margin:0;font-size:17px;line-height:1.55}
.ep-resume .src{margin-top:10px;font-size:14px;color:var(--muted)}
.epbtn .hasres{position:absolute;top:6px;left:8px;font-size:13px}
.player-wrap{margin-top:16px;background:#000;border-radius:var(--radius);overflow:hidden;box-shadow:var(--shadow);
  aspect-ratio:16/9}
.player-wrap iframe{width:100%;height:100%;border:0;display:block}
.controls{display:flex;gap:12px;flex-wrap:wrap;margin-top:16px}
.controls .btn{flex:1 1 180px}
.ext-notice{background:#fff;border:1px solid var(--border);border-radius:var(--radius);padding:26px 22px;text-align:center}
.ext-notice .big{font-size:52px}
footer{max-width:1120px;margin:auto;padding:0 18px 40px;color:var(--muted);font-size:14px}
.backlink{background:none;border:none;color:var(--accent);font-weight:800;font-size:18px;padding:12px 18px 12px 6px;min-height:52px}
@media (max-width:620px){
  .top-in{padding:10px 14px}.controls{flex-direction:column}.controls .btn{width:100%}#startBtn{width:100%}.logo b{font-size:22px}.logo .heart{width:38px;height:38px;font-size:20px}.logo small{display:none}.catbtn{padding:8px 11px;font-size:14px}.catnav-in{padding:8px 10px;gap:8px}
  .grid{grid-template-columns:repeat(auto-fill,minmax(165px,1fr));gap:14px}
  .card h3,.card .card-title,.upcard .card-title{font-size:18px}
  .search{flex:0 1 140px;min-width:92px;max-width:150px}
  .series-poster{width:100%}
  .infolist{grid-template-columns:1fr;gap:2px}
  .infolist dd{margin-bottom:8px}
}
@media (prefers-reduced-motion:no-preference){html{scroll-behavior:smooth}
.card:hover{transform:translateY(-3px);box-shadow:0 14px 34px rgba(80,20,50,.16)}
.card:hover .poster img{transform:scale(1.04)}}
.top10-window:focus-visible{outline-color:#fff}
@media (prefers-reduced-motion:reduce){*{transition:none!important}.top10-track{animation:none}.top10-window{overflow-x:auto}}
/* ===== Thème « cinéma » (inspiré Netflix) ===== */
body{background:#141414;-webkit-font-smoothing:antialiased}
header.top{background:rgba(20,20,20,.96);border-bottom:1px solid #262626}
.logo .heart{background:linear-gradient(135deg,#8e3b46,#5f2733);border-radius:8px}
.logo b{font-weight:900;letter-spacing:.01em}
.catnav{border-top-color:#262626}
.catbtn{background:transparent;border-color:transparent;color:#b3b3b3;border-radius:6px;font-weight:600}
.catbtn:hover{color:#fff;border-color:transparent}
.catbtn.active{background:#8e3b46;border-color:#8e3b46;color:#fff;font-weight:800}
.search input{background:#262626;border-color:#4d4d4d;color:#fff;border-radius:6px}
.search input::placeholder{color:#b3b3b3}
.search input:focus{border-color:#8e3b46;box-shadow:0 0 0 3px rgba(142,59,70,.35)}
.btn{border-radius:6px;border-color:#8e3b46;background:#8e3b46}
.btn:hover{background:#a34a56}
.btn.ghost{background:rgba(109,109,110,.7);border-color:transparent;color:#fff}
.btn.ghost:hover{background:rgba(109,109,110,.45)}
.btn:disabled:hover{background:#8e3b46}
.btn.ghost:disabled:hover{background:rgba(109,109,110,.7)}
.card{background:#1f1f1f;border-color:#262626;box-shadow:0 4px 18px rgba(0,0,0,.35)}
.card .meta{color:#b3b3b3}
.card .dispo.complet{color:#46d369}
.card .dispo.encours{color:#f5c518}
.card .dispo.incomplet{color:#d29aa2}
.resumechip{background:#2b1a1f;color:#fff}
.resume{background:linear-gradient(120deg,#8e3b46,#5f2733)}
.tag{background:#2a2a2a;color:#fff}
.tag.ok,.tag.complet{background:#0f2d1a;color:#46d369}
.tag.encours{background:#332a06;color:#f5c518}
.tag.incomplet{background:#3d0a0d;color:#d29aa2}
.badge{color:#6f2b35}
.badge.encours{color:#92400e}
.top10bar{background:#000}
.majbar{background:#1c1c1c}
.majbar b{color:#ffb347}
.t10-imgwrap{background:#262626;border-radius:6px}
.note{background:#1f1f1f;border-color:#2e2e2e;border-left-color:#8e3b46;color:#d9d9d9}
.epbtn{background:#1f1f1f;border-color:#333;border-radius:8px;color:#fff}
.epbtn:hover{border-color:#8a8a8a}
.epbtn .tick{color:#46d369}
.epbtn.external{background:#262626;border-color:#555}
.epbtn.current{background:#2b1a1f;box-shadow:inset 0 0 0 2px #8e3b46}
.epbtn.current .num{color:#d29aa2}
.ep-resume{background:#1f1f1f;border-color:#2e2e2e;border-left-color:#8e3b46}
.ext-notice{background:#1f1f1f;border-color:#2e2e2e}
.noresult{background:#1f1f1f;border-color:#333}
.backlink{color:#e5e5e5}
.backlink:hover{color:#fff;text-decoration:underline}
.cattile{background:#1f1f1f;border-color:#262626}
.cattile .t-count{color:#d29aa2}
.upcard{background:#1f1f1f;border-color:#3a3a3a}
.upcard .soondate{color:#d29aa2}
footer{border-top:1px solid #262626;padding-top:18px}
.series-poster{width:min(440px,100%);aspect-ratio:16/9}
.synopsis{color:#e5e5e5}
.player-wrap{border:1px solid #262626}
.progbar{position:absolute;left:0;right:0;bottom:0;height:5px;background:rgba(255,255,255,.35);z-index:3}
.progbar i{display:block;height:100%;background:#8e3b46}
.hero{position:relative;border-radius:12px;overflow:hidden;min-height:400px;display:flex;align-items:flex-end;margin:0 0 6px;background:#000;box-shadow:var(--shadow)}
.hero-bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.hero-shade{position:absolute;inset:0;background:linear-gradient(90deg,rgba(0,0,0,.80) 0%,rgba(0,0,0,.38) 55%,rgba(0,0,0,.08) 100%),linear-gradient(0deg,#141414 0%,rgba(20,20,20,0) 48%)}
.hero-in{position:relative;padding:clamp(18px,4vw,44px);max-width:660px}
.hero-kicker{color:#ff4d4d;font-weight:800;letter-spacing:.14em;font-size:13px;margin:0 0 8px}
.hero-title{font-size:clamp(30px,6vw,54px);font-weight:900;line-height:1.02;margin:0 0 10px;text-shadow:0 2px 14px rgba(0,0,0,.65)}
.hero-meta{color:#e5e5e5;font-weight:700;margin:0 0 8px;font-size:16px}
.hero-syn{display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;color:#d9d9d9;font-size:16px;line-height:1.45;margin:0 0 18px;max-width:56ch}
.hero-btns{display:flex;gap:10px;flex-wrap:wrap}
.nbtn{display:inline-flex;align-items:center;justify-content:center;gap:10px;min-height:52px;padding:10px 26px;border-radius:6px;font-size:18px;font-weight:800;border:none}
.nbtn.primary{background:#fff;color:#000}
.nbtn.primary:hover{background:rgba(255,255,255,.75)}
.nbtn.ghost{background:rgba(109,109,110,.7);color:#fff}
.nbtn.ghost:hover{background:rgba(109,109,110,.45)}
.nrow{margin:26px 0 4px}
.nrow-head{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin-bottom:6px}
.nrow-head h2{font-size:21px;margin:0}
.seeall{background:none;border:none;color:#b3b3b3;font-weight:700;font-size:15px;min-height:44px;padding:6px 4px;flex:none}
.seeall:hover{color:#fff;text-decoration:underline}
.nrow-window{overflow-x:auto;scroll-snap-type:x proximity;scrollbar-width:none;-webkit-mask-image:linear-gradient(90deg,transparent,#000 14px,#000 calc(100% - 14px),transparent);mask-image:linear-gradient(90deg,transparent,#000 14px,#000 calc(100% - 14px),transparent)}
.nrow-window::-webkit-scrollbar{display:none}
.nrow-track{display:flex;gap:10px;width:max-content;padding:6px 2px 12px}
.nrow .card,.nrow .upcard{flex:0 0 252px;width:252px;scroll-snap-align:start}
@media (max-width:620px){
  .hero{min-height:330px}
  .nrow .card,.nrow .upcard{flex-basis:168px;width:168px}
  .nrow-head h2{font-size:18px}
}
@media (hover:hover) and (prefers-reduced-motion:no-preference){
  .card:hover{transform:scale(1.035);box-shadow:0 16px 38px rgba(0,0,0,.6)}
  .card:hover .poster img{transform:scale(1.07)}
  .nrow .card:hover{position:relative;z-index:3}
}


/* ===== Typographie : hiérarchie resserrée, alignements, relief ===== */
h1{font-size:clamp(24px,3.5vw,32px);letter-spacing:-.01em;text-wrap:balance}
h2{font-size:clamp(20px,3vw,26px);text-wrap:balance}
.logo b{font-size:24px}
.hero{min-height:340px}
.hero-title{font-size:clamp(26px,4.5vw,40px);line-height:1.08;text-shadow:0 3px 18px rgba(0,0,0,.65),0 1px 4px rgba(0,0,0,.5)}
.hero-kicker{font-size:12px}
.hero-meta{font-size:15px;text-shadow:0 1px 6px rgba(0,0,0,.7)}
.hero-syn{font-size:15.5px;line-height:1.5;text-shadow:0 1px 5px rgba(0,0,0,.55)}
.hero-in{padding:clamp(16px,3.5vw,36px);text-align:left}
.card h3,.card .card-title,.upcard .card-title{font-size:19px;line-height:1.25;text-wrap:balance}
.card .body,.upcard .body{padding:13px 15px 15px}
.card .meta{font-size:14px;line-height:1.4}
.card{box-shadow:0 10px 26px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,255,255,.06)}
.poster .initial,.series-poster .initial,.t10-init{text-shadow:0 2px 10px rgba(0,0,0,.55),0 0 2px rgba(0,0,0,.4)}
.synopsis{font-size:17.5px;line-height:1.52;max-width:64ch}
.lead{font-size:17px;margin-bottom:14px}
.section-title{font-size:21px}
.nrow{margin:20px 0 2px}
.nrow-head h2{font-size:19px}
main{padding-top:16px}
.eps-head h3{font-size:21px}
.epbtn .num{font-size:25px}
.ep-resume h3{font-size:18px}
.resume b{font-size:18px}
.watch-title{text-wrap:balance}
@media (max-width:620px){
  .hero{min-height:300px}
  .hero-title{font-size:clamp(24px,7vw,32px)}
}

/* ===== Titres en boutons noirs cadrés (25/12) ===== */
.nrow-head h2,#catTitle,#homeTitle,#searchTitle,.series-info h2,.watch-title,.section-title,.eps-head h3,.ep-resume h3{
  display:inline-block;background:#000;color:#fff;border:1px solid #3a3a3a;border-radius:6px;
  padding:7px 14px;font-size:17px;line-height:1.25;
  box-shadow:0 4px 12px rgba(0,0,0,.45),inset 0 1px 0 rgba(255,255,255,.08)}
#catTitle,#homeTitle,.series-info h2{font-size:20px;padding:9px 18px}
#catTitle,#homeTitle{margin:4px 0 0}
.watch-title{font-size:18px}
.lead{display:inline-block;max-width:100%;background:#000;border:1px solid #333;border-radius:8px;
  color:#d9d9d9;padding:8px 14px;font-size:14.5px;line-height:1.45;margin:10px 0 14px;
  box-shadow:0 4px 12px rgba(0,0,0,.35)}
.hero-kicker{display:inline-block;background:rgba(0,0,0,.72);border:1px solid rgba(255,255,255,.35);
  color:#fff;border-radius:4px;padding:4px 10px;font-size:11px;letter-spacing:.12em}
.hero-meta{display:inline-block;background:rgba(0,0,0,.5);border-radius:4px;padding:3px 9px}
.card .dispo{display:inline-block;background:#000;border:1px solid #333;border-radius:999px;padding:2px 10px;font-size:12.5px}
.tag{background:#000;border:1px solid #333}
@media (max-width:620px){
  #catTitle,#homeTitle,.series-info h2{font-size:18px;padding:8px 14px}
  .nrow-head h2,#searchTitle,.watch-title,.section-title,.eps-head h3,.ep-resume h3{font-size:16px}
}

/* ===== Structure globale : grille épurée, espaces sombres, vignettes 2:3 (25/12) ===== */
.top-in,.catnav-in,main,footer{max-width:1400px}
main{padding:28px clamp(16px,3vw,40px) 76px}
.grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:26px 14px}
@media (min-width:640px){.grid{grid-template-columns:repeat(3,minmax(0,1fr));gap:30px 20px}}
@media (min-width:1024px){.grid{grid-template-columns:repeat(4,minmax(0,1fr));gap:34px 22px}}
@media (min-width:1280px){.grid{grid-template-columns:repeat(5,minmax(0,1fr));gap:36px 24px}}
@media (min-width:1700px){.grid{grid-template-columns:repeat(6,minmax(0,1fr))}}
.poster{aspect-ratio:2/3}
.poster img{object-position:center 32%}
.card,.upcard{border-radius:10px}
.card .card-title,.upcard .card-title{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;min-height:calc(1.25em*2)}
.homesec{margin:46px 0 0}
.homesec:first-child{margin-top:34px}
.nrow-head{margin-bottom:16px}
@media (max-width:639px){
  .homesec{margin-top:34px}
  .homesec:first-child{margin-top:26px}
  .card .body,.upcard .body{padding:11px 12px 13px}
  .card .card-title,.upcard .card-title{font-size:18px}
  .poster .initial{font-size:52px}
}

/* ===== Esthétique sombre ultra-épurée, tactile au millimètre, micro-interactions, modales floutées (25/12) ===== */
/* Échelle d'espacement (multiples de 4 px) : 12 / 16 / 20 / 24 / 32 / 36 / 48 */
body{background:#0a0a0a}
header.top{background:rgba(10,10,10,.90);backdrop-filter:blur(14px) saturate(1.2);-webkit-backdrop-filter:blur(14px) saturate(1.2)}
.card,.upcard{background:#000;border-color:rgba(255,255,255,.09)}
.card .body,.upcard .body{background:transparent}
.badge{background:rgba(0,0,0,.72);color:#fff;border:1px solid rgba(255,255,255,.35);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px)}
.badge.encours{color:#ffd479}
/* Grille pensée pour le pouce : gouttières de 12 px mini au mobile, cibles ≥ 48 px */
.grid{gap:20px 12px}
@media (min-width:640px){.grid{gap:28px 16px}}
@media (min-width:1024px){.grid{gap:32px 20px}}
@media (min-width:1280px){.grid{gap:36px 24px}}
.catbtn,.seeall{min-height:48px}
.search input{height:52px}
.epbtn{min-height:96px}
.nbtn{min-height:56px}
/* Agrandissement fluide des affiches (survol, toucher, focus) */
.card,.upcard{transition:transform .28s cubic-bezier(.22,.61,.36,1),box-shadow .28s cubic-bezier(.22,.61,.36,1),border-color .2s ease}
.poster img{transition:transform .45s cubic-bezier(.22,.61,.36,1)}
.card:active{transform:scale(1.03);z-index:2}
.card:active .poster img{transform:scale(1.08)}
.card:focus-visible{transform:scale(1.02)}
@media (hover:hover) and (prefers-reduced-motion:no-preference){
  .card:hover{transform:scale(1.03)}
  .card:hover .poster img{transform:scale(1.06)}
  .upcard:hover{transform:scale(1.02)}
}
/* Surcouche d'informations instantanée sur l'affiche */
.poster-overlay{position:absolute;left:0;right:0;bottom:0;z-index:2;padding:32px 12px 12px;
  background:linear-gradient(0deg,rgba(0,0,0,.85) 0%,rgba(0,0,0,.45) 55%,rgba(0,0,0,0) 100%);
  color:#fff;text-align:left;opacity:0;transform:translateY(6px);
  transition:opacity .14s ease,transform .14s ease;pointer-events:none}
.poster-overlay b{display:block;font-size:14px;line-height:1.25}
.poster-overlay span{display:block;font-size:12.5px;color:#e5e5e5;margin-top:2px}
/* Titre + infos en bas de l'affiche, sur léger fond noir */
.poster-caption{position:absolute;left:0;right:0;bottom:0;z-index:2;padding:30px 10px 10px;background:linear-gradient(0deg,rgba(0,0,0,.9) 0%,rgba(0,0,0,.82) 42%,rgba(0,0,0,.55) 68%,rgba(0,0,0,0) 100%);color:#fff;pointer-events:none}
.poster-title{font-size:16px;font-weight:800;line-height:1.2;text-shadow:0 1px 8px rgba(0,0,0,.6);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.poster-chips{display:flex;flex-wrap:wrap;gap:5px;margin-top:7px}
.pchip{font-size:11.5px;font-weight:700;line-height:1.3;padding:3px 9px;border-radius:999px;background:rgba(0,0,0,.55);border:1px solid rgba(255,255,255,.3);color:#fff}
.pchip.red{background:#8e3b46;border-color:#8e3b46}
.card:hover .poster-overlay,.card:focus-visible .poster-overlay,.card:active .poster-overlay,
.upcard:hover .poster-overlay{opacity:1;transform:none}
/* Fenêtres série / lecteur : modales plein écran à fond flouté, entrée douce */
#view-series:not(.hidden),#view-watch:not(.hidden){
  position:fixed;inset:0;z-index:60;overflow-y:auto;overscroll-behavior:contain;
  padding:16px clamp(16px,3vw,40px) 64px;
  background:rgba(8,8,8,.78);
  backdrop-filter:blur(16px) saturate(1.15);-webkit-backdrop-filter:blur(16px) saturate(1.15);
  animation:mmModalIn .28s cubic-bezier(.22,.61,.36,1)}
#view-series:not(.hidden)>*,#view-watch:not(.hidden)>*{max-width:1120px;margin-left:auto;margin-right:auto}
#view-series:not(.hidden)>.backlink,#view-watch:not(.hidden)>.backlink{display:flex;align-items:center}
#seriesDetail{margin-top:12px}
@keyframes mmModalIn{from{opacity:0;transform:scale(.985) translateY(12px)}to{opacity:1;transform:none}}
@media (prefers-reduced-motion:reduce){
  #view-series:not(.hidden),#view-watch:not(.hidden){animation:none}
  .poster-overlay{transition:none}
}

/* ===== Menu fixe toujours visible + icônes de catégories explicites (25/12) ===== */
header.top{position:sticky;top:0;z-index:70}
body.modal-open header.top{background:#0a0a0a}
#view-series:not(.hidden),#view-watch:not(.hidden){padding-top:152px}
.catbtn .cat-ic{display:inline-block;font-size:19px;line-height:1;margin-right:3px;transform:translateY(1px)}
/* Menu v2 : en-tête collé en haut + 4 zones tactiles égales (icône au-dessus du libellé court) */
.top{position:sticky;top:0;z-index:50;background:#141414;box-shadow:0 10px 24px rgba(0,0,0,.45)}
.catnav-in{max-width:820px;padding:8px 12px 10px}
.catmenu{display:flex;gap:6px;width:100%;overflow:visible}
.catbtn{flex:1 1 0;min-width:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;padding:8px 4px;font-size:12.5px;line-height:1.15;border-radius:12px}
.catbtn .cat-ic{margin:0;font-size:20px;transform:none}
.catbtn:focus-visible{outline:3px solid #fff;outline-offset:-3px}
.catbtn .cat-ic{display:inline-flex}
.catbtn .cat-ic svg{width:23px;height:23px;display:block}
/* État actif : l'icône et le fond du segment changent de couleur ensemble, en douceur */
.catbtn{transition:background-color .25s ease,color .25s ease,transform .12s ease}
.catbtn:active{transform:scale(.96)}
.catbtn .cat-ic{opacity:.72;transition:opacity .25s ease,transform .25s ease}
.catbtn.active .cat-ic{opacity:1;transform:scale(1.14)}
/* Onglets inactifs : boutons noirs bien en relief, on voit que ce sont des boutons */
.catbtn{transition:background-color .25s ease,color .25s ease,transform .12s ease,box-shadow .25s ease}
.catbtn{background:linear-gradient(180deg,#2b2b31,#151518);border:1px solid rgba(255,255,255,.14);color:#c9c9cf;box-shadow:inset 0 1px 0 rgba(255,255,255,.14),inset 0 -2px 3px rgba(0,0,0,.55),0 3px 7px rgba(0,0,0,.45)}
.catbtn .cat-ic{color:#ececf0;opacity:.85}
.catbtn:hover{border-color:rgba(255,255,255,.28)}
.catbtn.active{background:linear-gradient(180deg,#a34a56,#b8060f);border-color:rgba(255,255,255,.25);color:#fff;box-shadow:inset 0 1px 0 rgba(255,255,255,.35),inset 0 -2px 3px rgba(0,0,0,.35),0 3px 7px rgba(0,0,0,.45)}
.catbtn.active .cat-ic{color:#fff;opacity:1}
.catbtn:active{transform:translateY(1px) scale(.98);box-shadow:inset 0 1px 0 rgba(255,255,255,.08),inset 0 -1px 2px rgba(0,0,0,.5),0 1px 3px rgba(0,0,0,.4)}
/* Bouton actif : même noir, mais enfoncé (pressé), icône et bordure rouges */
.catbtn.active{background:linear-gradient(180deg,#232329,#0d0d10);border-color:rgba(142,59,70,.65);color:#fff;box-shadow:inset 0 3px 8px rgba(0,0,0,.8),inset 0 -1px 0 rgba(255,255,255,.08),0 1px 2px rgba(0,0,0,.4)}
.catbtn.active .cat-ic{color:#ff4747}
/* Bouton actif : fond rouge bien visible, pour montrer clairement quel onglet est actif */
.catbtn.active{background:linear-gradient(180deg,#a34a56,#b8060f);border-color:rgba(255,255,255,.3);color:#fff;box-shadow:inset 0 1px 0 rgba(255,255,255,.35),inset 0 -2px 3px rgba(0,0,0,.35),0 3px 7px rgba(0,0,0,.45)}
.catbtn.active .cat-ic{color:#fff}
@media (prefers-reduced-motion: reduce){.catbtn{transition:none}.catbtn:active{transform:none}.catbtn .cat-ic{transition:none}}

/* ===== Boutons précédent/suivant : gros, noir et rouge, juste sous le lecteur, avant le résumé (25/12) ===== */
#view-watch .controls{flex-direction:row;flex-wrap:nowrap;gap:12px;margin-top:16px}
#view-watch .controls .btn{flex:1 1 0;min-height:64px;padding:14px 10px;font-size:18px;line-height:1.25;border-radius:10px;text-wrap:balance;
  transition:transform .15s ease,background-color .15s ease,border-color .15s ease}
#view-watch .controls .btn:active{transform:scale(.98)}
#prevBtn{background:#000;border:2px solid #3a3a3a;color:#fff}
#prevBtn:hover{background:#1c1c1c;border-color:#5a5a5a}
#nextBtn{background:#8e3b46;border:2px solid #8e3b46;color:#fff}
#nextBtn:hover{background:#a34a56;border-color:#a34a56}
#prevBtn:disabled,#prevBtn:disabled:hover{background:#141414;border-color:#2a2a2a;color:#9a9a9a;opacity:1}
#nextBtn:disabled,#nextBtn:disabled:hover{background:#1a1a1a;border-color:#2e2e2e;color:#9a9a9a;opacity:1}

/* ===== Pastille langue des épisodes : FR quand le français est disponible (25/12) ===== */
.epbtn .langfr{display:inline-block;margin-top:3px;background:#000;border:1px solid #555;color:#fff;font-size:10.5px;font-weight:800;letter-spacing:.08em;line-height:1.4;padding:1px 8px;border-radius:999px}
.lang-note{background:#000;border:1px solid #333;border-radius:8px;color:#e5e5e5;padding:10px 14px;font-size:14.5px;line-height:1.45;margin:14px auto 0;white-space:pre-line}
.langpick{position:absolute;top:12px;right:12px;z-index:4;background:rgba(0,0,0,.78);color:#fff;border:1px solid rgba(255,255,255,.45);font-size:11px;font-weight:800;letter-spacing:.06em;line-height:1;padding:6px 8px;border-radius:999px;backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px)}
.t10-imgwrap{position:relative}
.lang-choices{display:flex;gap:8px;flex-wrap:wrap;margin:12px auto 0;max-width:900px}
.lang-choice{min-height:44px;padding:10px 16px;border-radius:999px;border:1px solid rgba(255,255,255,.4);background:#1a1a1a;color:#fff;font-size:14px;font-weight:800;display:inline-flex;align-items:center;gap:6px}
.lang-choice[aria-pressed="true"]{background:#8e3b46;border-color:#8e3b46}
.lang-choice:focus-visible{outline:3px solid #fff;outline-offset:2px}
.player-wrap{position:relative}
.cc-overlay{position:absolute;left:50%;transform:translateX(-50%);bottom:56px;max-width:88%;z-index:6;pointer-events:none;text-align:center;background:rgba(0,0,0,.72);color:#fff;font-size:clamp(15px,2.6vw,22px);line-height:1.35;font-weight:600;padding:6px 14px;border-radius:8px;white-space:pre-line}
.cc-overlay:empty{display:none}
/* Lot A : rangée Reprendre + badge Nouveau */
.resume-row{display:flex;gap:14px;overflow-x:auto;padding:4px 2px 14px;scroll-snap-type:x proximity;scrollbar-width:none}
.resume-row::-webkit-scrollbar{display:none}
.resume-card{flex:0 0 240px;width:240px;scroll-snap-align:start;text-align:left;background:var(--card);border:1px solid var(--border);border-radius:var(--radius);overflow:hidden;color:var(--ink);padding:0;box-shadow:var(--shadow);min-height:48px}
.resume-thumb{position:relative;display:block;aspect-ratio:16/9;background:#262626;overflow:hidden}
.resume-thumb img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.resume-meta{display:block;padding:10px 12px 12px}
.resume-meta b{display:block;font-size:16px;line-height:1.25}
.resume-meta small{display:block;color:var(--muted);font-size:13px;margin-top:2px}
.badge.nouveau{left:auto;right:12px;background:#8e3b46;color:#fff}
@media (max-width:620px){.resume-card{flex-basis:180px;width:180px}}
/* Lot quotidien : compte à rebours épisode suivant */
.next-countdown{display:flex;flex-wrap:wrap;gap:10px;align-items:center;background:var(--card);border:1px solid var(--border);border-left:6px solid var(--accent);border-radius:var(--radius);padding:14px 16px;margin:12px 0;font-size:17px;font-weight:700}
.next-countdown .btn{min-height:52px}
/* Lot Favoris + affiches Netflix : rangées horizontales accueil, cœur favori */
.card{position:relative}
.card-open{display:block;width:100%;background:none;border:none;padding:0;margin:0;color:inherit;font:inherit;text-align:left;cursor:pointer}
.fav-btn{position:absolute;top:10px;right:10px;z-index:6;width:48px;height:48px;min-width:48px;border-radius:50%;border:1px solid rgba(255,255,255,.5);background:rgba(0,0,0,.62);color:#fff;font-size:23px;line-height:1;display:grid;place-items:center;backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px)}
.fav-btn[aria-pressed="true"]{background:#8e3b46;border-color:#ffb3b8}
.fav-btn:focus-visible{outline:3px solid #fff;outline-offset:2px}
.card .badge.nouveau{top:98px;left:auto;right:10px}
.card .langpick{top:66px;right:10px}
.rowgrid{display:flex;gap:16px;overflow-x:auto;padding:6px 2px 16px;scroll-snap-type:x proximity;scrollbar-width:none}
.rowgrid::-webkit-scrollbar{display:none}
.rowgrid .card,.rowgrid .upcard{flex:0 0 min(62vw,250px);width:min(62vw,250px);scroll-snap-align:start;display:flex;flex-direction:column}
.rowgrid .card-open{flex:1 1 auto}
.rowgrid .upcard .body{flex:1 1 auto}
@media (min-width:640px){.rowgrid .card,.rowgrid .upcard{flex-basis:260px;width:260px}}
@media (max-width:400px){.rowgrid .card,.rowgrid .upcard{flex-basis:62vw;width:62vw}}
.resume-card{flex-basis:232px;width:232px}
@media (max-width:620px){.resume-card{flex-basis:218px;width:218px}}
.fav-series-btn[aria-pressed="true"]{background:#8e3b46;border-color:#8e3b46;color:#fff}
#homeTitle:focus,#catTitle:focus,#searchTitle:focus,.watch-title:focus,#seriesDetail h2:focus{outline:none}
/* Lecteur protégé : toucher l'image = pause/lecture, jamais de sortie vers YouTube */
.player-shield{position:absolute;left:0;right:0;top:0;bottom:54px;z-index:5;border:0;padding:0;margin:0;background:transparent;cursor:pointer;display:grid;place-items:center;-webkit-tap-highlight-color:transparent}
.player-shield .shield-ic{font-size:54px;color:rgba(255,255,255,.92);text-shadow:0 2px 14px rgba(0,0,0,.6);opacity:0;transition:opacity .35s ease;pointer-events:none}
.player-shield.show .shield-ic{opacity:1}
.player-shield:focus-visible{outline:3px solid #fff;outline-offset:-3px}
.top-in .search{margin-left:auto}
/* Page d'entrée animée : les deux personnages se rejoignent et s'embrassent */
.entry-splash{position:fixed;inset:0;z-index:100;display:grid;place-items:center;padding:20px;background:linear-gradient(180deg,#d7edfd 0%,#f2f8ff 55%,#ffffff 100%);color:#14213d;text-align:center;transition:opacity .45s ease,visibility .45s}
.entry-splash.exit{opacity:0;visibility:hidden;pointer-events:none}
.entry-in{width:min(94vw,560px)}
.entry-logo{width:58px;height:58px;margin:0 auto 10px;border-radius:16px;background:linear-gradient(135deg,#8e3b46,#5f2733);color:#fff;display:grid;place-items:center;font-size:30px;box-shadow:0 10px 24px rgba(20,33,61,.25)}
.entry-title{font-size:clamp(30px,8vw,44px);font-weight:900;letter-spacing:-.02em;line-height:1.05}
.entry-sub{color:#3d5170;font-size:16px;margin:6px 0 4px;font-weight:600}
.entry-stage{position:relative;height:min(50vh,430px);min-height:300px;margin:2px auto 0}
.entry-stage .char{position:absolute;bottom:0;height:96%;width:auto;max-width:48%;object-fit:contain;filter:drop-shadow(0 12px 16px rgba(20,33,61,.18))}
.entry-stage .char-f{left:3%;animation:entryF 2.1s cubic-bezier(.22,.61,.36,1) .15s both}
.entry-stage .char-m{right:3%;animation:entryM 2.1s cubic-bezier(.22,.61,.36,1) .15s both}
@keyframes entryF{from{transform:translateX(-58vw) rotate(-5deg)}to{transform:translateX(24%) rotate(3deg)}}
@keyframes entryM{from{transform:translateX(58vw) rotate(5deg)}to{transform:translateX(-30%) rotate(-3deg)}}
.entry-stage .kiss{position:absolute;top:15%;left:50%;font-size:clamp(46px,11vw,76px);line-height:1;opacity:0;transform:translate(-50%,0) scale(.2) rotate(-10deg);animation:kissPop .55s ease 2.05s both}
@keyframes kissPop{0%{opacity:0;transform:translate(-50%,0) scale(.2) rotate(-10deg)}60%{opacity:1;transform:translate(-50%,0) scale(1.3) rotate(4deg)}100%{opacity:1;transform:translate(-50%,0) scale(1.05) rotate(6deg)}}
.entry-stage .sheart{position:absolute;top:8%;color:#8e3b46;font-size:clamp(18px,4.5vw,26px);opacity:0;animation:heartUp 1.5s ease both}
.entry-stage .sheart.h1{left:41%;animation-delay:2.15s}
.entry-stage .sheart.h2{left:49%;animation-delay:2.35s;font-size:clamp(24px,6vw,34px)}
.entry-stage .sheart.h3{left:57%;animation-delay:2.5s}
@keyframes heartUp{0%{opacity:0;transform:translateY(14px) scale(.5)}35%{opacity:1}100%{opacity:0;transform:translateY(-30px) scale(1.05)}}
.logo-anim{display:flex;flex-direction:column;align-items:center;gap:16px;margin:6px 0 30px}
.logo-heart{width:66px;height:66px;border-radius:50%;background:linear-gradient(160deg,#8e3b46,#6f2b35);display:grid;place-items:center;color:#fff;box-shadow:0 12px 28px rgba(176,6,16,.35);animation:logoCoeurIn .9s cubic-bezier(.22,.61,.36,1) both}
.logo-heart svg{width:33px;height:33px}
@keyframes logoCoeurIn{from{opacity:0;transform:scale(.55)}60%{opacity:1;transform:scale(1.08)}100%{opacity:1;transform:scale(1)}}
.logo-letters{display:flex;align-items:baseline;gap:1px;font-size:clamp(30px,8vw,42px);font-weight:850;letter-spacing:.01em;color:#14213d;line-height:1.05}
.logo-letters span{opacity:0;transform:translateY(14px);animation:logoLettreIn .55s ease forwards}
.logo-letters span.logo-sp{width:.32em}
@keyframes logoLettreIn{to{opacity:1;transform:translateY(0)}}
.logo-rule{width:124px;height:2px;background:#c20811;border-radius:2px;transform:scaleX(0);animation:logoTraitIn .8s .8s cubic-bezier(.22,.61,.36,1) forwards}
@keyframes logoTraitIn{to{transform:scaleX(1)}}
.logo-sub{margin:0;font-size:11px;font-weight:700;letter-spacing:.34em;text-transform:uppercase;color:#5b6b82;opacity:0;animation:logoFadeIn .8s 1.05s ease forwards}
@keyframes logoFadeIn{to{opacity:1}}
@media (prefers-reduced-motion: reduce){.logo-heart,.logo-letters span,.logo-rule,.logo-sub{animation:none!important;opacity:1!important;transform:none!important}}
.entry-btn{min-width:220px;min-height:60px;font-size:20px;margin-top:14px;opacity:0;pointer-events:none;transition:opacity .4s ease}
.entry-splash.ready .entry-btn{opacity:1;pointer-events:auto}
/* Bouton Entrer raffiné (25/12 soir) : grand, arrondi, dégradé + ombre douce, montée en douceur et reflet unique */
.entry-btn{position:relative;overflow:hidden;min-width:min(260px,82vw);min-height:62px;padding:14px 34px;font-size:21px;font-weight:800;letter-spacing:.01em;
  border-radius:14px;border:1px solid rgba(0,0,0,.14);background:linear-gradient(180deg,#a34a56,#b8060f);
  box-shadow:0 12px 28px rgba(142,59,70,.34),inset 0 1px 0 rgba(255,255,255,.35);
  transform:translateY(10px);transition:opacity .4s ease,transform .45s cubic-bezier(.22,.61,.36,1)}
.entry-splash.ready .entry-btn{transform:none}
.entry-btn::after{content:"";position:absolute;top:-20%;bottom:-20%;left:-45%;width:34%;pointer-events:none;
  background:linear-gradient(100deg,transparent,rgba(255,255,255,.38),transparent);transform:skewX(-18deg)}
.entry-splash.ready .entry-btn::after{animation:btnReflet .9s ease .35s 1 both}
@keyframes btnReflet{from{left:-45%}to{left:125%}}
.entry-btn:active{transform:scale(.98)}
.entry-btn:focus-visible{outline:3px solid #14213d;outline-offset:3px}
.entry-hint{color:#3d5170}
.intro-layer{position:absolute;inset:0;z-index:3;background:#000;display:grid;place-items:center;opacity:0;visibility:hidden;pointer-events:none;transition:opacity .35s ease,visibility .35s}
.entry-splash.intro-on .intro-layer{opacity:1;visibility:visible;pointer-events:auto}
.intro-layer video{width:100%;height:100%;object-fit:contain;background:#000;display:block}
/* Interaction bouton <-> vidéo peaufinee (25/12 soir) */
.intro-layer{transition:opacity .65s ease,visibility .65s}
.entry-in{transition:opacity .65s ease,transform .65s ease,filter .65s ease}
.entry-splash.intro-on .entry-in{opacity:0;transform:scale(.985);filter:blur(3px)}
.entry-splash.ready .entry-btn:active{transform:scale(.97)}
.intro-progress{position:absolute;left:0;right:0;bottom:0;height:3px;background-color:rgba(255,255,255,.14);background-image:repeating-linear-gradient(90deg,transparent 0,transparent calc(100%/7 - 1px),rgba(255,255,255,.35) calc(100%/7 - 1px),rgba(255,255,255,.35) calc(100%/7));opacity:0;transition:opacity .4s ease}
.entry-splash.intro-on .intro-progress{opacity:1}
.intro-progress i{display:block;height:100%;width:0;background:#8e3b46}
.intro-skip-btn{z-index:6;position:absolute;left:50%;bottom:calc(18px + env(safe-area-inset-bottom));transform:translateX(-50%);min-width:224px;min-height:48px;padding:12px 22px;border-radius:999px;border:1px solid rgba(255,255,255,.45);background:rgba(8,8,10,.72);color:#fff;font-size:16px;font-weight:800;display:inline-flex;align-items:center;justify-content:center;gap:8px;cursor:pointer;opacity:0;transition:opacity .4s ease}
.intro-skip-btn svg{width:17px;height:17px;flex:none}
.entry-splash.intro-on .intro-skip-btn{opacity:1}
.intro-skip-btn:active{transform:translateX(-50%) scale(.97)}
.intro-skip-btn:focus-visible{outline:3px solid #fff;outline-offset:3px}
.intro-reprise{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:min(84vw,340px);background:rgba(12,12,15,.93);border:1px solid rgba(255,255,255,.22);border-radius:18px;overflow:hidden;box-shadow:0 18px 44px rgba(0,0,0,.6);text-align:center;z-index:4}
.intro-reprise img{width:100%;aspect-ratio:16/9;object-fit:cover;display:block;background:#111}
.intro-reprise-txt{padding:14px 18px 18px}
.intro-reprise-txt span{display:inline-block;background:#c20811;color:#fff;font-size:11px;font-weight:800;letter-spacing:.09em;text-transform:uppercase;padding:4px 10px;border-radius:999px}
.intro-reprise-txt h3{margin:8px 0 2px;font-size:25px;line-height:1.15}
.intro-reprise-txt p{margin:0;color:#d6d6dc;font-size:15px;line-height:1.45}
.intro-slides{position:absolute;inset:0;z-index:2;pointer-events:none;background:radial-gradient(920px 520px at 50% 38%,#1d1d21 0%,#0c0c0e 52%,#050506 100%)}
.intro-slide{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;padding:28px 22px;text-align:center;opacity:0;transform:translateY(8px) scale(1.015);filter:blur(3px);transition:opacity .55s ease,transform .55s cubic-bezier(.22,.61,.36,1),filter .55s ease;pointer-events:none}
.intro-slide.active{opacity:1;transform:none;filter:none}
.intro-slide>*{opacity:0;transform:translateY(10px);transition:opacity .55s ease,transform .55s cubic-bezier(.22,.61,.36,1)}
.intro-slide.active>*{opacity:1;transform:none}
.intro-slide.active>*:nth-child(2){transition-delay:.08s}
.intro-slide.active>*:nth-child(3){transition-delay:.16s}
.intro-slide.active>*:nth-child(4){transition-delay:.24s}
.intro-slide.active>*:nth-child(5){transition-delay:.32s}
.intro-heart{animation:coeurIntro 1.8s ease-in-out infinite}
@keyframes coeurIntro{0%,100%{transform:scale(1)}30%{transform:scale(1.07)}45%{transform:scale(1.02)}}
.intro-teaser-poster{animation:introKenburns 9s ease-out both}
.intro-heart{width:56px;height:56px;border-radius:50%;background:linear-gradient(160deg,#8e3b46,#6f2b35);display:grid;place-items:center;margin-bottom:18px}
.intro-heart svg{width:27px;height:27px;color:#fff}
.intro-slide h2{font-size:34px;margin:0 0 10px;line-height:1.15;color:#fff;font-weight:750;letter-spacing:-.01em}
.intro-slide h3{font-size:30px;margin:0 0 6px;line-height:1.15;color:#fff;font-weight:750;letter-spacing:-.005em}
.intro-slide p{margin:0;color:#c6c6cf;font-size:17px;line-height:1.5;max-width:350px}
.intro-slide h2.intro-greet{font-size:44px;line-height:1.1;margin:0 0 12px}
.intro-slide p.intro-sub{color:#b3b3b3;font-size:17px}
.intro-teaser{position:absolute;inset:0;overflow:hidden;background:#000}
.intro-teaser-bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;filter:blur(18px) brightness(.38) saturate(.75);transform:scale(1.25)}
.intro-teaser-poster{z-index:2;position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.intro-teaser-host{z-index:1;position:absolute;left:50%;top:36%;width:128%;aspect-ratio:16/9;transform:translate(-50%,-50%)}
.intro-teaser-host iframe,.intro-teaser-host>div{width:100%!important;height:100%!important;border:0;display:block}
.intro-teaser-shade{z-index:3;position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.34),transparent 30%,transparent 40%,rgba(0,0,0,.94) 86%)}
.intro-teaser-txt{z-index:4;position:absolute;left:20px;right:20px;bottom:calc(108px + env(safe-area-inset-bottom));text-align:center}
.intro-teaser-txt p{color:#f2f2f5}
.intro-row{display:flex;align-items:center;gap:12px;margin:0 0 12px;text-align:left;width:min(88vw,340px)}
.intro-row img{width:104px;aspect-ratio:16/9;object-fit:cover;border-radius:8px;border:1px solid rgba(255,255,255,.18);flex:none;background:#111}
.intro-row span{color:#fff;font-size:18px;font-weight:700;line-height:1.3}
.intro-list{text-align:left}
.intro-list p{color:#fff;font-size:19px;margin:0 0 8px}
.intro-slide .intro-info{margin-top:10px;color:#8f8f99;font-size:11.5px;font-weight:700;letter-spacing:.07em;text-transform:uppercase}
.intro-cta{pointer-events:auto;margin-top:16px;min-height:48px;padding:12px 24px;border-radius:999px;border:1px solid rgba(255,255,255,.65);background:rgba(8,8,10,.78);color:#fff;font-size:16px;font-weight:800;display:inline-flex;align-items:center;justify-content:center;gap:8px;cursor:pointer;font-family:inherit}
.intro-cta:active{transform:scale(.98)}
.intro-cta:focus-visible{outline:3px solid #fff;outline-offset:3px}
.intro-row-btn{pointer-events:auto;flex:none;margin-left:auto;min-height:48px;min-width:72px;padding:10px 18px;border-radius:999px;border:1px solid rgba(255,255,255,.55);background:rgba(255,255,255,.08);color:#fff;font-size:15px;font-weight:800;cursor:pointer;font-family:inherit}
.intro-row-btn:focus-visible{outline:3px solid #fff;outline-offset:3px}
.intro-badge{position:relative;overflow:hidden;display:inline-block;background:#6f2b35;color:#fff;font-size:11px;font-weight:800;letter-spacing:.1em;text-transform:uppercase;padding:6px 10px;border-radius:6px;margin-bottom:12px}
.intro-badge::after{content:'';position:absolute;top:0;bottom:0;left:-70%;width:45%;background:linear-gradient(100deg,transparent,rgba(255,255,255,.55),transparent);transform:skewX(-18deg)}
.intro-slide.active .intro-badge::after{animation:none}
@keyframes badgeReflet{from{left:-70%}to{left:130%}}
.intro-slide.active .intro-badge{animation:none}
@keyframes badgeSlam{from{transform:scale(.5)}60%{transform:scale(1.12)}to{transform:scale(1)}}
.intro-chips{display:flex;gap:7px;justify-content:center;flex-wrap:wrap;margin-top:9px;align-items:center}
.intro-chips span{color:#dcdce2;font-size:11px;font-weight:700;letter-spacing:.15em;text-transform:uppercase}
.intro-chips span+span::before{content:'· ';color:#9a9aa5}
.intro-badge.dark{background:rgba(255,255,255,.08);border:1px solid rgba(255,255,255,.3)}
.intro-kicker{background:transparent;color:#b3b3b3;font-size:11px;letter-spacing:.24em;padding:0 2px 10px;border-bottom:1px solid rgba(142,59,70,.7);border-radius:0;margin-bottom:20px}
.intro-kicker::after{display:none}
.intro-cardimg{width:min(82vw,340px);aspect-ratio:16/9;object-fit:cover;border-radius:10px;border:1px solid rgba(255,255,255,.2);box-shadow:0 12px 30px rgba(0,0,0,.5);margin-bottom:16px;background:#111;animation:introKenburns 7s ease-out both}
@keyframes introKenburns{from{transform:scale(1)}to{transform:scale(1.04)}}
.entry-splash.slides-on #introVideo{display:none}
@media (prefers-reduced-motion: reduce){.intro-progress,.intro-skip-btn,.intro-reprise{display:none}.intro-slide{transition:none}.intro-cardimg,.intro-heart,.intro-teaser-poster{animation:none}.intro-slide>*{transition:none}.intro-slide.active .intro-badge::after{animation:none}}.entry-in,.intro-layer{transition:none}}
@media (prefers-reduced-motion: reduce){.entry-btn{transform:none;transition:none}.entry-btn::after{display:none}.entry-btn:active{transform:none}}
.entry-hint{color:#5a6d8a;font-size:13.5px;margin:10px 0 0}
/* Canapé au milieu : les personnages viennent s'y asseoir avec le pop-corn */
.sofa{position:absolute;left:50%;bottom:4%;width:min(86%,360px);height:47%;transform:translateX(-50%);animation:sofaUp .7s cubic-bezier(.22,.61,.36,1) 1.05s both}
@keyframes sofaUp{from{transform:translate(-50%,115%);opacity:0}to{transform:translate(-50%,0);opacity:1}}
.sofa-back{position:absolute;top:0;left:4%;right:4%;height:64%;border-radius:16px 16px 10px 10px;background:linear-gradient(90deg,transparent calc(33.3% - 1px),rgba(0,0,0,.18) 33.3%,transparent calc(33.3% + 1px),transparent calc(66.6% - 1px),rgba(0,0,0,.18) 66.6%,transparent calc(66.6% + 1px)),linear-gradient(180deg,#c81e1e,#991b1b);box-shadow:inset 0 3px 0 rgba(255,255,255,.25)}
.sofa-arm{position:absolute;top:16%;width:12%;height:74%;border-radius:12px;background:linear-gradient(180deg,#dc2626,#b91c1c);box-shadow:inset 0 3px 0 rgba(255,255,255,.22)}
.sofa-arm.arm-l{left:0}.sofa-arm.arm-r{right:0}
.sofa-base{position:absolute;bottom:0;left:0;right:0;height:46%;border-radius:10px;background:linear-gradient(180deg,#b91c1c,#7f1d1d);box-shadow:inset 0 2px 0 rgba(255,255,255,.18)}
.sofa-foot{position:absolute;bottom:-7px;width:9%;height:8px;border-radius:3px;background:#3f2a20}
.sofa-foot.foot-l{left:8%}.sofa-foot.foot-r{right:8%}
.popcorn{position:absolute;left:50%;bottom:38%;font-size:58px;line-height:1;transform:translateX(-50%);transform-origin:50% 82%;animation:popIn .45s cubic-bezier(.34,1.56,.64,1) 1.9s both}
@keyframes popIn{from{transform:translateX(-50%) scale(0) rotate(-14deg);opacity:0}to{transform:translateX(-50%) scale(1) rotate(0deg);opacity:1}}
.pellet{position:absolute;left:50%;bottom:41%;font-size:25px;line-height:1;opacity:0;pointer-events:none}
.zut-bubble{position:absolute;right:4%;top:3%;background:#fff;color:#14213d;font-weight:800;font-size:19px;padding:8px 15px;border-radius:14px;box-shadow:0 6px 18px rgba(20,33,61,.25);opacity:0;transform:scale(.5) rotate(-8deg);pointer-events:none}
div.entry-stage.gag .popcorn{animation:popTip .55s ease forwards}
@keyframes popTip{0%{transform:translateX(-50%) scale(1) rotate(0deg)}35%{transform:translateX(-44%) translateY(-8px) scale(1.06) rotate(44deg)}100%{transform:translateX(-28%) translateY(38px) scale(1) rotate(80deg)}}
div.entry-stage.gag .pellet{animation:pelletFly .9s cubic-bezier(.17,.67,.35,1) both}
@keyframes pelletFly{0%{opacity:0;transform:translate(-50%,0) scale(.35) rotate(0deg)}10%{opacity:1}62%{opacity:1}100%{opacity:0;transform:translate(calc(-50% + var(--dx)),var(--dy)) scale(1.05) rotate(var(--r))}}
div.entry-stage.gag .zut-bubble{animation:zutPop 1.8s ease both}
@keyframes zutPop{0%{opacity:0;transform:scale(.5) rotate(-8deg)}18%{opacity:1;transform:scale(1.1) rotate(2deg)}30%{transform:scale(1) rotate(0deg)}78%{opacity:1}100%{opacity:0;transform:scale(.92) translateY(-6px)}}
div.entry-stage.gag .char-m{animation:OopsM .55s ease}
@keyframes OopsM{0%,100%{transform:translateX(-30%) rotate(-3deg)}25%{transform:translateX(-30%) rotate(-7deg) translateY(-5px)}55%{transform:translateX(-30%) rotate(0deg) translateY(2px)}}
.entry-splash.jump .sofa{animation:none;transform:translate(-50%,0);opacity:1}
.entry-splash.jump .popcorn{animation:none;transform:translateX(-50%) scale(1);opacity:1}
@media (prefers-reduced-motion: reduce){
  .entry-stage .sofa{animation:none;transform:translate(-50%,0);opacity:1}
  .entry-stage .popcorn{animation:none;opacity:1;transform:translateX(-50%)}
  .entry-stage .pellet,.entry-stage .zut-bubble{display:none}
  .entry-stage.gag .popcorn,.entry-stage.gag .char-m{animation:none}
}
.entry-splash.jump .char-f{animation:none;transform:translateX(24%) rotate(3deg)}
.entry-splash.jump .char-m{animation:none;transform:translateX(-30%) rotate(-3deg)}
.entry-splash.jump .kiss{animation:none;opacity:1;transform:translate(-50%,0) scale(1.05) rotate(6deg)}
.entry-splash.jump .sheart{animation:none;opacity:.95}
@media (prefers-reduced-motion: reduce){
  .entry-stage .char-f{animation:none;transform:translateX(24%) rotate(3deg)}
  .entry-stage .char-m{animation:none;transform:translateX(-30%) rotate(-3deg)}
  .entry-stage .kiss{animation:none;opacity:1;transform:translate(-50%,0) scale(1.05) rotate(6deg)}
  .entry-stage .sheart{animation:none;opacity:.9}
  .entry-btn{opacity:1;pointer-events:auto}
}
/* Badges nouveautés : bandeau fin pleine largeur collé en haut de l'affiche, style bouton relief ; rouge = série, noir = épisode, mots alternés qui clignotent */
.badge2{position:absolute;top:0;left:0;right:0;z-index:3;display:flex;align-items:center;justify-content:center;gap:7px;padding:5px 8px;border-radius:0;font-size:12px;font-weight:800;letter-spacing:.03em;color:#fff;line-height:1;border-left:0;border-right:0;border-top:0}
.badge2.serie{background:linear-gradient(180deg,#a34a56,#b8060f);border:0;border-bottom:1px solid rgba(255,255,255,.45);box-shadow:inset 0 1px 0 rgba(255,255,255,.35),0 2px 6px rgba(0,0,0,.35)}
.badge2.episode{background:linear-gradient(180deg,#2b2b31,#0d0d10);border:0;border-bottom:1px solid rgba(255,255,255,.3);box-shadow:inset 0 1px 0 rgba(255,255,255,.16),0 2px 6px rgba(0,0,0,.4)}
/* Médailles en relief assorties : série = badge rouge + médaille noire ★ ; épisode = badge noir + médaille rouge ▶ */
.b2-ic{font-style:normal;display:inline-grid;place-items:center;width:18px;height:18px;border-radius:50%;font-size:10px;line-height:1;color:#fff;border:1px solid rgba(255,255,255,.22);box-shadow:inset 0 1px 1px rgba(255,255,255,.35),inset 0 -1px 2px rgba(0,0,0,.7),0 1px 3px rgba(0,0,0,.5);text-shadow:0 1px 1px rgba(0,0,0,.6)}
.badge2.serie .b2-ic{background:radial-gradient(circle at 35% 30%,#4a4a52,#17171b 72%)}
.badge2.episode .b2-ic{background:radial-gradient(circle at 35% 30%,#ff7a7a,#c40e18 75%);border-color:rgba(255,255,255,.4)}
.b2w-wrap{position:relative;display:inline-grid;justify-items:center;min-width:68px}
.b2w{grid-area:1/1;opacity:0;animation:b2alt 2.4s ease-in-out infinite;white-space:nowrap}
.b2w.w2{animation-delay:1.2s}
@keyframes b2alt{0%{opacity:0}10%{opacity:1}42%{opacity:1}52%{opacity:0}100%{opacity:0}}
@media (prefers-reduced-motion: reduce){.b2w{animation:none;opacity:1}.b2w-wrap{display:inline-grid;grid-template-columns:auto auto;min-width:0}.b2w{grid-area:auto}.b2w.w1::after{content:"\00a0"}}
/* Titres de sections : pleine largeur, bien centrés, relief comme les boutons du menu */
#catTitle,#homeTitle,#searchTitle,.section-title{display:block;width:100%;text-align:center;background:linear-gradient(180deg,#2b2b31,#141417);border:1px solid rgba(255,255,255,.16);border-radius:14px;color:#fff;padding:14px 16px;font-size:20px;line-height:1.25;box-shadow:inset 0 1px 0 rgba(255,255,255,.16),inset 0 -2px 3px rgba(0,0,0,.55),0 3px 7px rgba(0,0,0,.45)}
#catTitle,#homeTitle,#searchTitle{margin:4px 0 14px}
.nrow-head{position:relative;margin-bottom:14px}
.nrow-head h2{display:flex;align-items:center;justify-content:center;width:100%;text-align:center;background:linear-gradient(180deg,#2b2b31,#141417);border:1px solid rgba(255,255,255,.16);border-radius:14px;color:#fff;padding:13px 90px;font-size:19px;line-height:1.25;box-shadow:inset 0 1px 0 rgba(255,255,255,.16),inset 0 -2px 3px rgba(0,0,0,.55),0 3px 7px rgba(0,0,0,.45)}
.nrow-head .seeall{position:absolute;right:10px;top:50%;transform:translateY(-50%);z-index:2;color:#d8d8de}
@media (max-width:620px){#catTitle,#homeTitle,#searchTitle,.section-title{font-size:18px;padding:12px 10px}.nrow-head h2{font-size:17px;padding:12px 70px}}

/* Tout centrer : fiche série + liste d'épisodes en bandeaux centrés ; pendant le visionnage, titre masqué (déjà sur la vidéo) */
.series-info h2{display:block;width:100%;text-align:center;background:linear-gradient(180deg,#2b2b31,#141417);border:1px solid rgba(255,255,255,.16);border-radius:14px;color:#fff;padding:13px 16px;font-size:20px;line-height:1.25;box-shadow:inset 0 1px 0 rgba(255,255,255,.16),inset 0 -2px 3px rgba(0,0,0,.55),0 3px 7px rgba(0,0,0,.45)}
.eps-head{display:flex;flex-direction:column;align-items:stretch;gap:8px}
.eps-head h3{display:block;width:100%;text-align:center;margin:0;background:linear-gradient(180deg,#2b2b31,#141417);border:1px solid rgba(255,255,255,.16);border-radius:12px;color:#fff;padding:11px 14px;font-size:18px;line-height:1.25;box-shadow:inset 0 1px 0 rgba(255,255,255,.16),inset 0 -2px 3px rgba(0,0,0,.55),0 3px 7px rgba(0,0,0,.45)}
.eps-head>span{display:block;text-align:center}
.ep-resume h3{display:block;text-align:center}
.watch-title,#watchOrig{position:absolute!important;width:1px!important;height:1px!important;overflow:hidden!important;clip-path:inset(50%)!important;white-space:nowrap!important;padding:0!important;margin:0!important;border:0!important}
@media (max-width:620px){.series-info h2{font-size:18px;padding:12px 10px}.eps-head h3{font-size:16px;padding:10px}}

/* Boutons précédent/suivant : même ligne juste sous le lecteur, taille normale (plus de gros blocs) */
#view-watch .controls{flex-direction:row;flex-wrap:nowrap;gap:10px;margin-top:12px}
#view-watch .controls .btn{flex:1 1 0;min-width:0;min-height:48px;padding:10px 8px;font-size:14px;line-height:1.2;border-radius:10px;white-space:nowrap}

/* Infos sur l'affiche : ligne nette SOUS l'image, l'affiche reste propre */
.poster-infos{display:flex;align-items:center;flex-wrap:wrap;gap:5px 12px;padding:8px 8px 4px;font-size:12.5px;line-height:1.3;color:#c8c8ce}
.poster-infos .pi{display:inline-flex;align-items:center;gap:4px}
.poster-infos .num{font-weight:700;color:#fff}
.poster-infos .st{color:#b9b9c0}
.poster-infos .dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#e8e8ec}
.poster-infos .st.encours .dot{background:#ff4747}
.poster-infos .st.incomplet .dot{background:transparent;border:1.5px solid #8a8a92;box-sizing:border-box}
.poster-infos .red{color:#ff4747;font-weight:700}

/* Onglet cliqué : fond rouge, texte et icône en noir avec petit relief embossé + léger grain */
.catbtn.active{background-image:radial-gradient(rgba(255,255,255,.08) 1px,transparent 1.4px),linear-gradient(180deg,#a34a56,#b8060f);background-size:3px 3px,100% 100%;background-color:#d10812;color:#141414;text-shadow:0 1px 0 rgba(255,255,255,.32)}
.catbtn.active .cat-ic{color:#141414;filter:drop-shadow(0 1px 0 rgba(255,255,255,.3))}

/* ===== Menu lisible PRO (25/12 soir) : blanc épais sur rouge uni, fini le noir sur rouge + grain =====
   Pourquoi : noir #141414 sur rouge saturé à 12,5 px = contraste faible, illisible.
   Maintenant : libellés 13,5 px gras (clamp responsive), icônes blanches pleines 25 px,
   onglet actif = blanc sur rouge uni foncé + fine barre blanche en bas (repère en plus de la couleur),
   inactifs = blanc cassé sur noir doux. Aucun zoom d'icône (netteté préservée). */
.catbtn{font-size:clamp(12px,3.4vw,13.5px);font-weight:700;letter-spacing:.01em;color:#e9e9ed;
  background:linear-gradient(180deg,#26262c,#17171a);border:1px solid rgba(255,255,255,.18);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.12),0 3px 8px rgba(0,0,0,.4)}
.catbtn .cat-ic{color:#fff;opacity:1}
.catbtn .cat-ic svg{width:25px;height:25px}
.catbtn:hover{color:#fff;border-color:rgba(255,255,255,.34)}
.catbtn.active{background-image:none;background-color:#c20811;color:#fff;font-weight:800;
  border-color:rgba(255,255,255,.35);text-shadow:none;
  box-shadow:inset 0 -1.5px 0 rgba(255,255,255,.92),inset 0 1px 0 rgba(255,255,255,.28),0 4px 10px rgba(0,0,0,.45)}
.catbtn.active .cat-ic{color:#fff;opacity:1;filter:none;transform:none}
.catbtn.active:hover{color:#fff}
.catmenu{gap:8px}
@media (max-width:360px){.catbtn{font-size:11.5px;padding:8px 2px;letter-spacing:0}}
@media (prefers-reduced-motion: reduce){.catbtn{transition:none}.catbtn:active{transform:none}}

/* Apparition douce des affiches au défilement : fondu + petite montée en cascade, désactivé si mouvement réduit */
html.reveal-on .reveal{opacity:0;transform:translateY(16px) scale(.985)}
html.reveal-on .reveal.in{opacity:1;transform:none;transition:opacity .55s ease,transform .55s ease}
@media (prefers-reduced-motion: reduce){html.reveal-on .reveal{opacity:1;transform:none}}

/* Logo animé : cœur qui bat doucement + reflet qui traverse le titre « Ma Minette » (désactivé si mouvement réduit) */
.logo .heart{animation:coeurBat 1.8s ease-in-out infinite}
@keyframes coeurBat{0%,100%{transform:scale(1)}12%{transform:scale(1.14)}24%{transform:scale(1)}36%{transform:scale(1.08)}48%{transform:scale(1)}}
.logo b{background:linear-gradient(100deg,#fff 0%,#fff 38%,#ffb3ba 47%,#ffd479 50%,#fff 62%,#fff 100%);background-size:220% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;-webkit-text-fill-color:transparent;animation:titreReflet 3.6s ease-in-out infinite}
@keyframes titreReflet{0%{background-position:110% 0}55%{background-position:-30% 0}100%{background-position:-30% 0}}
@media (prefers-reduced-motion: reduce){.logo .heart{animation:none}.logo b{animation:none;background:none;color:#fff;-webkit-text-fill-color:#fff}}

/* Message du jour personnalisé (niveau 1, 25/12 soir) : carte sombre alignée sur le site */
.daily-card{display:flex;gap:10px;align-items:stretch;margin:0 0 14px}
.daily-main{flex:1 1 auto;min-width:0;min-height:56px;display:flex;gap:12px;align-items:center;text-align:left;background:linear-gradient(180deg,#232329,#151518);border:1px solid rgba(255,255,255,.16);border-radius:14px;color:#e8e8ec;padding:12px 14px;box-shadow:inset 0 1px 0 rgba(255,255,255,.12),0 3px 8px rgba(0,0,0,.4);cursor:pointer;font:inherit}
.daily-main:active{transform:scale(.99)}
.daily-heart{flex:none;width:38px;height:38px;border-radius:50%;background:linear-gradient(135deg,#a34a56,#b8060f);color:#fff;display:grid;place-items:center;box-shadow:inset 0 1px 0 rgba(255,255,255,.35),0 3px 8px rgba(0,0,0,.4)}
.daily-heart svg{width:20px;height:20px;display:block}
.daily-txt{display:flex;flex-direction:column;gap:2px;min-width:0}
.daily-txt strong{color:#fff;font-size:16px;line-height:1.25}
.daily-txt>span{font-size:14.5px;line-height:1.45;color:#c9c9cf}
.daily-txt .daily-cta{color:#ff7373;font-weight:800;font-size:13.5px;margin-top:2px}
.daily-listen{flex:none;width:52px;min-height:56px;border-radius:14px;background:#1d1d21;border:1px solid rgba(255,255,255,.16);color:#fff;display:grid;place-items:center;cursor:pointer;font:inherit}
.daily-listen svg{width:23px;height:23px;display:block}
.daily-listen[aria-pressed="true"]{background:#c20811;border-color:rgba(255,255,255,.35)}
.daily-main:focus-visible,.daily-listen:focus-visible{outline:3px solid #fff;outline-offset:2px}
@media (max-width:620px){.daily-heart{width:34px;height:34px}.daily-main{gap:10px;padding:11px 12px}}
@media (prefers-reduced-motion: reduce){.daily-main{transition:none}.daily-main:active{transform:none}}
/* Boutons de la fiche série : même ligne centrée juste sous l'affiche, même style que les boutons vidéo */
.series-actions{flex:1 1 100%;width:100%;display:flex;justify-content:center;gap:10px;flex-wrap:nowrap;margin-top:-8px}
.series-actions .btn{flex:1 1 0;min-width:0;min-height:48px;padding:10px 12px;font-size:clamp(11px,3vw,13px);line-height:1.2;border-radius:10px;white-space:nowrap}
#startBtn{width:auto;background:#8e3b46;border:2px solid #8e3b46;color:#fff}
#lastBtn{background:#000;border:2px solid #3a3a3a;color:#fff}

/* Harmonisation graphiste : palette stricte noir/blanc/rouge, alignements et tailles sobres */
.tag{padding:4px 11px;font-size:12.5px}
.tag.ok,.tag.complet,.tag.encours,.tag.incomplet{background:#1d1d21;border:1px solid rgba(255,255,255,.16);color:#e8e8ec}
.tag.st .dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#e8e8ec;margin-right:7px;vertical-align:1px}
.tag.st.encours .dot{background:#ff4747}
.tag.st.incomplet .dot{background:transparent;border:1.5px solid #8a8a92;box-sizing:border-box}
.epbtn .tick{color:#ff4747}
.epbtn.external{background:#141417;border:1px solid rgba(255,255,255,.14)}
.epbtn.external.current{border-color:#8e3b46;background:#2b1a1f;box-shadow:inset 0 0 0 2px #8e3b46}
.card .dispo.complet{color:#e8e8ec}.card .dispo.encours{color:#d29aa2}.card .dispo.incomplet{color:#9a9a9a}
.tags{justify-content:center}
.lead{display:block;width:fit-content;max-width:100%;margin:0 auto 14px;text-align:center}
#accueilJour{background:#141414;border-radius:16px;padding:18px 14px 6px;margin:14px 0 18px;color:#f5f5f5}
#accueilJour .aj-card{background:transparent;border:0;box-shadow:none;border-radius:0;overflow:visible}
#accueilJour .aj-title{color:#fff}
#accueilJour .aj-kicker{color:#ff4d57}
#accueilJour .aj-chip{background:rgba(255,255,255,.08);border-color:rgba(255,255,255,.28);color:#fff}
#accueilJour .aj-chip.active{background:#8e3b46;border-color:#8e3b46}
#accueilJour .aj-card h3{color:#fff}
#accueilJour .aj-card p{color:#d9d9d9}
#accueilJour .aj-info{color:#9a9a9a!important}
#accueilJour .aj-mini-title{color:#ff4d57}
#accueilJour .aj-row{border-top-color:rgba(255,255,255,.12)}
#accueilJour .aj-mid strong{color:#fff}
#accueilJour .aj-ep{color:#9a9a9a}
#accueilJour .aj-line{border-top-color:rgba(255,255,255,.12)}
#accueilJour .aj-line strong{color:#fff}
#accueilJour .aj-line span{color:#a8a8a8}
#accueilJour .aj-btn{background:#fff;color:#111;border:0;border-radius:8px}
#accueilJour .aj-mini{background:transparent;border:1px solid rgba(255,255,255,.4);color:#fff}
#accueilJour .aj-resume-link{color:#fff}
#accueilJour .aj-player{border-radius:12px;overflow:hidden}
#view-home:has(#accueilJour:not(:empty)) #heroZone,#view-home:has(#accueilJour:not(:empty)) #dailyZone{display:none}
#accueilJour{margin:4px 0 8px}
.aj-head{text-align:center;margin:16px 0 14px}
.aj-kicker{color:#c20811;font-size:11px;font-weight:800;letter-spacing:.24em;text-transform:uppercase}
.aj-title{font-size:25px;font-weight:850;line-height:1.15;color:#14213d;margin:6px 0 4px}
.aj-sub{color:#5b6b82;font-size:14.5px;line-height:1.45;max-width:360px;margin:0 auto}
.aj-card{background:#fff;border:1px solid #e3e8f0;border-radius:14px;overflow:hidden;margin:0 0 14px;box-shadow:0 6px 20px rgba(20,33,61,.06)}
.aj-card>img{width:100%;aspect-ratio:21/9;object-fit:cover;display:block;background:#111}
.aj-body{padding:16px;text-align:center}
.aj-badge{display:inline-block;background:#c20811;color:#fff;font-size:10.5px;font-weight:800;letter-spacing:.12em;text-transform:uppercase;padding:5px 10px;border-radius:6px}
.aj-badge.alt{background:#14213d}
.aj-card h3{font-size:21px;font-weight:800;line-height:1.2;color:#14213d;margin:10px 0 8px}
.aj-card p{font-size:15.5px;line-height:1.55;color:#33415c;text-align:left;margin:0}
.aj-info{font-size:11px!important;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:#8494ab!important;text-align:center!important;margin-top:10px!important}
.aj-btn{width:100%;margin-top:14px}
.aj-row{display:flex;align-items:center;gap:12px;padding:12px 2px;border-top:1px solid #eef1f6;text-align:left}
.aj-row:first-of-type{border-top:0}
.aj-row img{width:104px;aspect-ratio:16/9;object-fit:cover;border-radius:8px;border:1px solid rgba(20,33,61,.12);flex:none;background:#111}
.aj-mid{flex:1;min-width:0}
.aj-mid strong{display:block;font-size:16px;color:#14213d;line-height:1.25}
.aj-ep{font-size:13px;color:#8494ab}
.aj-mini{flex:none;min-height:48px;padding:10px 18px}
.aj-line{padding:8px 2px;border-top:1px solid #eef1f6;text-align:left}
.aj-line strong{display:block;color:#14213d;font-size:16px}
.aj-line span{font-size:13.5px;color:#5b6b82}
.aj-heart{width:44px;height:44px;margin:0 auto 10px;border-radius:50%;background:linear-gradient(160deg,#8e3b46,#6f2b35);display:grid;place-items:center;color:#fff}
.aj-heart svg{width:22px;height:22px}
.aj-msg{text-align:center!important;font-size:16px!important}
.aj-player{position:relative;background:#000}
.aj-player img{width:100%;aspect-ratio:16/9;object-fit:cover;display:block}
.aj-play{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:72px;height:72px;border-radius:50%;background:#fff;display:grid;place-items:center;color:#111;text-decoration:none;box-shadow:0 10px 26px rgba(0,0,0,.45)}
.aj-play svg{width:34px;height:34px;margin-left:4px}
.aj-play:active{transform:translate(-50%,-50%) scale(.94)}
.aj-play:focus-visible{outline:3px solid #fff;outline-offset:3px}
.aj-dur{position:absolute;right:10px;bottom:12px;background:rgba(0,0,0,.78);color:#fff;font-size:12px;font-weight:700;padding:3px 7px;border-radius:5px}
.aj-prog{position:absolute;left:0;right:0;bottom:0;height:4px;background:rgba(255,255,255,.35)}
.aj-prog i{display:block;height:100%;background:#8e3b46}
.aj-mini-title{font-size:11px;font-weight:800;letter-spacing:.14em;text-transform:uppercase;color:#c20811;text-align:left;margin:12px 0 5px}
.aj-resume-link{display:inline-flex;align-items:center;justify-content:center;min-height:48px;margin-top:6px;color:#14213d;font-size:14px;font-weight:750;text-decoration:underline;text-underline-offset:3px}
.aj-listen{display:inline-flex;align-items:center;justify-content:center;gap:12px;min-height:48px;margin-top:12px;padding:6px 18px 6px 6px;border-radius:999px;border:1px solid rgba(255,255,255,.4);background:rgba(255,255,255,.08);color:#fff;font-size:15px;font-weight:750;cursor:pointer;font-family:inherit}
.aj-listen-ico{width:40px;height:40px;border-radius:50%;background:#fff;color:#111;display:grid;place-items:center;font-size:15px;flex:none}
.aj-listen[aria-pressed="true"] .aj-listen-ico{background:#8e3b46;color:#fff}
.aj-badges{display:flex;justify-content:center;gap:8px;flex-wrap:wrap}
.aj-manque{border:1px solid rgba(255,255,255,.5);color:#fff;font-size:10.5px;font-weight:800;letter-spacing:.1em;text-transform:uppercase;padding:5px 10px;border-radius:6px;display:inline-flex;align-items:center;min-height:26px}
.aj-listen:active{transform:scale(.98)}
.aj-listen:focus-visible{outline:3px solid #fff;outline-offset:2px}
#accueilJour .aj-sous-titre{text-align:center;color:#a8a8a8;font-size:14px;line-height:1.45;margin:0 0 2px}
.aj-choix{display:flex;gap:10px;margin-top:12px}
.aj-choix-btn{flex:1 1 0;min-height:48px;padding:10px 8px;font-size:14.5px;line-height:1.25;text-decoration:none;background:transparent;border:1px solid rgba(255,255,255,.45);color:#fff;border-radius:8px}
.aj-choix-btn.primaire{background:#fff;color:#111;border-color:#fff}
.aj-submenu{display:flex;flex-wrap:wrap;justify-content:center;gap:6px;margin:0 0 12px}
.aj-chip{min-height:48px;padding:10px 14px;border-radius:999px;border:1px solid #cfd8e6;background:#fff;color:#14213d;font-size:13.5px;font-weight:750;cursor:pointer;font-family:inherit}
.aj-chip:active{transform:scale(.97)}
.aj-chip:focus-visible{outline:3px solid #c20811;outline-offset:2px}
.aj-chip.active{background:#c20811;border-color:#c20811;color:#fff}
.aj-card{scroll-margin-top:126px}
.aj-card.aj-focus{outline:3px solid #c20811;outline-offset:2px}
.lang-choices{justify-content:center}
.search-ic{display:inline-flex;color:#9a9a9a}
.ext-play{display:grid;place-items:center;width:64px;height:64px;margin:0 auto 14px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#d29aa2,#c40e18);color:#fff;font-size:27px;padding-left:5px;box-shadow:inset 0 1px 2px rgba(255,255,255,.5),inset 0 -3px 6px rgba(0,0,0,.35),0 6px 16px rgba(0,0,0,.4)}
.noresult{background:#141417;border:1px solid rgba(255,255,255,.14);color:#b9b9c0}
.upcard{border:2px solid rgba(255,255,255,.12)}
.hero-btns{flex-wrap:nowrap}
.hero-btns .nbtn{min-height:48px;padding:10px 18px;font-size:16px}
.nrow-head .seeall{font-size:13px;padding:6px 8px}
@media (max-width:620px){.nrow-head h2{font-size:15.5px}}

/* Vraies icônes SVG : même famille que le menu (trait fin, monochrome), thème vidéo */
.btn svg,.nbtn svg{width:18px;height:18px;flex:none;display:block}
.series-actions .btn{gap:7px;font-size:clamp(10.5px,2.9vw,12.5px)}
.series-actions .btn svg{width:15px;height:15px}
#view-watch .controls .btn svg{width:18px;height:18px}
.b2-ic svg{width:11px;height:11px;display:block}
.poster-infos .pi svg{width:13px;height:13px;opacity:.8;flex:none}
.poster-infos .pi.red svg{width:12px;height:12px;opacity:1}
.epbtn .tick svg{width:15px;height:15px;display:block}
.epbtn .hasres{color:#ff4747}
.epbtn .hasres svg{width:13px;height:13px;display:block}
.epbtn .langfr svg{width:11px;height:11px;vertical-align:-2px;margin-right:3px}
.epbtn .dur svg{width:11px;height:11px;vertical-align:-1px;margin-left:2px}
.lang-choice svg{width:17px;height:17px}
.seeall svg{width:14px;height:14px;vertical-align:-2px;margin-left:1px}
.nrow-head h2 svg{width:16px;height:16px;margin-right:8px;flex:none}
.logo .heart svg{width:21px;height:21px;display:block}
.ext-play{padding-left:0}
.ext-play svg{width:28px;height:28px;margin-left:4px}

/* Ajustements icônes : résumé et boutons vidéo (texte qui tient sur une ligne) */
.ep-resume h3 svg{width:15px;height:15px;vertical-align:-2px;margin-right:6px}
#view-watch .controls .btn{gap:7px;font-size:13.5px}
#view-watch .controls .btn svg{width:16px;height:16px}


/* ===== Beta fusionnée (26/12/2026) : résumé auto, Sélecteur, filtres, annotation.
   Préfixe mm- pour ne jamais entrer en collision avec les styles existants. ===== */
.mm-digest{background:#1f1f1f;border:1px solid #333;border-radius:14px;padding:16px;margin:6px 0 18px;box-shadow:0 10px 26px rgba(0,0,0,.35)}
.mm-dtop{display:flex;align-items:center;gap:12px}
.mm-dkick{color:#c98a92;font-size:.75rem;font-weight:900;text-transform:uppercase;letter-spacing:.08em;white-space:nowrap}
.mm-segs{display:flex;gap:6px;flex:1}
.mm-seg{flex:1;min-height:48px;background:none;border:0;padding:10px 2px;cursor:pointer}
.mm-seg i{display:block;height:6px;border-radius:99px;background:#3a3a3a;overflow:hidden}
.mm-seg b{display:block;height:100%;width:0;background:#c98a92}
.mm-seg.done b{width:100%}
.mm-seg.active b{animation:mmsegfill 6s linear forwards}
@keyframes mmsegfill{to{width:100%}}
.mm-digest.voicing .mm-seg.active b{width:100%;animation:none}
.mm-digest.paused .mm-seg.active b{animation-play-state:paused}
.mm-rot{position:relative;min-height:96px;margin-top:4px;touch-action:pan-y}
.mm-rot-item{position:absolute;inset:0;opacity:0;transition:opacity .6s ease;pointer-events:none}
.mm-rot-item.active{opacity:1;pointer-events:auto}
.mm-rot-item p{margin:6px 0;font-size:1.16rem;line-height:1.45}
.mm-rmeta{display:block;color:#b3b3b3;font-size:.92rem;margin-top:4px}
.mm-dcontrols{display:flex;gap:10px;flex-wrap:wrap;margin-top:10px}
.mm-dbtn{min-height:48px;padding:10px 16px;border-radius:999px;border:1px solid #454545;background:#2a2a2a;color:#f5f5f5;font-weight:700;font-size:.92rem;display:inline-flex;align-items:center;justify-content:center;gap:8px;cursor:pointer;flex:1 1 120px}
.mm-dbtn.mm-primary{background:#8e3b46;border-color:#8e3b46;color:#fff}
.mm-dbtn[aria-pressed="true"]{background:#8e3b46;border-color:#8e3b46;color:#fff}
.mm-dbtn.mm-off{opacity:.6}
.mm-dbtn.mm-off #mmVoiceLabel{text-decoration:line-through}
.mm-prio-chip{margin:12px 0 0;background:#8e3b46;color:#fff;border-radius:8px;padding:10px 12px;font-weight:700;font-size:.9rem}
.mm-ddetail{margin-top:14px;border-top:1px solid #333;padding-top:10px}
.mm-ddetail h3{margin:4px 0 10px;font-size:1rem}
.mm-ddetail li{margin:8px 0;color:#dcdcdc}
.mm-speedrow{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:12px;color:#b3b3b3;font-size:.88rem}
.mm-spdbtn{min-height:44px;min-width:52px;padding:8px 12px;border-radius:999px;border:1px solid #454545;background:#2a2a2a;color:#f5f5f5;font-weight:700;cursor:pointer}
.mm-spdbtn[aria-pressed="true"]{background:#8e3b46;border-color:#8e3b46;color:#fff}
.mm-dfoot{color:#b3b3b3;font-size:.85rem;margin:12px 0 0}
.mm-selcard{background:#1f1f1f;border:1px solid #333;border-radius:14px;overflow:hidden;margin-bottom:18px;box-shadow:0 10px 26px rgba(0,0,0,.35)}
.mm-selhero{position:relative;height:205px;background:#000}
.mm-selhero img{width:100%;height:100%;object-fit:cover;object-position:center 22%;display:block}
.mm-selhero::after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,0) 40%,rgba(0,0,0,.55) 72%,#1f1f1f 100%)}
.mm-selhero .mm-tag{position:absolute;top:12px;left:12px;z-index:1;background:#8e3b46;color:#fff;font-weight:800;font-size:.78rem;border-radius:99px;padding:5px 12px}
.mm-selhero .mm-when{position:absolute;left:12px;bottom:10px;z-index:1;background:rgba(0,0,0,.72);color:#fff;border:1px solid rgba(255,255,255,.35);font-size:.8rem;font-weight:700;border-radius:8px;padding:5px 10px}
.mm-selbody{padding:2px 16px 16px}
.mm-selbody h2{margin:6px 0 4px;font-size:1.35rem;text-align:center}
.mm-selmeta{color:#b3b3b3;margin:0 0 10px;text-align:center}
.mm-progress{height:10px;border-radius:99px;background:#333;overflow:hidden;margin:10px 0}
.mm-progress b{display:block;height:100%;background:#c98a92}
.mm-annotline{margin:8px 0 0;color:#e8a7ae;font-size:.92rem;text-align:center}
.mm-ordrow{display:flex;gap:10px;flex-wrap:wrap;margin:4px 0 14px}
.mm-ordrow .mm-dbtn{flex:1 1 150px}
.mm-selhead{text-align:center}
.mm-selhead h2{margin:18px 0 4px;font-size:1.3rem}
.mm-selhead p{color:#b3b3b3;margin:0 0 12px}
.mm-panel{background:#1f1f1f;border:1px solid #333;border-radius:12px;padding:16px;margin:18px 0}
.mm-searchbox{width:100%;min-height:52px;border-radius:999px;border:1px solid #333;background:#121212;color:#f5f5f5;padding:0 18px;font-size:1rem}
.mm-fgroup{margin-top:16px}
.mm-fgroup h3{margin:0 0 8px;font-size:.95rem}
.mm-chips{display:flex;flex-wrap:wrap;gap:8px}
.mm-chip{min-height:48px;padding:10px 14px;border-radius:999px;border:1px solid #454545;background:#2a2a2a;color:#f5f5f5;font-weight:700;font-size:.9rem;cursor:pointer}
.mm-chip .mm-cnt{opacity:.72;font-weight:600}
.mm-chip[aria-pressed="true"]{background:#8e3b46;border-color:#8e3b46;color:#fff}
.mm-fbar{display:flex;gap:10px;flex-wrap:wrap;margin-top:16px}
.mm-fbar .btn{flex:1 1 170px}
.mm-annotrow{margin-top:16px}
.mm-annot-flex{display:flex;gap:10px;flex-wrap:wrap;margin-top:10px}
.mm-annot-flex input{flex:1 1 200px;min-height:52px;border-radius:999px;border:1px solid #454545;background:#121212;color:#f5f5f5;padding:0 16px;font-size:1rem}
.mm-annot-flex .btn{flex:0 1 auto;width:auto}
.card .poster img{object-fit:cover}
@media (prefers-reduced-motion: reduce){
  .mm-rot-item{transition:none}
  .mm-seg.active b{animation:none;width:100%}
}


/* ===== Beta validée — validation globale auteur 26/12/2026 : barre du bas figée,
   voile affiches, recommandations locales, peaufinage R1. Additif : n'enlève rien. ===== */
body{padding-bottom:calc(84px + env(safe-area-inset-bottom))}
#view-series:not(.hidden),#view-watch:not(.hidden){padding-bottom:calc(96px + env(safe-area-inset-bottom))!important}
#view-home{scroll-padding-top:150px}
#mmResumeRoot,#mmSelecteurRoot,#mmRecosRoot,#mmFiltresRoot,#homeSections{scroll-margin-top:150px}
.mm-bottomnav{position:fixed;left:0;right:0;bottom:0;z-index:90;background:rgba(11,11,11,.97);border-top:1px solid #333333;padding:6px 4px calc(6px + env(safe-area-inset-bottom))}
.mm-bottomnav-row{max-width:680px;margin:0 auto;display:flex}
.mm-bottomnav a{flex:1;min-height:60px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;color:#b3b3b3;text-decoration:none;font-size:.78rem;font-weight:700;border-radius:12px;padding:6px 2px}
.mm-bottomnav a svg{width:23px;height:23px;flex:none}
.mm-bottomnav a:focus-visible{outline:3px solid #ffffff;outline-offset:-3px}
.mm-bottomnav a.mm-nav-on{color:#ffffff;box-shadow:inset 0 -3px 0 #8e3b46}
.mm-bottomnav a.mm-nav-on svg{color:#c98a92}
.poster::after{content:"";position:absolute;left:0;right:0;bottom:0;height:64%;background:linear-gradient(180deg,rgba(0,0,0,0),rgba(0,0,0,.55) 72%,rgba(0,0,0,.88));pointer-events:none;z-index:2}
.poster-caption{z-index:4}
.progbar i,.aj-prog i{background:#c98a92}
.mm-recos{margin:26px 0 4px}
.mm-recos h2{margin:0 0 4px;font-size:clamp(22px,3.4vw,30px)}
.mm-recos .mm-recos-sub{margin:0 0 12px;color:#b3b3b3}
.mm-reco{display:flex;gap:12px;align-items:center;background:#1f1f1f;border:1px solid #2e2e2e;border-radius:14px;padding:10px;color:#ffffff;text-decoration:none;margin-bottom:10px}
.mm-reco:focus-visible{outline:3px solid #ffffff;outline-offset:2px}
.mm-reco img{width:112px;height:63px;object-fit:cover;border-radius:8px;background:#262626;flex:none}
.mm-reco h3{margin:0 0 2px;font-size:1rem}
.mm-reco p{margin:0;color:#b3b3b3;font-size:.85rem}
@media (prefers-reduced-motion: reduce){.mm-bottomnav a{box-shadow:none}.mm-bottomnav a.mm-nav-on{box-shadow:inset 0 -3px 0 #8e3b46}}


/* Contraste R1 : l'accent bordeaux reste en fond de bouton (blanc dessus 7,33:1) ;
   quand il servait de texte ou de repère sur fond sombre, on prend le rose doux assorti. */
.backlink{color:#d29aa2}
.epbtn .tick{color:#d29aa2}
.epbtn.current{border-color:#c98a92;box-shadow:inset 0 0 0 2px #c98a92}
.epbtn.current .num{color:#d29aa2}
.epbtn.external .dur{color:#d29aa2}
:focus-visible{outline-color:#c98a92}

</style>
</head>
<body>
<div id="entrySplash" class="entry-splash" role="dialog" aria-modal="true" aria-label="Bienvenue sur Ma Minette">
  <div class="entry-in">
    <div class="logo-anim" role="img" aria-label="Ma Minette">
      <div class="logo-heart" aria-hidden="true"><svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 20.7C6.4 16.9 3 13.6 3 9.9 3 7.2 5 5 7.6 5c1.7 0 3.4.9 4.4 2.4C13 5.9 14.7 5 16.4 5 19 5 21 7.2 21 9.9c0 3.7-3.4 7-9 10.8Z"/></svg></div>
      <div class="logo-letters" aria-hidden="true"><span style="animation-delay:.10s">M</span><span style="animation-delay:.17s">a</span><span class="logo-sp" style="animation-delay:.24s"></span><span style="animation-delay:.31s">M</span><span style="animation-delay:.38s">i</span><span style="animation-delay:.45s">n</span><span style="animation-delay:.52s">e</span><span style="animation-delay:.59s">t</span><span style="animation-delay:.66s">t</span><span style="animation-delay:.73s">e</span></div>
      <div class="logo-rule" aria-hidden="true"></div>
      <p class="logo-sub" aria-hidden="true">Mes séries turques</p>
    </div>
    <button type="button" class="btn entry-btn" id="enterBtn">Entrer <svg aria-hidden="true" viewBox="0 0 24 24" width="19" height="19" fill="currentColor"><path d="M8 5v14l11-7z"/></svg></button>
    <p class="entry-hint">Le résumé démarre quand vous touchez Entrer</p>
  </div>
  <div class="intro-layer" id="introLayer" aria-hidden="true"><video id="introVideo" playsinline preload="auto" src="intro-resume.mp4"></video><audio id="introMusic" preload="none" loop></audio><div class="intro-slides" id="introSlides" hidden></div><div class="intro-reprise" id="introReprise" hidden><img id="introRepriseImg" alt=""><div class="intro-reprise-txt"><span>Ta reprise</span><h3 id="introRepriseTitle"></h3><p id="introRepriseText"></p></div></div><div class="intro-progress"><i id="introProgressBar"></i></div><button type="button" id="introSkipBtn" class="intro-skip-btn" aria-label="Quitter le résumé">Quitter le résumé <svg aria-hidden="true" viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg></button></div>
</div>
<header class="top">
  <div class="top-in">
    <button class="logo" id="logoBtn" aria-label="Ma Minette, retour à l’accueil">
      <span class="heart" aria-hidden="true"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/></svg></span>
      <span><b>Ma Minette</b><small>Mes séries turques préférées</small></span>
    </button>
      <div class="search">
        <label class="sr-only" for="searchInput">Chercher une série</label>
        <span class="search-ic" aria-hidden="true"><svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 20 20"/></svg></span>
        <input id="searchInput" type="search" placeholder="Rechercher…" aria-label="Chercher une série">
      </div>
  </div>
  <nav class="catnav" aria-label="Catégories de séries">
    <div class="catnav-in">
      <div class="catmenu">
        <button class="catbtn" data-catlink="home"><span class="cat-ic" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M3 20h18"/><path d="M6.5 20V14h11V20"/><path d="M8 14a4 4 0 0 1 8 0"/><path d="M12 10V7.6"/><path d="M13.2 4.9A1.7 1.7 0 1 0 13.2 7.3 1.35 1.35 0 1 1 13.2 4.9Z"/><path d="M4.3 20V9.5M3.4 12.8h1.8M3.6 9.5 4.3 7l.7 2.5"/><path d="M19.7 20V9.5M18.8 12.8h1.8M18.3 9.5 19 7l.7 2.5"/><path d="M10.8 20v-2.4a1.2 1.2 0 0 1 2.4 0V20"/></svg></span>Accueil</button>
        <button class="catbtn" data-catlink="encours"><span class="cat-ic" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M2.6 10.4 5.2 4.4h15.6l.6 6"/><path d="M7.7 4.6 6.4 10.3M11.9 4.6l-1.3 5.7M16.1 4.6l-1.3 5.7"/><path d="M3.5 10.2h17V19a1.6 1.6 0 0 1-1.6 1.6H5.1A1.6 1.6 0 0 1 3.5 19Z"/><path d="M6.6 14h6.2M6.6 17h3.8"/></svg></span>En cours</button>
        <button class="catbtn" data-catlink="terminees"><span class="cat-ic" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M7 4h10v4.5c0 2.8-2.2 5-5 5s-5-2.2-5-5Z"/><path d="M7 5.2H4.9a2.6 2.6 0 0 0 2.7 4.6M17 5.2h2.1a2.6 2.6 0 0 1-2.7 4.6"/><path d="M12 13.5V17M9.4 17h5.2M8.6 20h6.8"/><polygon points="12,7.2 12.42,8.06 13.36,8.18 12.68,8.84 12.86,9.76 12,9.3 11.14,9.76 11.32,8.84 10.64,8.18 11.58,8.06" fill="currentColor" stroke="none"/></svg></span>Terminées</button>
        <button class="catbtn" data-catlink="prochainement"><span class="cat-ic" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"><path d="M3 9.2A2.2 2.2 0 0 1 5.2 7h13.6A2.2 2.2 0 0 1 21 9.2v1.1a2.4 2.4 0 0 0 0 3.4v1.1a2.2 2.2 0 0 1-2.2 2.2H5.2A2.2 2.2 0 0 1 3 14.8v-1.1a2.4 2.4 0 0 0 0-3.4Z"/><path d="M15.5 7v10" stroke-dasharray="2 2.2"/><polygon points="9.3,9.9 9.9,11.2 11.3,11.35 10.25,12.3 10.55,13.65 9.3,12.95 8.05,13.65 8.35,12.3 7.3,11.35 8.7,11.2" fill="currentColor" stroke="none"/></svg></span>Bientôt</button>
      </div>
    </div>
  </nav>
</header>

<main>
  <!-- Accueil -->
  <section id="view-home">
    <div id="mmResumeRoot"></div>
    <section id="accueilJour" aria-label="Page d'accueil — le résumé de ta visite"></section>
    <div id="heroZone"></div>
    <div id="dailyZone"></div>
    <div id="resumeZone"></div>
    <div id="mmSelecteurRoot"></div>
    <div id="mmRecosRoot"></div>
    <h1 id="homeTitle" tabindex="-1">Mes séries</h1>
    <p class="lead" id="homeLead"></p>
    <div id="mmFiltresRoot"></div>
    <div id="homeSections"></div>
  </section>

  <!-- Catégorie -->
  <section id="view-cat" class="hidden">
    <h1 id="catTitle" tabindex="-1"></h1>
    <p class="lead" id="catLead"></p>
    <div class="grid" id="catGrid"></div>
    <div class="noresult hidden" id="catEmpty">
      <p style="font-size:20px;margin:0">Rien à afficher ici pour le moment.</p>
    </div>
  </section>

  <!-- Recherche -->
  <section id="view-search" class="hidden">
    <h1 id="searchTitle" tabindex="-1">Recherche</h1>
    <p class="lead" id="searchLead"></p>
    <div class="grid" id="searchGrid"></div>
    <div class="noresult hidden" id="noResult">
      <p style="font-size:20px;margin:0 0 14px">Aucune série ne correspond à cette recherche.</p>
      <button class="btn ghost" id="clearSearch">Tout afficher</button>
    </div>
  </section>

  <!-- Fiche série -->
  <section id="view-series" class="hidden" role="dialog" aria-label="Fiche de la série">
    <button class="backlink" id="seriesBack">← Toutes les séries</button>
    <div id="seriesDetail"></div>
  </section>

  <!-- Lecteur -->
  <section id="view-watch" class="hidden" role="dialog" aria-label="Lecteur de l’épisode">
    <button class="backlink" id="watchBack">← Les épisodes</button>
    <h2 class="watch-title" id="watchTitle" tabindex="-1"></h2>
    <p class="orig" id="watchOrig"></p>
    <div class="player-wrap" id="playerWrap"></div>
    <div class="next-countdown hidden" id="nextCountdown" role="status"><span id="nextCountdownTxt"></span><button class="btn" id="nextNowBtn" type="button"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5.5v13l11-6.5Z"/></svg> Épisode suivant</button><button class="btn ghost" id="nextCancelBtn" type="button">Annuler</button></div>
    <div class="ext-notice hidden" id="extNotice">
      <span class="ext-play" aria-hidden="true"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5.5v13l11-6.5Z"/></svg></span>
      <p><strong>Cette version officielle ne peut pas être lue directement ici.</strong><br>
      Un seul appui sur le bouton ci-dessous ouvre l’épisode sur la chaîne officielle YouTube.</p>
      <a class="btn" id="extLink" href="#" target="_blank" rel="noopener">Regarder sur YouTube ↗</a>
    </div>
    <div class="controls">
      <button class="btn ghost" id="prevBtn"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M18 5.5v13L9.5 12Z"/><rect x="4.9" y="5.5" width="2.7" height="13" rx="1.1"/></svg> Épisode précédent</button>
      <button class="btn" id="nextBtn"><svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6 5.5v13l8.5-6.5Z"/><rect x="16.4" y="5.5" width="2.7" height="13" rx="1.1"/></svg> Épisode suivant</button>
    </div>
    <p class="lang-note hidden" id="langNote" role="status"></p>
    <div class="lang-choices hidden" id="langChoices" role="group" aria-label="Choisir la langue des sous-titres">
      <button type="button" class="lang-choice" id="langFrBtn" aria-pressed="false"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><rect x="3" y="5.5" width="18" height="13" rx="3"/><path d="M7 10h6M7 13.8h3.6M14 13.8h3"/></svg> Français</button>
      <button type="button" class="lang-choice" id="langSqBtn" aria-pressed="false"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><rect x="3" y="5.5" width="18" height="13" rx="3"/><path d="M7 10h6M7 13.8h3.6M14 13.8h3"/></svg> Albanais</button>
    </div>
    <div class="ep-resume hidden" id="epResume">
      <h3><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true" style="vertical-align:-2px;margin-right:6px"><path d="M7 3.5h6.8L18.5 8v12.5H7Z"/><path d="M13.7 3.7v4.5h4.5"/><path d="M9.6 13h4.8M9.6 16.4h4.8" stroke-linecap="round"/></svg>Résumé de cet épisode</h3>
      <p id="epResumeText"></p>
      <p class="src" id="epResumeSrc"></p>
    </div>
  </section>
</main>

<footer>
  Vidéos : chaînes officielles YouTube des diffuseurs turcs (Kanal D, Star TV, Show TV, ATV), lues directement sur cette page.
  Votre progression et les épisodes déjà vus sont mémorisés sur cet appareil uniquement.
</footer>
  <nav class="mm-bottomnav" id="mmBottomNav" aria-label="Menu principal">
    <div class="mm-bottomnav-row">
      <a href="#/" data-mm2-nav="home" aria-current="page"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 10.5 12 3l9 7.5"/><path d="M5 9v11h14V9"/><path d="M9.5 20v-6h5v6"/></svg><span>Accueil</span></a>
      <a href="#/" data-mm2-nav="series"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="3" width="8" height="8" rx="1.5"/><rect x="3" y="13" width="8" height="8" rx="1.5"/><rect x="13" y="13" width="8" height="8" rx="1.5"/></svg><span>Séries</span></a>
      <a href="#/" data-mm2-nav="reprendre"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/></svg><span>Reprendre</span></a>
      <a href="#/" data-mm2-nav="memoire"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 3h12v18l-6-4.5L6 21z"/></svg><span>Mémoire</span></a>
    </div>
  </nav>
<noscript><p style="text-align:center;padding:20px">Ce site a besoin de JavaScript pour afficher les séries et le lecteur.</p></noscript>

<script src="https://www.youtube.com/iframe_api"></script>
<script>
"use strict";
const SERIES = __SERIES_DATA__;
const UPCOMING = __UPCOMING_DATA__;
const INTRO_JOUR = __INTRO_JOUR_DATA__;
const MESSAGE_PERSO = __MESSAGE_PERSO_DATA__;
const INTRO_AUDIO = __INTRO_AUDIO_DATA__;
const TRAILERS_OFFICIELS = {karakuyu: 't2-kYNXfYKA'};
const byId = {};
SERIES.forEach(s => byId[s.id] = s);

const $ = id => document.getElementById(id);
function storeGet(k, d){ try{ const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; }catch(e){ return d; } }
function storeSet(k, v){ try{ localStorage.setItem(k, JSON.stringify(v)); }catch(e){} }
let watched = storeGet('mm-watched', {});      // {serieId: [n, ...]}
let progress = storeGet('mm-progress', {});    // {serieId: {n, t}}
let lastWatch = storeGet('mm-last', null);     // {sid, n}
let favs = storeGet('mm-favs', []);          // [serieId, ...] (ordre d'ajout)
if(!Array.isArray(favs)) favs = [];

const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const norm = s => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i').toLowerCase();
function fmtDur(s){
  if(!s || s < 60) return '';
  const h = Math.floor(s/3600), m = Math.round((s%3600)/60);
  return h > 0 ? (h + ' h ' + String(m).padStart(2,'0')) : (m + ' min');
}
function firstEmbed(s){ return s.episodes.find(e => e.mode === 'embed') || s.episodes[0]; }
function thumbImg(s, cls){
  const ep = firstEmbed(s);
  return ep && ep.id ? `<img class="${cls||''}" src="https://i.ytimg.com/vi/${ep.id}/maxresdefault.jpg" alt="" loading="lazy" decoding="async" onerror="this.remove()">` : '';
}
function statusTag(s){
  const txt = s.dispo_classe === 'complet' ? 'Complète' : (s.dispo_classe === 'encours' ? 'En cours' : 'Incomplète');
  return `<span class="tag st ${esc(s.dispo_classe)}"><i class="dot" aria-hidden="true"></i>${txt}</span>`;
}
function fmtMaj(iso){
  if(!iso) return '';
  const p = iso.split('-');
  return p.length === 3 ? `${+p[2]}/${+p[1]}/${p[0]}` : iso;
}
function isWatched(sid, n){ return (watched[sid] || []).includes(n); }
function markWatched(sid, n){
  watched[sid] = watched[sid] || [];
  if(!watched[sid].includes(n)){ watched[sid].push(n); storeSet('mm-watched', watched); }
}
function isFav(sid){ return favs.includes(sid); }
function favButtonHTML(s){
  const on = isFav(s.id);
  return `<button type="button" class="fav-btn" data-fav="${s.id}" aria-pressed="${on}" aria-label="${on ? 'Retirer des favoris : ' : 'Ajouter aux favoris : '}${esc(s.titre)}" title="${on ? 'Dans mes favoris' : 'Ajouter aux favoris'}">${on ? '♥' : '♡'}</button>`;
}
function paintFavButtons(){
  document.querySelectorAll('[data-fav]').forEach(b => {
    const on = isFav(b.dataset.fav);
    b.setAttribute('aria-pressed', on);
    if(b.classList.contains('fav-btn')){ b.textContent = on ? '♥' : '♡'; }
    else { b.textContent = on ? '♥ Dans mes favoris' : '♡ Ajouter aux favoris'; }
    const s = byId[b.dataset.fav];
    if(s && b.classList.contains('fav-btn')) b.setAttribute('aria-label', (on ? 'Retirer des favoris : ' : 'Ajouter aux favoris : ') + s.titre);
  });
}
function toggleFav(sid){
  favs = isFav(sid) ? favs.filter(id => id !== sid) : [...favs, sid];
  storeSet('mm-favs', favs);
  paintFavButtons();
  const h = location.hash || '';
  if(h.indexOf('#/cat/fav') === 0) renderCat('fav');
  else if(h === '' || h === '#' || h === '#/') renderHome();
}

/* ---------- Accueil ---------- */
const IC = {
  play: '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5.5v13l11-6.5Z"/></svg>',
  next: '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6 5.5v13l8.5-6.5Z"/><rect x="16.4" y="5.5" width="2.7" height="13" rx="1.1"/></svg>',
  prev: '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M18 5.5v13L9.5 12Z"/><rect x="4.9" y="5.5" width="2.7" height="13" rx="1.1"/></svg>',
  info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="12" cy="12" r="8.5"/><path d="M12 11v5" stroke-linecap="round"/><circle cx="12" cy="7.9" r="1.2" fill="currentColor" stroke="none"/></svg>',
  doc: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M7 3.5h6.8L18.5 8v12.5H7Z"/><path d="M13.7 3.7v4.5h4.5"/><path d="M9.6 13h4.8M9.6 16.4h4.8" stroke-linecap="round"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12.8l4.4 4.4L19 7.6"/></svg>',
  ext: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 17 17 7M9.2 7H17v7.8"/></svg>',
  cc: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><rect x="3" y="5.5" width="18" height="13" rx="3"/><path d="M7 10h6M7 13.8h3.6M14 13.8h3"/></svg>',
  cal: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><rect x="4" y="5.5" width="16" height="15" rx="2.5"/><path d="M4 10.6h16M8.6 3.4v4.2M15.4 3.4v4.2"/></svg>',
  star: '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 3.6l2.5 5.2 5.7.8-4.1 4 1 5.7L12 16.6l-5.1 2.7 1-5.7-4.1-4 5.7-.8Z"/></svg>',
  chev: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9.5 5l6.5 7-6.5 7"/></svg>'
};
let query = '';
function cardHTML(s){
  const ep = firstEmbed(s);
  const frN = s.episodes.reduce((n, e) => n + (e.lang && e.lang.fr ? 1 : 0), 0);
  const majTs = s.maj ? new Date(s.maj + 'T12:00:00').getTime() : 0;
  const isNew = majTs && (Date.now() - majTs < 10 * 864e5) && (Date.now() - majTs >= -864e5);
  const addedTs = s.added ? new Date(s.added + 'T12:00:00').getTime() : 0;
  const isNewSeries = addedTs && (Date.now() - addedTs < 10 * 864e5) && (Date.now() - addedTs >= -864e5);
  const newBadge = isNewSeries ? '<span class="badge2 serie" role="img" aria-label="Nouvelle série"><i class="b2-ic" aria-hidden="true">' + IC.star + '</i><span class="b2w-wrap" aria-hidden="true"><span class="b2w w1">Nouvelle</span><span class="b2w w2">Série</span></span></span>' : (isNew && !isNewSeries ? '<span class="badge2 episode" role="img" aria-label="Nouvel épisode"><i class="b2-ic" aria-hidden="true">' + IC.play + '</i><span class="b2w-wrap" aria-hidden="true"><span class="b2w w1">Nouvel</span><span class="b2w w2">Épisode</span></span></span>' : '');
  const prog = progress[s.id];
  const resumed = prog && s.episodes.some(e => e.n === prog.n);
  const pct = (prog && ep && ep.duree && prog.n === ep.n && prog.t > 15) ? Math.min(95, Math.round(prog.t / ep.duree * 100)) : 0;
  return `<div class="card" data-mmsid="${s.id}" data-mmgenre="${esc((s.genre||[]).join('|'))}" data-mmchaine="${esc(s.chaine||'')}" data-mmstatut="${esc(s.statut||'')}" data-mmdispo="${esc(s.dispo_classe||'')}" data-mmresume="${s.episodes.some(e=>e.resume)?'oui':'non'}" data-mmtitre="${esc(norm(s.titre))}">
    <button type="button" class="card-open" data-serie="${s.id}" aria-label="${esc(s.titre)}, ${s.episodes.length} épisodes">
    <div class="poster" style="background:linear-gradient(135deg,${s.hue[0]},${s.hue[1]})">
      ${newBadge}
      <span class="initial" aria-hidden="true">${esc(s.titre.charAt(0))}</span>
      ${thumbImg(s)}
      <span class="poster-caption" aria-hidden="true"><span class="poster-title">${esc(s.titre)}</span></span>
      ${pct ? `<span class="progbar" aria-hidden="true"><i style="width:${pct}%"></i></span>` : ''}
    </div>
    <div class="poster-infos"><span class="pi num">${s.episodes.length}</span><span class="pi st ${s.dispo_classe === 'complet' ? 'complet' : (s.dispo_classe === 'encours' ? 'encours' : 'incomplet')}"><i class="dot" aria-hidden="true"></i>${s.dispo_classe === 'complet' ? 'Complète' : (s.dispo_classe === 'encours' ? 'En cours' : 'Incomplète')}</span>${resumed ? `<span class="pi red">${IC.play} Reprendre ép. ${prog.n}</span>` : ''}</div>
    </button>
  </div>`;
}
let heroIsResume = false;
function heroBox(s, ep, kicker, isResume){
  const img = (ep && ep.id) ? `<img class="hero-bg" src="https://i.ytimg.com/vi/${ep.id}/maxresdefault.jpg" alt="" onerror="this.remove()">` : '';
  const where = isResume ? ('Épisode ' + ep.n + ' sur ' + s.episodes.length) : (s.episodes.length + ' épisodes');
  const playLbl = isResume ? IC.play + ' Reprendre' : IC.play + ' Lecture';
  return `<div class="hero">${img}<div class="hero-shade"></div>
    <div class="hero-in">
      <p class="hero-kicker">${kicker}</p>
      <h2 class="hero-title">${esc(s.titre)}</h2>
      <p class="hero-meta">${s.dispo_classe === 'complet' ? 'Complète' : (s.dispo_classe === 'encours' ? 'En cours' : 'Incomplète')} • ${where}</p>
      <div class="hero-btns">
        <button class="nbtn primary" id="heroPlay" data-sid="${s.id}" data-n="${ep.n}">${playLbl}</button>
        <button class="nbtn ghost" id="heroInfo" data-sid="${s.id}">${IC.info} Plus d’infos</button>
      </div>
    </div></div>`;
}
function sectionHTML(icon, title, cat, cards){
  return `<section class="homesec"><div class="nrow-head"><h2>${icon ? icon + ' ' : ''}${title}</h2><button class="seeall" data-catlink="${cat}" aria-label="Tout voir : ${title}">Tout voir ${IC.chev}</button></div><div class="rowgrid" role="region" aria-label="${title} — faites glisser horizontalement">${cards}</div></section>`;
}
/* Apparition douce des affiches au défilement (respecte prefers-reduced-motion) */
let revealIO = null, revealQueued = false;
function initReveal(){
  if(revealIO === null){
    if(!('IntersectionObserver' in window) || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    document.documentElement.classList.add('reveal-on');
    revealIO = new IntersectionObserver((entries) => {
      entries.forEach((e, i) => { if(e.isIntersecting){ e.target.style.transitionDelay = Math.min(i * 70, 280) + 'ms'; e.target.classList.add('in'); revealIO.unobserve(e.target); } });
    }, {threshold: .12, rootMargin: '0px 0px -6% 0px'});
  }
  if(!revealIO) return;
  document.querySelectorAll('.card:not(.reveal), .upcard:not(.reveal), .resume-card:not(.reveal)').forEach(el => { el.classList.add('reveal'); revealIO.observe(el); });
}
function watchReveal(){
  initReveal();
  if(!('MutationObserver' in window) || !document.body) return;
  const mo = new MutationObserver(() => {
    if(revealQueued) return; revealQueued = true;
    requestAnimationFrame(() => { revealQueued = false; initReveal(); });
  });
  mo.observe(document.body, {childList: true, subtree: true});
}
watchReveal();
/* ---------- Message du jour (automatique, données du site + appareil) ---------- */
function dailyMsgData(){
  const now = new Date();
  const greet = (now.getHours() >= 5 && now.getHours() < 18 ? 'Bonjour' : 'Bonsoir') + ' Ma Minette';
  const noonToday = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 12).getTime();
  let best = null;
  SERIES.forEach(s => {
    if(s.statut !== 'En cours' || !s.episodes.length || !s.maj) return;
    const maj = new Date(s.maj + 'T12:00:00').getTime();
    const age = (noonToday - maj) / 864e5;
    if(age >= -1 && age < 3 && (!best || maj > best.maj)) best = {s:s, ep:s.episodes[s.episodes.length - 1], maj:maj};
  });
  if(best) return {greet:greet, text:'Le nouvel épisode de ' + best.s.titre + ' est arrivé. Ton canapé et ton pop-corn t’attendent.', cta:'Regarder l’épisode ' + best.ep.n, hash:'#/voir/' + best.s.id + '/' + best.ep.n};
  if(lastWatch && byId[lastWatch.sid]){
    const s = byId[lastWatch.sid];
    const ep = s.episodes.find(e => e.n === lastWatch.n);
    if(ep) return {greet:greet, text:'On se retrouve à l’épisode ' + ep.n + ' de ' + s.titre + ', là où tu t’étais arrêtée. Le meilleur reste à venir.', cta:'Reprendre : ' + s.titre, hash:'#/voir/' + s.id + '/' + ep.n};
  }
  const plans = [
    {titre:'Journée douceur', phrase:'Un seul épisode ou rien du tout, aujourd’hui c’est toi qui choisis.', genres:['Romance', 'Comédie romantique']},
    {titre:'Journée romance', phrase:'Aujourd’hui, place aux belles histoires d’amour.', genres:['Romance', 'Comédie romantique']},
    {titre:'Journée drame', phrase:'Aujourd’hui, place aux grandes émotions.', genres:['Drame']},
    {titre:'Journée enquête', phrase:'Aujourd’hui, place aux mystères et aux frissons.', genres:['Policier', 'Thriller', 'Mystère']},
    {titre:'Journée romance', phrase:'Aujourd’hui, place aux belles histoires d’amour.', genres:['Romance', 'Comédie romantique']},
    {titre:'Journée drame', phrase:'Aujourd’hui, place aux grandes émotions.', genres:['Drame']},
    {titre:'Journée marathon', phrase:'Aujourd’hui, installe-toi confortablement : marathon bien mérité.', genres:['Drame', 'Romance']}
  ];
  const plan = plans[now.getDay()];
  const cand = SERIES.filter(s => (s.genre || []).some(g => plan.genres.includes(g))).sort((a,b) => {
    const ea = a.statut === 'En cours' ? 0 : 1, eb = b.statut === 'En cours' ? 0 : 1;
    return ea - eb || String(b.maj || '').localeCompare(String(a.maj || ''));
  })[0];
  if(cand) return {greet:greet, text:plan.titre + ' : ' + plan.phrase + ' « ' + cand.titre + ' » t’attend.', cta:'Découvrir : ' + cand.titre, hash:'#/serie/' + cand.id};
  return {greet:greet, text:plan.titre + ' : ' + plan.phrase, cta:'Voir les séries en cours', hash:'#/cat/encours'};
}
function dailyMsgHTML(){
  const d = dailyMsgData();
  if(!d) return '';
  return `<section class="daily-card" aria-label="Message du jour"><button type="button" class="daily-main" id="dailyGo" data-hash="${esc(d.hash)}"><span class="daily-heart" aria-hidden="true"><svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 20.7C6.4 16.9 3 13.6 3 9.9 3 7.2 5 5 7.6 5c1.7 0 3.4.9 4.4 2.4C13 5.9 14.7 5 16.4 5 19 5 21 7.2 21 9.9c0 3.7-3.4 7-9 10.8Z"/></svg></span><span class="daily-txt"><strong>${esc(d.greet)}</strong><span>${esc(d.text)}</span><span class="daily-cta">${esc(d.cta)}</span></span></button><button type="button" class="daily-listen" id="dailyListen" data-text="${esc(d.greet + '. ' + d.text)}" aria-label="Écouter le message du jour" aria-pressed="false"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 9.5v5h3.5L12 18.5v-13L7.5 9.5H4Z" fill="currentColor" stroke="none"/><path d="M15 9.2a4 4 0 0 1 0 5.6M17.8 6.8a7.5 7.5 0 0 1 0 10.4"/></svg></button></section>`;
}
function bindDailyMsg(){
  const go = $('dailyGo'), listen = $('dailyListen');
  if(go) go.addEventListener('click', () => location.hash = go.dataset.hash);
  if(!listen) return;
  listen.addEventListener('click', () => {
    try{
      if(!('speechSynthesis' in window)) return;
      if(window.speechSynthesis.speaking){ window.speechSynthesis.cancel(); listen.setAttribute('aria-pressed', 'false'); return; }
      const u = new SpeechSynthesisUtterance(listen.dataset.text || '');
      u.lang = 'fr-FR'; u.rate = 0.98; u.pitch = 1.05;
      u.onstart = () => listen.setAttribute('aria-pressed', 'true');
      u.onend = u.onerror = () => listen.setAttribute('aria-pressed', 'false');
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(u);
    }catch(e){}
  });
}
function renderHome(){
  const encours = SERIES.filter(s => s.statut === 'En cours');
  const terminees = SERIES.filter(s => s.statut !== 'En cours');
  const soon = UPCOMING || [];
  const totalEps = SERIES.reduce((a,s) => a + s.episodes.length, 0);
  $('homeLead').textContent = SERIES.length + ' séries · ' + totalEps + ' épisodes';
  heroIsResume = false;
  const hz = $('heroZone');
  let heroDone = false;
  const newCands = SERIES.filter(s => s.statut === 'En cours').map(s => {
    const seen = [...(watched[s.id] || []), ...(progress[s.id] ? [progress[s.id].n] : [])];
    if(!seen.length || !s.episodes.length) return null;
    const latest = s.episodes[s.episodes.length - 1];
    const majTs = s.maj ? new Date(s.maj + 'T12:00:00').getTime() : 0;
    const recent = !majTs || (Date.now() - majTs < 14 * 864e5);
    return (latest.n > Math.max(...seen) && recent) ? {s, ep: latest, majTs} : null;
  }).filter(Boolean).sort((a, b) => b.majTs - a.majTs);
  if(newCands.length){
    hz.innerHTML = heroBox(newCands[0].s, newCands[0].ep, '🆕 NOUVEL ÉPISODE DISPONIBLE', false);
    heroDone = true;
  }
  if(lastWatch && byId[lastWatch.sid]){
    const s = byId[lastWatch.sid];
    const ep = s.episodes.find(e => e.n === lastWatch.n);
    if(ep){ hz.innerHTML = heroBox(s, ep, '▶ REPRENDRE OÙ VOUS ÉTIEZ', true); heroIsResume = true; heroDone = true; }
  }
  if(!heroDone){
    const feat = [...encours].sort((a,b) => (b.maj || '').localeCompare(a.maj || ''))[0] || SERIES[0];
    if(feat){
      const prog = progress[feat.id];
      const ep = feat.episodes.find(e => e.n === (prog ? prog.n : 1)) || feat.episodes[0];
      hz.innerHTML = heroBox(feat, ep, 'À LA UNE • EN PRODUCTION', false);
    }
  }
  $('dailyZone').innerHTML = dailyMsgHTML(); bindDailyMsg();
  const hp = $('heroPlay'), hi = $('heroInfo');
  if(hp) hp.addEventListener('click', () => location.hash = '#/voir/' + hp.dataset.sid + '/' + hp.dataset.n);
  if(hi) hi.addEventListener('click', () => location.hash = '#/serie/' + hi.dataset.sid);
  const sections = [];
  if(encours.length) sections.push(sectionHTML('', 'En production', 'encours', encours.map(cardHTML).join('')));
  if(terminees.length) sections.push(sectionHTML('', 'Séries terminées', 'terminees', terminees.map(cardHTML).join('')));
  if(soon.length) sections.push(sectionHTML('', 'Prochainement — bientôt à l’antenne', 'prochainement', soon.map(upcardHTML).join('')));
  $('homeSections').innerHTML = sections.join('');
  bindCards($('homeSections'));
  renderResume();
}
function renderResume(){
  const z = $('resumeZone');
  const items = Object.keys(progress).map(sid => {
    const s = byId[sid], p = progress[sid];
    if(!s || !p || !p.n) return null;
    const ep = s.episodes.find(e => e.n === p.n);
    return ep ? {s, ep, p} : null;
  }).filter(Boolean).sort((a, b) => (b.p.ts || 0) - (a.p.ts || 0) || (b.p.t || 0) - (a.p.t || 0));
  if(!items.length){ z.innerHTML = ''; return; }
  const cards = items.slice(0, 8).map(({s, ep, p}) => {
    const pct = (ep.duree && p.t > 15) ? Math.min(95, Math.round(p.t / ep.duree * 100)) : 0;
    const left = ep.duree ? Math.max(0, ep.duree - (p.t || 0)) : 0;
    const img = ep.id ? `<img src="https://i.ytimg.com/vi/${ep.id}/maxresdefault.jpg" alt="" loading="lazy" decoding="async" onerror="this.remove()">` : '';
    const sub = (p.t > 15 ? `Reprendre à ${fmtDur(p.t)}` : `Épisode ${ep.n}`) + (left ? ` • reste ${fmtDur(left)}` : '');
    return `<button class="resume-card" data-sid="${s.id}" data-n="${ep.n}" aria-label="Reprendre ${esc(s.titre)}, épisode ${ep.n}">
      <span class="resume-thumb">${img}${pct ? `<span class="progbar" aria-hidden="true"><i style="width:${pct}%"></i></span>` : ''}</span>
      <span class="resume-meta"><b>${esc(s.titre)}</b><small>Épisode ${ep.n} • ${esc(sub)}</small></span>
    </button>`;
  }).join('');
  z.innerHTML = `<section aria-label="Reprendre vos séries"><div class="nrow-head"><h2>${IC.play} Reprendre vos séries</h2></div><div class="resume-row">${cards}</div></section>`;
  z.querySelectorAll('.resume-card').forEach(b => b.addEventListener('click', () => location.hash = '#/voir/' + b.dataset.sid + '/' + b.dataset.n));
}

/* ---------- Prochainement (séries annoncées, pas encore diffusées) ---------- */
/* ---------- Navigation par catégories + recherche ---------- */
function bindCards(root){
  if(!root) return;
  root.querySelectorAll('.card-open').forEach(c =>
    c.addEventListener('click', () => location.hash = '#/serie/' + c.dataset.serie));
  root.querySelectorAll('.fav-btn[data-fav]').forEach(b =>
    b.addEventListener('click', ev => { ev.preventDefault(); ev.stopPropagation(); toggleFav(b.dataset.fav); }));
}
function setActiveCat(key){
  document.querySelectorAll('.catbtn').forEach(b => {
    const on = b.dataset.catlink === key;
    b.classList.toggle('active', on);
    if(on) b.setAttribute('aria-current', 'page'); else b.removeAttribute('aria-current');
  });
}
function upcardHTML(u){
  return `<div class="upcard">
    <div class="poster" style="background:linear-gradient(135deg,${u.hue[0]},${u.hue[1]})">
      <span class="badge">Bientôt</span>
      <span class="initial" aria-hidden="true">${esc(u.titre.charAt(0))}</span>
      <span class="poster-caption" aria-hidden="true"><span class="poster-title">${esc(u.titre)}</span></span>
    </div>
    <div class="poster-infos"><span class="pi">${IC.cal} Première : ${u.premiere ? fmtMaj(u.premiere) : 'date à confirmer'}</span><span class="pi">${esc(u.chaine)}${u.genres && u.genres.length ? ' • ' + esc(u.genres.join(', ')) : ''}</span></div>
</div>`;
}
function renderCat(cat){
  const grid = $('catGrid');
  if(cat === 'prochainement'){
    const soon = UPCOMING || [];
    $('catTitle').textContent = 'Prochainement — bientôt à l’antenne';
    $('catLead').textContent = soon.length
      ? soon.length + (soon.length > 1 ? ' séries annoncées, pas encore diffusées.' : ' série annoncée, pas encore diffusée.')
      : 'Aucune série annoncée pour le moment. Les prochaines nouveautés apparaîtront ici dès leur annonce.';
    grid.innerHTML = soon.map(upcardHTML).join('');
    $('catEmpty').classList.toggle('hidden', soon.length > 0);
  } else if(cat === 'fav') {
    const list = favs.map(id => byId[id]).filter(Boolean);
    $('catTitle').textContent = 'Mes favoris';
    $('catLead').textContent = list.length
      ? list.length + (list.length > 1 ? ' séries que vous aimez, retrouvées ici en un instant.' : ' série que vous aimez, retrouvée ici en un instant.')
      : 'Touchez le cœur ♡ en haut d’une affiche pour l’ajouter ici. Vos favoris restent sur cet appareil.';
    grid.innerHTML = list.map(cardHTML).join('');
    bindCards(grid);
    $('catEmpty').classList.toggle('hidden', list.length > 0);
  } else if(cat === 'fr') {
    const frCount = s => s.episodes.reduce((n, e) => n + (e.lang && e.lang.fr ? 1 : 0), 0);
    const list = SERIES.filter(s => frCount(s) > 0).sort((a, b) => frCount(b) - frCount(a) || a.titre.localeCompare(b.titre, 'fr'));
    $('catTitle').textContent = 'Séries avec sous-titres français';
    $('catLead').textContent = list.length
      ? list.length + ' séries avec des épisodes en français confirmé 🇫🇷 (les plus pourvues en premier).'
      : 'Aucune série en français confirmée pour le moment.';
    grid.innerHTML = list.map(cardHTML).join('');
    bindCards(grid);
    $('catEmpty').classList.toggle('hidden', list.length > 0);
  } else {
    const enc = cat === 'encours';
    const list = SERIES.filter(s => enc ? s.statut === 'En cours' : s.statut !== 'En cours');
    $('catTitle').textContent = enc ? 'En production' : 'Séries terminées';
    $('catLead').textContent = enc
      ? 'Les séries actuellement diffusées — de nouveaux épisodes arrivent chaque semaine.'
      : 'Les séries achevées — à regarder en intégralité, du premier au dernier épisode.';
    grid.innerHTML = list.map(cardHTML).join('');
    bindCards(grid);
    $('catEmpty').classList.toggle('hidden', list.length > 0);
  }
  setActiveCat(cat);
}
function renderSearch(){
  const qNorm = norm(query);
  const tokens = qNorm.split(/\s+/).filter(Boolean);
  // Mot-clé FR / français : ne garder que les séries avec des épisodes en français confirmé 🇫🇷
  const wantFr = tokens.some(t => t === 'fr' || t === 'francais' || t === 'francaise');
  const q = tokens.filter(t => !(wantFr && (t === 'fr' || t === 'francais' || t === 'francaise'))).join(' ');
  const frCount = s => s.episodes.reduce((n, e) => n + (e.lang && e.lang.fr ? 1 : 0), 0);
  let list = SERIES.filter(s => {
    if(wantFr && frCount(s) === 0) return false;
    return !q || norm(s.titre + ' ' + s.casting + ' ' + s.genre.join(' ') + ' ' + s.chaine).includes(q);
  });
  if(wantFr && !q) list = list.slice().sort((a, b) => frCount(b) - frCount(a) || a.titre.localeCompare(b.titre, 'fr'));
  $('searchGrid').innerHTML = list.map(cardHTML).join('');
  bindCards($('searchGrid'));
  $('noResult').classList.toggle('hidden', list.length !== 0);
  $('searchLead').textContent = qNorm
    ? (list.length + ' série(s) trouvée(s) pour « ' + query.trim() + ' »' + (wantFr ? ' — avec épisodes en français confirmé 🇫🇷' : ''))
    : 'Tapez le nom d’une série, ou « FR » pour voir les séries avec des épisodes en français.';
  setActiveCat('__search__');
}

/* ---------- Fiche série ---------- */
function renderSeries(s){
  const prog = progress[s.id];
  const startN = prog ? prog.n : 1;
  const startLabel = prog ? (IC.play + ' Reprendre l’épisode ' + prog.n) : (IC.play + ' Commencer l’épisode 1');
  $('seriesDetail').innerHTML = `
    <div class="series-head">
      <div class="series-poster" style="background:linear-gradient(135deg,${s.hue[0]},${s.hue[1]})">
        <span class="initial" aria-hidden="true">${esc(s.titre.charAt(0))}</span>
        ${thumbImg(s)}
      </div>
      <div class="series-actions">
        <button class="btn" id="startBtn">${startLabel}</button>
        <button class="btn ghost" id="lastBtn">${IC.next} Dernier épisode (${s.episodes.length})</button>
      </div>
      <div class="series-info">
        <h2 tabindex="-1">${esc(s.titre)}</h2>
        <div class="tags">${statusTag(s)}${s.genre.map(g => `<span class="tag">${esc(g)}</span>`).join('')}</div>
        <p class="synopsis">${esc(s.synopsis)}</p>
        <dl class="infolist">
          <dt>Chaîne d’origine</dt><dd>${esc(s.chaine)} (Turquie)</dd>
          <dt>Années</dt><dd>${esc(s.annees).replace(/[-–—]+\s*$/, '')}${s.annees && /[-–—]\s*$/.test(s.annees) ? ' — en cours' : ''}</dd>
          <dt>Épisodes</dt><dd>${s.episodes.length}${s.statut === 'En cours' ? ' pour le moment — la suite arrive chaque semaine' : ''}</dd>
          <dt>Avec</dt><dd>${esc(s.casting)}</dd>
        </dl>
        ${s.note ? `<p class="note">${esc(s.note)}</p>` : ''}
      </div>
    </div>
    <div class="eps-head"><h3>Choisir un épisode</h3><span style="color:var(--muted)">${s.episodes.length} épisodes, dans l’ordre</span></div>
    <div class="eps-grid">
      ${s.episodes.map(e => { const curN = (lastWatch && lastWatch.sid === s.id) ? lastWatch.n : null; const durTxt = e.mode === 'external' ? 'sur YouTube' : fmtDur(e.duree); return `<button class="epbtn${e.mode==='external'?' external':''}${e.n===curN?' current':''}" data-ep="${e.n}"${e.n===curN?' aria-current="true"':''}
        aria-label="Épisode ${e.n}${durTxt ? ', ' + durTxt : ''}${e.mode==='external' ? ' (ouvre YouTube)' : ''}${e.n===curN ? ' (repris en dernier)' : ''}${e.lang && e.lang.fr ? ', ' + e.lang.fr_label : (e.lang && e.lang.sq ? ', ' + e.lang.sq_label : '')}">
        ${isWatched(s.id, e.n) ? '<span class="tick" aria-hidden="true">' + IC.check + '</span>' : ''}
        ${e.resume ? '<span class="hasres" aria-hidden="true" title="Résumé en français disponible">' + IC.doc + '</span>' : ''}
        <span class="num">${e.n}</span>
        <span class="dur">${e.mode === 'external' ? 'sur YouTube ' + IC.ext : fmtDur(e.duree)}</span>
        ${e.lang && !e.lang.fr && e.lang.sq ? `<span class="langfr" title="${esc(e.lang.sq_label)}">${IC.cc} SQ</span>` : ''}
      </button>`; }).join('')}
    </div>`;
  $('startBtn').addEventListener('click', () => location.hash = '#/voir/' + s.id + '/' + startN);
  const lb = $('lastBtn');
  if(lb) lb.addEventListener('click', () => location.hash = '#/voir/' + s.id + '/' + s.episodes[s.episodes.length - 1].n);
  const sb = $('seriesBack');
  if(sb){ sb.textContent = s.statut === 'En cours' ? '← En production' : '← Séries terminées'; sb.onclick = () => location.hash = s.statut === 'En cours' ? '#/cat/encours' : '#/cat/terminees'; }
  $('seriesDetail').querySelectorAll('.epbtn').forEach(b =>
    b.addEventListener('click', () => location.hash = '#/voir/' + s.id + '/' + b.dataset.ep));
}

/* ---------- Lecteur ---------- */
let current = null;      // {sid, n}
let ytPlayer = null, ytTimer = null;
let subCues = null, subTimer = null, subOn = true;
function stopSubSync(){
  if(subTimer){ clearInterval(subTimer); subTimer = null; }
  subCues = null;
  const o = $('ccOverlay'); if(o) o.textContent = '';
}
function startSubSync(ep, sid){
  stopSubSync();
  subOn = true;
  if(!ep || !ep.subfr) return;
  fetch(ep.subfr).then(r => r.ok ? r.json() : null).then(d => {
    if(!d || !d.cues || !current || current.n !== ep.n || current.sid !== sid) return;
    subCues = d.cues;
    subTimer = setInterval(() => {
      const o = $('ccOverlay'); if(!o) return;
      if(!subOn || !ytPlayer || !ytPlayer.getCurrentTime){ o.textContent = ''; return; }
      let t = 0; try{ t = ytPlayer.getCurrentTime() || 0; }catch(e){ return; }
      let lo = 0, hi = subCues.length - 1, ans = -1;
      while(lo <= hi){ const mid = (lo + hi) >> 1; if(subCues[mid][1] >= t){ ans = mid; hi = mid - 1; } else lo = mid + 1; }
      const c = ans >= 0 ? subCues[ans] : null;
      o.textContent = (c && t >= c[0]) ? c[2] : '';
    }, 250);
  }).catch(() => {});
}
function selectCaptionLang(lang){
  try{
    if(!ytPlayer || !ytPlayer.setOption) return false;
    try{ ytPlayer.setOption('captions', 'language', lang); }catch(e){}
    let track = {languageCode: lang};
    try{
      const list = ytPlayer.getOption && ytPlayer.getOption('captions', 'tracklist');
      const found = (list || []).find(t => t && t.languageCode === lang);
      if(found) track = found;
    }catch(e){}
    ytPlayer.setOption('captions', 'track', track);
    try{ ytPlayer.setOption('captions', 'reload', true); }catch(e){}
    return true;
  }catch(e){ return false; }
}
function clearTimer(){ if(ytTimer){ clearInterval(ytTimer); ytTimer = null; } }
function saveProgress(){
  if(!current || !ytPlayer || !ytPlayer.getCurrentTime) return;
  try{
    const t = Math.floor(ytPlayer.getCurrentTime()), d = ytPlayer.getDuration() || 0;
    if(t > 5 && (!d || t < d - 20)){
      progress[current.sid] = {n: current.n, t, ts: Date.now()};
      storeSet('mm-progress', progress);
    }
  }catch(e){}
}
document.addEventListener('visibilitychange', () => { if(document.visibilityState === 'hidden') saveProgress(); });
window.addEventListener('pagehide', saveProgress);
let nextTimer = null;
function cancelNextCountdown(){
  if(nextTimer){ clearInterval(nextTimer); nextTimer = null; }
  const box = $('nextCountdown'); if(box) box.classList.add('hidden');
}
function onPlayerStateChange(ev){
  if(!current) return;
  const YT = window.YT;
  clearTimer();
  if(ev.data === YT.PlayerState.PLAYING){
    const shp = $('playerShield'); if(shp) shp.setAttribute('aria-label', 'Mettre en pause');
    saveProgress();
    ytTimer = setInterval(saveProgress, 5000);
  } else if(ev.data === YT.PlayerState.PAUSED){
    const shp2 = $('playerShield'); if(shp2) shp2.setAttribute('aria-label', 'Lire');
    saveProgress();
  } else if(ev.data === YT.PlayerState.ENDED){
    if(progress[current.sid] && progress[current.sid].n === current.n){ delete progress[current.sid]; storeSet('mm-progress', progress); }
    const s = byId[current.sid];
    const nxt = s.episodes.find(e => e.n === current.n + 1);
    if(nxt){
      const box = $('nextCountdown'), txt = $('nextCountdownTxt');
      const fromSid = s.id, fromN = current.n;
      const stillHere = () => current && current.sid === fromSid && current.n === fromN;
      if(box && txt){
        cancelNextCountdown();
        let left = 8;
        box.classList.remove('hidden');
        txt.textContent = 'Épisode suivant (' + nxt.n + ') dans ' + left + ' s';
        const go = () => { cancelNextCountdown(); if(stillHere()) location.hash = '#/voir/' + fromSid + '/' + nxt.n; };
        $('nextNowBtn').onclick = go;
        $('nextCancelBtn').onclick = () => cancelNextCountdown();
        nextTimer = setInterval(() => {
          if(!stillHere()){ cancelNextCountdown(); return; }
          left--;
          if(left <= 0) go();
          else txt.textContent = 'Épisode suivant (' + nxt.n + ') dans ' + left + ' s';
        }, 1000);
      } else {
        setTimeout(() => { if(stillHere()) location.hash = '#/voir/' + fromSid + '/' + nxt.n; }, 900);
      }
    }
  }
}
let shieldTimer = null;
function shieldFlash(icon){
  const sh = $('playerShield'); if(!sh) return;
  const ic = sh.querySelector('.shield-ic'); if(ic) ic.textContent = icon;
  sh.classList.add('show');
  clearTimeout(shieldTimer);
  shieldTimer = setTimeout(() => sh.classList.remove('show'), 650);
}
function togglePlayPause(){
  if(!ytPlayer || !ytPlayer.playVideo) return;
  let st = null; try{ st = ytPlayer.getPlayerState(); }catch(e){}
  if(st === 1){ ytPlayer.pauseVideo(); shieldFlash('❚❚'); }
  else { ytPlayer.playVideo(); shieldFlash('▶'); }
}
function seekBy(sec){
  if(!ytPlayer || !ytPlayer.getCurrentTime || !ytPlayer.seekTo) return;
  try{ ytPlayer.seekTo(ytPlayer.getCurrentTime() + sec, true); shieldFlash(sec < 0 ? '« 10 s' : '10 s »'); }catch(e){}
}
function bindShield(){
  const sh = $('playerShield'); if(!sh) return;
  let lastTap = 0, tapTimer = null;
  sh.addEventListener('click', ev => {
    const now = Date.now();
    const rect = sh.getBoundingClientRect();
    const x = ev.clientX ? (ev.clientX - rect.left) / Math.max(1, rect.width) : 0.5;
    if(now - lastTap < 300){
      clearTimeout(tapTimer); tapTimer = null; lastTap = 0;
      if(x < 0.4) seekBy(-10); else if(x > 0.6) seekBy(10); else togglePlayPause();
      return;
    }
    lastTap = now;
    tapTimer = setTimeout(() => { tapTimer = null; lastTap = 0; togglePlayPause(); }, 280);
  });
  sh.addEventListener('keydown', ev => {
    if(ev.key === 'ArrowRight'){ ev.preventDefault(); seekBy(10); }
    else if(ev.key === 'ArrowLeft'){ ev.preventDefault(); seekBy(-10); }
  });
}
function renderWatch(s, ep){
  cancelNextCountdown();
  current = {sid: s.id, n: ep.n};
  lastWatch = {sid: s.id, n: ep.n}; storeSet('mm-last', lastWatch);
  markWatched(s.id, ep.n);
  clearTimer();
  $('watchTitle').textContent = s.titre + ' — Épisode ' + ep.n + ' sur ' + s.episodes.length;
  $('watchOrig').textContent = ep.titre || '';
  const langNote = $('langNote');
  if(ep.lang && ep.lang.fr && ep.lang.fr_note){
    langNote.textContent = (ep.lang.fr_kind === 'audio-fr') ? ep.lang.fr_note
      : 'Sous-titres français : touchez CC dans le lecteur si rien ne s’affiche.';
    langNote.classList.remove('hidden');
  }
  else if(ep.lang && ep.lang.sq && ep.lang.sq_note){
    langNote.textContent = (ep.lang.sq_kind === 'audio-sq') ? ep.lang.sq_note
      : 'Sous-titres albanais en secours : touchez CC dans le lecteur si rien ne s’affiche.';
    langNote.classList.remove('hidden');
  }
  else { langNote.textContent = ''; langNote.classList.add('hidden'); }
  const showFrChoice = ep.mode === 'embed' && ep.lang && ep.lang.fr && ep.lang.fr_kind !== 'audio-fr';
  const showSqChoice = ep.mode === 'embed' && ep.lang && ep.lang.sq && !ep.lang.fr && ep.lang.sq_kind !== 'audio-sq';
  const frBtn = $('langFrBtn'), sqBtn = $('langSqBtn'), choicesBox = $('langChoices');
  frBtn.classList.toggle('hidden', !showFrChoice); frBtn.style.display = showFrChoice ? '' : 'none';
  sqBtn.classList.toggle('hidden', !showSqChoice); sqBtn.style.display = showSqChoice ? '' : 'none';
  choicesBox.classList.toggle('hidden', !(showFrChoice || showSqChoice));
  choicesBox.style.display = (showFrChoice || showSqChoice) ? '' : 'none';
  frBtn.setAttribute('aria-pressed', showFrChoice ? 'true' : 'false');
  sqBtn.setAttribute('aria-pressed', (!showFrChoice && showSqChoice) ? 'true' : 'false');
  frBtn.onclick = () => {
    if(ep.subfr){
      subOn = !subOn;
      const o = $('ccOverlay'); if(o && !subOn) o.textContent = '';
      frBtn.setAttribute('aria-pressed', subOn ? 'true' : 'false');
      return;
    }
    if(selectCaptionLang('fr')){ frBtn.setAttribute('aria-pressed', 'true'); sqBtn.setAttribute('aria-pressed', 'false'); }
  };
  sqBtn.onclick = () => { if(selectCaptionLang('sq')){ sqBtn.setAttribute('aria-pressed', 'true'); frBtn.setAttribute('aria-pressed', 'false'); } };
  const resBox = $('epResume'), resTxt = $('epResumeText'), resSrc = $('epResumeSrc');
  if(ep.resume){
    resBox.classList.remove('hidden');
    resTxt.textContent = ep.resume;
    resSrc.textContent = ep.resume_src ? ('Source : ' + ep.resume_src + ' — résumé officiel, traduit en français.') : 'Résumé officiel, traduit en français.';
  } else {
    resBox.classList.add('hidden'); resTxt.textContent = ''; resSrc.textContent = '';
  }
  $('watchBack').onclick = () => location.hash = '#/serie/' + s.id;
  const idx = s.episodes.findIndex(e => e.n === ep.n);
  const prev = s.episodes[idx - 1], next = s.episodes[idx + 1];
  const pb = $('prevBtn'), nb = $('nextBtn');
  pb.disabled = !prev;
  nb.disabled = !next;
  nb.innerHTML = next ? (IC.next + ' Épisode suivant (' + next.n + ')') : (IC.next + ' Dernier épisode');
  pb.onclick = () => { if(prev) location.hash = '#/voir/' + s.id + '/' + prev.n; };
  nb.onclick = () => { if(next) location.hash = '#/voir/' + s.id + '/' + next.n; };

  const wrap = $('playerWrap'), notice = $('extNotice');
  if(ep.mode === 'external'){
    wrap.innerHTML = ''; wrap.classList.add('hidden');
    notice.classList.remove('hidden');
    $('extLink').href = 'https://www.youtube.com/watch?v=' + ep.id;
    stopSubSync();
    ytPlayer = null;
    return;
  }
  wrap.classList.remove('hidden');
  notice.classList.add('hidden');
  const prog = progress[s.id];
  const start = (prog && prog.n === ep.n && prog.t > 15) ? prog.t : 0;
  const params = 'rel=0&modestbranding=1&playsinline=1&autoplay=1&hl=fr&enablejsapi=1' + (start ? '&start=' + start : '');
  // Sous-titres activés d’office sur les épisodes où la langue est confirmée :
  // français prioritaire ; albanais seulement en secours (même règle que la pastille).
  let ccParams = '&cc_lang_pref=fr';
  if(ep.subfr){ ccParams = ''; }
  else if(ep.lang && ep.lang.fr && ep.lang.fr_kind !== 'audio-fr'){ ccParams = '&cc_load_policy=1&cc_lang_pref=fr'; }
  else if(ep.lang && ep.lang.sq && ep.lang.sq_kind !== 'audio-sq'){ ccParams = '&cc_load_policy=1&cc_lang_pref=sq'; }
  wrap.innerHTML = `<iframe id="playerFrame" title="Lecture — ${esc(s.titre)}, épisode ${ep.n}"
    src="https://www.youtube-nocookie.com/embed/${ep.id}?${params}${ccParams}"
    allow="accelerometer; autoplay; encrypted-media; fullscreen; picture-in-picture" allowfullscreen></iframe>`;
  if(ep.subfr) wrap.insertAdjacentHTML('beforeend', '<div id="ccOverlay" class="cc-overlay" aria-hidden="true"></div>');
  startSubSync(ep, s.id);
  // Passage automatique à l’épisode suivant quand l’API YouTube est disponible.
  try{
    if(window.YT && YT.Player){
      if(ytPlayer && ytPlayer.destroy) ytPlayer.destroy();
      // Les sous-titres auto-générés/traduits ne démarrent pas avec le seul cc_load_policy :
      // on sélectionne donc aussi la piste confirmée via l’API (français, ou albanais en secours).
      const ccLang = (ep.lang && ep.lang.fr && ep.lang.fr_kind !== 'audio-fr' && !ep.subfr) ? 'fr'
        : (ep.lang && ep.lang.sq && ep.lang.sq_kind !== 'audio-sq') ? 'sq' : '';
      const applyCC = (p) => {
        if(!ccLang || !p || !p.setOption) return;
        try{ p.setOption('captions', 'language', ccLang); }catch(e){}
        try{
          let track = {languageCode: ccLang};
          try{
            const list = p.getOption && p.getOption('captions', 'tracklist');
            const found = (list || []).find(t => t && t.languageCode === ccLang);
            if(found) track = found;
          }catch(e){}
          p.setOption('captions', 'track', track);
          try{ p.setOption('captions', 'reload', true); }catch(e){}
        }catch(e){}
      };
      const scheduleCC = () => {
        applyCC(ytPlayer);
        [1200, 3500].forEach(d => setTimeout(() => { if(current && current.n === ep.n) applyCC(ytPlayer); }, d));
      };
      ytPlayer = new YT.Player('playerFrame', {events: {
        onApiChange: () => applyCC(ytPlayer),
        onReady: () => scheduleCC(),
        onStateChange: (ev) => { if(ev.data === window.YT.PlayerState.PLAYING) applyCC(ytPlayer); onPlayerStateChange(ev); },
        onError: () => {
          // Lecture intégrée refusée (géo-blocage, embed désactivé, vidéo indisponible) :
          // on bascule proprement vers le lien officiel YouTube au lieu d'un écran mort.
          try{ if(ytPlayer && ytPlayer.destroy) ytPlayer.destroy(); }catch(e){}
          ytPlayer = null;
          wrap.classList.add('hidden');
          notice.classList.remove('hidden');
          $('extLink').href = 'https://www.youtube.com/watch?v=' + ep.id;
        }
      }});
    } else ytPlayer = null;
  }catch(e){ ytPlayer = null; }
}

/* ---------- Navigation ---------- */
let suppressFocus = false;
function show(view){
  ['view-home','view-cat','view-search','view-series','view-watch'].forEach(v => $(v).classList.toggle('hidden', v !== view));
  const isModal = (view === 'view-series' || view === 'view-watch');
  document.body.style.overflow = isModal ? 'hidden' : '';
  document.body.classList.toggle('modal-open', isModal);
  if(isModal) $(view).scrollTop = 0;
  window.scrollTo(0, 0);
  const target = view === 'view-home' ? $('homeTitle')
    : view === 'view-cat' ? $('catTitle')
    : view === 'view-search' ? $('searchTitle')
    : view === 'view-watch' ? $('watchTitle')
    : document.querySelector('#seriesDetail h2');
  if(target && !suppressFocus) target.focus({preventScroll: true});
  suppressFocus = false;
}
function router(){
  const h = location.hash || '#/';
  const parts = h.replace(/^#\//,'').split('/');
  if(parts[0] === 'serie' && byId[parts[1]]){
    clearTimer(); current = null;
    renderSeries(byId[parts[1]]); setActiveCat(byId[parts[1]].statut === 'En cours' ? 'encours' : 'terminees'); show('view-series');
  } else if(parts[0] === 'voir' && byId[parts[1]]){
    const s = byId[parts[1]];
    const ep = s.episodes.find(e => e.n === parseInt(parts[2], 10)) || s.episodes[0];
    renderWatch(s, ep); setActiveCat(s.statut === 'En cours' ? 'encours' : 'terminees'); show('view-watch');
  } else if(parts[0] === 'cat' && ['encours','terminees','prochainement','fr','fav'].includes(parts[1])){
    clearTimer(); current = null;
    renderCat(parts[1]); show('view-cat');
  } else if(parts[0] === 'recherche'){
    clearTimer(); current = null;
    renderSearch(); show('view-search');
  } else {
    clearTimer(); current = null;
    renderHome(); setActiveCat('home'); show('view-home');
  }
}
document.addEventListener('click', e => {
  const b = e.target.closest ? e.target.closest('[data-catlink]') : null;
  if(!b) return;
  const k = b.dataset.catlink;
  location.hash = k === 'home' ? '#/' : '#/cat/' + k;
});
window.addEventListener('hashchange', router);
document.querySelectorAll('[data-back="home"]').forEach(b => b.addEventListener('click', () => location.hash = '#/'));
$('logoBtn').addEventListener('click', () => { $('searchInput').value = ''; query = ''; location.hash = '#/'; renderHome(); });
$('searchInput').addEventListener('input', e => {
  query = e.target.value;
  if(location.hash !== '#/recherche'){ suppressFocus = true; location.hash = '#/recherche'; }
  else renderSearch();
});
$('clearSearch').addEventListener('click', () => { $('searchInput').value = ''; query = ''; if(location.hash !== '#/') location.hash = '#/'; else renderHome(); });
document.addEventListener('keydown', e => {
  if(e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA')) return;
  const h = location.hash || '';
  if(e.key === 'Tab' && (h.startsWith('#/serie/') || h.startsWith('#/voir/'))){
    const root = h.startsWith('#/voir/') ? $('view-watch') : $('view-series');
    const f = Array.from(root.querySelectorAll('button:not([disabled]), a[href], [tabindex="-1"]')).filter(el => el.offsetParent !== null || el === document.activeElement);
    if(f.length){
      const first = f[0], last = f[f.length - 1];
      if(!root.contains(document.activeElement)){ e.preventDefault(); first.focus(); }
      else if(e.shiftKey && document.activeElement === first){ e.preventDefault(); last.focus(); }
      else if(!e.shiftKey && document.activeElement === last){ e.preventDefault(); first.focus(); }
    }
    return;
  }
  if(e.key === 'Escape'){
    if(h.startsWith('#/voir/')){ const p = h.split('/'); location.hash = '#/serie/' + p[2]; }
    else if(h.startsWith('#/serie/')) location.hash = '#/';
  } else if(h.startsWith('#/voir/') && current){
    if(e.key === 'ArrowRight') $('nextBtn').click();
    if(e.key === 'ArrowLeft') $('prevBtn').click();
  }
});
if('serviceWorker' in navigator){ window.addEventListener('load', () => { navigator.serviceWorker.register('sw.js').catch(() => {}); }); }
/* Page d'entrée : les personnages se rejoignent, puis bouton Entrer */
(function initEntrySplash(){
  const splash = $('entrySplash'); if(!splash) return;
  try{ if(sessionStorage.getItem('mm-entered')){ splash.remove(); return; } }catch(e){}
  const readyTimer = setTimeout(() => splash.classList.add('ready'), 2100);
  const stage = $('entryStage');
  const reducedMotion = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  let gagDone = false;
  const introVideo = $('introVideo');
  const enterBtn = $('enterBtn');
  let introStarted = false;
  let introDone = false;
  let safetyTimer = null;
  const planTimers = [];
  let musicCtx = null;
  let slideInterval = null;
  let slidesTotalMs = 0;
  let teaserPlayer = null;
  let teaserDirect = false;
  let teaserTimer = null;
  let voixAudio = null;
  let wakeLockSentinel = null;
  function demandeWakeLock(){
    try{
      if(!('wakeLock' in navigator) || !navigator.wakeLock || typeof navigator.wakeLock.request !== 'function') return;
      if(document.visibilityState && document.visibilityState !== 'visible') return;
      navigator.wakeLock.request('screen').then(sw => {
        wakeLockSentinel = sw;
        try{ sw.addEventListener('release', () => { if(wakeLockSentinel === sw) wakeLockSentinel = null; }); }catch(e){}
      }).catch(() => {});
    }catch(e){}
  }
  function libereWakeLock(){
    try{ if(wakeLockSentinel){ const sw = wakeLockSentinel; wakeLockSentinel = null; sw.release().catch(() => {}); } }catch(e){}
  }
  function finishEntry(){
    if(introDone) return;
    introDone = true;
    libereWakeLock();
    if(safetyTimer) clearTimeout(safetyTimer);
    planTimers.forEach(clearTimeout); planTimers.length = 0;
    try{ if(window.speechSynthesis) speechSynthesis.cancel(); }catch(e){}
    try{ if(voixAudio){ voixAudio.pause(); voixAudio = null; } }catch(e){}
    const mus0 = $('introMusic'); if(mus0){ try{ mus0.pause(); }catch(e){} }
    if(slideInterval){ clearInterval(slideInterval); slideInterval = null; }
    if(musicCtx){ try{ musicCtx.close(); }catch(e){} musicCtx = null; }
    stopTeaser();
    try{ sessionStorage.setItem('mm-entered','1'); }catch(e){}
    splash.remove();
    const ht = $('homeTitle');
    if(ht) ht.focus({preventScroll:true});
  }
  const progressBar = $('introProgressBar');
  function updateProgress(){
    if(introVideo && introVideo.duration && progressBar){
      progressBar.style.width = (introVideo.currentTime / introVideo.duration * 100) + '%';
    }
  }
  const skipBtn = $('introSkipBtn');
  if(skipBtn) skipBtn.addEventListener('click', ev => { ev.stopPropagation(); if(introStarted) finishEntry(); });
  function voixFrMasculine(){
    try{
      const vs = (window.speechSynthesis && speechSynthesis.getVoices) ? speechSynthesis.getVoices() : [];
      const fr = vs.filter(v => (v.lang || '').toLowerCase().indexOf('fr') === 0);
      if(!fr.length) return null;
      const masculin = ['Thomas','Paul','Jacques','Henri','Nicolas','Mathieu','Julien','Lucas','Hugo','Louis','Pierre','Olivier','Antoine','male'];
      const feminin = ['Amélie','Amelie','Samantha','Audrey','Marie','Julie','Virginie','Chloé','Léa','Céline','Isabelle','Anne','Françoise','Monica','female'];
      function nom(v){ return (v.name || '').toLowerCase(); }
      let v = fr.find(x => masculin.some(n => nom(x).indexOf(n.toLowerCase()) >= 0));
      if(v) return v;
      v = fr.find(x => !feminin.some(n => nom(x).indexOf(n.toLowerCase()) >= 0));
      return v || fr[0];
    }catch(e){ return null; }
  }
  function startMusic(){
    try{
      const AC = window.AudioContext || window.webkitAudioContext;
      if(!AC) return;
      musicCtx = new AC();
      const ctx = musicCtx;
      const master = ctx.createGain(); master.gain.value = .05; master.connect(ctx.destination);
      const chords = [[220,261.63,329.63],[174.61,220,261.63],[261.63,329.63,392.0],[196.0,246.94,293.66]];
      const bar = 7;
      for(let ci = 0; ci < 8; ci++){
        const chord = chords[ci % 4];
        const t0 = ctx.currentTime + ci * bar;
        const g = ctx.createGain();
        g.gain.setValueAtTime(0, t0);
        g.gain.linearRampToValueAtTime(1, t0 + 1.2);
        g.gain.setValueAtTime(1, t0 + bar - 1);
        g.gain.linearRampToValueAtTime(0, t0 + bar + 1.2);
        g.connect(master);
        chord.forEach(f => {
          const o = ctx.createOscillator(); o.type = 'sine'; o.frequency.value = f;
          o.connect(g); o.start(t0); o.stop(t0 + bar + 1.3);
          const o2 = ctx.createOscillator(); o2.type = 'triangle'; o2.frequency.value = f * 1.005;
          const g2 = ctx.createGain(); g2.gain.value = .32;
          o2.connect(g2); g2.connect(g); o2.start(t0); o2.stop(t0 + bar + 1.3);
          const ob = ctx.createOscillator(); ob.type = 'triangle'; ob.frequency.value = chord[0] / 2;
          const gb = ctx.createGain(); gb.gain.value = .5;
          ob.connect(gb); gb.connect(g); ob.start(t0); ob.stop(t0 + bar + 1.3);
        });
      }
      [[440,0.3],[659.25,0.75],[880,1.2],[440,49.3],[659.25,49.75],[880,50.2]].forEach(pair => {
        const o = ctx.createOscillator(), g = ctx.createGain();
        o.type = 'sine'; o.frequency.value = pair[0];
        const t0 = ctx.currentTime + pair[1];
        g.gain.setValueAtTime(.45, t0);
        g.gain.exponentialRampToValueAtTime(.001, t0 + 1.4);
        o.connect(g); g.connect(master); o.start(t0); o.stop(t0 + 1.5);
      });
      if(ctx.state === 'suspended') ctx.resume().catch(() => {});
    }catch(e){}
  }
  /* ===== Moteur d'intro automatique =====
     A chaque ouverture, la sequence est reconstruite depuis :
     - le catalogue du site (SERIES / UPCOMING, deja a jour par le robot),
     - les habitudes sur cet appareil (mm-last, mm-watched, mm-intro-vus),
     - le message perso injecte (MESSAGE_PERSO, sinon INTRO_JOUR, sinon defaut).
     Chaque section est un constructeur independant : si ses donnees manquent,
     elle retourne null et la sequence continue. Pour ajouter une option plus
     tard : ecrire un constructeur dans builders{} puis ajouter son nom dans
     INTRO_CONFIG.ordre. Rien d'autre a toucher dans le rendu. */
  const INTRO_CONFIG = {
    ordre: __PARAM_INTRO_ORDRE__,
    fenetreNouveauteJours: __PARAM_INTRO_FENETRE__,
    maxAutresNouveautes: __PARAM_INTRO_MAX_AUTRES__,
    maxBientot: __PARAM_INTRO_MAX_BIENTOT__,
    eviterDejaAnnonces: __PARAM_INTRO_EVITER__,
    retourRapideHeures: __PARAM_INTRO_RETOUR_RAPIDE__,
    resumePhrases: __PARAM_RESUME_PHRASES__,
    resumeMaxCaracteres: __PARAM_RESUME_MAX__,
    dureeMessageMs: __PARAM_DUREE_MESSAGE__,
    dureeIntroMs: 4200,
    dureeListeMs: 6000,
    dureeRepriseMs: 5200,
    dureeIdeeMs: 5000,
    dureeBientotMs: 4200
  };
  const INTRO_TAP_TERMINE = __PARAM_TAP_TERMINE__;
  const INTRO_BOUTONS_ACTION = __PARAM_BOUTONS_ACTION__;
  const ECRAN_TOUJOURS_ALLUME = __PARAM_ECRAN_ALLUME__;
  function introLireJSON(cle, defaut){
    try{ const v = JSON.parse(localStorage.getItem(cle) || 'null'); return v == null ? defaut : v; }catch(e){ return defaut; }
  }
  function introAgeJours(iso){
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || '');
    if(!m) return null;
    const a = Date.UTC(parseInt(m[1], 10), parseInt(m[2], 10) - 1, parseInt(m[3], 10));
    const t = new Date();
    const b = Date.UTC(t.getFullYear(), t.getMonth(), t.getDate());
    return Math.round((b - a) / 86400000);
  }
  function introContexte(){
    const watched = introLireJSON('mm-watched', {}) || {};
    const last = introLireJSON('mm-last', null);
    const vus = introLireJSON('mm-intro-vus', {}) || {};
    const lastIntro = introLireJSON('mm-intro-last', null);
    const toutes = (typeof SERIES !== 'undefined' && SERIES) ? SERIES : [];
    const enCours = toutes.filter(x => x.statut === 'En cours' && x.episodes && x.episodes.length)
      .sort((a, b) => ((b.maj || '').localeCompare(a.maj || '')) || ((b.added || '').localeCompare(a.added || '')));
    function dernierEp(s){ return (s && s.episodes && s.episodes.length) ? s.episodes[s.episodes.length - 1] : null; }
    function estVu(sid, n){ return (watched[sid] || []).indexOf(n) >= 0; }
    function cle(sid, n){ return sid + ':' + n; }
    function prochainNonVu(s){ return s ? ((s.episodes || []).find(e => !estVu(s.id, e.n)) || null) : null; }
    function nbVus(s){ if(!s) return 0; const v = watched[s.id] || []; return (s.episodes || []).filter(e => v.indexOf(e.n) >= 0).length; }
    function ageSerie(s){ return introAgeJours(s ? (s.maj || s.added) : ''); }
    function frais(s){ const a = ageSerie(s); return a == null || (a >= -2 && a <= INTRO_CONFIG.fenetreNouveauteJours); }
    function dejaAnnonce(s){ const ep = dernierEp(s); return ep ? Object.prototype.hasOwnProperty.call(vus, cle(s.id, ep.n)) : true; }
    function nouveauPourVisiteur(s){
      const ep = dernierEp(s);
      return !!(ep && !estVu(s.id, ep.n) && frais(s) && (!INTRO_CONFIG.eviterDejaAnnonces || !dejaAnnonce(s)));
    }
    const compteGenres = {};
    toutes.forEach(s => { const n = nbVus(s); if(n) (s.genre || []).forEach(g => { compteGenres[g] = (compteGenres[g] || 0) + n; }); });
    let genreFavori = null, genreFavoriNb = 0;
    Object.keys(compteGenres).forEach(g => { if(compteGenres[g] > genreFavoriNb){ genreFavoriNb = compteGenres[g]; genreFavori = g; } });
    return {watched, last, vus, lastIntro, toutes, enCours, dernierEp, estVu, cle, prochainNonVu, nbVus, ageSerie, frais, dejaAnnonce, nouveauPourVisiteur, genreFavori, mainId:null, repriseId:null};
  }
  function buildIntroPlans(){
    const MOIS = ['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre'];
    function dateFr(iso){
      const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso || '');
      if(!m) return iso || '';
      return 'le ' + (m[3] === '01' ? '1er' : String(parseInt(m[3], 10))) + ' ' + MOIS[parseInt(m[2], 10) - 1];
    }
    function duree(txt, mini){ return Math.max(mini, txt.length / 14 + 1.2) * 1000; }
    function premieresPhrases(texte, n, max){
      const parties = (texte || '').split(/(?<=[.!?])\s+/).map(x => x.trim()).filter(Boolean);
      const revelation = /apprend|découvre|révèle|comprend|réalise|en réalité|effarement|stupéfaction|tombe sur/i;
      const pris = [];
      parties.forEach((ph, i) => {
        if(pris.length >= n) return;
        if(i > 0 && revelation.test(ph)) return;
        pris.push(ph);
      });
      let out = pris.join(' ');
      if(out.length > max){
        out = out.slice(0, max);
        const cut = out.lastIndexOf(' ');
        if(cut > 80) out = out.slice(0, cut);
        out = out.replace(/[,;:]+$/, '') + '.';
      }
      return out;
    }
    function dureeEp(sec){
      if(!sec) return '';
      sec = Math.round(sec);
      const h = Math.floor(sec / 3600), m = Math.round((sec % 3600) / 60);
      return h ? (h + ' h ' + (m < 10 ? '0' : '') + m) : (Math.round(sec / 60) + ' min');
    }
    function dureeAudioPour(texte, mini){
      try{
        const a = (typeof INTRO_AUDIO !== 'undefined' && INTRO_AUDIO && INTRO_AUDIO.texts) ? INTRO_AUDIO.texts[texte] : null;
        if(a && a.dur) return Math.max(mini, Math.round(a.dur * 1000) + 650);
      }catch(e){}
      return mini;
    }
    function planNouveautePour(serie, ctx, estNouveau){
      const ep = ctx.dernierEp(serie);
      if(!ep) return null;
      const res = premieresPhrases(ep.resume || '', INTRO_CONFIG.resumePhrases, INTRO_CONFIG.resumeMaxCaracteres);
      const infos = [serie.chaine, (serie.genre || []).join(', '), dureeEp(ep.duree), (ep.lang && ep.lang.fr) ? 'Sous-titres FR auto' : ''].filter(Boolean);
      const annonce = estNouveau
        ? ("Le nouvel épisode de " + serie.titre + ", l'épisode " + ep.n + ", est sorti.")
        : ("Le dernier épisode de " + serie.titre + ", l'épisode " + ep.n + ", est disponible.");
      const resVoix = premieresPhrases(ep.resume || '', INTRO_CONFIG.resumePhrases, INTRO_CONFIG.resumeMaxCaracteres);
      const phrasesRes = resVoix ? (resVoix.match(/[^.!?]+[.!?]+/g) || [resVoix]).map(x => x.trim()).filter(Boolean) : [];
      const morceaux = [annonce].concat(phrasesRes).concat(["Je ne te dis pas la suite : à toi de la découvrir."]);
      const txt = morceaux.join(' ');
      const trailerId = (typeof TRAILERS_OFFICIELS !== 'undefined' && TRAILERS_OFFICIELS[serie.id]) || '';
      const debuts = trailerId ? [2, 16, 30, 44] : [5, 65, 170, 25];
      const cuts = [];
      let accC = 0;
      morceaux.forEach((mo, ix) => { cuts.push({delai: Math.round(accC), t: debuts[Math.min(ix, debuts.length - 1)]}); accC += mo.length / 15 * 1000; });
      return {type:'nouveaute', sid:serie.id, duree:dureeAudioPour(txt, Math.min(20000, Math.max(10000, txt.length / 14 * 1000 + 1500))), texte:txt, titre:serie.titre, episode:ep.n, cta:{label:'Voir l’épisode ' + ep.n, href:'#/voir/' + serie.id + '/' + ep.n}, vid:ep.id || '', teaserId: trailerId || (ep.id || ''), teaserDebut: debuts[0], teaserFin: trailerId ? 62 : 29, cuts: cuts, genres: (serie.genre || []), resume: res, info: infos.join(' · '), cle: ctx.cle(serie.id, ep.n)};
    }
    function infoReprise(ctx){
      if(ctx.last && ctx.last.sid){
        const ser = ctx.toutes.find(x => x.id === ctx.last.sid);
        if(ser && ser.episodes && ser.episodes.length){
          const ep = ser.episodes.find(e => e.n === ctx.last.n) || ctx.dernierEp(ser);
          if(ep){
            const prog = (introLireJSON('mm-progress', {}) || {})[ser.id];
            let minute = 0, minuteTexte = '';
            if(prog && prog.n === ctx.last.n && prog.t >= 150){
              minute = Math.max(5, Math.min(120, Math.round(Math.floor(prog.t / 60) / 5) * 5));
              minuteTexte = ', à la ' + minute + 'e minute';
            }
            return {titre:ser.titre, vid:ep.id || '', texte:"Tu t'étais arrêtée à " + ser.titre + ", épisode " + ctx.last.n + minuteTexte + ".", sid:ser.id, episode:ctx.last.n, badge:'Ta reprise', kind:'arretee', minute:minute, dernierN:ser.episodes[ser.episodes.length - 1].n, resumeVu:premieresPhrases(ep.resume || '', 2, 220), dureeTxt:dureeEp(ep.duree), dureeSec:ep.duree || 0};
          }
        }
      }
      const entamees = ctx.toutes.filter(s => s.episodes && s.episodes.length && ctx.nbVus(s) > 0 && ctx.prochainNonVu(s))
        .sort((a, b) => (ctx.nbVus(b) - ctx.nbVus(a)) || ((b.maj || '').localeCompare(a.maj || '')));
      if(entamees.length){
        const s = entamees[0];
        const ep = ctx.prochainNonVu(s);
        const epPrec = s.episodes.find(e => e.n === ep.n - 1) || null;
        return {titre:s.titre, vid:ep.id || '', texte:"Tu as commencé « " + s.titre + " » : il te reste l'épisode " + ep.n + ".", sid:s.id, episode:ep.n, badge:'Ta reprise', kind:'entamee', dernierN:s.episodes[s.episodes.length - 1].n, resumeVu:epPrec ? premieresPhrases(epPrec.resume || '', 2, 220) : '', dureeTxt:dureeEp(ep.duree), dureeSec:ep.duree || 0};
      }
      const cand = ctx.enCours.find(s => s.id !== ctx.mainId && ctx.prochainNonVu(s)) || ctx.enCours.find(s => ctx.prochainNonVu(s)) || null;
      if(cand){
        const ep = ctx.prochainNonVu(cand);
        return {titre:cand.titre, vid:ep.id || '', texte:"Aujourd'hui, « " + cand.titre + " » t'attend.", sid:cand.id, episode:ep.n, badge:'À découvrir', kind:'decouverte', dernierN:cand.episodes[cand.episodes.length - 1].n, resumeVu:'', dureeTxt:dureeEp(ep.duree), dureeSec:ep.duree || 0};
      }
      return null;
    }
    const builders = {
      accueil(ctx){
        const txt = "Salam aleykoum. Je suis content de te revoir.";
        return {type:'intro', duree:dureeAudioPour(txt, INTRO_CONFIG.dureeIntroMs + 400), titre:'Salam aleykoum', texte:txt, voix:{rate:.92, pitch:.94}};
      },
      nouveaute(ctx){
        const fraiches = ctx.enCours.filter(s => ctx.nouveauPourVisiteur(s));
        let serie = fraiches[0] || null;
        const estNouveau = !!serie;
        if(!serie) serie = ctx.enCours.find(s => { const ep = ctx.dernierEp(s); return ep && !ctx.estVu(s.id, ep.n); }) || null;
        if(!serie) return null;
        ctx.mainId = serie.id;
        return planNouveautePour(serie, ctx, estNouveau);
      },
      aussiNouveau(ctx){
        const items = ctx.enCours
          .filter(s => s.id !== ctx.mainId && ctx.nouveauPourVisiteur(s))
          .slice(0, INTRO_CONFIG.maxAutresNouveautes)
          .map(s => { const ep = ctx.dernierEp(s); return {titre:s.titre, sid:s.id, episode:ep.n, vid:ep.id || '', cle:ctx.cle(s.id, ep.n)}; });
        if(!items.length) return null;
        const txtA = "Aussi tout frais : " + items.map(o => o.titre + ", épisode " + o.episode).join(' ; ') + ".";
        return {type:'liste', duree:dureeAudioPour(txtA, INTRO_CONFIG.dureeListeMs), texte:txtA, items:items};
      },
      reprise(ctx){
        const info = infoReprise(ctx);
        if(!info) return null;
        ctx.repriseId = info.sid;
        let audioFragments = null;
        if(info.kind === 'arretee'){ audioFragments = ['rep_arretee', 'titre_' + info.sid, 'ep_' + info.episode]; if(info.minute) audioFragments.push('min_' + info.minute); }
        else if(info.kind === 'entamee') audioFragments = ['tu_as_commence', 'titre_' + info.sid, 'il_te_reste', 'ep_' + info.episode];
        else if(info.kind === 'decouverte') audioFragments = ['aujourdhui', 'titre_' + info.sid, 'tattend'];
        let dureeRep = INTRO_CONFIG.dureeRepriseMs;
        if(audioFragments && typeof INTRO_AUDIO !== 'undefined' && INTRO_AUDIO && INTRO_AUDIO.fragments){
          let totalFrag = 0;
          audioFragments.forEach(k => { const f = INTRO_AUDIO.fragments[k]; if(f && f.dur) totalFrag += f.dur; });
          if(totalFrag) dureeRep = Math.max(dureeRep, Math.round(totalFrag * 1000) + 900);
        }
        const ctaRep = info.kind === 'arretee' ? {label:'Reprendre l’épisode ' + info.episode, href:'#/voir/' + info.sid + '/' + info.episode}
          : info.kind === 'entamee' ? {label:'Voir le prochain épisode', href:'#/voir/' + info.sid + '/' + info.episode}
          : {label:'Découvrir la série', href:'#/voir/' + info.sid + '/' + info.episode};
        return {type:'reprise', duree:dureeRep, texte:info.texte, badge:info.badge, repriseInfo:info, cle:ctx.cle(info.sid, info.episode), audioFragments:audioFragments, cta:ctaRep};
      },
      idee(ctx){
        const cand = ctx.enCours
          .filter(s => s.id !== ctx.mainId && s.id !== ctx.repriseId && ctx.prochainNonVu(s))
          .sort((a, b) => {
            const fa = ctx.genreFavori && (a.genre || []).includes(ctx.genreFavori) ? 0 : 1;
            const fb = ctx.genreFavori && (b.genre || []).includes(ctx.genreFavori) ? 0 : 1;
            return fa - fb || ((b.maj || '').localeCompare(a.maj || '')) || ((b.added || '').localeCompare(a.added || ''));
          })[0] || null;
        if(!cand) return null;
        const ep = ctx.prochainNonVu(cand);
        return {type:'idee', duree:dureeAudioPour("Une idée pour changer d'ambiance : « " + cand.titre + " » (" + (cand.genre || []).join(', ') + ").", INTRO_CONFIG.dureeIdeeMs), texte:"Une idée pour changer d'ambiance : « " + cand.titre + " » (" + (cand.genre || []).join(', ') + ").", titre:cand.titre, sid:cand.id, episode:ep ? ep.n : 0, vid:ep ? (ep.id || '') : '', cta:{label:'Découvrir cette série', href:'#/voir/' + cand.id + '/' + (ep ? ep.n : 1)}, info:((cand.chaine || '') + ' · ' + (cand.genre || []).join(', ')).trim()};
      },
      bientot(ctx){
        const items = ((typeof UPCOMING !== 'undefined' && UPCOMING) ? UPCOMING : [])
          .map(up => ({titre:up.titre, premiere:up.premiere || '', date:dateFr(up.premiere || ''), chaine:up.chaine || '', genres:up.genres || []}))
          .filter(it => { const a = introAgeJours(it.premiere); return a == null || (a <= 2 && a >= -120); })
          .sort((a, b) => (a.premiere || '9999-12-31').localeCompare(b.premiere || '9999-12-31'))
          .slice(0, INTRO_CONFIG.maxBientot);
        if(!items.length || !items[0].titre) return null;
        const txt = "Bientôt sur Ma Minette : " + items.map(it => it.titre + " (" + it.date + ", " + it.chaine + ")").join(' ; ') + ".";
        return {type:'bientot', duree:dureeAudioPour(txt, INTRO_CONFIG.dureeBientotMs), texte:txt, items:items, titre:items[0].titre, date:items[0].date, chaine:items[0].chaine};
      },
      message(ctx){
        let perso = '';
        try{ if(typeof MESSAGE_PERSO !== 'undefined' && MESSAGE_PERSO) perso = String(MESSAGE_PERSO).trim(); }catch(e){}
        if(!perso){ try{ if(INTRO_JOUR && INTRO_JOUR.plans){ const mp = INTRO_JOUR.plans.find(pp => pp.type === 'message'); if(mp && mp.texte) perso = mp.texte; } }catch(e){} }
        if(!perso) perso = "Ton canapé et ton pop-corn t'attendent. Belle soirée, Ma Minette.";
        return {type:'message', duree:INTRO_CONFIG.dureeMessageMs, texte:perso, muet:true};
      }
    };
    const ctx = introContexte();
    const retourRapide = !!(typeof ctx.lastIntro === 'number' && (Date.now() - ctx.lastIntro < INTRO_CONFIG.retourRapideHeures * 3600000) && !ctx.enCours.some(s => ctx.nouveauPourVisiteur(s)));
    const plans = [];
    INTRO_CONFIG.ordre.forEach(nom => {
      try{
        if(retourRapide && (nom === 'nouveaute' || nom === 'aussiNouveau' || nom === 'idee' || nom === 'bientot')) return;
        const b = builders[nom];
        if(!b) return;
        const p = b(ctx);
        if(p){ p.section = nom; plans.push(p); }
      }catch(e){}
    });
    try{
      const novP = plans.find(pp => pp.section === 'nouveaute');
      const repP = plans.find(pp => pp.section === 'reprise');
      if(novP && repP && repP.repriseInfo && novP.sid && repP.repriseInfo.sid === novP.sid && (repP.repriseInfo.kind === 'arretee' || repP.repriseInfo.kind === 'entamee')){
        const ri = repP.repriseInfo;
        let base = [];
        if(ri.kind === 'arretee'){ base = ['rep_arretee', 'titre_' + ri.sid, 'ep_' + ri.episode]; if(ri.minute) base.push('min_' + ri.minute); }
        else base = ['tu_as_commence', 'titre_' + ri.sid, 'il_te_reste', 'ep_' + ri.episode];
        const frags = base.concat(['et_nouvel_ep', 'res_' + ri.sid]);
        if(typeof INTRO_AUDIO !== 'undefined' && INTRO_AUDIO && INTRO_AUDIO.fragments && frags.every(k => INTRO_AUDIO.fragments[k] && INTRO_AUDIO.fragments[k].src)){
          novP.audioFragments = frags;
          novP.texte = ri.texte + " Et le nouvel épisode est sorti. " + (novP.resume || '') + " Je ne te dis pas la suite : à toi de la découvrir.";
          novP.info = (novP.info ? novP.info + ' · ' : '') + "Ta reprise : épisode " + ri.episode + (ri.minute ? ", " + ri.minute + "e minute" : "");
          novP.cta = {label:'Continuer avec le nouvel épisode', href:'#/voir/' + ri.sid + '/' + novP.episode};
          novP.repriseInfo = ri;
          let tot = 0; frags.forEach(k => { const f = INTRO_AUDIO.fragments[k]; if(f && f.dur) tot += f.dur; });
          if(tot) novP.duree = Math.max(novP.duree, Math.round(tot * 1000) + 900);
          plans.splice(plans.indexOf(repP), 1);
        }
      }
    }catch(e){}
    if(!plans.length){
      const a = builders.accueil(ctx); if(a){ a.section = 'accueil'; plans.push(a); }
      const m = builders.message(ctx); if(m){ m.section = 'message'; plans.push(m); }
    }
    return plans;
  }
  let accueilAudio = null;
  let idLectureAccueil = 0;
  let btnEcouteActif = null;
  function arreterLectureAccueil(){
    idLectureAccueil++;
    try{ if(accueilAudio) accueilAudio.pause(); }catch(e){}
  }
  function jouerSequenceAudio(srcs){
    const monId = ++idLectureAccueil;
    let a = accueilAudio;
    if(!a){ a = new Audio(); accueilAudio = a; }
    return (async () => {
      for(const src of srcs){
        if(monId !== idLectureAccueil) return;
        await new Promise(resolve => {
          let termine = false;
          const fini = () => { if(!termine){ termine = true; resolve(true); } };
          try{
            a.onended = fini;
            a.onerror = fini;
            a.src = src; a.volume = .95;
            const pr = a.play(); if(pr && pr.catch) pr.catch(fini);
            setTimeout(fini, 30000);
          }catch(e){ fini(); }
        });
        if(monId !== idLectureAccueil) return;
        await new Promise(r => setTimeout(r, 120));
      }
    })();
  }
  function boutonEcoute(srcs){
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'aj-listen';
    b.setAttribute('aria-label', 'Écouter le résumé audio');
    b.setAttribute('aria-pressed', 'false');
    const ico = document.createElement('span');
    ico.className = 'aj-listen-ico'; ico.textContent = '▶'; ico.setAttribute('aria-hidden', 'true');
    const txt = document.createElement('span');
    txt.className = 'aj-listen-txt'; txt.textContent = 'Écouter';
    b.appendChild(ico); b.appendChild(txt);
    function maj(playing){
      ico.textContent = playing ? '■' : '▶';
      txt.textContent = playing ? 'Arrêter' : 'Écouter';
      b.setAttribute('aria-pressed', playing ? 'true' : 'false');
    }
    b.addEventListener('click', () => {
      if(btnEcouteActif === b){
        arreterLectureAccueil();
        maj(false);
        btnEcouteActif = null;
        try{ libereWakeLock(); }catch(e){}
        return;
      }
      if(btnEcouteActif){
        const pTxt = btnEcouteActif.querySelector('.aj-listen-txt');
        const pIco = btnEcouteActif.querySelector('.aj-listen-ico');
        if(pTxt) pTxt.textContent = 'Écouter';
        if(pIco) pIco.textContent = '▶';
        btnEcouteActif.setAttribute('aria-pressed', 'false');
      }
      arreterLectureAccueil();
      btnEcouteActif = b;
      maj(true);
      try{ demandeWakeLock(); }catch(e){}
      const prom = jouerSequenceAudio(srcs);
      const monId = idLectureAccueil;
      prom.then(() => {
        if(monId === idLectureAccueil && btnEcouteActif === b){
          maj(false);
          btnEcouteActif = null;
          try{ libereWakeLock(); }catch(e){}
        }
      });
    });
    return b;
  }
  function renderAccueilJour(){
    const host = document.getElementById('accueilJour');
    if(!host || typeof SERIES === 'undefined' || !SERIES.length) return;
    try{ arreterLectureAccueil(); btnEcouteActif = null; }catch(e){}
    let plans = [];
    try{ plans = buildIntroPlans(); }catch(e){ plans = []; }
    if(!plans.length){ host.innerHTML = ''; return; }
    const mkA = (tag, cls, txt) => { const el = document.createElement(tag); if(cls) el.className = cls; if(txt != null) el.textContent = txt; return el; };
    const par = {}; plans.forEach(pp => { par[pp.section] = pp; });
    function marquerVuPlan(){
      try{
        const deja = introLireJSON('mm-intro-vus', {}) || {};
        plans.forEach(pp => {
          if(pp.type === 'nouveaute' && pp.cle) deja[pp.cle] = Date.now();
          if(pp.type === 'liste' && pp.items) pp.items.forEach(it => { if(it.cle) deja[it.cle] = Date.now(); });
        });
        localStorage.setItem('mm-intro-vus', JSON.stringify(deja));
      }catch(e){}
    }
    function ctaLien(cta){
      const a = mkA('a', 'btn aj-btn', cta.label);
      a.href = cta.href;
      a.addEventListener('click', marquerVuPlan);
      return a;
    }
    const navBar = mkA('nav', 'aj-submenu', null);
    navBar.setAttribute('aria-label', 'Rubriques du résumé');
    function carte(badge, badgeAlt, secId, secLabel){
      const card = mkA('div', 'aj-card');
      if(secId) card.id = secId;
      const body = mkA('div', 'aj-body');
      body.appendChild(mkA('span', 'aj-badge' + (badgeAlt ? ' alt' : ''), badge));
      card.appendChild(body);
      host.appendChild(card);
      if(secId && secLabel){
        const chip = mkA('button', 'aj-chip', secLabel);
        chip.type = 'button';
        chip.addEventListener('click', () => {
          navBar.querySelectorAll('.aj-chip').forEach(c => { c.classList.remove('active'); c.removeAttribute('aria-current'); });
          chip.classList.add('active'); chip.setAttribute('aria-current', 'true');
          const cible = document.getElementById(secId);
          if(cible){
            cible.scrollIntoView({behavior: reducedMotion ? 'auto' : 'smooth', block: 'start'});
            cible.classList.add('aj-focus');
            setTimeout(() => cible.classList.remove('aj-focus'), 1600);
          }
        });
        navBar.appendChild(chip);
      }
      return {card, body};
    }
    host.innerHTML = '';
    const head = mkA('div', 'aj-head');
    head.appendChild(mkA('div', 'aj-kicker', "Page d'accueil"));
    head.appendChild(mkA('h2', 'aj-title', "Aujourd'hui sur Ma Minette"));
    host.appendChild(head);
    host.appendChild(navBar);
    function srcsEcouteAccueil(plan, ri, estFusion){
      try{
        const audio = (typeof INTRO_AUDIO !== 'undefined' && INTRO_AUDIO) ? INTRO_AUDIO : null;
        if(!audio || !plan) return [];
        const fragSrc = k => (audio.fragments && audio.fragments[k] && audio.fragments[k].src) ? audio.fragments[k].src : '';
        let srcs = [];
        const frags = plan.audioFragments || [];
        const base = estFusion ? frags.slice(0, -2) : frags;
        base.forEach(k => { const v = fragSrc(k); if(v) srcs.push(v); });
        let manques = 0;
        if(ri && ri.dernierN){
          manques = Math.max(0, ri.dernierN - ri.episode + (ri.kind === 'entamee' ? 1 : 0));
          const vuKey = ri.kind === 'arretee' ? ('vu_' + ri.sid + '_' + ri.episode) : (ri.kind === 'entamee' ? ('vu_' + ri.sid + '_' + (ri.episode - 1)) : null);
          if(vuKey && fragSrc(vuKey)) srcs.push(fragSrc(vuKey));
        }
        if(estFusion){
          if(manques >= 2 && fragSrc('manque_' + Math.min(30, manques))) srcs.push(fragSrc('manque_' + Math.min(30, manques)));
          else if(fragSrc('et_nouvel_ep')) srcs.push(fragSrc('et_nouvel_ep'));
          if(fragSrc('a_toi_decouvrir')) srcs.push(fragSrc('a_toi_decouvrir'));
          return srcs;
        }
        if(manques >= 1 && fragSrc('manque_' + Math.min(30, manques))) srcs.push(fragSrc('manque_' + Math.min(30, manques)));
        if(srcs.length) return srcs;
        const ent = audio.texts ? audio.texts[plan.texte || ''] : null;
        return ent && ent.src ? [ent.src] : [];
      }catch(e){ return []; }
    }
    function srcsPourPlan(plan){
      try{
        const audio = (typeof INTRO_AUDIO !== 'undefined' && INTRO_AUDIO) ? INTRO_AUDIO : null;
        if(!audio || !plan) return [];
        if(plan.audioFragments && audio.fragments){
          const srcs = []; let ok = true;
          plan.audioFragments.forEach(k => { const f = audio.fragments[k]; if(f && f.src) srcs.push(f.src); else ok = false; });
          if(ok && srcs.length) return srcs;
        }
        const ent = audio.texts ? audio.texts[plan.texte || ''] : null;
        return ent && ent.src ? [ent.src] : [];
      }catch(e){ return []; }
    }
    function court2(txt){ const m = (txt || '').match(/[^.!?]+[.!?]+/g) || []; return m.slice(0, 2).join(' ').trim(); }
    function dureeDepuisInfo(info){
      const seg = (info || '').split(' · ').map(x => x.trim());
      return seg.find(x => /^\d+\s*h\s*\d{2}$|^\d+\s*min$/.test(x)) || '';
    }
    function carteLecteur(o){
      const card = mkA('div', 'aj-card');
      if(o.secId) card.id = o.secId;
      const body = mkA('div', 'aj-body');
      const badgesDiv = mkA('div', 'aj-badges', null);
      badgesDiv.appendChild(mkA('span', 'aj-badge' + (o.badgeAlt ? ' alt' : ''), o.badge));
      if(o.manques >= 1) badgesDiv.appendChild(mkA('span', 'aj-manque', o.manques === 1 ? '1 épisode manqué' : (o.manques + ' épisodes manqués')));
      body.appendChild(badgesDiv);
      body.appendChild(mkA('h3', '', o.titre || ''));
      if(o.sousTitre) body.appendChild(mkA('p', 'aj-sous-titre', o.sousTitre));
      (o.lignes || []).forEach(lg => {
        if(lg.label) body.appendChild(mkA('div', 'aj-mini-title', lg.label));
        body.appendChild(mkA('p', '', lg.texte));
      });
      if(o.info) body.appendChild(mkA('p', 'aj-info', o.info));
      card.appendChild(body);
      host.appendChild(card);
      if(o.secId && o.secLabel){
        const chip = mkA('button', 'aj-chip', o.secLabel);
        chip.type = 'button';
        chip.addEventListener('click', () => {
          navBar.querySelectorAll('.aj-chip').forEach(c => { c.classList.remove('active'); c.removeAttribute('aria-current'); });
          chip.classList.add('active'); chip.setAttribute('aria-current', 'true');
          const cible = document.getElementById(o.secId);
          if(cible){
            cible.scrollIntoView({behavior: reducedMotion ? 'auto' : 'smooth', block: 'start'});
            cible.classList.add('aj-focus');
            setTimeout(() => cible.classList.remove('aj-focus'), 1600);
          }
        });
        navBar.appendChild(chip);
      }
      if(o.vid){
        const frame = mkA('div', 'aj-player');
        const im = mkA('img', '', null); im.alt = ''; im.loading = 'lazy';
        im.src = 'https://i.ytimg.com/vi/' + o.vid + '/maxresdefault.jpg';
        im.addEventListener('error', () => im.remove());
        frame.appendChild(im);
        const play = mkA('a', 'aj-play', null);
        play.href = o.ctaHref;
        play.setAttribute('aria-label', o.ctaLabel);
        play.innerHTML = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M8 5v14l11-7z"/></svg>';
        play.addEventListener('click', marquerVuPlan);
        frame.appendChild(play);
        if(o.dureeTxt) frame.appendChild(mkA('span', 'aj-dur', o.dureeTxt));
        if(o.progres){
          const bar = mkA('div', 'aj-prog', null);
          const fill = mkA('i', '', null);
          fill.style.width = Math.min(95, Math.max(2, Math.round(o.progres))) + '%';
          bar.appendChild(fill);
          frame.appendChild(bar);
        }
        card.insertBefore(frame, body);
      }
      if(o.ecouteSrcs && o.ecouteSrcs.length) body.appendChild(boutonEcoute(o.ecouteSrcs));
      if(o.choix && o.choix.length){
        const rowCh = mkA('div', 'aj-choix', null);
        o.choix.forEach(ch => {
          const a = mkA('a', 'btn aj-choix-btn' + (ch.primaire ? ' primaire' : ''), ch.label);
          a.href = ch.href;
          a.addEventListener('click', marquerVuPlan);
          rowCh.appendChild(a);
        });
        body.appendChild(rowCh);
      } else if(o.ctaHref && o.ctaLabel){
        const a = mkA('a', 'btn aj-btn', o.ctaLabel);
        a.href = o.ctaHref;
        a.addEventListener('click', marquerVuPlan);
        body.appendChild(a);
      }
      if(o.lienSecondaire && !o.choix){
        const a2 = mkA('a', 'aj-resume-link', o.lienSecondaire.label);
        a2.href = o.lienSecondaire.href;
        a2.addEventListener('click', marquerVuPlan);
        body.appendChild(a2);
      }
      return card;
    }
    const nov = par['nouveaute'];
    const rep = par['reprise'];
    const fusion = !!(nov && nov.repriseInfo);
    if(nov){
      const ri = fusion ? nov.repriseInfo : null;
      const lignes = [];
      carteLecteur({
        secId: 'aj-sec-nouveaute', secLabel: 'Nouveauté', badge: 'Nouvel épisode · ' + nov.episode, titre: nov.titre,
        vid: nov.vid, lignes, sousTitre: ri ? (ri.texte || '') : '', ecouteSrcs: srcsEcouteAccueil(nov, ri, fusion), manques: fusion ? Math.max(0, nov.episode - ri.episode) : 0, choix: fusion ? [{label: 'Revenir à l\'épisode ' + ri.episode, href: '#/voir/' + ri.sid + '/' + ri.episode, primaire: false}, {label: "Regarder l'épisode " + nov.episode, href: nov.cta ? nov.cta.href : '#', primaire: true}] : null,
        info: nov.info ? nov.info.split(' · ').slice(0, 2).join(' · ') : '',
        dureeTxt: dureeDepuisInfo(nov.info),
        progres: (fusion && ri.minute && ri.dureeSec) ? (ri.minute * 60 / ri.dureeSec * 100) : 0,
        ctaHref: nov.cta ? nov.cta.href : '#', ctaLabel: "Regarder l'épisode " + nov.episode,
        lienSecondaire: (fusion && ri.minute) ? {label: "Reprendre l'épisode " + ri.episode + ' à la ' + ri.minute + 'e minute', href: '#/voir/' + ri.sid + '/' + ri.episode} : null
      });
    }
    if(rep){
      const inf = rep.repriseInfo || {};
      const lignes = [];
      carteLecteur({
        secId: 'aj-sec-reprise', secLabel: 'Reprise', badge: rep.badge || 'Ta reprise', badgeAlt: true, titre: inf.titre,
        vid: inf.vid, lignes, sousTitre: rep.texte || inf.texte || '', ecouteSrcs: srcsEcouteAccueil(rep, inf, false), manques: inf.kind === 'decouverte' ? 0 : Math.max(0, (inf.dernierN || 0) - inf.episode + (inf.kind === 'entamee' ? 1 : 0)), info: '',
        dureeTxt: inf.dureeTxt || '',
        progres: (inf.minute && inf.dureeSec) ? (inf.minute * 60 / inf.dureeSec * 100) : 0,
        ctaHref: rep.cta ? rep.cta.href : '#', ctaLabel: rep.cta ? rep.cta.label : 'Voir'
      });
    }
    const autres = par['aussiNouveau'];
    if(autres && autres.items && autres.items.length){
      const {body} = carte('Aussi nouveau', true, 'aj-sec-aussi', 'Aussi');
      autres.items.forEach(it => {
        const row = mkA('div', 'aj-row');
        if(it.vid){
          const im = mkA('img', '', null); im.alt = ''; im.loading = 'lazy';
          im.src = 'https://i.ytimg.com/vi/' + it.vid + '/maxresdefault.jpg';
          im.addEventListener('error', () => im.remove());
          row.appendChild(im);
        }
        const mid = mkA('div', 'aj-mid');
        mid.appendChild(mkA('strong', '', it.titre));
        mid.appendChild(mkA('span', 'aj-ep', 'Épisode ' + it.episode));
        row.appendChild(mid);
        const a = mkA('a', 'btn aj-mini', 'Voir');
        a.href = '#/voir/' + it.sid + '/' + it.episode;
        a.setAttribute('aria-label', 'Voir ' + it.titre + ', épisode ' + it.episode);
        a.addEventListener('click', marquerVuPlan);
        row.appendChild(a);
        body.appendChild(row);
      });
    }
    const idee = par['idee'];
    if(idee){
      const {body} = carte("Pour changer d'ambiance", true, 'aj-sec-idee', 'Idée');
      body.appendChild(mkA('h3', '', idee.titre || ''));
      if(idee.info) body.appendChild(mkA('p', 'aj-info', idee.info));
      if(idee.cta) body.appendChild(ctaLien(idee.cta));
    }
    const bientot = par['bientot'];
    if(bientot && bientot.items && bientot.items.length){
      const {body} = carte('Bientôt à ne pas manquer', false, 'aj-sec-bientot', 'Bientôt');
      bientot.items.forEach(it => {
        const line = mkA('div', 'aj-line');
        line.appendChild(mkA('strong', '', it.titre));
        line.appendChild(mkA('span', '', (it.date || '') + ' · ' + (it.chaine || '')));
        body.appendChild(line);
      });
    }
    const msg = par['message'];
    if(msg && msg.texte){
      const {body} = carte('Un petit mot pour toi', true, 'aj-sec-message', 'Mot');
      const h = mkA('div', 'aj-heart', null);
      h.innerHTML = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 20.7C6.4 16.9 3 13.6 3 9.9 3 7.2 5 5 7.6 5c1.7 0 3.4.9 4.4 2.4C13 5.9 14.7 5 16.4 5 19 5 21 7.2 21 9.9c0 3.7-3.4 7-9 10.8Z"/></svg>';
      body.appendChild(h);
      body.appendChild(mkA('p', 'aj-msg', msg.texte));
    }
    if(navBar.children.length < 2) navBar.remove();
  }
  try{ renderAccueilJour(); }catch(e){}
  try{ window.addEventListener('hashchange', () => setTimeout(() => { try{ renderAccueilJour(); }catch(e){} }, 60)); }catch(e){}
  function reprisePourSlide(){
    try{
      const last = JSON.parse(localStorage.getItem('mm-last') || 'null');
      if(last && last.sid){
        const ser = SERIES.find(x => x.id === last.sid);
        if(ser && ser.episodes && ser.episodes.length){
          const ep = ser.episodes.find(e => e.n === last.n) || ser.episodes[ser.episodes.length - 1];
          return {titre:ser.titre, vid:ep ? ep.id : '', texte:"Tu t'étais arrêtée à " + ser.titre + ", épisode " + last.n + "."};
        }
      }
    }catch(e){}
    const cand = SERIES.filter(x => x.statut === 'En cours' && x.episodes && x.episodes.length)
      .sort((a,b) => (b.maj || '').localeCompare(a.maj || ''))[0];
    if(cand){
      const lep = cand.episodes[cand.episodes.length - 1];
      return {titre:cand.titre, vid:lep.id || '', texte:"Aujourd'hui, « " + cand.titre + " » t'attend."};
    }
    return null;
  }
  function stopTeaser(){
    if(teaserTimer){ clearInterval(teaserTimer); teaserTimer = null; }
    if(teaserPlayer){
      try{ if(teaserPlayer.stopVideo) teaserPlayer.stopVideo(); }catch(e){}
      try{ if(teaserPlayer.destroy) teaserPlayer.destroy(); }catch(e){}
      teaserPlayer = null;
    }
    const host = $('introTeaserHost');
    if(host) host.innerHTML = '';
  }
  function seekTeaser(t){
    try{ if(teaserPlayer && teaserPlayer.seekTo) teaserPlayer.seekTo(t, true); }catch(e){}
  }
  function mountTeaser(vid, debut, fin){
    stopTeaser();
    teaserDirect = false;
    const host = $('introTeaserHost');
    if(!host || !vid) return;
    try{
      if(window.YT && YT.Player){
        const div = document.createElement('div');
        host.appendChild(div);
        teaserPlayer = new YT.Player(div, {
          width: '100%', height: '100%', videoId: vid,
          playerVars: {autoplay: 1, mute: 1, controls: 0, playsinline: 1, rel: 0, modestbranding: 1, iv_load_policy: 3, startSeconds: debut, endSeconds: fin, disablekb: 1},
          events: {
            onReady: ev => { try{ ev.target.mute(); ev.target.playVideo(); }catch(e){} },
            onStateChange: ev => {
              try{
                if(ev.data === YT.PlayerState.PLAYING){ const im = document.querySelector('.intro-teaser-poster'); if(im) im.style.display = 'none'; }
                else if(ev.data === YT.PlayerState.ENDED){ ev.target.seekTo(debut, true); ev.target.playVideo(); }
                else if(ev.data === YT.PlayerState.PAUSED){ setTimeout(() => { try{ ev.target.playVideo(); }catch(e){} }, 450); }
              }catch(e){}
            },
            onError: () => {
              try{
                if(teaserDirect) return;
                teaserDirect = true;
                const h = $('introTeaserHost');
                if(!h) return;
                h.innerHTML = '';
                const fr = document.createElement('iframe');
                fr.src = 'https://www.youtube-nocookie.com/embed/' + vid + '?autoplay=1&mute=1&controls=0&playsinline=1&rel=0&modestbranding=1&start=' + debut + '&end=' + fin + '&loop=1&playlist=' + vid;
                fr.allow = 'autoplay; encrypted-media; picture-in-picture';
                fr.title = 'Aperçu officiel';
                h.appendChild(fr);
                fr.addEventListener('load', () => { const im = document.querySelector('.intro-teaser-poster'); if(im) im.style.display = 'none'; });
                teaserPlayer = fr;
              }catch(e){}
            }
          }
        });
        teaserTimer = setInterval(() => {
          try{
            if(teaserPlayer && teaserPlayer.getCurrentTime && teaserPlayer.getPlayerState && teaserPlayer.getPlayerState() === 1 && teaserPlayer.getCurrentTime() >= fin) teaserPlayer.seekTo(debut, true);
          }catch(e){}
        }, 700);
        return;
      }
    }catch(e){}
    const fr = document.createElement('iframe');
    fr.src = 'https://www.youtube-nocookie.com/embed/' + vid + '?autoplay=1&mute=1&controls=0&playsinline=1&rel=0&modestbranding=1&start=' + debut + '&end=' + fin + '&loop=1&playlist=' + vid;
    fr.allow = 'autoplay; encrypted-media; picture-in-picture';
    fr.title = 'Aperçu officiel';
    host.appendChild(fr);
    fr.addEventListener('load', () => { const im = document.querySelector('.intro-teaser-poster'); if(im) im.style.display = 'none'; });
    teaserPlayer = fr;
  }
  function startSlides(){
    const box = $('introSlides');
    if(!box || typeof SERIES === 'undefined' || !SERIES.length) return false;
    const plans = buildIntroPlans();
    if(!plans.length) return false;
    try{
      window.__introPlans = plans;
      const deja = introLireJSON('mm-intro-vus', {}) || {};
      plans.forEach(pp => {
        if(pp.type === 'nouveaute' && pp.cle) deja[pp.cle] = Date.now();
        if(pp.type === 'liste' && pp.items) pp.items.forEach(it => { if(it.cle) deja[it.cle] = Date.now(); });
      });
      localStorage.setItem('mm-intro-vus', JSON.stringify(deja));
      localStorage.setItem('mm-intro-last', JSON.stringify(Date.now()));
    }catch(e){}
    function mk(tag, cls, txt){
      const e = document.createElement(tag);
      if(cls) e.className = cls;
      if(txt != null) e.textContent = txt;
      return e;
    }
    function heartEl(){
      const h = mk('div', 'intro-heart', null);
      h.innerHTML = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M12 20.7C6.4 16.9 3 13.6 3 9.9 3 7.2 5 5 7.6 5c1.7 0 3.4.9 4.4 2.4C13 5.9 14.7 5 16.4 5 19 5 21 7.2 21 9.9c0 3.7-3.4 7-9 10.8Z"/></svg>';
      return h;
    }
    function ctaBouton(cta){
      const b = mk('button', 'intro-cta', cta.label);
      b.type = 'button';
      b.addEventListener('click', ev => { ev.stopPropagation(); const href = cta.href; finishEntry(); if(href) location.hash = href; });
      return b;
    }
    function ctaLigne(it){
      const b = mk('button', 'intro-row-btn', 'Voir');
      b.type = 'button';
      b.setAttribute('aria-label', 'Voir ' + it.titre + ', épisode ' + it.episode);
      b.addEventListener('click', ev => { ev.stopPropagation(); const href = '#/voir/' + it.sid + '/' + it.episode; finishEntry(); location.hash = href; });
      return b;
    }
    const slides = plans.map(plan => {
      const sl = mk('section', 'intro-slide', null);
      if(plan.type === 'intro'){
        sl.appendChild(mk('span', 'intro-badge intro-kicker', 'Ma Minette présente'));
        sl.appendChild(heartEl());
        sl.appendChild(mk('h2', 'intro-greet', plan.titre || 'Salam aleykoum'));
        sl.appendChild(mk('p', 'intro-sub', 'Je suis content de te revoir.'));
      } else if(plan.type === 'nouveaute'){
        const tz = mk('div', 'intro-teaser', null);
        if(plan.vid){
          const bg = mk('img', 'intro-teaser-bg', null);
          bg.alt = ''; bg.src = 'https://i.ytimg.com/vi/' + (plan.teaserId || plan.vid) + '/maxresdefault.jpg';
          tz.appendChild(bg);
          const im = mk('img', 'intro-teaser-poster', null);
          im.alt = ''; im.src = 'https://i.ytimg.com/vi/' + (plan.teaserId || plan.vid) + '/maxresdefault.jpg';
          im.addEventListener('error', () => { im.style.display = 'none'; });
          tz.appendChild(im);
        }
        const host = mk('div', 'intro-teaser-host', null);
        host.id = 'introTeaserHost';
        tz.appendChild(host);
        tz.appendChild(mk('div', 'intro-teaser-shade', null));
        const tx = mk('div', 'intro-teaser-txt', null);
        tx.appendChild(mk('span', 'intro-badge', 'Nouveau · épisode ' + plan.episode));
        tx.appendChild(mk('h3', '', plan.titre));
        if(plan.genres && plan.genres.length){
          const chips = mk('div', 'intro-chips', null);
          plan.genres.forEach(g => { chips.appendChild(mk('span', '', g)); });
          tx.appendChild(chips);
        }
        if(plan.resume) tx.appendChild(mk('p', '', plan.resume));
        if(plan.info) tx.appendChild(mk('p', 'intro-info', plan.info));
        if(plan.cta && INTRO_BOUTONS_ACTION) tx.appendChild(ctaBouton(plan.cta));
        tz.appendChild(tx);
        sl.appendChild(tz);
      } else if(plan.type === 'reprise'){
        const info = plan.repriseInfo || reprisePourSlide();
        plan.texte = info ? info.texte : "C'est le moment de découvrir une nouvelle série.";
        sl.appendChild(mk('span', 'intro-badge dark', plan.badge || 'Ta reprise'));
        if(info && info.vid){
          const im = mk('img', 'intro-cardimg', null);
          im.alt = ''; im.src = 'https://i.ytimg.com/vi/' + info.vid + '/maxresdefault.jpg';
          im.addEventListener('error', () => { im.style.display = 'none'; });
          sl.appendChild(im);
        }
        sl.appendChild(mk('h3', '', info ? info.titre : 'Ma Minette'));
        sl.appendChild(mk('p', '', plan.texte));
        if(plan.cta && INTRO_BOUTONS_ACTION) sl.appendChild(ctaBouton(plan.cta));
      } else if(plan.type === 'liste'){
        sl.appendChild(mk('span', 'intro-badge', 'Aussi nouveau'));
        const lw = mk('div', 'intro-list', null);
        (plan.items || []).forEach(it => {
          const row = mk('div', 'intro-row', null);
          if(it.vid){
            const im = mk('img', '', null);
            im.alt = ''; im.src = 'https://i.ytimg.com/vi/' + it.vid + '/maxresdefault.jpg';
            im.addEventListener('error', () => { im.style.display = 'none'; });
            row.appendChild(im);
          }
          row.appendChild(mk('span', '', it.titre + ' — épisode ' + it.episode));
          if(it.sid && INTRO_BOUTONS_ACTION) row.appendChild(ctaLigne(it));
          lw.appendChild(row);
        });
        sl.appendChild(lw);
        sl.appendChild(mk('p', 'intro-info', 'Le détail est sur la page Accueil'));
      } else if(plan.type === 'idee'){
        sl.appendChild(mk('span', 'intro-badge dark', "Pour changer d'ambiance"));
        if(plan.vid){
          const im = mk('img', 'intro-cardimg', null);
          im.alt = ''; im.src = 'https://i.ytimg.com/vi/' + (plan.teaserId || plan.vid) + '/maxresdefault.jpg';
          im.addEventListener('error', () => { im.style.display = 'none'; });
          sl.appendChild(im);
        }
        sl.appendChild(mk('h3', '', plan.titre));
        if(plan.info) sl.appendChild(mk('p', '', plan.info));
        if(plan.cta && INTRO_BOUTONS_ACTION) sl.appendChild(ctaBouton(plan.cta));
      } else if(plan.type === 'bientot'){
        sl.appendChild(mk('span', 'intro-badge', 'Bientôt'));
        if(plan.items && plan.items.length){
          plan.items.forEach(it => { sl.appendChild(mk('h3', '', it.titre)); sl.appendChild(mk('p', '', it.date + ' · ' + it.chaine)); });
        } else {
          sl.appendChild(mk('h2', '', plan.titre));
          sl.appendChild(mk('p', '', plan.date + ' · ' + plan.chaine));
        }
        sl.appendChild(mk('p', 'intro-info', 'Une nouvelle série à noter'));
      } else if(plan.type === 'message'){
        sl.appendChild(heartEl());
        sl.appendChild(mk('p', '', plan.texte));
      }
      box.appendChild(sl);
      return sl;
    });
    box.hidden = false;
    slidesTotalMs = plans.reduce((a, pp) => a + pp.duree, 0) + 1600;
    startMusic();
    const t0 = Date.now();
    if(progressBar){
      slideInterval = setInterval(() => {
        const pct = Math.min(100, (Date.now() - t0) / slidesTotalMs * 100);
        progressBar.style.width = pct + '%';
        if(pct >= 100 && slideInterval){ clearInterval(slideInterval); slideInterval = null; }
      }, 100);
    }
    function joueAudio(src){
      return new Promise((res, rej) => {
        try{
          try{ speechSynthesis.cancel(); }catch(e){}
          let a = voixAudio;
          if(!a){ a = new Audio(); voixAudio = a; }
          try{ a.pause(); }catch(e){}
          a.volume = .95;
          let termine = false;
          const fini = () => { if(!termine){ termine = true; res(true); } };
          a.onended = fini;
          a.onerror = () => { if(!termine){ termine = true; rej(new Error('audio')); } };
          a.src = src;
          const pr = a.play(); if(pr && pr.catch) pr.catch(rej);
          planTimers.push(setTimeout(fini, 40000));
        }catch(e){ rej(e); }
      });
    }
    function parlePlan(plan){
      try{
        if(!plan || plan.muet || plan.type === 'message') return;
        const audio = (typeof INTRO_AUDIO !== 'undefined' && INTRO_AUDIO) ? INTRO_AUDIO : null;
        if(!audio) return;
        if(plan.audioFragments && audio.fragments){
          const srcs = [];
          plan.audioFragments.forEach(k => { const f = audio.fragments[k]; if(f && f.src) srcs.push(f.src); });
          if(srcs.length && srcs.length === plan.audioFragments.length){
            (async () => {
              for(const src of srcs){
                if(introDone) return;
                try{ await joueAudio(src); }catch(e){ return; }
                await new Promise(r => setTimeout(r, 80));
              }
            })();
            return;
          }
        }
        const txt = plan.texte || '';
        const ent = audio.texts ? audio.texts[txt] : null;
        if(ent && ent.src){ joueAudio(ent.src).catch(() => {}); return; }
      }catch(e){}
    }
    let acc = 300;
    plans.forEach((plan, i) => {
      const delay = acc; acc += plan.duree;
      planTimers.push(setTimeout(() => {
        if(introDone) return;
        slides.forEach((sl, j) => sl.classList.toggle('active', j === i));
        if(plan.type === 'nouveaute' && plan.vid){
          const vidT = plan.teaserId || plan.vid;
          const debT = plan.teaserDebut || 5, finT = plan.teaserFin || 29;
          planTimers.push(setTimeout(() => { if(!introDone) mountTeaser(vidT, debT, finT); }, 350));
          (plan.cuts || []).forEach(cu => {
            planTimers.push(setTimeout(() => { if(!introDone) seekTeaser(cu.t); }, 350 + cu.delai));
          });
        } else {
          stopTeaser();
        }
        parlePlan(plan);
      }, delay));
    });
    planTimers.push(setTimeout(() => { finishEntry(); }, acc + 1600));
    return true;
  }
  function startNarration(IV){
    if(!IV || !IV.plans) return;
    function speakText(txt){
      try{
        if(!window.speechSynthesis || !txt) return;
        const u = new SpeechSynthesisUtterance(txt);
        u.lang = 'fr-FR'; u.rate = .98; u.pitch = 1.05; const vv = voixFrMasculine(); if(vv){ u.voice = vv; u.lang = vv.lang || u.lang; }
        speechSynthesis.cancel(); speechSynthesis.speak(u);
      }catch(e){}
    }
    const ov = $('introReprise');
    let acc = 300;
    IV.plans.forEach(plan => {
      const delay = acc; acc += (plan.duree || 4) * 1000;
      planTimers.push(setTimeout(() => {
        if(introDone) return;
        if(plan.type === 'reprise'){
          let info = null;
          try{
            const last = JSON.parse(localStorage.getItem('mm-last') || 'null');
            if(last && last.sid && typeof SERIES !== 'undefined'){
              const ser = SERIES.find(x => x.id === last.sid);
              if(ser && ser.episodes && ser.episodes.length){
                const ep = ser.episodes.find(e => e.n === last.n) || ser.episodes[ser.episodes.length - 1];
                info = { titre: ser.titre, vid: ep ? ep.id : '', texte: "Tu t'étais arrêtée à " + ser.titre + ", épisode " + last.n + "." };
              }
            }
          }catch(e){}
          if(!info && typeof SERIES !== 'undefined'){
            const cand = SERIES.filter(x => x.statut === 'En cours').sort((a,b) => (b.maj || '').localeCompare(a.maj || ''))[0];
            if(cand && cand.episodes && cand.episodes.length){
              const lep = cand.episodes[cand.episodes.length - 1];
              info = { titre: cand.titre, vid: lep.id || '', texte: "Aujourd'hui, « " + cand.titre + " » t'attend." };
            }
          }
          if(info){
            const tEl = $('introRepriseTitle'), xEl = $('introRepriseText'), imEl = $('introRepriseImg');
            if(tEl) tEl.textContent = info.titre;
            if(xEl) xEl.textContent = info.texte;
            if(imEl){ imEl.style.display = info.vid ? '' : 'none'; if(info.vid) imEl.src = 'https://i.ytimg.com/vi/' + info.vid + '/maxresdefault.jpg'; }
            if(ov) ov.hidden = false;
            speakText(info.texte);
          }
        } else {
          if(ov) ov.hidden = true;
          speakText(plan.texte || '');
        }
      }, delay));
    });
  }
  splash.addEventListener('click', ev => {
    if(ev.target.closest && ev.target.closest('#enterBtn')) return;
    if(!introStarted){
      if(!reducedMotion && !splash.classList.contains('ready')){
        splash.classList.add('jump','ready');
        clearTimeout(readyTimer);
      }
      return;
    }
    /* Pendant l'intro, toucher l'écran ne termine rien (consigne C9), sauf si le paramètre l'autorise. */
    if(INTRO_TAP_TERMINE) finishEntry();
    return;
  });
  if(enterBtn) enterBtn.addEventListener('click', () => {
    if(introStarted || introDone) return;
    if(reducedMotion){
      splash.classList.add('exit');
      setTimeout(finishEntry, 460);
      return;
    }
    if(!introVideo){ finishEntry(); return; }
    introStarted = true;
    clearTimeout(readyTimer);
    try{ document.addEventListener('visibilitychange', () => { if(document.visibilityState === 'visible' && introStarted && !introDone && ECRAN_TOUJOURS_ALLUME) demandeWakeLock(); }); }catch(e){}
    if(ECRAN_TOUJOURS_ALLUME) demandeWakeLock();
    try{
      voixAudio = new Audio();
      const _a = (typeof INTRO_AUDIO !== 'undefined' && INTRO_AUDIO && INTRO_AUDIO.texts) ? INTRO_AUDIO.texts["Salam aleykoum. Je suis content de te revoir."] : null;
      if(_a && _a.src){ voixAudio.src = _a.src; voixAudio.volume = .95; const _p = voixAudio.play(); if(_p && _p.catch) _p.catch(() => {}); }
    }catch(e){}
    let IV = null; try{ IV = INTRO_JOUR; }catch(e){}
    splash.classList.add('jump','ready','intro-on');
    let slidesMode = false;
    try{ slidesMode = startSlides(); }catch(e){ slidesMode = false; }
    if(slidesMode){
      splash.classList.add('slides-on');
      try{ introVideo.pause(); }catch(e){}
    } else {
      if(IV && IV.video && !introVideo.src.includes(IV.video)) introVideo.src = IV.video;
      if(!IV && introVideo.src.includes('intro-resume')) introVideo.src = 'intro.mp4';
      introVideo.addEventListener('ended', finishEntry, {once:true});
      let fallbackTried = false;
      introVideo.addEventListener('error', () => {
        if(!fallbackTried && !introVideo.src.includes('intro.mp4')){
          fallbackTried = true;
          introVideo.src = 'intro.mp4'; introVideo.load();
          const p2 = introVideo.play(); if(p2 && p2.catch) p2.catch(() => {});
          return;
        }
        finishEntry();
      });
      if(IV){
        const mus = $('introMusic');
        if(mus){ mus.src = IV.musique || 'intro-musique.mp3'; mus.volume = .35; const pm = mus.play(); if(pm && pm.catch) pm.catch(() => {}); }
        startNarration(IV);
      }
    }
    try{ introVideo.currentTime = 0; }catch(e){}
    introVideo.addEventListener('timeupdate', updateProgress);
    if(!slidesMode){
      const played = introVideo.play();
      if(played && played.catch) played.catch(() => finishEntry());
    }
    const armSafety = () => { if(safetyTimer) clearTimeout(safetyTimer); const d = slidesMode ? (slidesTotalMs + 2500) : ((introVideo.duration && isFinite(introVideo.duration)) ? introVideo.duration*1000 + 2500 : 16000); safetyTimer = setTimeout(finishEntry, d); };
    introVideo.addEventListener('loadedmetadata', armSafety, {once:true});
    armSafety();
  });
})();
router();

/* ===== Beta fusionnée (26/12/2026) : résumé auto + priorité audio, Sélecteur,
   filtres, annotation lecteur. Additif : réutilise SERIES/byId/watched/progress/
   lastWatch/storeGet/storeSet du site. Ne casse jamais le site si un module échoue. ===== */
(function(){
"use strict";
try{
var mmRootR=document.getElementById('mmResumeRoot');
var mmRootS=document.getElementById('mmSelecteurRoot');
var mmRootF=document.getElementById('mmFiltresRoot');
if(!mmRootR||!mmRootS||!mmRootF) return;
var reducedMM=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
var mmPrefs=storeGet('mm-beta-prefs',{})||{};
if(!mmPrefs.order)mmPrefs.order='resume';
if(!mmPrefs.banned)mmPrefs.banned=[];
if(!mmPrefs.snoozed)mmPrefs.snoozed={};
if(!mmPrefs.filters)mmPrefs.filters={g:{},q:''};
if(!mmPrefs.speed)mmPrefs.speed='6s';
function mmSavePrefs(){storeSet('mm-beta-prefs',mmPrefs);}
var mmAnnot=storeGet('mm-beta-annot',{})||{};
function mmKey(sid,n){return sid+':'+n;}
function mmIsStarted(sid){return !!((watched[sid]&&watched[sid].length)||(progress[sid]&&progress[sid].t>15));}
function mmSeenCount(s){return (watched[s.id]||[]).length;}
function mmNextUnwatched(s){var w=watched[s.id]||[];for(var i=0;i<s.episodes.length;i++){var e=s.episodes[i];var inProg=progress[s.id]&&progress[s.id].n===e.n&&progress[s.id].t>15;if(w.indexOf(e.n)===-1&&!inProg)return e;}return null;}
function mmResumeTarget(){
  if(lastWatch&&byId[lastWatch.sid]){
    var s=byId[lastWatch.sid],p=progress[s.id];
    if(p&&p.n===lastWatch.n&&p.t>15)return{s:s,n:p.n,pos:p.t};
    var nu=mmNextUnwatched(s);
    if(nu)return{s:s,n:nu.n,pos:(p&&p.n===nu.n?p.t:0)};
  }
  return null;
}
function mmNovelty(){
  var cands=SERIES.filter(function(s){return mmPrefs.banned.indexOf(s.id)===-1;}).map(function(s){
    var last=s.episodes[s.episodes.length-1];if(!last)return null;
    if(mmPrefs.snoozed[mmKey(s.id,last.n)])return null;
    var seenMax=0;(watched[s.id]||[]).forEach(function(n){if(n>seenMax)seenMax=n;});
    if(progress[s.id]&&progress[s.id].n>seenMax)seenMax=progress[s.id].n;
    var majTs=s.maj?new Date(s.maj+'T12:00:00').getTime():0;
    return{s:s,ep:last,majTs:majTs,fresh:last.n>seenMax};
  }).filter(Boolean).sort(function(a,b){return b.majTs-a.majTs;});
  for(var i=0;i<cands.length;i++)if(cands[i].fresh)return cands[i];
  return cands[0]||null;
}
function mmThumbUrl(sid,n){var s=byId[sid];if(!s)return'';var ep=s.episodes.find(function(e){return e.n===n;})||firstEmbed(s);return ep&&ep.id?('https://i.ytimg.com/vi/'+ep.id+'/maxresdefault.jpg'):'';}
function mmReste(ep,pos){return ep&&ep.duree&&ep.duree>pos?('≈ '+fmtDur(ep.duree-pos)+' restantes'):'';}
function mmEpOf(s,n){return s.episodes.find(function(e){return e.n===n;})||null;}

function mmBuildLines(){
  var lines=[],rt=mmResumeTarget();
  if(rt){
    var ep=mmEpOf(rt.s,rt.n),an=mmAnnot[mmKey(rt.s.id,rt.n)],reste=mmReste(ep,rt.pos);
    var annotTxt=an&&an.text?(' · annotation : « '+an.text+' »'):'';
    lines.push({label:'À reprendre',
      html:'<strong>À reprendre :</strong> '+esc(rt.s.titre)+' — épisode '+rt.n+', arrêtée à '+fmtDur(rt.pos)+'.<span class="mm-rmeta">'+esc(reste)+esc(annotTxt)+'</span>',
      say:'À reprendre : '+rt.s.titre+', épisode '+rt.n+', arrêtée à '+fmtDur(rt.pos)+(reste?', '+reste.replace('≈','environ '):'')+'.'});
  }else{
    var tot=0;SERIES.forEach(function(s){tot+=s.episodes.length;});
    lines.push({label:'Découverte',
      html:'<strong>Découverte :</strong> aucune série commencée sur cet appareil.<span class="mm-rmeta">'+SERIES.length+' séries · '+tot+' épisodes vous attendent</span>',
      say:'Mode découverte : aucune série commencée sur cet appareil. '+SERIES.length+' séries et '+tot+' épisodes vous attendent.'});
  }
  var nov=mmNovelty();
  if(nov){
    lines.push({label:'Nouveauté',
      html:'<strong>Nouveauté :</strong> '+esc(nov.s.titre)+' — épisode '+nov.ep.n+' prêt à regarder.<span class="mm-rmeta">'+(nov.ep.resume?'Résumé officiel disponible':'Le plus récent du catalogue')+'</span>',
      say:'Nouveauté : '+nov.s.titre+', épisode '+nov.ep.n+', est prêt à regarder.'+(nov.ep.resume?' Résumé officiel disponible.':'')});
  }else{
    lines.push({label:'Nouveautés',html:'<strong>Nouveautés :</strong> aucun nouvel épisode à signaler pour le moment.',say:'Aucun nouvel épisode à signaler pour le moment.'});
  }
  var waiting=SERIES.filter(function(s){return mmIsStarted(s.id)&&(!rt||s.id!==rt.s.id);}).map(function(s){return{s:s,ep:mmNextUnwatched(s)};}).filter(function(w){return w.ep;});
  if(waiting.length){
    var noms=waiting.slice(0,2).map(function(w){return w.s.titre+' ép. '+w.ep.n;}).join(' · ');
    lines.push({label:'Épisodes qui attendent',
      html:'<strong>Ça attend :</strong> '+waiting.length+' épisode'+(waiting.length>1?'s':'')+' dans vos séries commencées.<span class="mm-rmeta">'+esc(noms)+'</span>',
      say:'Dans vos séries commencées, '+waiting.length+' épisode'+(waiting.length>1?'s vous attendent':' vous attend')+' : '+noms+'.'});
  }else{
    lines.push({label:'Épisodes qui attendent',html:'<strong>Ça attend :</strong> rien en attente dans vos séries commencées.',say:'Rien en attente dans vos séries commencées.'});
  }
  var notStarted=SERIES.filter(function(s){return !mmIsStarted(s.id);});
  var termC=notStarted.filter(function(s){return s.dispo_classe==='complet'&&s.statut!=='En cours';}).length;
  lines.push({label:'Pas encore commencées',
    html:'<strong>Pas encore commencées :</strong> '+notStarted.length+' série'+(notStarted.length>1?'s':'')+'.<span class="mm-rmeta">dont '+termC+' terminées et complètes, prêtes en entier</span>',
    say:'Pas encore commencées : '+notStarted.length+' séries, dont '+termC+' terminées et complètes, prêtes en entier.'});
  return lines;
}
function mmBuildDetail(){
  var tot=0,res=0,lang=0;
  SERIES.forEach(function(s){s.episodes.forEach(function(e){tot++;if(e.resume)res++;if(e.lang&&e.lang.fr)lang++;});});
  function counts(fn){var o={};SERIES.forEach(function(s){fn(s).forEach(function(v){o[v]=(o[v]||0)+1;});});return o;}
  var gc=counts(function(s){return s.genre||[];}),cc=counts(function(s){return[s.chaine];});
  function tri(o){return Object.keys(o).sort(function(a,b){return o[b]-o[a];}).map(function(k){return k+' '+o[k];}).join(' · ');}
  var nC=SERIES.filter(function(s){return s.dispo_classe==='complet';}).length;
  var nE=SERIES.filter(function(s){return s.dispo_classe==='encours';}).length;
  var inc=SERIES.filter(function(s){return s.dispo_classe==='incomplet';}).map(function(s){return s.titre+(s.note?' ('+s.note+')':'');}).join(' ; ');
  var started=SERIES.filter(function(s){return mmIsStarted(s.id);});
  var mtxt=started.length?started.map(function(s){return s.titre+' : '+mmSeenCount(s)+'/'+s.episodes.length+' vus';}).join(' · '):'aucune série commencée sur cet appareil pour le moment';
  return '<h3>Le compte rendu complet — même synthèse, tous les détails</h3><ul>'+
    '<li><strong>Le catalogue aujourd’hui :</strong> '+SERIES.length+' séries, '+tot+' épisodes, '+res+' résumés FR officiels, sous-titres FR confirmés sur '+lang+' épisodes.</li>'+
    '<li><strong>Catégories :</strong> '+esc(tri(gc))+'.</li>'+
    '<li><strong>Chaînes :</strong> '+esc(tri(cc))+'.</li>'+
    '<li><strong>Disponibilité :</strong> '+nC+' complètes · '+nE+' seulement complètes pour le moment · '+SERIES.filter(function(s){return s.dispo_classe==='incomplet';}).length+' incomplètes précisées : '+esc(inc)+'.</li>'+
    '<li><strong>Votre mémoire (cet appareil) :</strong> '+esc(mtxt)+'.</li>'+
    '<li><strong>Règle anti-spoiler :</strong> le résumé complet d’un épisode ne s’affiche que s’il n’est pas commencé ; pendant une reprise, seul votre arrêt et votre annotation sont montrés.</li></ul>';
}

/* voix automatique + priorité (un seul son à la fois) */
var mmIdx=0,mmAuto=!reducedMM,mmSound=true,mmGesture=false,mmSpeaking=false,mmMedia=false,mmTouch=false,mmHold=false,mmToken=0,mmTimer=null,mmScrollTimer=null;
var mmHasSpeech=('speechSynthesis' in window);
function mmItems(){return Array.prototype.slice.call(mmRootR.querySelectorAll('.mm-rot-item'));}
function mmSegs(){return Array.prototype.slice.call(mmRootR.querySelectorAll('.mm-seg'));}
function mmDigestEl(){return mmRootR.querySelector('.mm-digest');}
function mmRestartFill(seg){if(!seg)return;var b=seg.querySelector('b');if(!b)return;b.style.animation='none';void b.offsetWidth;b.style.animation='';}
function mmShow(n){
  var items=mmItems(),segs=mmSegs();if(!items.length)return;
  mmIdx=((n%items.length)+items.length)%items.length;
  items.forEach(function(it,i){it.classList.toggle('active',i===mmIdx);it.setAttribute('aria-hidden',i===mmIdx?'false':'true');});
  segs.forEach(function(sg,i){sg.classList.toggle('done',i<mmIdx);sg.classList.toggle('active',i===mmIdx);if(i===mmIdx)sg.setAttribute('aria-current','true');else sg.removeAttribute('aria-current');});
  if(!mmSpeaking&&mmAuto&&!reducedMM)mmRestartFill(segs[mmIdx]);
  else if(!mmSpeaking&&segs[mmIdx]){var b=segs[mmIdx].querySelector('b');if(b)b.style.animation='none';}
}
function mmGo(n){mmShow(n);if(mmSpeaking)mmSpeak();}
function mmCanVoice(){return mmSound&&mmGesture&&!mmMedia&&!mmTouch&&!document.hidden;}
function mmUpdateBtn(){
  var btn=mmRootR.querySelector('[data-mm-act="voice"]'),lbl=mmRootR.querySelector('#mmVoiceLabel');
  if(!btn||!lbl)return;
  lbl.textContent=!mmSound?'Son coupé':(mmSpeaking?'Arrêter le son':'Son auto');
  btn.setAttribute('aria-pressed',mmSound?'true':'false');
  btn.classList.toggle('mm-off',!mmSound);
}
function mmSpeak(){
  var items=mmItems();if(!items.length)return;
  if(!mmCanVoice()){mmSpeaking=false;mmUpdateBtn();if(mmAuto&&!reducedMM)mmRestartFill(mmSegs()[mmIdx]);return;}
  mmSpeaking=true;var d=mmDigestEl();if(d)d.classList.add('voicing');mmUpdateBtn();
  if(mmTimer){clearTimeout(mmTimer);mmTimer=null;}
  if(!mmHasSpeech){mmTimer=setTimeout(mmAdvance,4200);return;}
  var myToken=++mmToken;
  window.speechSynthesis.cancel();
  var u=new SpeechSynthesisUtterance(items[mmIdx].getAttribute('data-say'));
  u.lang='fr-FR';u.rate=1;
  u.onend=function(){if(myToken===mmToken&&mmSpeaking)mmAdvance();};
  u.onerror=function(){if(myToken===mmToken&&mmSpeaking)mmAdvance();};
  window.speechSynthesis.speak(u);
}
function mmAdvance(){if(!mmSpeaking||mmMedia||!mmSound)return;mmShow(mmIdx+1);mmSpeak();}
function mmStartVoice(){if(!mmSpeaking&&mmCanVoice())mmSpeak();}
function mmStopVoice(){
  mmSpeaking=false;mmToken++;
  if(mmTimer){clearTimeout(mmTimer);mmTimer=null;}
  var d=mmDigestEl();if(d)d.classList.remove('voicing');
  if(mmHasSpeech)window.speechSynthesis.cancel();
  mmUpdateBtn();
  if(mmAuto&&!reducedMM)mmRestartFill(mmSegs()[mmIdx]);
}
function mmSetMedia(p){
  mmMedia=!!p;
  var chip=mmRootR.querySelector('#mmPrioChip');if(chip)chip.classList.toggle('hidden',!p);
  if(p)mmStopVoice();
  mmUpdateBtn();
}
window.MM_AUDIO={setMediaPlaying:mmSetMedia,isSpeaking:function(){return mmSpeaking;}};
function mmPauseTouch(){if(mmSpeaking&&mmHasSpeech){try{window.speechSynthesis.pause();}catch(e){}}}
function mmResumeTouch(){
  if(mmSpeaking&&mmHasSpeech&&!mmMedia){try{window.speechSynthesis.resume();}catch(e){}}
  if(mmSound&&mmGesture&&!mmMedia&&!mmSpeaking)mmStartVoice();
}
mmRootR.addEventListener('click',function(e){
  if(!e.target.closest)return;
  var sp=e.target.closest('[data-mm-speed]');
  if(sp){
    mmRootR.querySelectorAll('[data-mm-speed]').forEach(function(x){x.setAttribute('aria-pressed','false');});
    sp.setAttribute('aria-pressed','true');mmPrefs.speed=sp.getAttribute('data-mm-speed');mmSavePrefs();
    mmRootR.querySelectorAll('.mm-seg b').forEach(function(f){f.style.animationDuration=mmPrefs.speed;});
    return;
  }
  var seg=e.target.closest('.mm-seg');
  if(seg){mmGo(mmSegs().indexOf(seg));return;}
  var act=e.target.closest('[data-mm-act]');
  if(act){
    var a=act.getAttribute('data-mm-act');
    if(a==='voice'){mmSound=!mmSound;if(!mmSound)mmStopVoice();else{mmGesture=true;mmStartVoice();}mmUpdateBtn();}
    else if(a==='pause'){mmAuto=!mmAuto;var pl=mmRootR.querySelector('#mmPauseLabel');if(pl)pl.textContent=mmAuto?'Pause':'Reprise auto';act.setAttribute('aria-pressed',mmAuto?'false':'true');if(mmAuto&&!reducedMM&&!mmSpeaking)mmRestartFill(mmSegs()[mmIdx]);}
    else if(a==='detail'){var det=mmRootR.querySelector('#mmDetail');if(det){det.hidden=!det.hidden;act.setAttribute('aria-expanded',det.hidden?'false':'true');}}
    return;
  }
  var rot=e.target.closest('#mmRot');
  if(rot){var r=rot.getBoundingClientRect();var x=(e.clientX-r.left)/r.width;if(x>0.62)mmGo(mmIdx+1);else if(x<0.38)mmGo(mmIdx-1);}
});
mmRootR.addEventListener('animationend',function(e){if(e.animationName==='mmsegfill'&&mmAuto&&!mmSpeaking&&!mmHold&&!reducedMM)mmShow(mmIdx+1);});
mmRootR.addEventListener('pointerdown',function(){mmHold=true;mmTouch=true;var d=mmDigestEl();if(d)d.classList.add('paused');mmPauseTouch();});
window.addEventListener('pointerup',function(){
  mmHold=false;var d=mmDigestEl();if(d&&!document.hidden)d.classList.remove('paused');
  if(mmTouch){mmTouch=false;setTimeout(mmResumeTouch,250);}
});
window.addEventListener('pointercancel',function(){mmHold=false;mmTouch=false;mmResumeTouch();});
window.addEventListener('pointerdown',function(){
  mmGesture=true;
  if(current&&current.sid){/* déjà en visionnage : la priorité reste au lecteur */}
  else if(mmSound&&!mmMedia&&!mmSpeaking&&!mmTouch)mmStartVoice();
});
window.addEventListener('keydown',function(){mmGesture=true;if(mmSound&&!mmMedia&&!mmSpeaking)mmStartVoice();});
window.addEventListener('scroll',function(){
  if(mmSpeaking)mmPauseTouch();
  if(mmScrollTimer)clearTimeout(mmScrollTimer);
  mmScrollTimer=setTimeout(mmResumeTouch,2000);
},{passive:true});
document.addEventListener('visibilitychange',function(){
  var d=mmDigestEl();if(d)d.classList.toggle('paused',document.hidden||mmHold);
  if(document.hidden)mmPauseTouch();else mmResumeTouch();
});
window.addEventListener('hashchange',function(){
  var h=location.hash||'';
  if(h.indexOf('#/voir')===0||h.indexOf('#/serie')===0)mmSetMedia(true);
  else if(h==='#/'||h==='')mmSetMedia(false);
});

function mmRenderResume(){
  var was=mmSpeaking;if(was)mmStopVoice();
  var lines=mmBuildLines();
  var segs=lines.map(function(l,i){return '<button type="button" class="mm-seg'+(i===0?' active':'')+'" aria-label="Information '+(i+1)+' sur '+lines.length+' : '+esc(l.label)+'"'+(i===0?' aria-current="true"':'')+'><i><b></b></i></button>';}).join('');
  var items=lines.map(function(l,i){return '<div class="mm-rot-item'+(i===0?' active':'')+'" data-say="'+esc(l.say)+'"'+(i===0?'':' aria-hidden="true"')+'><p>'+l.html+'</p></div>';}).join('');
  var speeds=['4s','6s','8s'].map(function(v){return '<button type="button" class="mm-spdbtn" data-mm-speed="'+v+'" aria-pressed="'+(mmPrefs.speed===v?'true':'false')+'">'+v.replace('s',' s')+'</button>';}).join('');
  mmRootR.innerHTML='<section class="mm-digest" id="mmDigest" aria-roledescription="carousel" aria-label="Résumé automatique de la page">'+
    '<div class="mm-dtop"><span class="mm-dkick">Résumé auto</span><div class="mm-segs" role="group" aria-label="Choisir une information">'+segs+'</div></div>'+
    '<div class="mm-rot" id="mmRot">'+items+'</div>'+
    '<div class="mm-dcontrols">'+
    '<button type="button" class="mm-dbtn mm-primary" data-mm-act="voice" aria-pressed="true" aria-label="Voix du résumé automatique : marche ou arrêt"><svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 10v4h4l5 4V6l-5 4z" fill="currentColor"/><path d="M16 9a4 4 0 0 1 0 6M18.5 6.5a8 8 0 0 1 0 11" fill="none" stroke="currentColor" stroke-width="2"/></svg><span id="mmVoiceLabel">Son auto</span></button>'+
    '<button type="button" class="mm-dbtn" data-mm-act="pause" aria-pressed="false"><span id="mmPauseLabel">'+(mmAuto?'Pause':'Reprise auto')+'</span></button>'+
    '<button type="button" class="mm-dbtn" data-mm-act="detail" aria-expanded="false" aria-controls="mmDetail">Détail</button>'+
    '</div>'+
    '<p class="mm-prio-chip'+(mmMedia?'':' hidden')+'" id="mmPrioChip">Un autre son a la priorité : le résumé se tait tout seul.</p>'+
    '<div class="mm-ddetail" id="mmDetail" hidden>'+mmBuildDetail()+'</div>'+
    '<div class="mm-speedrow" role="group" aria-label="Vitesse du résumé"><span>Vitesse :</span>'+speeds+'</div>'+
    '<p class="mm-dfoot">La voix démarre seule après votre premier toucher sur le site (règle du téléphone, hors de notre choix). Glissez ou maintenez le doigt ici : le son se met en pause pendant que vous manipulez, puis reprend. Dès qu’un épisode ou un autre son joue, le résumé se tait automatiquement — jamais deux sons en même temps.</p>'+
    '</section>';
  mmRootR.querySelectorAll('.mm-seg b').forEach(function(f){f.style.animationDuration=mmPrefs.speed;});
  mmIdx=0;mmShow(0);
  if(was)mmStartVoice();
  mmUpdateBtn();
}

/* Sélecteur */
function mmSelResumeCard(){
  var rt=mmResumeTarget();
  if(!rt){
    var nov=mmNovelty(),s0=nov?nov.s:SERIES[0];if(!s0)return'';
    var e0=nov?nov.ep:s0.episodes[s0.episodes.length-1];
    return '<article class="mm-selcard"><div class="mm-selhero"><img src="'+esc(mmThumbUrl(s0.id,e0.n))+'" alt="" onerror="this.remove()"><span class="mm-tag">Pour commencer</span><span class="mm-when">'+s0.episodes.length+' épisodes · '+esc(s0.statut)+'</span></div>'+
      '<div class="mm-selbody"><h2>'+esc(s0.titre)+'</h2><p class="mm-selmeta">Rien en reprise sur cet appareil pour le moment. Le plus récent : épisode '+e0.n+'.</p>'+
      '<a class="btn" href="#/voir/'+s0.id+'/'+e0.n+'">Regarder l’épisode '+e0.n+'</a><div class="btnrow"><a class="btn dark" href="#/serie/'+s0.id+'">Voir la fiche</a></div></div></article>';
  }
  var s=rt.s,ep=mmEpOf(s,rt.n),pct=ep&&ep.duree?Math.min(100,Math.round(rt.pos/ep.duree*100)):0;
  var an=mmAnnot[mmKey(s.id,rt.n)];
  return '<article class="mm-selcard"><div class="mm-selhero"><img src="'+esc(mmThumbUrl(s.id,rt.n))+'" alt="" onerror="this.remove()"><span class="mm-tag">À reprendre</span><span class="mm-when">Arrêtée à '+fmtDur(rt.pos)+'</span></div>'+
    '<div class="mm-selbody"><h2>'+esc(s.titre)+'</h2><p class="mm-selmeta">Épisode '+rt.n+(mmReste(ep,rt.pos)?' · '+esc(mmReste(ep,rt.pos)):'')+'</p>'+
    '<div class="mm-progress" role="img" aria-label="'+pct+' pour cent vu"><b style="width:'+pct+'%"></b></div>'+
    (an&&an.text?'<p class="mm-annotline">Annotation : « '+esc(an.text)+' »</p>':'')+
    '<a class="btn" href="#/voir/'+s.id+'/'+rt.n+'">Reprendre à '+fmtDur(rt.pos)+'</a>'+
    '<div class="btnrow"><button type="button" class="btn dark" data-mm-sact="restart" data-sid="'+s.id+'" data-n="'+rt.n+'">Recommencer</button>'+
    '<button type="button" class="btn dark" data-mm-sact="retirer" data-sid="'+s.id+'" data-n="'+rt.n+'">Retirer</button></div></div></article>';
}
function mmSelNoveltyCard(){
  var nov=mmNovelty();
  if(!nov)return '<article class="mm-selcard"><div class="mm-selbody" style="padding-top:16px"><h2>Nouveautés</h2><p class="mm-selmeta">Aucune nouveauté à signaler pour le moment.</p></div></article>';
  var s=nov.s,e=nov.ep;
  return '<article class="mm-selcard"><div class="mm-selhero"><img src="'+esc(mmThumbUrl(s.id,e.n))+'" alt="" onerror="this.remove()"><span class="mm-tag">Nouveauté</span><span class="mm-when">Épisode '+e.n+' prêt</span></div>'+
    '<div class="mm-selbody"><h2>'+esc(s.titre)+'</h2><p class="mm-selmeta">Épisode '+e.n+' · '+s.episodes.length+' épisodes · '+esc(s.statut)+(e.resume?' · résumé officiel disponible':'')+'</p>'+
    '<a class="btn" href="#/voir/'+s.id+'/'+e.n+'">Regarder</a>'+
    '<div class="btnrow"><button type="button" class="btn dark" data-mm-sact="snooze" data-sid="'+s.id+'" data-n="'+e.n+'">Plus tard</button>'+
    '<button type="button" class="btn dark" data-mm-sact="ban" data-sid="'+s.id+'">Ne plus proposer</button></div></div></article>';
}
function mmRenderSelecteur(){
  var head='<div class="mm-selhead"><h2>Sélecteur</h2><p>Là où vous en êtes, et ce qui vient de sortir.</p></div>'+
    '<div class="mm-ordrow" role="group" aria-label="Ordre d’affichage">'+
    '<button type="button" class="mm-dbtn" data-mm-sact="order-resume" aria-pressed="'+(mmPrefs.order==='resume'?'true':'false')+'">Reprise d’abord</button>'+
    '<button type="button" class="mm-dbtn" data-mm-sact="order-nouv" aria-pressed="'+(mmPrefs.order==='nouv'?'true':'false')+'">Nouveautés d’abord</button></div>';
  mmRootS.innerHTML=head+(mmPrefs.order==='resume'?mmSelResumeCard()+mmSelNoveltyCard():mmSelNoveltyCard()+mmSelResumeCard());
}
mmRootS.addEventListener('click',function(e){
  if(!e.target.closest)return;
  var b=e.target.closest('[data-mm-sact]');if(!b)return;
  var act=b.getAttribute('data-mm-sact'),sid=b.getAttribute('data-sid'),n=parseInt(b.getAttribute('data-n')||'0',10);
  if(act==='order-resume'){mmPrefs.order='resume';mmSavePrefs();mmRenderSelecteur();return;}
  if(act==='order-nouv'){mmPrefs.order='nouv';mmSavePrefs();mmRenderSelecteur();return;}
  if(act==='retirer'){
    if(progress[sid]&&progress[sid].n===n){delete progress[sid];storeSet('mm-progress',progress);}
    if(lastWatch&&lastWatch.sid===sid&&lastWatch.n===n){lastWatch=null;storeSet('mm-last',null);}
    renderHome();return;
  }
  if(act==='restart'){
    if(progress[sid]&&progress[sid].n===n){delete progress[sid];storeSet('mm-progress',progress);}
    var cible='#/voir/'+sid+'/'+n;
    if(location.hash===cible){location.hash='#/serie/'+sid;setTimeout(function(){location.hash=cible;},80);}
    else location.hash=cible;
    return;
  }
  if(act==='snooze'){mmPrefs.snoozed[mmKey(sid,n)]=Date.now();mmSavePrefs();renderHome();return;}
  if(act==='ban'){if(mmPrefs.banned.indexOf(sid)===-1)mmPrefs.banned.push(sid);mmSavePrefs();renderHome();return;}
});

/* Filtres */
function mmGroupDefs(){
  function counts(fn){var o={};SERIES.forEach(function(s){fn(s).forEach(function(v){o[v]=(o[v]||0)+1;});});return o;}
  var gc=counts(function(s){return s.genre||[];}),cc=counts(function(s){return[s.chaine];}),sc=counts(function(s){return[s.statut];}),dc=counts(function(s){return[s.dispo_classe||''];});
  function keys(o){return Object.keys(o).sort(function(a,b){return o[b]-o[a]||(a<b?-1:1);});}
  var dispoLbl={complet:'Complète',encours:'Complète pour le moment',incomplet:'Incomplète'};
  return [
    {key:'mmgenre',label:'Genres',opts:keys(gc).map(function(v){return{v:v,label:v,cnt:gc[v]};})},
    {key:'mmchaine',label:'Chaînes',opts:keys(cc).map(function(v){return{v:v,label:v,cnt:cc[v]};})},
    {key:'mmstatut',label:'Statut',opts:['En cours','Terminée'].filter(function(v){return sc[v];}).map(function(v){return{v:v,label:v,cnt:sc[v]};})},
    {key:'mmdispo',label:'Disponibilité',opts:['complet','encours','incomplet'].filter(function(v){return dc[v];}).map(function(v){return{v:v,label:dispoLbl[v]+' ('+dc[v]+')',cnt:null};})},
    {key:'mmresume',label:'Résumés FR',opts:[{v:'oui',label:'Avec résumé FR ('+SERIES.filter(function(s){return s.episodes.some(function(e){return e.resume;});}).length+')',cnt:null}]}
  ];
}
function mmRenderFiltresInit(){
  if(mmRootF.dataset.built)return;mmRootF.dataset.built='1';
  var groups=mmGroupDefs().map(function(g){
    var chips=g.opts.map(function(o){
      var on=(mmPrefs.filters.g[g.key]||[]).indexOf(o.v)>-1;
      var inner=o.cnt!=null?esc(o.label)+' <span class="mm-cnt">('+o.cnt+')</span>':esc(o.label);
      return '<button type="button" class="mm-chip" data-mm-chipg="'+g.key+'" data-mm-chipv="'+esc(o.v)+'" aria-pressed="'+(on?'true':'false')+'">'+inner+'</button>';
    }).join('');
    return '<div class="mm-fgroup"><h3>'+esc(g.label)+'</h3><div class="mm-chips">'+chips+'</div></div>';
  }).join('');
  mmRootF.innerHTML='<div class="mm-panel"><label for="mmSearchInput" style="font-weight:800;display:block;margin-bottom:8px">Rechercher une série</label>'+
    '<input class="mm-searchbox" id="mmSearchInput" type="search" placeholder="Ex : Kara, Ömür, anne…" autocomplete="off" value="'+esc(mmPrefs.filters.q||'')+'">'+
    groups+
    '<p class="note" id="mmResCount"></p>'+
    '<div class="mm-fbar"><button type="button" class="btn" data-mm-fact="voir" id="mmBtnVoir">Afficher les résultats</button><button type="button" class="btn dark" data-mm-fact="clear">Tout effacer</button></div>'+
    '<p class="note hidden" id="mmAucun" style="color:#e8a7ae;font-weight:700">Aucun résultat avec ces filtres — touchez « Tout effacer » pour revenir au catalogue complet.</p></div>';
}
function mmPasse(card,onlyGroup,onlyVal){
  var q=norm(mmPrefs.filters.q||'');
  if(q&&(card.dataset.mmtitre||'').indexOf(q)===-1)return false;
  var g=mmPrefs.filters.g;
  for(var key in g){
    if(!g[key].length)continue;
    var vals=(card.dataset[key]||'').split('|');
    if(key===onlyGroup){if(vals.indexOf(onlyVal)===-1)return false;continue;}
    var ok=false;vals.forEach(function(v){if(g[key].indexOf(v)>-1)ok=true;});
    if(!ok)return false;
  }
  return true;
}
function mmApplyFilters(){
  var cards=Array.prototype.slice.call(document.querySelectorAll('.card[data-mmsid]'));
  var n=0;
  cards.forEach(function(c){var ok=mmPasse(c,null,null);c.classList.toggle('hidden',!ok);if(ok)n++;});
  var rc=mmRootF.querySelector('#mmResCount');if(rc)rc.textContent=n+' série'+(n>1?'s':'')+' affichée'+(n>1?'s':'')+' (accueil)';
  var bv=mmRootF.querySelector('#mmBtnVoir');if(bv)bv.textContent='Afficher les '+n+' résultat'+(n>1?'s':'');
  var au=mmRootF.querySelector('#mmAucun');if(au)au.classList.toggle('hidden',n!==0);
  mmRootF.querySelectorAll('.mm-chip').forEach(function(ch){
    var g=ch.getAttribute('data-mm-chipg'),v=ch.getAttribute('data-mm-chipv'),cnt=0;
    cards.forEach(function(c){if(mmPasse(c,g,v))cnt++;});
    var span=ch.querySelector('.mm-cnt');
    if(span)span.textContent='('+cnt+')';
  });
}
mmRootF.addEventListener('input',function(e){
  if(e.target&&e.target.id==='mmSearchInput'){mmPrefs.filters.q=e.target.value;mmSavePrefs();mmApplyFilters();}
});
mmRootF.addEventListener('click',function(e){
  if(!e.target.closest)return;
  var chip=e.target.closest('[data-mm-chipg]');
  if(chip){
    var g=chip.getAttribute('data-mm-chipg'),v=chip.getAttribute('data-mm-chipv');
    var arr=mmPrefs.filters.g[g]||[];var ix=arr.indexOf(v);
    if(ix>-1)arr.splice(ix,1);else arr.push(v);
    mmPrefs.filters.g[g]=arr;mmSavePrefs();
    chip.setAttribute('aria-pressed',ix>-1?'false':'true');
    mmApplyFilters();return;
  }
  var b=e.target.closest('[data-mm-fact]');if(!b)return;
  if(b.getAttribute('data-mm-fact')==='clear'){
    mmPrefs.filters={g:{},q:''};mmSavePrefs();
    var inp=mmRootF.querySelector('#mmSearchInput');if(inp)inp.value='';
    mmRootF.querySelectorAll('.mm-chip').forEach(function(c){c.setAttribute('aria-pressed','false');});
    mmApplyFilters();
  }else{
    var hs=document.getElementById('homeSections');if(hs)hs.scrollIntoView({behavior:reducedMM?'auto':'smooth',block:'start'});
  }
});

/* Annotation dans le lecteur (branchée sur la mémoire du site) */
function mmInjectAnnot(s,ep){
  var host=document.getElementById('view-watch');if(!host)return;
  var old=document.getElementById('mmAnnotRow');if(old)old.remove();
  var row=document.createElement('div');row.id='mmAnnotRow';row.className='mm-panel mm-annotrow';
  var ex=mmAnnot[mmKey(s.id,ep.n)];
  row.innerHTML='<p style="margin:0 0 4px;font-weight:800">Annotation <span id="mmAnnotShow" style="font-weight:400">'+(ex&&ex.text?'« '+esc(ex.text)+' »':'aucune pour le moment')+'</span></p>'+
    '<div class="mm-annot-flex"><input id="mmAnnotInput" type="text" placeholder="Écrire une annotation (ex : la lettre dans le tiroir)" aria-label="Texte de l’annotation" autocomplete="off">'+
    '<button type="button" class="btn dark" id="mmAnnotBtn">Noter à cet instant</button></div>'+
    '<p class="note" id="mmAnnotMsg" style="margin:8px 0 0"></p>';
  var pw=document.getElementById('playerWrap');
  if(pw&&pw.parentNode)pw.parentNode.insertBefore(row,pw.nextSibling);else host.appendChild(row);
  var btn=row.querySelector('#mmAnnotBtn'),inp=row.querySelector('#mmAnnotInput');
  btn.addEventListener('click',function(){
    var txt=(inp.value||'').trim();
    if(!txt){inp.focus();inp.placeholder='Écrivez quelques mots avant de noter…';return;}
    var t=0;
    try{if(typeof ytPlayer!=='undefined'&&ytPlayer&&ytPlayer.getCurrentTime)t=Math.floor(ytPlayer.getCurrentTime());}catch(e){}
    if(!t&&progress[s.id]&&progress[s.id].n===ep.n)t=progress[s.id].t||0;
    mmAnnot[mmKey(s.id,ep.n)]={text:txt,t:t};storeSet('mm-beta-annot',mmAnnot);
    if(t>5){progress[s.id]={n:ep.n,t:t,ts:Date.now()};storeSet('mm-progress',progress);}
    row.querySelector('#mmAnnotShow').textContent='« '+txt+' »';
    var msg=row.querySelector('#mmAnnotMsg');
    if(msg)msg.textContent='Annotation enregistrée'+(t?' à '+fmtDur(t):'')+' — elle apparaîtra dans le Sélecteur et le résumé.';
    inp.value='';
  });
}

function mmRenderAll(){
  mmRenderResume();
  mmRenderSelecteur();
  mmRenderFiltresInit();
  mmApplyFilters();
}
if(typeof renderHome==='function'){
  var mmOrigHome=renderHome;
  renderHome=function(){mmOrigHome();try{mmRenderAll();}catch(e){}};
}
if(typeof onPlayerStateChange==='function'){
  var mmOrigState=onPlayerStateChange;
  onPlayerStateChange=function(ev){
    try{var YT=window.YT;mmSetMedia(!!(YT&&ev&&ev.data===YT.PlayerState.PLAYING));}catch(e){}
    return mmOrigState(ev);
  };
}
if(typeof renderWatch==='function'){
  var mmOrigWatch=renderWatch;
  renderWatch=function(s,ep){mmOrigWatch(s,ep);try{mmInjectAnnot(s,ep);}catch(e){}};
}
try{mmRenderAll();}catch(e){}
}catch(e){/* beta fusionnée : ne jamais casser le site si un module échoue */}
})();



/* ===== Beta validée (26/12/2026) : barre du bas figée + recommandations locales.
   Additif : réutilise SERIES/byId/watched/progress/lastWatch/storeGet. ===== */
(function(){
"use strict";
try{
var mm2Root=document.getElementById('mmRecosRoot');
var mm2Nav=document.getElementById('mmBottomNav');
var mm2Reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
function mm2Started(s){return !!((watched[s.id]&&watched[s.id].length)||(progress[s.id]&&progress[s.id].t>15));}
function mm2FirstEp(s){
  try{if(typeof firstEmbed==='function'){var e=firstEmbed(s);if(e&&e.id)return e;}}catch(err){}
  for(var i=0;i<s.episodes.length;i++)if(s.episodes[i].id)return s.episodes[i];
  return s.episodes[0]||null;
}
function mm2ResumeTarget(){
  if(lastWatch&&byId[lastWatch.sid]){
    var s=byId[lastWatch.sid],p=progress[s.id];
    if(p&&p.n===lastWatch.n&&p.t>15)return{s:s,n:p.n};
    var w=watched[s.id]||[];
    for(var i=0;i<s.episodes.length;i++){var e=s.episodes[i];var inProg=p&&p.n===e.n&&p.t>15;if(w.indexOf(e.n)===-1&&!inProg)return{s:s,n:e.n};}
  }
  return null;
}
function mm2RenderRecos(){
  if(!mm2Root)return;
  var started=SERIES.filter(mm2Started);
  if(!started.length){mm2Root.innerHTML='';return;}
  var prefs=storeGet('mm-beta-prefs',{})||{};
  var banned=prefs.banned||[];
  var genres={};
  started.forEach(function(s){(s.genre||[]).forEach(function(g){genres[g]=1;});});
  var cands=SERIES.filter(function(s){return !mm2Started(s)&&banned.indexOf(s.id)===-1;}).map(function(s){
    var score=0;
    (s.genre||[]).forEach(function(g){if(genres[g])score+=2;});
    started.forEach(function(st){if(st.chaine&&st.chaine===s.chaine)score+=0;});
    var majTs=s.maj?new Date(s.maj+'T12:00:00').getTime():0;
    return{s:s,score:score,majTs:majTs,complet:s.dispo_classe==='complet'?1:0};
  }).filter(function(c){return c.score>0;}).sort(function(a,b){return b.score-a.score||b.complet-a.complet||b.majTs-a.majTs;}).slice(0,3);
  if(!cands.length){mm2Root.innerHTML='';return;}
  var rows=cands.map(function(c){
    var s=c.s,e=mm2FirstEp(s);
    var thumb=e&&e.id?('https://i.ytimg.com/vi/'+e.id+'/maxresdefault.jpg'):'';
    var meta=[(s.genre||[]).join(', '),s.chaine,s.episodes.length+' épisodes'].filter(Boolean).join(' · ');
    return '<a class="mm-reco" href="#/serie/'+s.id+'">'+(thumb?'<img src="'+esc(thumb)+'" alt="" loading="lazy" onerror="this.remove()">':'')+'<span><h3>'+esc(s.titre)+'</h3><p>'+esc(meta)+'</p></span></a>';
  }).join('');
  mm2Root.innerHTML='<section class="mm-recos" aria-label="Recommandations locales"><h2>Parce que vous avez vu…</h2><p class="mm-recos-sub">Choisi sur cet appareil, selon vos genres regardés — aucun envoi, aucun compte.</p>'+rows+'</section>';
}
function mm2SetActive(key){
  if(!mm2Nav)return;
  mm2Nav.querySelectorAll('a[data-mm2-nav]').forEach(function(a){
    var on=a.getAttribute('data-mm2-nav')===key;
    a.classList.toggle('mm-nav-on',on);
    if(on)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');
  });
}
function mm2Scroll(el){if(el)el.scrollIntoView({behavior:mm2Reduced?'auto':'smooth',block:'start'});}
function mm2GoHomeThen(cb){
  var h=location.hash||'';
  if(h==='#/'||h===''){cb();}
  else{location.hash='#/';setTimeout(cb,140);}
}
document.addEventListener('click',function(e){
  if(!e.target.closest||!mm2Nav)return;
  var a=e.target.closest('a[data-mm2-nav]');if(!a||!mm2Nav.contains(a))return;
  var key=a.getAttribute('data-mm2-nav');
  e.preventDefault();
  mm2SetActive(key);
  if(key==='home'){
    mm2GoHomeThen(function(){window.scrollTo({top:0,behavior:mm2Reduced?'auto':'smooth'});});
  }else if(key==='series'){
    mm2GoHomeThen(function(){mm2Scroll(document.getElementById('mmFiltresRoot')||document.getElementById('homeSections'));});
  }else if(key==='reprendre'){
    var rt=mm2ResumeTarget();
    if(rt){location.hash='#/voir/'+rt.s.id+'/'+rt.n;}
    else{mm2GoHomeThen(function(){mm2Scroll(document.getElementById('mmSelecteurRoot')||document.getElementById('mmResumeRoot'));});}
  }else if(key==='memoire'){
    mm2GoHomeThen(function(){
      mm2Scroll(document.getElementById('mmResumeRoot'));
      var det=document.getElementById('mmDetail');
      var btn=document.querySelector('[data-mm-act="detail"]');
      if(det&&det.hidden&&btn)btn.click();
    });
  }
});
window.addEventListener('hashchange',function(){
  var h=location.hash||'';
  if(h.indexOf('#/voir')===0||h.indexOf('#/serie')===0)mm2SetActive('');
  else mm2Nav&&mm2Nav.querySelectorAll('a[data-mm2-nav]').forEach(function(a){a.classList.remove('mm-nav-on');a.removeAttribute('aria-current');});
});
if(typeof renderHome==='function'){
  var mm2PrevHome=renderHome;
  renderHome=function(){mm2PrevHome();try{mm2RenderRecos();}catch(e){}};
}
try{mm2RenderRecos();}catch(e){}
}catch(e){/* beta v2 : ne jamais casser le site si un module échoue */}
})();

</script>
</body>
</html>
"""

def dispo_info(s):
    """État affiché sur la fiche d'en-tête : diffusion (terminée / en cours de réalisation)
    + disponibilité dans le lecteur (complète / incomplète avec les épisodes concernés)."""
    by = {e['n']: e for e in s['episodes']}
    en_cours = s.get('statut') == 'En cours'
    diffusion = 'En cours de réalisation' if en_cours else 'Terminée'
    if not by:
        return f"{diffusion} · Incomplète (aucun épisode)", 'incomplet'
    absents = [n for n in range(1, max(by) + 1) if n not in by]
    externes = sorted(n for n, e in by.items() if e['mode'] != 'embed')
    if absents or externes:
        det = []
        if externes:
            det.append(f"épisode(s) {', '.join(map(str, externes))} sur YouTube")
        if absents:
            det.append(f"épisode(s) {', '.join(map(str, absents))} absent(s)")
        return f"{diffusion} · Incomplète ({'; '.join(det)})", 'incomplet'
    if en_cours:
        return f"{diffusion} · Complète pour le moment", 'encours'
    return f"{diffusion} · Complète", 'complet'

# Résumés rédigés en français (donnees/resumes.json) : prioritaires sur les synopsis par défaut
try:
    _resumes = json.load(open(os.path.join(BASE, 'resumes.json'), encoding='utf-8'))
    for _s in SERIES:
        if _s['id'] in _resumes:
            _s['synopsis'] = _resumes[_s['id']]
except Exception:
    pass

# Dates de dernière mise à jour (écrites par auto_update.py quand un épisode est ajouté)
try:
    _maj_map = json.load(open(os.path.join(BASE, 'maj.json'), encoding='utf-8'))
    for _s in SERIES:
        if _s['id'] in _maj_map:
            _s['maj'] = _maj_map[_s['id']]
except Exception:
    pass

# Résumés par épisode (donnees/resumes-episodes.json, traduits en français)
try:
    _ep_res = json.load(open(os.path.join(BASE, 'resumes-episodes.json'), encoding='utf-8'))
    _ep_src = {'karakuyu': 'Kanal D', 'susuz-yaz': 'Kanal D', 'fatmagul': 'Kanal D',
               'askimemnu': 'Kanal D', 'vatanim-sensin': 'Kanal D', 'siyah-beyaz-ask': 'Kanal D',
               'omur-usta': 'NOW', 'gunesin-dogdugu-yer': 'ATV', 'icerde': 'Show TV',
               'alti-ustu-istanbul': 'ATV', 'guller-ve-gunahlar': 'Kanal D', 'sevdan-bir-ates': 'Show TV'}
    for _s in SERIES:
        _m = _ep_res.get(_s['id'], {})
        for _e in _s['episodes']:
            _t = _m.get(str(_e['n'])) or _m.get(_e['n'])
            if _t:
                _e['resume'] = _t
                if _s['id'] in _ep_src:
                    _e['resume_src'] = _ep_src[_s['id']]
except Exception:
    pass

# Langues des épisodes (donnees/langues-episodes.json, produit par probe_langues.py)
try:
    _langues = json.load(open(os.path.join(BASE, 'langues-episodes.json'), encoding='utf-8'))
    _stem = {'askimemnu': 'askmemnu', 'erkenci-kus': 'erkenci'}
    for _s in SERIES:
        _m = _langues.get(_s['id']) or _langues.get(_stem.get(_s['id'], ''))
        if _m:
            for _e in _s['episodes']:
                _info = _m.get(str(_e['n']))
                if _info and (_info.get('fr') or _info.get('sq')):
                    _e['lang'] = {'fr': bool(_info.get('fr')), 'fr_kind': _info.get('fr_kind', ''), 'fr_label': _info.get('fr_label', ''), 'fr_note': _info.get('fr_note', ''),
                                  'sq': bool(_info.get('sq')), 'sq_kind': _info.get('sq_kind', ''), 'sq_label': _info.get('sq_label', ''), 'sq_note': _info.get('sq_note', '')}
except Exception:
    pass

# Sous-titres FR légers extraits (site/sous-titres/<série>-<n>.json) : activés seulement si le fichier existe
try:
    _sub_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'site', 'sous-titres')
    if os.path.isdir(_sub_dir):
        for _s in SERIES:
            for _e in _s['episodes']:
                _lg = _e.get('lang') or {}
                if _lg.get('fr') and _lg.get('fr_kind') != 'audio-fr':
                    _rel = f"{_s['id']}-{_e['n']}.json"
                    if os.path.exists(os.path.join(_sub_dir, _rel)):
                        _e['subfr'] = 'sous-titres/' + _rel
except Exception:
    pass

for _s in SERIES:
    _s['dispo_label'], _s['dispo_classe'] = dispo_info(_s)

def upcoming_series():
    """Séries annoncées/à venir (donnees/veille.json) pas encore diffusées ni sur le site :
    affichées dans la catégorie « Prochainement » de l'accueil."""
    try:
        veille = json.load(open(os.path.join(BASE, 'veille.json'), encoding='utf-8'))
    except Exception:
        return []
    try:
        auto = json.load(open(os.path.join(BASE, 'auto-series.json'), encoding='utf-8'))
    except Exception:
        auto = []
    auto_ids = {str(a.get('tvmaze_id')) for a in auto}
    known = {s['titre'].strip().lower() for s in SERIES}
    genre_fr = {'Drama': 'Drame', 'Romance': 'Romance', 'Comedy': 'Comédie', 'Thriller': 'Thriller',
                'Crime': 'Policier', 'Action': 'Action', 'Horror': 'Horreur', 'Fantasy': 'Fantaisie',
                'Science-Fiction': 'Science-fiction', 'Mystery': 'Mystère', 'Adventure': 'Aventure',
                'Family': 'Familial', 'History': 'Historique', 'War': 'Guerre'}
    hues = [('#7f1d1d', '#b45309'), ('#881337', '#be185d'), ('#1e3a5f', '#0369a1'),
            ('#065f46', '#059669'), ('#4c1d95', '#9d174d'), ('#111827', '#374151'),
            ('#7c2d12', '#c2410c'), ('#164e63', '#0e7490')]
    today = date.today()
    out = []
    for sid, v in (veille or {}).items():
        if str(sid) in auto_ids or str(v.get('tvmaze_id')) in auto_ids:
            continue
        titre = (v.get('titre') or '').strip()
        if not titre or titre.lower() in known:
            continue
        prem = v.get('premiere') or ''
        if prem:
            try:
                pdate = date.fromisoformat(prem)
            except Exception:
                continue
            if pdate < today - timedelta(days=2) or pdate > today + timedelta(days=120):
                continue
            if v.get('statut') == 'Ended' and pdate < today:
                continue
        genres = [genre_fr.get(g, g) for g in (v.get('genres') or [])][:3] or ['Drame']
        hue = hues[len(out) % len(hues)]
        out.append({'titre': titre, 'chaine': v.get('chaine') or 'Chaîne turque',
                    'premiere': prem, 'genres': genres, 'hue': [hue[0], hue[1]]})
    out.sort(key=lambda u: u['premiere'] or '9999-12-31')
    return out

INTRO_FEMME = 'data:image/webp;base64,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'
INTRO_HOMME = 'data:image/webp;base64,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'

# ===== Voix neuronale de l'intro (Gerard, fr-BE) : audio genere par le robot =====
VOIX_INTRO = 'fr-BE-GerardNeural'
_PITCH_INTRO = '-3Hz'

# === PARAMETRES DU SITE : source unique issue des consignes (MEMOIRE-ARENA/02-CONSIGNES.md) ===
# Modifier un réglage ici modifie le site entier (intro, voix, boutons, écran). Ne jamais retoucher les valeurs ailleurs.
PARAMETRES_SITE = {
    'intro_ordre': ['accueil', 'nouveaute', 'aussiNouveau', 'reprise', 'idee', 'bientot', 'message'],
    'intro_fenetre_jours': 14,
    'intro_max_autres': 3,
    'intro_max_bientot': 2,
    'intro_eviter_deja_annonces': True,
    'intro_retour_rapide_heures': 3,
    'intro_resume_phrases': 3,
    'intro_resume_max_caracteres': 380,
    'intro_duree_message_ms': 3800,
    'intro_tap_termine': False,
    'intro_boutons_action': True,
    'ecran_toujours_allume': True,
    'voix_rates': {'accueil': '-2%', 'nouveaute': '+2%', 'aussi': '+2%', 'idee': '+2%', 'bientot': '+0%', 'fragments': '+2%'},
}
_FF_INTRO = 'non cherche'

def _trouver_ffmpeg():
    global _FF_INTRO
    if _FF_INTRO != 'non cherche':
        return _FF_INTRO
    exe = shutil.which('ffmpeg')
    if not exe:
        try:
            import imageio_ffmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            exe = None
    if not exe:
        for motif in ('/usr/local/lib/python*/site-packages/imageio_ffmpeg/binaries/ffmpeg-*',
                      os.path.expanduser('~/.local/lib/python*/site-packages/imageio_ffmpeg/binaries/ffmpeg-*')):
            trouves = sorted(glob.glob(motif))
            if trouves:
                exe = trouves[0]
                break
    _FF_INTRO = exe
    return exe

def _duree_mp3(chemin, texte):
    ff = _trouver_ffmpeg()
    if ff:
        try:
            r = subprocess.run([ff, '-i', chemin], capture_output=True, text=True, timeout=30)
            m = re.search(r'Duration: (\d+):(\d+):([\d.]+)', r.stderr or '')
            if m:
                return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
        except Exception:
            pass
    return max(1.0, len(texte) / 13.0)

def _masterise_voix(brut, dest):
    ff = _trouver_ffmpeg()
    if ff:
        try:
            subprocess.run([ff, '-y', '-v', 'error', '-i', brut,
                            '-af', 'silenceremove=start_periods=1:start_silence=0.1:start_threshold=0.02,areverse,silenceremove=start_periods=1:start_silence=0.1:start_threshold=0.02,areverse,highpass=f=70,acompressor=threshold=-18dB:ratio=3:attack=5:release=120,loudnorm=I=-16:TP=-1.5:LRA=11',
                            '-ar', '44100', '-ac', '1', '-c:a', 'libmp3lame', '-b:a', '96k', dest],
                           check=True, timeout=60)
            return
        except Exception:
            pass
    shutil.copyfile(brut, dest)

def _age_jours_intro(iso):
    try:
        d = datetime.strptime((iso or '')[:10], '%Y-%m-%d').date()
    except Exception:
        return None
    return (date.today() - d).days

def _date_fr_intro(iso):
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', iso or '')
    if not m:
        return iso or ''
    mois = ['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre']
    return 'le ' + ('1er' if m.group(3) == '01' else str(int(m.group(3)))) + ' ' + mois[int(m.group(2)) - 1]

def _premieres_phrases_fr(texte, maxi=280, n_phrases=2):
    parties = [p.strip() for p in re.split(r'(?<=[.!?])\s+', texte or '') if p.strip()]
    revelation = re.compile(r'apprend|découvre|révèle|comprend|réalise|en réalité|effarement|stupéfaction|tombe sur', re.I)
    pris = []
    for i, ph in enumerate(parties):
        if len(pris) >= n_phrases:
            break
        if i > 0 and revelation.search(ph):
            continue
        pris.append(ph)
    out = ' '.join(pris)
    if len(out) > maxi:
        out = out[:maxi]
        cut = out.rfind(' ')
        if cut > 80:
            out = out[:cut]
        out = re.sub(r'[,;:]+$', '', out) + '.'
    return out

def _textes_voix_intro(message_perso, intro_jour):
    textes = {}
    def ajoute(texte, rate='-6%'):
        if texte:
            textes[texte] = rate
    ajoute("Salam aleykoum. Je suis content de te revoir.", PARAMETRES_SITE['voix_rates']['accueil'])
    en_cours = [s for s in SERIES if s.get('statut') == 'En cours' and s.get('episodes')]
    en_cours = sorted(en_cours, key=lambda s: ((s.get('maj') or ''), (s.get('added') or '')), reverse=True)
    def frais(s):
        a = _age_jours_intro(s.get('maj') or s.get('added'))
        return a is None or (-2 <= a <= 14)
    def texte_nouveaute(s, est_nouveau=True):
        ep = s['episodes'][-1]
        res = _premieres_phrases_fr(ep.get('resume') or '', PARAMETRES_SITE['intro_resume_max_caracteres'], PARAMETRES_SITE['intro_resume_phrases'])
        phrases = [p.strip() for p in re.findall(r'[^.!?]+[.!?]+', res) if p.strip()]
        annonce = f"Le nouvel épisode de {s['titre']}, l'épisode {ep['n']}, est sorti." if est_nouveau else f"Le dernier épisode de {s['titre']}, l'épisode {ep['n']}, est disponible."
        return ' '.join([annonce] + phrases + ["Je ne te dis pas la suite : à toi de la découvrir."])
    for s in en_cours:
        ajoute(texte_nouveaute(s, True), PARAMETRES_SITE['voix_rates']['nouveaute'])
        ajoute(texte_nouveaute(s, False), PARAMETRES_SITE['voix_rates']['nouveaute'])
    for principal in en_cours:
        autres = [s for s in en_cours if s['id'] != principal['id'] and frais(s)][:3]
        if autres:
            ajoute("Aussi tout frais : " + ' ; '.join(f"{s['titre']}, épisode {s['episodes'][-1]['n']}" for s in autres) + ".", PARAMETRES_SITE['voix_rates']['aussi'])
    for s in en_cours:
        ajoute(f"Une idée pour changer d'ambiance : « {s['titre']} » ({', '.join(s.get('genre') or [])}).", PARAMETRES_SITE['voix_rates']['idee'])
    items = []
    for up in upcoming_series():
        a = _age_jours_intro(up.get('premiere') or '')
        if a is None or (-120 <= a <= 2):
            items.append(up)
    items = items[:2]
    if items:
        ajoute("Bientôt sur Ma Minette : " + ' ; '.join(f"{u['titre']} ({_date_fr_intro(u.get('premiere') or '')}, {u.get('chaine') or ''})" for u in items) + ".", PARAMETRES_SITE['voix_rates']['bientot'])
    perso = (message_perso or '').strip()
    if not perso and intro_jour:
        for pp in intro_jour.get('plans') or []:
            if pp.get('type') == 'message' and pp.get('texte'):
                perso = pp['texte']
                break
    if not perso:
        perso = "Ton canapé et ton pop-corn t'attendent. Belle soirée, Ma Minette."
    # Message de fin : affiche a l'ecran seulement (muet), jamais parle.
    fragments = {
        'rep_arretee': "Tu t'étais arrêtée à",
        'aujourdhui': "Aujourd'hui,",
        'tattend': "t'attend.",
        'et_nouvel_ep': "Et le nouvel épisode est sorti.",
        'a_toi_decouvrir': "À toi de le découvrir.",
        'tu_as_commence': "Tu as commencé",
        'il_te_reste': "il te reste",
    }
    for s in SERIES:
        fragments['titre_' + s['id']] = s['titre']
    for s in en_cours:
        _res = _premieres_phrases_fr(s['episodes'][-1].get('resume') or '', PARAMETRES_SITE['intro_resume_max_caracteres'], PARAMETRES_SITE['intro_resume_phrases'])
        if _res:
            fragments['res_' + s['id']] = _res + " Je ne te dis pas la suite : à toi de la découvrir."
        for _ep in s['episodes']:
            _vu = _premieres_phrases_fr(_ep.get('resume') or '', 220, 2)
            if _vu:
                fragments['vu_' + s['id'] + '_' + str(_ep['n'])] = _vu
    nmax = 0
    for s in SERIES:
        for e in s.get('episodes') or []:
            try:
                nmax = max(nmax, int(e.get('n') or 0))
            except Exception:
                pass
    for n in range(1, nmax + 1):
        fragments[f'ep_{n}'] = f"épisode {n}."
    for m in range(5, 121, 5):
        fragments[f'min_{m}'] = f"à la {m}e minute."
    for m in range(1, 31):
        fragments[f'manque_{m}'] = f"Tu as manqué {m} épisode" + ("s." if m > 1 else ".")
    return textes, fragments

async def _syntheses_voix(manquant):
    import asyncio
    import edge_tts
    sem = asyncio.Semaphore(6)
    async def une(item):
        async with sem:
            try:
                comm = edge_tts.Communicate(item['texte'], VOIX_INTRO, rate=item['rate'], pitch=_PITCH_INTRO)
                await comm.save(item['brut'])
                item['ok'] = True
            except Exception as e:
                item['ok'] = False
                print(f"  voix intro: echec {item['cle']}: {e}")
    await asyncio.gather(*[une(it) for it in manquant])

def _nettoie_audio_intro(dossier, manifeste):
    references = set()
    for cat in ('texts', 'fragments'):
        for entree in (manifeste.get(cat) or {}).values():
            if entree and entree.get('src'):
                references.add(entree['src'])
    supprimes = 0
    try:
        for nom in os.listdir(dossier):
            if nom.endswith('.mp3') and ('audio-intro/' + nom) not in references:
                try:
                    os.remove(os.path.join(dossier, nom)); supprimes += 1
                except Exception:
                    pass
    except Exception:
        pass
    return supprimes

def genere_audio_intro(message_perso='', intro_jour=None):
    racine = os.path.dirname(os.path.abspath(__file__))
    dossier = os.path.join(racine, 'site', 'audio-intro')
    manifeste_path = os.path.join(dossier, 'manifest.json')
    manifeste = {'voix': VOIX_INTRO, 'texts': {}, 'fragments': {}}
    try:
        if os.path.exists(manifeste_path):
            ancien = json.load(open(manifeste_path, encoding='utf-8'))
            if isinstance(ancien, dict):
                manifeste['texts'] = ancien.get('texts') or {}
                manifeste['fragments'] = ancien.get('fragments') or {}
    except Exception:
        pass
    try:
        textes, fragments = _textes_voix_intro(message_perso, intro_jour)
    except Exception as e:
        print(f"  voix intro: textes indisponibles ({e})")
        return manifeste
    manquant = []
    def prepare(categorie, cle, texte, rate):
        entree = manifeste[categorie].get(cle)
        if entree and entree.get('src') and entree.get('rate') == rate and os.path.exists(os.path.join(racine, 'site', entree['src'])):
            return
        nom = hashlib.sha256(f"{VOIX_INTRO}|{rate}|{_PITCH_INTRO}|{texte}".encode('utf-8')).hexdigest()[:20] + '.mp3'
        dest = os.path.join(dossier, nom)
        manquant.append({'cat': categorie, 'cle': cle, 'texte': texte, 'rate': rate,
                         'dest': dest, 'src': 'audio-intro/' + nom, 'brut': dest + '.brut.mp3'})
    for texte_, rate_ in textes.items():
        prepare('texts', texte_, texte_, rate_)
    for cle_, texte_ in fragments.items():
        prepare('fragments', cle_, texte_, PARAMETRES_SITE['voix_rates']['fragments'])
    if manquant:
        try:
            try:
                import edge_tts  # noqa: F401
            except Exception:
                subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'edge-tts==7.4.2'], timeout=300)
                import importlib; importlib.invalidate_caches()
                import edge_tts  # noqa: F401
            import asyncio
            os.makedirs(dossier, exist_ok=True)
            asyncio.run(_syntheses_voix(manquant))
        except Exception as e:
            print(f"  voix intro: generation impossible ({e}) — repli voix de l'appareil")
            return manifeste
        for item in manquant:
            if item.get('ok') and os.path.exists(item['brut']):
                _masterise_voix(item['brut'], item['dest'])
                try:
                    os.remove(item['brut'])
                except Exception:
                    pass
                manifeste[item['cat']][item['cle']] = {'src': item['src'], 'rate': item['rate'],
                                                        'dur': round(_duree_mp3(item['dest'], item['texte']), 2)}
    manifeste['texts'] = {k: v for k, v in manifeste['texts'].items() if k in textes}
    manifeste['fragments'] = {k: v for k, v in manifeste['fragments'].items() if k in fragments}
    nb_nettoyes = _nettoie_audio_intro(dossier, manifeste)
    try:
        os.makedirs(dossier, exist_ok=True)
        with open(manifeste_path, 'w', encoding='utf-8') as f:
            json.dump(manifeste, f, ensure_ascii=False, indent=1)
    except Exception:
        pass
    try:
        if manifeste['texts'] or manifeste['fragments']:
            dest_public = os.path.join(racine, 'public', 'audio-intro')
            if os.path.isdir(dest_public):
                shutil.rmtree(dest_public)
            shutil.copytree(dossier, dest_public)
    except Exception:
        pass
    print(f"  voix intro: {len(manifeste['texts'])} phrases + {len(manifeste['fragments'])} fragments audio (nouveaux: {len(manquant)}, nettoyes: {nb_nettoyes})")
    return manifeste


def main():
    data = json.dumps(SERIES, ensure_ascii=False).replace('</', '<\\/')
    html = TEMPLATE.replace('__SERIES_DATA__', data)
    html = html.replace('__UPCOMING_DATA__', json.dumps(upcoming_series(), ensure_ascii=False).replace('</', '<\\/'))
    try:
        _intro_jour = json.loads(open(os.path.join('donnees', 'intro-jour.json'), encoding='utf-8').read())
    except Exception:
        _intro_jour = None
    html = html.replace('__INTRO_JOUR_DATA__', json.dumps(_intro_jour, ensure_ascii=False).replace('</', '<\\/'))
    try:
        _message_perso = open(os.path.join('donnees', 'message-perso.txt'), encoding='utf-8').read().strip()
    except Exception:
        _message_perso = ''
    html = html.replace('__MESSAGE_PERSO_DATA__', json.dumps(_message_perso, ensure_ascii=False).replace('</', '<\\/'))
    _intro_audio = genere_audio_intro(_message_perso, _intro_jour)
    _pp = PARAMETRES_SITE
    html = html.replace('__PARAM_INTRO_ORDRE__', json.dumps(_pp['intro_ordre'], ensure_ascii=False))
    html = html.replace('__PARAM_INTRO_FENETRE__', json.dumps(_pp['intro_fenetre_jours']))
    html = html.replace('__PARAM_INTRO_MAX_AUTRES__', json.dumps(_pp['intro_max_autres']))
    html = html.replace('__PARAM_INTRO_MAX_BIENTOT__', json.dumps(_pp['intro_max_bientot']))
    html = html.replace('__PARAM_INTRO_EVITER__', json.dumps(_pp['intro_eviter_deja_annonces']))
    html = html.replace('__PARAM_INTRO_RETOUR_RAPIDE__', json.dumps(_pp['intro_retour_rapide_heures']))
    html = html.replace('__PARAM_RESUME_PHRASES__', json.dumps(_pp['intro_resume_phrases']))
    html = html.replace('__PARAM_RESUME_MAX__', json.dumps(_pp['intro_resume_max_caracteres']))
    html = html.replace('__PARAM_DUREE_MESSAGE__', json.dumps(_pp['intro_duree_message_ms']))
    html = html.replace('__PARAM_TAP_TERMINE__', json.dumps(_pp['intro_tap_termine']))
    html = html.replace('__PARAM_BOUTONS_ACTION__', json.dumps(_pp['intro_boutons_action']))
    html = html.replace('__PARAM_ECRAN_ALLUME__', json.dumps(_pp['ecran_toujours_allume']))
    html = html.replace('__INTRO_AUDIO_DATA__', json.dumps(_intro_audio, ensure_ascii=False).replace('</', '<\\/'))
    html = html.replace('__INTRO_FEMME__', INTRO_FEMME)
    html = html.replace('__INTRO_HOMME__', INTRO_HOMME)
    try:
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo('Europe/Paris'))
    except Exception:
        now = datetime.now()
    mois = ['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre']
    gen_date = f"{now.day} {mois[now.month-1]} {now.year}"
    html = html.replace('__GEN_DATE__', gen_date)
    if ENVI_TEST:
        html = html.replace('<body>', '<body class="env-test">', 1)
        _bandeau = ('<div class="site-test-banner" role="note">SITE TEST — prototype en validation · '
                    'Le vrai site est sur ma-minette-2.pages.dev</div>'
                    '<style>body.env-test .site-test-banner{position:sticky;top:0;z-index:80;background:#6f2b35;color:#fff;'
                    'text-align:center;font-weight:700;font-size:13px;line-height:1.25;padding:9px 12px;height:38px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}'
                    'body.env-test header.top{top:38px}'
                    'body.env-test .aj-card{scroll-margin-top:164px}</style>')
        html = html.replace('<body class="env-test">', '<body class="env-test">' + _bandeau, 1)
        html = html.replace('<title>Ma Minette — Séries turques</title>', '<title>Ma Minette TEST — Séries turques</title>', 1)
        html = html.replace('content="Ma Minette">', 'content="Ma Minette TEST">', 1)
        html = html.replace('<p class="logo-sub" aria-hidden="true">Mes séries turques</p>', '<p class="logo-sub" aria-hidden="true">Mes séries turques — TEST</p>', 1)
        print("ENVIRONNEMENT TEST : bandeau SITE TEST + titres TEST appliqués")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(html)
    with open(SW_OUT, 'w', encoding='utf-8') as f:
        f.write(SW_CONTENT)
    _man = {
      "name": ("Ma Minette TEST — Séries turques" if ENVI_TEST else "Ma Minette — Séries turques"),
      "short_name": ("Ma Minette TEST" if ENVI_TEST else "Ma Minette"),
      "description": ("Site de test Ma Minette — prototype en validation, distinct du site réel." if ENVI_TEST else "Vos séries turques en lecture intégrée : en production, terminées et prochainement."),
      "lang": "fr", "start_url": ".", "scope": ".", "display": "standalone",
      "orientation": "any", "background_color": "#141414", "theme_color": "#141414",
      "icons": [
        {"src": "icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}
      ]
    }
    with open(os.path.join(os.path.dirname(OUT), 'manifest.webmanifest'), 'w', encoding='utf-8') as f:
        json.dump(_man, f, ensure_ascii=False, indent=2)
    total = sum(len(s['episodes']) for s in SERIES)
    embed = sum(1 for s in SERIES for e in s['episodes'] if e['mode'] == 'embed')
    ext = total - embed
    print(f"OK {OUT}")
    print(f"{len(SERIES)} séries, {total} épisodes ({embed} intégrables, {ext} via YouTube)")
    for s in SERIES:
        n = len(s['episodes']); em = sum(1 for e in s['episodes'] if e['mode'] == 'embed')
        print(f"  {s['id']:18s} {n:3d} épisodes ({em} intégrables)")

if __name__ == '__main__':
    main()
