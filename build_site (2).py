#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Génère le site statique « Ma Minette » (site/index.html) à partir des cartographies vérifiées.
Relancer ce script après chaque mise à jour de donnees/*.json : python3 build_site.py"""
import json, os
from datetime import datetime, date, timedelta

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'donnees', '')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'site', 'index.html')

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

def S(id, titre, annees, chaine, genre, casting, synopsis, statut, c1, c2, episodes, badge=None, note=None, maj='2020-01-01'):
    s = {'id': id, 'titre': titre, 'annees': annees, 'chaine': chaine, 'genre': genre,
         'casting': casting, 'synopsis': synopsis, 'statut': statut,
         'hue': [c1, c2], 'episodes': episodes, 'maj': maj}
    if badge: s['badge'] = badge
    if note: s['note'] = note
    return s

SERIES = [
    S('karakuyu', 'Karakuyu', '2026–', 'Kanal D', ['Drame', 'Romance'],
      'Özge Törer, Onur Tuna, Sermiyan Midyat',
      "Ferda, enseignante à Istanbul, hérite mystérieusement de terres dans le village de Karakuyu. "
      "Treize ans après avoir fui son village, elle doit y revenir affronter son passé et la famille Maranoğlu.",
      'En cours', '#7f1d1d', '#b45309',
      eps_from_dict(load('karakuyu-episodes.json')),
      badge='Nouveau', note="La suite chaque jeudi, dès la mise en ligne officielle.", maj='2026-12-24'),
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
                          maj=_a.get('maj') or _a.get('added') or '2026-12-24'))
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
  --accent:#e50914; --accent-dark:#b00610; --accent-soft:#331016;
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
.logo .heart{background:linear-gradient(135deg,#e50914,#8f040c);border-radius:8px}
.logo b{font-weight:900;letter-spacing:.01em}
.catnav{border-top-color:#262626}
.catbtn{background:transparent;border-color:transparent;color:#b3b3b3;border-radius:6px;font-weight:600}
.catbtn:hover{color:#fff;border-color:transparent}
.catbtn.active{background:#e50914;border-color:#e50914;color:#fff;font-weight:800}
.search input{background:#262626;border-color:#4d4d4d;color:#fff;border-radius:6px}
.search input::placeholder{color:#b3b3b3}
.search input:focus{border-color:#e50914;box-shadow:0 0 0 3px rgba(229,9,20,.35)}
.btn{border-radius:6px;border-color:#e50914;background:#e50914}
.btn:hover{background:#f6121d}
.btn.ghost{background:rgba(109,109,110,.7);border-color:transparent;color:#fff}
.btn.ghost:hover{background:rgba(109,109,110,.45)}
.btn:disabled:hover{background:#e50914}
.btn.ghost:disabled:hover{background:rgba(109,109,110,.7)}
.card{background:#1f1f1f;border-color:#262626;box-shadow:0 4px 18px rgba(0,0,0,.35)}
.card .meta{color:#b3b3b3}
.card .dispo.complet{color:#46d369}
.card .dispo.encours{color:#f5c518}
.card .dispo.incomplet{color:#ff6b6b}
.resumechip{background:#331016;color:#fff}
.resume{background:linear-gradient(120deg,#e50914,#7f040c)}
.tag{background:#2a2a2a;color:#fff}
.tag.ok,.tag.complet{background:#0f2d1a;color:#46d369}
.tag.encours{background:#332a06;color:#f5c518}
.tag.incomplet{background:#3d0a0d;color:#ff6b6b}
.badge{color:#b00610}
.badge.encours{color:#92400e}
.top10bar{background:#000}
.majbar{background:#1c1c1c}
.majbar b{color:#ffb347}
.t10-imgwrap{background:#262626;border-radius:6px}
.note{background:#1f1f1f;border-color:#2e2e2e;border-left-color:#e50914;color:#d9d9d9}
.epbtn{background:#1f1f1f;border-color:#333;border-radius:8px;color:#fff}
.epbtn:hover{border-color:#8a8a8a}
.epbtn .tick{color:#46d369}
.epbtn.external{background:#262626;border-color:#555}
.epbtn.current{background:#331016;box-shadow:inset 0 0 0 2px #e50914}
.epbtn.current .num{color:#ff6b6b}
.ep-resume{background:#1f1f1f;border-color:#2e2e2e;border-left-color:#e50914}
.ext-notice{background:#1f1f1f;border-color:#2e2e2e}
.noresult{background:#1f1f1f;border-color:#333}
.backlink{color:#e5e5e5}
.backlink:hover{color:#fff;text-decoration:underline}
.cattile{background:#1f1f1f;border-color:#262626}
.cattile .t-count{color:#ff6b6b}
.upcard{background:#1f1f1f;border-color:#3a3a3a}
.upcard .soondate{color:#ff6b6b}
footer{border-top:1px solid #262626;padding-top:18px}
.series-poster{width:min(440px,100%);aspect-ratio:16/9}
.synopsis{color:#e5e5e5}
.player-wrap{border:1px solid #262626}
.progbar{position:absolute;left:0;right:0;bottom:0;height:5px;background:rgba(255,255,255,.35);z-index:3}
.progbar i{display:block;height:100%;background:#e50914}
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
  .card .card-title,.upcard .card-title{font-size:16.5px}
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

/* ===== Boutons précédent/suivant : gros, noir et rouge, juste sous le lecteur, avant le résumé (25/12) ===== */
#view-watch .controls{flex-direction:row;flex-wrap:nowrap;gap:12px;margin-top:16px}
#view-watch .controls .btn{flex:1 1 0;min-height:64px;padding:14px 10px;font-size:18px;line-height:1.25;border-radius:10px;text-wrap:balance;
  transition:transform .15s ease,background-color .15s ease,border-color .15s ease}
#view-watch .controls .btn:active{transform:scale(.98)}
#prevBtn{background:#000;border:2px solid #3a3a3a;color:#fff}
#prevBtn:hover{background:#1c1c1c;border-color:#5a5a5a}
#nextBtn{background:#e50914;border:2px solid #e50914;color:#fff}
#nextBtn:hover{background:#f6121d;border-color:#f6121d}
#prevBtn:disabled,#prevBtn:disabled:hover{background:#141414;border-color:#2a2a2a;color:#9a9a9a;opacity:1}
#nextBtn:disabled,#nextBtn:disabled:hover{background:#1a1a1a;border-color:#2e2e2e;color:#9a9a9a;opacity:1}

/* ===== Pastille langue des épisodes : FR quand le français est disponible (25/12) ===== */
.epbtn .langfr{display:inline-block;margin-top:3px;background:#000;border:1px solid #555;color:#fff;font-size:10.5px;font-weight:800;letter-spacing:.08em;line-height:1.4;padding:1px 8px;border-radius:999px}
.lang-note{background:#000;border:1px solid #333;border-radius:8px;color:#e5e5e5;padding:10px 14px;font-size:14.5px;line-height:1.45;margin:14px auto 0;white-space:pre-line}
.langpick{position:absolute;top:12px;right:12px;z-index:4;background:rgba(0,0,0,.78);color:#fff;border:1px solid rgba(255,255,255,.45);font-size:11px;font-weight:800;letter-spacing:.06em;line-height:1;padding:6px 8px;border-radius:999px;backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px)}
.t10-imgwrap{position:relative}
.lang-choices{display:flex;gap:8px;flex-wrap:wrap;margin:12px auto 0;max-width:900px}
.lang-choice{min-height:44px;padding:10px 16px;border-radius:999px;border:1px solid rgba(255,255,255,.4);background:#1a1a1a;color:#fff;font-size:14px;font-weight:800;display:inline-flex;align-items:center;gap:6px}
.lang-choice[aria-pressed="true"]{background:#e50914;border-color:#e50914}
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
.badge.nouveau{left:auto;right:12px;background:#e50914;color:#fff}
@media (max-width:620px){.resume-card{flex-basis:180px;width:180px}}
/* Lot quotidien : compte à rebours épisode suivant */
.next-countdown{display:flex;flex-wrap:wrap;gap:10px;align-items:center;background:var(--card);border:1px solid var(--border);border-left:6px solid var(--accent);border-radius:var(--radius);padding:14px 16px;margin:12px 0;font-size:17px;font-weight:700}
.next-countdown .btn{min-height:52px}
/* Lot Favoris + affiches Netflix : rangées horizontales accueil, cœur favori */
.card{position:relative}
.card-open{display:block;width:100%;background:none;border:none;padding:0;margin:0;color:inherit;font:inherit;text-align:left;cursor:pointer}
.fav-btn{position:absolute;top:10px;right:10px;z-index:6;width:48px;height:48px;min-width:48px;border-radius:50%;border:1px solid rgba(255,255,255,.5);background:rgba(0,0,0,.62);color:#fff;font-size:23px;line-height:1;display:grid;place-items:center;backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px)}
.fav-btn[aria-pressed="true"]{background:#e50914;border-color:#ffb3b8}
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
.fav-series-btn[aria-pressed="true"]{background:#e50914;border-color:#e50914;color:#fff}
#homeTitle:focus,#catTitle:focus,#searchTitle:focus,.watch-title:focus,#seriesDetail h2:focus{outline:none}
</style>
</head>
<body>
<header class="top">
  <div class="top-in">
    <button class="logo" id="logoBtn" aria-label="Ma Minette, retour à l’accueil">
      <span class="heart" aria-hidden="true">♥</span>
      <span><b>Ma Minette</b><small>Mes séries turques préférées</small></span>
    </button>
  </div>
  <nav class="catnav" aria-label="Catégories de séries">
    <div class="catnav-in">
      <div class="catmenu">
        <button class="catbtn" data-catlink="home"><span class="cat-ic" aria-hidden="true">🏠</span>Accueil</button>
        <button class="catbtn" data-catlink="encours"><span class="cat-ic" aria-hidden="true">📺</span>En production</button>
        <button class="catbtn" data-catlink="terminees"><span class="cat-ic" aria-hidden="true">🏁</span>Séries terminées</button>
        <button class="catbtn" data-catlink="prochainement"><span class="cat-ic" aria-hidden="true">📅</span>Prochainement</button>
        <button class="catbtn" data-catlink="fr"><span class="cat-ic" aria-hidden="true">🇫🇷</span>Français</button>
        <button class="catbtn" data-catlink="fav"><span class="cat-ic" aria-hidden="true">❤️</span>Favoris</button>
      </div>
      <div class="search">
        <label class="sr-only" for="searchInput">Chercher une série</label>
        <span aria-hidden="true">🔍</span>
        <input id="searchInput" type="search" placeholder="Rechercher une série… (FR = français)" aria-label="Chercher une série">
      </div>
    </div>
  </nav>
</header>
<div class="top10bar">
  <div class="top10-window" id="top10Window" tabindex="0" role="region" aria-label="Dernières séries mises à jour — faites glisser horizontalement pour parcourir, ou utilisez les touches fléchées du clavier"><div class="top10-track" id="top10Track"></div></div>
  <div class="majbar" id="majBar" role="status"></div>
</div>

<main>
  <!-- Accueil -->
  <section id="view-home">
    <div id="heroZone"></div>
    <div id="resumeZone"></div>
    <h1 id="homeTitle" tabindex="-1">Mes séries</h1>
    <p class="lead" id="homeLead"></p>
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
    <div class="next-countdown hidden" id="nextCountdown" role="status"><span id="nextCountdownTxt"></span><button class="btn" id="nextNowBtn" type="button">▶ Épisode suivant</button><button class="btn ghost" id="nextCancelBtn" type="button">Annuler</button></div>
    <div class="ext-notice hidden" id="extNotice">
      <div class="big" aria-hidden="true">▶️</div>
      <p><strong>Cette version officielle ne peut pas être lue directement ici.</strong><br>
      Un seul appui sur le bouton ci-dessous ouvre l’épisode sur la chaîne officielle YouTube.</p>
      <a class="btn" id="extLink" href="#" target="_blank" rel="noopener">Regarder sur YouTube ↗</a>
    </div>
    <div class="controls">
      <button class="btn ghost" id="prevBtn">← Épisode précédent</button>
      <button class="btn" id="nextBtn">Épisode suivant →</button>
    </div>
    <p class="lang-note hidden" id="langNote" role="status"></p>
    <div class="lang-choices hidden" id="langChoices" role="group" aria-label="Choisir la langue des sous-titres">
      <button type="button" class="lang-choice" id="langFrBtn" aria-pressed="false">🇫🇷 Français</button>
      <button type="button" class="lang-choice" id="langSqBtn" aria-pressed="false">🇦🇱 Albanais</button>
    </div>
    <div class="ep-resume hidden" id="epResume">
      <h3>📝 Résumé de cet épisode</h3>
      <p id="epResumeText"></p>
      <p class="src" id="epResumeSrc"></p>
    </div>
  </section>
</main>

<footer>
  Vidéos : chaînes officielles YouTube des diffuseurs turcs (Kanal D, Star TV, Show TV, ATV), lues directement sur cette page.
  Votre progression et les épisodes déjà vus sont mémorisés sur cet appareil uniquement.
</footer>
<noscript><p style="text-align:center;padding:20px">Ce site a besoin de JavaScript pour afficher les séries et le lecteur.</p></noscript>

<script src="https://www.youtube.com/iframe_api"></script>
<script>
"use strict";
const SERIES = __SERIES_DATA__;
const UPCOMING = __UPCOMING_DATA__;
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
  return ep && ep.id ? `<img class="${cls||''}" src="https://i.ytimg.com/vi/${ep.id}/hqdefault.jpg" alt="" loading="lazy" decoding="async" onerror="this.remove()">` : '';
}
function statusTag(s){
  const ic = s.dispo_classe === 'complet' ? '✅' : (s.dispo_classe === 'encours' ? '🔄' : '⚠️');
  return `<span class="tag ${esc(s.dispo_classe)}">${ic} ${esc(s.dispo_label)}</span>`;
}
function fmtMaj(iso){
  if(!iso) return '';
  const p = iso.split('-');
  return p.length === 3 ? `${+p[2]}/${+p[1]}/${p[0]}` : iso;
}
function renderTop10(){
  const track = $('top10Track');
  if(!track) return;
  const byMaj = (a,b) => (b.maj || '').localeCompare(a.maj || '') || b.episodes.length - a.episodes.length;
  let items = SERIES.filter(s => s.maj && s.maj > '2020-06-01').sort(byMaj);
  if(!items.length) items = [...SERIES].sort(byMaj).slice(0, 10);
  track.innerHTML = items.map((s,i) => {
    const ep = firstEmbed(s);
    const frN = s.episodes.reduce((n, e) => n + (e.lang && e.lang.fr ? 1 : 0), 0);
    const img = ep && ep.id
      ? `<img src="https://i.ytimg.com/vi/${ep.id}/hqdefault.jpg" alt="" loading="lazy" decoding="async" draggable="false" onerror="this.remove()">` : '';
    return `<button class="top10-item" data-serie="${s.id}" aria-label="${esc(s.titre)}"><span class="t10-imgwrap" style="background:linear-gradient(135deg,${s.hue[0]},${s.hue[1]})"><span class="t10-init" aria-hidden="true">${esc(s.titre.charAt(0))}</span>${img}${frN ? '<span class="langpick" role="img" aria-label="' + frN + ' épisode(s) en français">🇫🇷 FR</span>' : ''}</span><span class="top10-cap"><b>${esc(s.titre)}</b></span></button>`;
  }).join('');
  const majBar = $('majBar');
  if(majBar && items.length){
    const maxMaj = items[0].maj || '';
    const same = items.filter(s => (s.maj || '') === maxMaj);
    const names = same.map(s => esc(s.titre)).join(', ');
    const pl = same.length > 1;
    majBar.innerHTML = `🆕 Dernière${pl ? 's' : ''} mise${pl ? 's' : ''} à jour${pl ? 's' : ''} le ${fmtMaj(maxMaj)} : <b>${names}</b>`;
  }
  track.querySelectorAll('.top10-item').forEach(b =>
    b.addEventListener('click', () => location.hash = '#/serie/' + b.dataset.serie));
  // Glisser-déposer à la souris pour faire défiler la rangée (le tactile défile nativement)
  const win = $('top10Window');
  if(!win || win.dataset.dragInit) return;
  win.dataset.dragInit = '1';
  let down = false, startX = 0, startL = 0, moved = false;
  win.addEventListener('pointerdown', e => {
    if(e.pointerType !== 'mouse') return;
    down = true; moved = false; startX = e.clientX; startL = win.scrollLeft;
    win.classList.add('dragging');
    try{ win.setPointerCapture(e.pointerId); }catch(_){}
  });
  win.addEventListener('pointermove', e => {
    if(!down) return;
    const dx = e.clientX - startX;
    if(Math.abs(dx) > 5) moved = true;
    win.scrollLeft = startL - dx;
  });
  const endDrag = () => {
    if(!down) return;
    down = false; win.classList.remove('dragging');
    if(moved) window.setTimeout(() => { moved = false; }, 60);
  };
  win.addEventListener('pointerup', endDrag);
  win.addEventListener('pointercancel', endDrag);
  win.addEventListener('click', e => {
    if(moved){ e.preventDefault(); e.stopPropagation(); moved = false; }
  }, true);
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
let query = '';
function cardHTML(s){
  const ep = firstEmbed(s);
  const frN = s.episodes.reduce((n, e) => n + (e.lang && e.lang.fr ? 1 : 0), 0);
  const majTs = s.maj ? new Date(s.maj + 'T12:00:00').getTime() : 0;
  const isNew = majTs && (Date.now() - majTs < 10 * 864e5) && (Date.now() - majTs >= -864e5);
  const prog = progress[s.id];
  const resumed = prog && s.episodes.some(e => e.n === prog.n);
  const pct = (prog && ep && ep.duree && prog.n === ep.n && prog.t > 15) ? Math.min(95, Math.round(prog.t / ep.duree * 100)) : 0;
  return `<div class="card">
    ${favButtonHTML(s)}
    <button type="button" class="card-open" data-serie="${s.id}" aria-label="${esc(s.titre)}, ${s.episodes.length} épisodes">
    <div class="poster" style="background:linear-gradient(135deg,${s.hue[0]},${s.hue[1]})">
      ${s.badge ? `<span class="badge${s.statut==='En cours'?' encours':''}">${esc(s.badge)}</span>` : ''}${isNew && !(s.badge && /nouveau/i.test(s.badge)) ? '<span class="badge nouveau">🆕 Nouveau</span>' : ''}
      ${frN ? `<span class="langpick" role="img" aria-label="${frN} épisode(s) en français" title="${frN} épisode(s) en français">🇫🇷 FR</span>` : ''}
      <span class="initial" aria-hidden="true">${esc(s.titre.charAt(0))}</span>
      ${thumbImg(s)}
      <span class="poster-overlay" aria-hidden="true"><b>${resumed ? '▶ Reprendre l’épisode ' + prog.n : '▶ Voir la fiche'}</b><span>${s.episodes.length} épisodes • ${esc(s.dispo_label)}</span></span>
      ${pct ? `<span class="progbar" aria-hidden="true"><i style="width:${pct}%"></i></span>` : ''}
    </div>
    <div class="body">
      <span class="card-title">${esc(s.titre)}</span>
      <p class="meta">${esc(s.annees)} • ${s.episodes.length} épisodes</p>
      <p class="dispo ${esc(s.dispo_classe)}">${s.dispo_classe === 'complet' ? '✅' : (s.dispo_classe === 'encours' ? '🔄' : '⚠️')} ${esc(s.dispo_label)}</p>
      ${resumed ? `<span class="resumechip">Reprendre l’épisode ${prog.n}</span>` : ''}
    </div>
    </button>
  </div>`;
}
let heroIsResume = false;
function heroBox(s, ep, kicker, isResume){
  const img = (ep && ep.id) ? `<img class="hero-bg" src="https://i.ytimg.com/vi/${ep.id}/hqdefault.jpg" alt="" onerror="this.remove()">` : '';
  const where = isResume ? ('Épisode ' + ep.n + ' sur ' + s.episodes.length) : (s.episodes.length + ' épisodes');
  const playLbl = isResume ? '▶ Reprendre' : '▶ Lecture';
  return `<div class="hero">${img}<div class="hero-shade"></div>
    <div class="hero-in">
      <p class="hero-kicker">${kicker}</p>
      <h2 class="hero-title">${esc(s.titre)}</h2>
      <p class="hero-meta">${esc(s.dispo_label || '')} • ${where}</p>
      <p class="hero-syn">${esc(s.synopsis || '')}</p>
      <div class="hero-btns">
        <button class="nbtn primary" id="heroPlay" data-sid="${s.id}" data-n="${ep.n}">${playLbl}</button>
        <button class="nbtn ghost" id="heroInfo" data-sid="${s.id}">ℹ Plus d’infos</button>
      </div>
    </div></div>`;
}
function sectionHTML(icon, title, cat, cards){
  return `<section class="homesec"><div class="nrow-head"><h2>${icon} ${title}</h2><button class="seeall" data-catlink="${cat}" aria-label="Tout voir : ${title}">Tout voir ›</button></div><div class="rowgrid" role="region" aria-label="${title} — faites glisser horizontalement">${cards}</div></section>`;
}
function renderHome(){
  const encours = SERIES.filter(s => s.statut === 'En cours');
  const terminees = SERIES.filter(s => s.statut !== 'En cours');
  const soon = UPCOMING || [];
  const totalEps = SERIES.reduce((a,s) => a + s.episodes.length, 0);
  $('homeLead').textContent = SERIES.length + ' séries · ' + totalEps + ' épisodes — parcourez les sections ci-dessous, touchez une vignette pour regarder, ou cherchez une série grâce à la barre en haut.';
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
  const hp = $('heroPlay'), hi = $('heroInfo');
  if(hp) hp.addEventListener('click', () => location.hash = '#/voir/' + hp.dataset.sid + '/' + hp.dataset.n);
  if(hi) hi.addEventListener('click', () => location.hash = '#/serie/' + hi.dataset.sid);
  const sections = [];
  const favList = favs.map(id => byId[id]).filter(Boolean);
  if(favList.length) sections.push(sectionHTML('❤️', 'Mes favoris', 'fav', favList.map(cardHTML).join('')));
  if(encours.length) sections.push(sectionHTML('📺', 'En production', 'encours', encours.map(cardHTML).join('')));
  if(terminees.length) sections.push(sectionHTML('🏁', 'Séries terminées', 'terminees', terminees.map(cardHTML).join('')));
  if(soon.length) sections.push(sectionHTML('📅', 'Prochainement — bientôt à l’antenne', 'prochainement', soon.map(upcardHTML).join('')));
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
    const img = ep.id ? `<img src="https://i.ytimg.com/vi/${ep.id}/hqdefault.jpg" alt="" loading="lazy" decoding="async" onerror="this.remove()">` : '';
    const sub = (p.t > 15 ? `Reprendre à ${fmtDur(p.t)}` : `Épisode ${ep.n}`) + (left ? ` • reste ${fmtDur(left)}` : '');
    return `<button class="resume-card" data-sid="${s.id}" data-n="${ep.n}" aria-label="Reprendre ${esc(s.titre)}, épisode ${ep.n}">
      <span class="resume-thumb">${img}${pct ? `<span class="progbar" aria-hidden="true"><i style="width:${pct}%"></i></span>` : ''}</span>
      <span class="resume-meta"><b>${esc(s.titre)}</b><small>Épisode ${ep.n} • ${esc(sub)}</small></span>
    </button>`;
  }).join('');
  z.innerHTML = `<section aria-label="Reprendre vos séries"><div class="nrow-head"><h2>▶ Reprendre vos séries</h2></div><div class="resume-row">${cards}</div></section>`;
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
      <span class="badge">🗓️ Bientôt</span>
      <span class="initial" aria-hidden="true">${esc(u.titre.charAt(0))}</span>
      <span class="poster-overlay" aria-hidden="true"><b>🗓️ Bientôt en diffusion</b><span>Première prévue le ${u.premiere ? fmtMaj(u.premiere) : 'date à confirmer'}</span></span>
    </div>
    <div class="body">
      <span class="card-title">${esc(u.titre)}</span>
      <p class="meta">${esc(u.chaine)} • ${esc((u.genres || []).join(', '))}</p>
      <p class="soondate">Première prévue le ${u.premiere ? fmtMaj(u.premiere) : 'date à confirmer'}</p>
      <p class="note2">Série annoncée : aucun épisode pour le moment. Elle arrivera ici dès sa diffusion officielle.</p>
    </div></div>`;
}
function renderCat(cat){
  const grid = $('catGrid');
  if(cat === 'prochainement'){
    const soon = UPCOMING || [];
    $('catTitle').textContent = '📅 Prochainement — bientôt à l’antenne';
    $('catLead').textContent = soon.length
      ? soon.length + (soon.length > 1 ? ' séries annoncées, pas encore diffusées.' : ' série annoncée, pas encore diffusée.')
      : 'Aucune série annoncée pour le moment. Les prochaines nouveautés apparaîtront ici dès leur annonce.';
    grid.innerHTML = soon.map(upcardHTML).join('');
    $('catEmpty').classList.toggle('hidden', soon.length > 0);
  } else if(cat === 'fav') {
    const list = favs.map(id => byId[id]).filter(Boolean);
    $('catTitle').textContent = '❤️ Mes favoris';
    $('catLead').textContent = list.length
      ? list.length + (list.length > 1 ? ' séries que vous aimez, retrouvées ici en un instant.' : ' série que vous aimez, retrouvée ici en un instant.')
      : 'Touchez le cœur ♡ en haut d’une affiche pour l’ajouter ici. Vos favoris restent sur cet appareil.';
    grid.innerHTML = list.map(cardHTML).join('');
    bindCards(grid);
    $('catEmpty').classList.toggle('hidden', list.length > 0);
  } else if(cat === 'fr') {
    const frCount = s => s.episodes.reduce((n, e) => n + (e.lang && e.lang.fr ? 1 : 0), 0);
    const list = SERIES.filter(s => frCount(s) > 0).sort((a, b) => frCount(b) - frCount(a) || a.titre.localeCompare(b.titre, 'fr'));
    $('catTitle').textContent = '🇫🇷 Séries avec sous-titres français';
    $('catLead').textContent = list.length
      ? list.length + ' séries avec des épisodes en français confirmé 🇫🇷 (les plus pourvues en premier).'
      : 'Aucune série en français confirmée pour le moment.';
    grid.innerHTML = list.map(cardHTML).join('');
    bindCards(grid);
    $('catEmpty').classList.toggle('hidden', list.length > 0);
  } else {
    const enc = cat === 'encours';
    const list = SERIES.filter(s => enc ? s.statut === 'En cours' : s.statut !== 'En cours');
    $('catTitle').textContent = enc ? '📺 En production' : '🏁 Séries terminées';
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
  const startLabel = prog ? `▶ Reprendre l’épisode ${prog.n}` : '▶ Commencer l’épisode 1';
  $('seriesDetail').innerHTML = `
    <div class="series-head">
      <div class="series-poster" style="background:linear-gradient(135deg,${s.hue[0]},${s.hue[1]})">
        <span class="initial" aria-hidden="true">${esc(s.titre.charAt(0))}</span>
        ${thumbImg(s)}
      </div>
      <div class="series-info">
        <h2 tabindex="-1">${esc(s.titre)}</h2>
        <div class="tags">${statusTag(s)}${s.genre.map(g => `<span class="tag">${esc(g)}</span>`).join('')}</div>
        <p class="synopsis">${esc(s.synopsis)}</p>
        <dl class="infolist">
          <dt>Chaîne d’origine</dt><dd>${esc(s.chaine)} (Turquie)</dd>
          <dt>Années</dt><dd>${esc(s.annees)}</dd>
          <dt>Épisodes</dt><dd>${s.episodes.length}${s.statut === 'En cours' ? ' pour le moment — la suite arrive chaque semaine' : ''}</dd>
          <dt>Avec</dt><dd>${esc(s.casting)}</dd>
        </dl>
        ${s.note ? `<p class="note">💡 ${esc(s.note)}</p>` : ''}
        <button class="btn" id="startBtn">${startLabel}</button>
        <button class="btn ghost" id="lastBtn">⏭ Dernier épisode (${s.episodes.length})</button>
        <button class="btn ghost fav-series-btn" id="favSeriesBtn" data-fav="${s.id}" aria-pressed="${isFav(s.id)}">${isFav(s.id) ? '♥ Dans mes favoris' : '♡ Ajouter aux favoris'}</button>
      </div>
    </div>
    <div class="eps-head"><h3>Choisir un épisode</h3><span style="color:var(--muted)">${s.episodes.length} épisodes, dans l’ordre</span></div>
    <div class="eps-grid">
      ${s.episodes.map(e => { const curN = (lastWatch && lastWatch.sid === s.id) ? lastWatch.n : null; const durTxt = e.mode === 'external' ? 'sur YouTube' : fmtDur(e.duree); return `<button class="epbtn${e.mode==='external'?' external':''}${e.n===curN?' current':''}" data-ep="${e.n}"${e.n===curN?' aria-current="true"':''}
        aria-label="Épisode ${e.n}${durTxt ? ', ' + durTxt : ''}${e.mode==='external' ? ' (ouvre YouTube)' : ''}${e.n===curN ? ' (repris en dernier)' : ''}${e.lang && e.lang.fr ? ', ' + e.lang.fr_label : (e.lang && e.lang.sq ? ', ' + e.lang.sq_label : '')}">
        ${isWatched(s.id, e.n) ? '<span class="tick" aria-hidden="true">✓</span>' : ''}
        ${e.resume ? '<span class="hasres" aria-hidden="true" title="Résumé en français disponible">📝</span>' : ''}
        <span class="num">${e.n}</span>
        <span class="dur">${e.mode === 'external' ? 'sur YouTube ↗' : fmtDur(e.duree)}</span>
        ${e.lang && e.lang.fr ? `<span class="langfr" title="${esc(e.lang.fr_label)}">🇫🇷 FR</span>` : (e.lang && e.lang.sq ? `<span class="langfr" title="${esc(e.lang.sq_label)}">🇦🇱 SQ</span>` : '')}
      </button>`; }).join('')}
    </div>`;
  $('startBtn').addEventListener('click', () => location.hash = '#/voir/' + s.id + '/' + startN);
  const lb = $('lastBtn');
  if(lb) lb.addEventListener('click', () => location.hash = '#/voir/' + s.id + '/' + s.episodes[s.episodes.length - 1].n);
  const fb = $('favSeriesBtn');
  if(fb) fb.addEventListener('click', () => toggleFav(s.id));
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
    saveProgress();
    ytTimer = setInterval(saveProgress, 5000);
  } else if(ev.data === YT.PlayerState.PAUSED){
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
      : '🇫🇷 Les sous-titres français sont activés automatiquement. Si rien ne s’affiche, touchez CC dans le lecteur, puis Paramètres → Sous-titres → Français.';
    langNote.classList.remove('hidden');
  }
  else if(ep.lang && ep.lang.sq && ep.lang.sq_note){
    langNote.textContent = (ep.lang.sq_kind === 'audio-sq') ? ep.lang.sq_note
      : '🇦🇱 Pas de français détecté pour cet épisode : les sous-titres albanais sont activés automatiquement en secours. Si rien ne s’affiche, touchez CC dans le lecteur, puis Paramètres → Sous-titres → Albanais.';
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
  nb.textContent = next ? ('Épisode suivant (' + next.n + ') →') : 'Dernier épisode';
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
    allow="accelerometer; autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe>`;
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
    renderTop10(); renderHome(); setActiveCat('home'); show('view-home');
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
router();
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
               'omur-usta': 'NOW', 'gunesin-dogdugu-yer': 'ATV', 'icerde': 'Show TV'}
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

def main():
    data = json.dumps(SERIES, ensure_ascii=False).replace('</', '<\\/')
    html = TEMPLATE.replace('__SERIES_DATA__', data)
    html = html.replace('__UPCOMING_DATA__', json.dumps(upcoming_series(), ensure_ascii=False).replace('</', '<\\/'))
    try:
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo('Europe/Paris'))
    except Exception:
        now = datetime.now()
    mois = ['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre']
    gen_date = f"{now.day} {mois[now.month-1]} {now.year}"
    html = html.replace('__GEN_DATE__', gen_date)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(html)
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
