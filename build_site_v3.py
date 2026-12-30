#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Générateur du site Ma Minette v3 (modèle propre, 27/12/2026).

Régénère site/index.html depuis les mêmes donnees/*.json que l'ancien
générateur : catalogue de base (donnees/v3-catalogue.json, amorcé au premier
run depuis le SERIES3 du site déposé), donnees/auto-series.json (ajouts
automatiques Elisa/scanner), donnees/<slug>-episodes.json (suivi des
épisodes par track_one), donnees/langues-episodes.json (pistes FR/SQ).
Le template v3 (accueil Netflix/Plex, page Séries séparée Séries turques /
Dramas asiatiques, lecture avec arrêt du lecteur à chaque navigation) est
embarqué ci-dessous. Aucune donnée inventée : les dramas asiatiques sont
des fiches Elisa « à brancher » tant que leurs épisodes officiels ne sont
pas cartographiés.
"""
import json, os, re, sys
from datetime import datetime, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, 'donnees')
SITE = os.path.join(BASE, 'site', 'index.html')
CATALOG = os.path.join(DATA, 'v3-catalogue.json')
TEMPLATE = '<!doctype html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n<meta name="theme-color" content="#141414">\n<title>Ma Minette — Séries turques</title>\n<style>\n:root{--bg:#141414;--bg2:#1f1f1f;--card:#2a2a2a;--txt:#fff;--mut:#b3b3b3;--acc:#e50914;--acc2:#f5c518;--line:rgba(255,255,255,.12);--r:10px}\n*{box-sizing:border-box}html,body{margin:0;padding:0;background:var(--bg);color:var(--txt);font-family:Inter,system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}\na{color:inherit;text-decoration:none}button{font:inherit;cursor:pointer}\nheader{position:fixed;inset:0 0 auto 0;height:64px;z-index:50;display:flex;align-items:center;gap:18px;padding:0 4vw;background:linear-gradient(180deg,rgba(0,0,0,.75),transparent)}\n.logo{display:flex;align-items:center;gap:10px;font-weight:900;font-size:22px;letter-spacing:.02em}\n.logo .mark{width:34px;height:34px;border-radius:9px;background:var(--acc);display:grid;place-items:center;font-size:19px}\n.logo em{font-style:normal;color:var(--acc)}\nnav.main{display:flex;gap:16px;font-size:14px;color:#e5e5e5}\nnav.main a{opacity:.85}nav.main a.on{opacity:1;font-weight:800}\n.headright{margin-left:auto;display:flex;align-items:center;gap:10px}\n.iconbtn{background:rgba(0,0,0,.55);border:1px solid rgba(255,255,255,.25);color:#fff;border-radius:999px;padding:8px 12px}\nmain{min-height:100vh}\n.wrap{padding:86px 4vw 110px}\nh1{font-size:clamp(28px,5vw,54px);line-height:1.02;margin:0 0 10px}h2{font-size:22px;margin:30px 0 12px}\n.lead{color:var(--mut);max-width:760px;line-height:1.5}\n.btn{display:inline-flex;align-items:center;gap:8px;border:0;border-radius:6px;padding:11px 18px;font-weight:800;background:#fff;color:#000}\n.btn.red{background:var(--acc);color:#fff}.btn.dark{background:rgba(109,109,110,.7);color:#fff}\n.hero{position:relative;min-height:72vh;display:flex;align-items:flex-end;padding:96px 4vw 44px;overflow:hidden}\n.hero img.bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.55}\n.hero:after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,rgba(20,20,20,.92) 0%,rgba(20,20,20,.45) 55%,transparent),linear-gradient(0deg,var(--bg),transparent 45%)}\n.hero .inner{position:relative;z-index:2;max-width:720px}\n.hero .kicker{letter-spacing:.18em;text-transform:uppercase;color:var(--acc2);font-weight:900;font-size:12px}\n.hero h1{margin:10px 0}.hero p{color:#e5e5e5;line-height:1.55;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}\n.hero .actions{display:flex;gap:10px;flex-wrap:wrap;margin-top:18px}\n.rowhead{display:flex;align-items:baseline;justify-content:space-between;padding:0 4vw;margin-top:34px}\n.rowhead h2{margin:0}.rowhead a{color:var(--mut);font-size:13px}\n.row{display:flex;gap:10px;overflow-x:auto;padding:14px 4vw 8px;scrollbar-width:none}.row::-webkit-scrollbar{display:none}\n.card{flex:0 0 auto;width:158px}\n.poster{aspect-ratio:2/3;border-radius:var(--r);overflow:hidden;background:var(--bg2);position:relative}\n.poster img{width:100%;height:100%;object-fit:cover;display:block}\n.card:hover .poster img{transform:scale(1.05)}.poster img{transition:transform .25s}\n.badge{position:absolute;top:8px;left:8px;background:var(--acc);color:#fff;font-size:10px;font-weight:900;padding:4px 7px;border-radius:999px}\n.card .t{font-weight:750;margin-top:8px;font-size:14px;line-height:1.25}\n.card .m{color:var(--mut);font-size:12px;margin-top:3px}\n.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:18px 12px}\n.grid .card{width:auto}\n.detailhero{position:relative;padding:110px 4vw 28px;overflow:hidden}\n.detailhero img.bg{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;opacity:.35}\n.detailhero:after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,rgba(20,20,20,.94),rgba(20,20,20,.55)),linear-gradient(0deg,var(--bg),transparent 55%)}\n.detailhero .inner{position:relative;z-index:2;max-width:860px}\n.meta{display:flex;flex-wrap:wrap;gap:8px;align-items:center;color:#e5e5e5;font-size:14px;margin:10px 0}\n.pill{border:1px solid var(--line);border-radius:999px;padding:5px 10px;background:rgba(0,0,0,.35)}\n.match{color:#46d369;font-weight:800}\n.backbtn{background:rgba(0,0,0,.5);border:1px solid rgba(255,255,255,.3);color:#fff;border-radius:999px;padding:8px 14px;margin-bottom:14px}\n.eps{display:grid;grid-template-columns:repeat(auto-fill,minmax(58px,1fr));gap:10px;margin-top:12px}\n.epbtn{background:var(--bg2);border:1px solid var(--line);color:#fff;border-radius:10px;padding:13px 6px;font-weight:800}\n.epbtn.cur{background:var(--acc);border-color:var(--acc)}\n.epbtn .fr{display:block;font-size:10px;color:var(--acc2);margin-top:3px;font-weight:800}\n.watchwrap{padding:84px 4vw 110px;max-width:1180px;margin:0 auto}\n.playerbox{position:relative;aspect-ratio:16/9;background:#000;border-radius:14px;overflow:hidden;border:1px solid var(--line)}\n.playerbox iframe{position:absolute;inset:0;width:100%;height:100%;border:0}\n.ccbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-top:12px}\n.ccbtn{background:#fff;color:#000;border:0;border-radius:999px;padding:9px 14px;font-weight:900}\n.ccbtn[aria-pressed="true"]{background:var(--acc);color:#fff}\n.ccline{position:absolute;left:50%;transform:translateX(-50%);bottom:7%;max-width:82%;background:rgba(0,0,0,.78);color:#fff;padding:8px 12px;border-radius:8px;font-size:clamp(14px,2.4vw,20px);text-align:center;display:none;z-index:3}\n.searchbox{width:100%;padding:14px 16px;border-radius:12px;border:1px solid var(--line);background:#232323;color:#fff;font-size:16px}\n.empty{border:1px dashed var(--line);border-radius:14px;padding:26px;color:var(--mut);text-align:center}\n.bottomnav{display:none}\n@media(max-width:760px){\n  nav.main{display:none}.wrap,.watchwrap{padding-left:16px;padding-right:16px}\n  .row,.rowhead{padding-left:16px;padding-right:16px}.hero,.detailhero{padding-left:16px;padding-right:16px}\n  .card{width:128px}.grid{grid-template-columns:repeat(3,1fr);gap:14px 8px}\n  .bottomnav{display:flex;position:fixed;left:0;right:0;bottom:0;z-index:60;background:rgba(20,20,20,.94);backdrop-filter:blur(10px);border-top:1px solid var(--line);padding:8px 6px calc(8px + env(safe-area-inset-bottom))}\n  .bottomnav a{flex:1;text-align:center;font-size:11px;color:var(--mut);padding:6px 2px}\n  .bottomnav a.on{color:#fff;font-weight:900}\n}\n</style>\n</head>\n<body>\n<header>\n  <a class="logo" href="#/"><span class="mark">M</span><span>Ma <em>Minette</em></span></a>\n  <nav class="main" id="topnav">\n    <a href="#/" data-r="">Accueil</a>\n    <a href="#/series" data-r="series">Séries</a>\n    <a href="#/mes-series" data-r="mes-series">Mes séries</a>\n    <a href="#/recherche" data-r="recherche">Recherche</a>\n  </nav>\n  <div class="headright"><button class="iconbtn" id="headSearch" type="button">Recherche</button></div>\n</header>\n<main id="app" aria-live="polite"></main>\n<nav class="bottomnav" id="bottomnav">\n  <a href="#/" data-r="">Accueil</a>\n  <a href="#/series" data-r="series">Séries</a>\n  <a href="#/mes-series" data-r="mes-series">Mes séries</a>\n  <a href="#/recherche" data-r="recherche">Recherche</a>\n</nav>\n<script>\nconst SERIES3 = __DATA_JSON__;\nconst NOUVEAUTES_IDS = __NOUV_JSON__;\nconst POP_IDS = [\'cukur\',\'kizilcik-serbeti\',\'uzak-sehir\',\'yali-capkini\',\'fatmagul\',\'askimemnu\',\'kara-sevda\',\'ezel\',\'erkenci-kus\',\'sen-cal-kapimi\'];\nconst ASIA_SEED = [{"id": "forest", "titre": "Forest", "titre_fr": "Forêt", "titre_en": null, "annees": "2020", "chaine": "Coréen", "genre": ["Drame"], "casting": "", "synopsis": "Kang San Hyeok (Park Hae Jin) est un employé au service des urgences intelligent et intrépide. Il excelle en tant que membre de son équipe de secours, répondant aux appels d\'urgence du 119, et sauvant souvent des vies en cours de route. Mais il est handicapé par des problèmes de mémoire et ne peut pas se rappeler certains détails importants concernant son enfance. Il aspire à dévoiler le secret de", "statut": "À brancher", "note": "Fiche référencée depuis Elisa (ta source). Les épisodes seront branchés via les chaînes et plateformes officielles (Viki, KOCOWA+, KBS World, SBS World, iQIYI, WeTV…) — pas encore dans le lecteur, aucune vidéo inventée.", "affiche": "https://static.wixstatic.com/media/e3c8e8_f059c053e1a94df2a57067c69e98d336~mv2.jpg/v1/fill/w_1200,h_675,al_c/e3c8e8_f059c053e1a94df2a57067c69e98d336~mv2.jpg", "categorie": "ASIA", "episodes": []}, {"id": "kluen-cheewit", "titre": "Kluen Cheewit", "titre_fr": "Les vagues de la Vie", "titre_en": "Waves of life", "annees": "2017", "chaine": "Thaïlandais", "genre": ["Drame"], "casting": "", "synopsis": "Jee est une actrice brillante au passé douloureux. Jee a été élevé dans un quartier pauvre où sa mère ne s\'occupait pas d\'elle et n\'a jamais semblé l\'aimé alors que Jee devait s\'occuper de sa mère lorsqu\'elle revenait ivre à la maison. C\'est une mamie qui était leur voisine qui s\'est donc occuper d\'elle petite fille. En grandissant, sa mère s\'est marié à un homme riche. Celle-ci ne voit pas que so", "statut": "À brancher", "note": "Fiche référencée depuis Elisa (ta source). Les épisodes seront branchés via les chaînes et plateformes officielles (Viki, KOCOWA+, KBS World, SBS World, iQIYI, WeTV…) — pas encore dans le lecteur, aucune vidéo inventée.", "affiche": "https://static.wixstatic.com/media/13d279_23724f956cc24e138aa93aefe2b6d3be~mv2.jpg/v1/fill/w_1140,h_641,al_c/13d279_23724f956cc24e138aa93aefe2b6d3be~mv2.jpg", "categorie": "ASIA", "episodes": []}, {"id": "leh-lub-salub-rarng", "titre": "Leh Lub Salub Rarng", "titre_fr": "Astuces Secrète Pendant un Échange de Corps", "titre_en": "Secret Trick While Bodies Switch", "annees": "2017", "chaine": "Thaïlandais", "genre": ["Drame"], "casting": "", "synopsis": "Rencontrez Ramin, un policier membre d\'une unité spéciale de haut niveau, c\'est un égocentrique playboy qui méprise les femmes ; et Petra une superstar arrogante et ingrate qui méprise les hommes et ses collègues. Le péché rassemble ces deux être pour leur apprendre l\'intégrité, l\'honnêteté et le respect en échangeant leurs corps. Ils vont faire face au danger, à des difficultés et à des obstacles", "statut": "À brancher", "note": "Fiche référencée depuis Elisa (ta source). Les épisodes seront branchés via les chaînes et plateformes officielles (Viki, KOCOWA+, KBS World, SBS World, iQIYI, WeTV…) — pas encore dans le lecteur, aucune vidéo inventée.", "affiche": "https://static.wixstatic.com/media/e3c8e8_17c0d34f8b1f403cbde8124d746f6771~mv2.jpg/v1/fill/w_848,h_456,al_c/e3c8e8_17c0d34f8b1f403cbde8124d746f6771~mv2.jpg", "categorie": "ASIA", "episodes": []}, {"id": "likit-ruk", "titre": "Likit Ruk", "titre_fr": "La Princesse Héritière", "titre_en": "The Crown Princess", "annees": "2018", "chaine": "Thaïlandais", "genre": ["Drame"], "casting": "", "synopsis": "Une princesse d\'un petit pays, Princesse Alice Madelaine Thereza Phillipe, est en danger après son couronnement. Pour la protéger, elle est envoyée secrètement en Thaïlande, où un officier de la marine, Lieutenant-Commandant Dawin Samuthyakorn, est chargé de la protéger. Pour sa propre sécurité, Princesse Alice accepte de se faire passer pour la femme du Lieutenant-Commandant Dawin, et change alor", "statut": "À brancher", "note": "Fiche référencée depuis Elisa (ta source). Les épisodes seront branchés via les chaînes et plateformes officielles (Viki, KOCOWA+, KBS World, SBS World, iQIYI, WeTV…) — pas encore dans le lecteur, aucune vidéo inventée.", "affiche": "https://static.wixstatic.com/media/13d279_ff7d4c8397464d03a66c14f6b9db22cf~mv2.png/v1/fill/w_900,h_675,al_c/13d279_ff7d4c8397464d03a66c14f6b9db22cf~mv2.png", "categorie": "ASIA", "episodes": []}, {"id": "miss-in-kiss", "titre": "Miss in Kiss", "titre_fr": "Baiser Manqué", "titre_en": "Miss in Kiss", "annees": "2016", "chaine": "Taïwanais", "genre": ["Drame"], "casting": "", "synopsis": "Après un tremblement de terre qui détruit la maison de Yue Qin, son père et elle s\'installent avec la famille de l\'ami de celui-ci, oncle Ah Li. À sa surprise, cet oncle et sa gentille et aimable femme sont les parents de son camarade d\'école froid et éloigné Jiang Zhi Shu, un génie avec un QI de 200, qui peu de temps auparavant l\'avait rejetée sans espoir. La proximité lui donnera-t-elle une seco", "statut": "À brancher", "note": "Fiche référencée depuis Elisa (ta source). Les épisodes seront branchés via les chaînes et plateformes officielles (Viki, KOCOWA+, KBS World, SBS World, iQIYI, WeTV…) — pas encore dans le lecteur, aucune vidéo inventée.", "affiche": "https://static.wixstatic.com/media/e3c8e8_d67218716ed74f95b936ad9e231994a2~mv2.jpg/v1/fill/w_700,h_355,al_c/e3c8e8_d67218716ed74f95b936ad9e231994a2~mv2.jpg", "categorie": "ASIA", "episodes": []}, {"id": "secret-garden-th", "titre": "Secret Garden", "titre_fr": "Jardin Secret", "titre_en": null, "annees": "2019", "chaine": "Thaïlande", "genre": ["Drame"], "casting": "", "synopsis": "Un PDG arrogant et excentrique et une cascadeuse pauvre et humble échangent leurs corps après une étrange séquence d\'événements. \u200b PS : Il s\'agit de l\'adaptation de la série coréenne du même nom disponible sur Netflix \u200b", "statut": "À brancher", "note": "Fiche référencée depuis Elisa (ta source). Les épisodes seront branchés via les chaînes et plateformes officielles (Viki, KOCOWA+, KBS World, SBS World, iQIYI, WeTV…) — pas encore dans le lecteur, aucune vidéo inventée.", "affiche": "https://static.wixstatic.com/media/e3c8e8_b8f70b4d765d48f5a706c77294774e55~mv2.jpg/v1/fill/w_578,h_577,al_c/e3c8e8_b8f70b4d765d48f5a706c77294774e55~mv2.jpg", "categorie": "ASIA", "episodes": []}, {"id": "the-rising-sun", "titre": "The Rising Sun", "titre_fr": "Le Soleil Levant", "titre_en": null, "annees": "2014", "chaine": "Thaïlande", "genre": ["Drame"], "casting": "", "synopsis": "Ryu et Mayumi se sont fiancés alors même que cette dernière était très jeune. Ryu, craignant que son amour pour elle puisse représenter une faiblesse, comme Prawdao l\'avait été pour Takeshi, l\'a délaissée pendant de nombreuses années. Mais maintenant qu\'elle semble lui échapper, il revient en force pour clamer son amour pour elle et la faire sienne, alors même que des problèmes surgissent au sein ", "statut": "À brancher", "note": "Fiche référencée depuis Elisa (ta source). Les épisodes seront branchés via les chaînes et plateformes officielles (Viki, KOCOWA+, KBS World, SBS World, iQIYI, WeTV…) — pas encore dans le lecteur, aucune vidéo inventée.", "affiche": "https://static.wixstatic.com/media/e3c8e8_de623e6aaffd493a9e2ef0ffbcf4af9d~mv2.jpg/v1/fill/w_1825,h_898,al_c/e3c8e8_de623e6aaffd493a9e2ef0ffbcf4af9d~mv2.jpg", "categorie": "ASIA", "episodes": []}, {"id": "my-girl-th", "titre": "My Girl", "titre_fr": "Ma Copine", "titre_en": null, "annees": "2018", "chaine": "Thaïlandais", "genre": ["Drame"], "casting": "", "synopsis": "Il s\'agit d\'un remake thaïlandais du drama coréen « My Girl ». Linin fait toutes sortes de petits boulots pour rembourser les dettes de son père. Le grand-père de Purith est gravement malade et il a recherché en vain sa fille et sa petite-fille disparues. Purith demande à Linin de se faire passer pour sa cousine disparu afin d\'exaucer les dernières volontés de son grand-père pendant qu\'il recherch", "statut": "À brancher", "note": "Fiche référencée depuis Elisa (ta source). Les épisodes seront branchés via les chaînes et plateformes officielles (Viki, KOCOWA+, KBS World, SBS World, iQIYI, WeTV…) — pas encore dans le lecteur, aucune vidéo inventée.", "affiche": "https://static.wixstatic.com/media/e3c8e8_620602d3a471451d801dd6b3489da918~mv2.jpg/v1/fill/w_780,h_439,al_c/e3c8e8_620602d3a471451d801dd6b3489da918~mv2.jpg", "categorie": "ASIA", "episodes": []}];\nconst app=document.getElementById(\'app\');\nASIA_SEED.forEach(s=>{if(!SERIES3.some(x=>x.id===s.id))SERIES3.push(s);}); const byId={}; SERIES3.forEach(s=>byId[s.id]=s);\nfunction esc(s){return String(s??\'\').replace(/[&<>"\']/g,c=>({\'&\':\'&amp;\',\'<\':\'&lt;\',\'>\':\'&gt;\',\'"\':\'&quot;\',"\'":\'&#39;\'}[c]));}\nfunction routes(){return location.hash.replace(/^#\\/?/,\'\').split(\'/\').filter(x=>x.length).map(decodeURIComponent);}\nfunction suivi(){try{return JSON.parse(localStorage.getItem(\'mm3-suivi\')||\'[]\');}catch(e){return[];}}\nfunction saveSuivi(a){try{localStorage.setItem(\'mm3-suivi\',JSON.stringify(a));}catch(e){}}\nfunction progress(){try{return JSON.parse(localStorage.getItem(\'mm3-progress\')||\'{}\');}catch(e){return{};}}\nfunction saveProgress(p){try{localStorage.setItem(\'mm3-progress\',JSON.stringify(p));}catch(e){}}\nfunction isSuivi(id){return suivi().indexOf(id)>=0;}\nfunction toggleSuivi(id){var a=suivi(),i=a.indexOf(id);if(i>=0)a.splice(i,1);else a.push(id);saveSuivi(a);}\nfunction eps(s){return (s.episodes||[]).slice().sort((a,b)=>(a.n||0)-(b.n||0));}\nfunction hasFR(e){return !!(e && (e.subfr || (e.lang && e.lang.fr)));}\nfunction resumeEp(s,n){var e=eps(s).find(x=>x.n===n);return e?e.resume||\'\':\'\';}\nfunction stopVideo(){\n  document.querySelectorAll(\'iframe[data-yt]\').forEach(f=>{try{f.src=\'about:blank\';}catch(e){} f.remove();});\n  var p=document.getElementById(\'player\'); if(p) p.innerHTML=\'\';\n  if(window.__mm3ccTimer){clearInterval(window.__mm3ccTimer);window.__mm3ccTimer=null;}\n}\nfunction navState(){\n  var r=routes()[0]||\'\';\n  document.querySelectorAll(\'[data-r]\').forEach(a=>{\n    var key=a.getAttribute(\'data-r\');\n    var on=(key===r) || (key===\'\' && (r===\'\'||r===\'voir\'||r===\'serie\'));\n    if(key===\'mes-series\'&&r===\'mes-series\')on=true;\n    a.classList.toggle(\'on\',on);\n  });\n}\nfunction card(s, badge){\n  var n=eps(s).length;\n  return \'<a class="card" href="#/serie/\'+esc(s.id)+\'"><div class="poster">\'+(badge?\'<span class="badge">\'+esc(badge)+\'</span>\':\'\')+\n    (s.affiche?\'<img loading="lazy" src="\'+esc(s.affiche)+\'" alt="">\':\'<div style="height:100%;display:grid;place-items:center;font-size:44px;font-weight:900;color:#8e8e96">\'+esc((s.titre||\'?\').charAt(0))+\'</div>\')+\'</div>\'+\n    \'<div class="t">\'+esc(s.titre)+\'</div><div class="m">\'+n+\' épisode\'+(n>1?\'s\':\'\')+(s.annees?\' · \'+esc(s.annees):\'\')+\'</div></a>\';\n}\nfunction row(title, list, href){\n  if(!list.length) return \'\';\n  return \'<div class="rowhead"><h2>\'+esc(title)+\'</h2>\'+(href?\'<a href="\'+href+\'">Tout voir</a>\':\'\')+\'</div>\'+\n    \'<div class="row">\'+list.map(s=>card(s, badgeOf(s))).join(\'\')+\'</div>\';\n}\nfunction badgeOf(s){ return (NOUVEAUTES_IDS||[]).indexOf(s.id)>=0 ? \'Nouveau\' : \'\'; }\nfunction heroSeries(){\n  return byId[\'karakuyu\'] || SERIES3.find(s=>s.statut===\'En cours\') || SERIES3[0];\n}\nfunction renderHome(){\n  var h=heroSeries(); var he=eps(h); var last=he.length?he[he.length-1].n:1;\n  var nouv=(NOUVEAUTES_IDS||[]).map(id=>byId[id]).filter(Boolean);\n  var encours=SERIES3.filter(s=>s.statut===\'En cours\');\n  var terminees=SERIES3.filter(s=>s.statut===\'Terminée\').sort((a,b)=>eps(b).length-eps(a).length);\n  var prog=progress(); var continuer=suivi().map(id=>byId[id]).filter(s=>s && prog[s.id] && prog[s.id] < eps(s).length);\n  var html=\'\';\n  html+=\'<section class="hero">\'+(h.affiche?\'<img class="bg" src="\'+esc(h.affiche)+\'" alt="">\':\'\')+\n    \'<div class="inner"><div class="kicker">Série du moment</div><h1>\'+esc(h.titre)+\'</h1>\'+\n    \'<div class="meta"><span class="match">\'+(hasFR(he[he.length-1])?\'FR\':\'\')+\'</span><span>\'+esc(h.annees||\'\')+\'</span><span>\'+esc(h.chaine||\'\')+\'</span><span>\'+eps(h).length+\' épisodes</span></div>\'+\n    \'<p>\'+esc(h.synopsis||\'\')+\'</p><div class="actions">\'+\n    \'<a class="btn" href="#/voir/\'+esc(h.id)+\'/\'+last+\'">Lecture</a>\'+\n    \'<a class="btn dark" href="#/serie/\'+esc(h.id)+\'">Plus d’infos</a></div></div></section>\';\n  html+=row(\'Continuer à regarder\', continuer);\n  html+=row(\'Nouveautés\', nouv, \'#/series\');\n  html+=row(\'Séries populaires\', POP_IDS.map(id=>byId[id]).filter(Boolean));\n  html+=row(\'En cours en ce moment\', encours);\n  html+=row(\'Séries terminées\', terminees.slice(0,18));\n  html+=row(\'Toutes les séries\', SERIES3.slice().sort((a,b)=>String(a.titre).localeCompare(String(b.titre),\'fr\')), \'#/series\');\n  var asia=SERIES3.filter(s=>s.categorie===\'ASIA\'); if(asia.length) html+=row(\'Dramas asiatiques\', asia);\n  app.innerHTML=html;\n}\nfunction renderSeries(){\n  const tri=(a,b)=>String(a.titre).localeCompare(String(b.titre),\'fr\');\n  const turques=SERIES3.filter(s=>s.categorie!==\'ASIA\').sort(tri);\n  const asia=SERIES3.filter(s=>s.categorie===\'ASIA\').sort(tri);\n  app.innerHTML=\'<div class="wrap"><h1>Séries</h1><p class="lead">Deux univers bien séparés : les séries turques déjà branchées, et les dramas asiatiques référencés (épisodes en cours de branchement via les sources officielles).</p>\'+\n    \'<h2 style="margin-top:28px">Séries turques (\'+turques.length+\')</h2><div class="grid" style="margin-top:14px">\'+turques.map(s=>card(s,badgeOf(s))).join(\'\')+\'</div>\'+\n    \'<h2 style="margin-top:38px">Dramas asiatiques (\'+asia.length+\')</h2>\'+\n    (asia.length?\'<div class="grid" style="margin-top:14px">\'+asia.map(s=>card(s,\'\')).join(\'\')+\'</div>\':\'<div class="empty" style="margin-top:14px">Aucun drama asiatique référencé pour le moment.</div>\')+\'</div>\';\n}\nfunction renderDetail(id){\n  var s=byId[id]; if(!s){app.innerHTML=\'<div class="wrap"><h1>Série introuvable</h1><p class="lead">Cette série n’existe plus dans le catalogue.</p></div>\';return;}\n  var list=eps(s); var prog=progress()[id]||0; var next=prog && prog<list.length ? list[prog].n : (list.length?list[0].n:1);\n  var genres=Array.isArray(s.genre)?s.genre.join(\', \'):(s.genre||\'\');\n  var casting=Array.isArray(s.casting)?s.casting.join(\', \'):(s.casting||\'\');\n  var html=\'<section class="detailhero">\'+(s.affiche?\'<img class="bg" src="\'+esc(s.affiche)+\'" alt="">\':\'\')+\n    \'<div class="inner"><button class="backbtn" type="button" data-back>← Retour</button>\'+\n    \'<h1>\'+esc(s.titre)+\'</h1>\'+\n    (s.titre_fr?\'<p class="lead" style="margin:0">\'+esc(s.titre_fr)+\'</p>\':\'\')+\n    \'<div class="meta"><span class="match">\'+list.length+\' épisodes</span><span>\'+esc(s.annees||\'\')+\'</span><span>\'+esc(s.chaine||\'\')+\'</span><span>\'+esc(s.statut||\'\')+\'</span></div>\'+\n    \'<div class="meta">\'+(genres?\'<span class="pill">\'+esc(genres)+\'</span>\':\'\')+(casting?\'<span class="pill">\'+esc(casting)+\'</span>\':\'\')+\'</div>\'+\n    \'<p class="lead">\'+esc(s.synopsis||\'\')+\'</p>\'+\n    \'<div class="actions" style="display:flex;gap:10px;flex-wrap:wrap;margin-top:16px">\'+\n    (list.length?\'<a class="btn" href="#/voir/\'+esc(id)+\'/\'+next+\'">Lecture</a>\':\'<span class="pill">Épisodes en cours de branchement — chaînes officielles</span>\')+\n    \'<button class="btn dark" type="button" data-follow="\'+esc(id)+\'">\'+(isSuivi(id)?\'✓ Dans Mes séries\':\'+ Mes séries\')+\'</button></div></div></section>\';\n  html+=\'<div class="wrap" style="padding-top:10px"><h2>Épisodes</h2><div class="eps">\'+\n    list.map(e=>\'<a class="epbtn" href="#/voir/\'+esc(id)+\'/\'+e.n+\'">\'+e.n+(hasFR(e)?\'<span class="fr">FR</span>\':\'\')+\'</a>\').join(\'\')+\n    \'</div>\'+((s.note)?\'<p class="lead" style="margin-top:18px">\'+esc(s.note)+\'</p>\':\'\')+\'</div>\';\n  app.innerHTML=html;\n  bindBackFollow();\n}\nfunction bindBackFollow(){\n  document.querySelectorAll(\'[data-back]\').forEach(b=>b.addEventListener(\'click\',()=>history.back()));\n  document.querySelectorAll(\'[data-follow]\').forEach(b=>b.addEventListener(\'click\',()=>{toggleSuivi(b.getAttribute(\'data-follow\')); render();}));\n}\nfunction renderWatch(id,nStr){\n  var s=byId[id]; var n=parseInt(nStr||\'1\',10)||1;\n  if(!s){app.innerHTML=\'<div class="wrap"><h1>Série introuvable</h1></div>\';return;}\n  var list=eps(s); var ep=list.find(e=>e.n===n)||list[0]; if(!ep){app.innerHTML=\'<div class="wrap"><h1>Aucun épisode</h1></div>\';return;}\n  n=ep.n;\n  var p=progress(); p[id]=Math.max(p[id]||0, list.indexOf(ep)); saveProgress(p);\n  var prev=list[list.indexOf(ep)-1], next=list[list.indexOf(ep)+1];\n  var yt=\'https://www.youtube.com/embed/\'+encodeURIComponent(ep.id)+\'?rel=0&modestbranding=1&playsinline=1&cc_load_policy=1&cc_lang_pref=fr\';\n  var html=\'<div class="watchwrap"><button class="backbtn" type="button" data-back>← Retour</button>\'+\n    \'<h1 style="font-size:clamp(24px,4vw,40px)">\'+esc(s.titre)+\' — Épisode \'+n+\'</h1>\'+\n    \'<div class="meta"><span>\'+esc(s.chaine||\'\')+\'</span><span>\'+esc(s.annees||\'\')+\'</span>\'+(hasFR(ep)?\'<span class="pill">Sous-titres FR</span>\':\'\')+\'</div>\'+\n    \'<div class="playerbox" id="player"><iframe data-yt title="Lecteur vidéo" src="\'+yt+\'" allow="accelerometer; autoplay; encrypted-media; picture-in-picture" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe><div class="ccline" id="ccLine"></div></div>\'+\n    \'<div class="ccbar"><button class="ccbtn" id="ccBtn" type="button" aria-pressed="false">Sous-titres FR : arrêt</button>\'+\n    \'<span style="color:var(--mut)">Le bouton coupe aussi la piste du lecteur quand un fichier FR maison existe.</span></div>\'+\n    (ep.resume?\'<p class="lead" style="margin-top:16px">\'+esc(ep.resume)+\'</p>\':\'\')+\n    \'<div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:16px">\'+\n    (prev?\'<a class="btn dark" href="#/voir/\'+esc(id)+\'/\'+prev.n+\'">← Épisode \'+prev.n+\'</a>\':\'\')+\n    \'<a class="btn dark" href="#/serie/\'+esc(id)+\'">Tous les épisodes</a>\'+\n    (next?\'<a class="btn" href="#/voir/\'+esc(id)+\'/\'+next.n+\'">Épisode \'+next.n+\' →</a>\':\'\')+\n    \'</div><h2>Épisodes</h2><div class="eps">\'+list.map(e=>\'<a class="epbtn \'+(e.n===n?\'cur\':\'\')+\'" href="#/voir/\'+esc(id)+\'/\'+e.n+\'">\'+e.n+(hasFR(e)?\'<span class="fr">FR</span>\':\'\')+\'</a>\').join(\'\')+\'</div></div>\';\n  app.innerHTML=html;\n  bindBackFollow();\n  setupCC(s,ep);\n}\nfunction setupCC(s,ep){\n  var btn=document.getElementById(\'ccBtn\'), line=document.getElementById(\'ccLine\');\n  if(!btn) return;\n  var cues=null, timer=null, on=false;\n  function fmt(t){var h=Math.floor(t/3600),m=Math.floor(t%3600/60),ss=Math.floor(t%60);return (h?h+\':\':\'\')+String(m).padStart(2,\'0\')+\':\'+String(ss).padStart(2,\'0\');}\n  async function load(){\n    if(cues!==null||!ep.subfr) return;\n    try{\n      var urls=[ep.subfr, \'https://ma-minette-2.pages.dev/\'+String(ep.subfr).replace(/^\\//,\'\')];\n      for(var i=0;i<urls.length;i++){\n        try{var r=await fetch(urls[i]); if(r.ok){cues=await r.json(); break;}}catch(e){}\n      }\n      if(!cues) cues=[];\n    }catch(e){cues=[];}\n  }\n  function tick(){\n    if(!on||!cues||!cues.length) return;\n    // Démo v3 : sans accès direct au temps du lecteur externe, on affiche la première cue FR disponible comme repère.\n    line.textContent=cues[0].t||cues[0].text||\'Sous-titres FR\';\n    line.style.display=\'block\';\n  }\n  btn.addEventListener(\'click\',async function(){\n    on=!on; btn.setAttribute(\'aria-pressed\',on?\'true\':\'false\');\n    btn.textContent=on?\'Sous-titres FR : activés\':\'Sous-titres FR : arrêt\';\n    if(on){ await load(); tick(); if(timer)clearInterval(timer); timer=setInterval(tick,1000); window.__mm3ccTimer=timer; }\n    else{ line.style.display=\'none\'; if(timer)clearInterval(timer); }\n  });\n}\nfunction renderMesSeries(){\n  var list=suivi().map(id=>byId[id]).filter(Boolean);\n  var prog=progress();\n  app.innerHTML=\'<div class="wrap"><h1>Mes séries</h1><p class="lead">Tes séries suivies, dans ce navigateur.</p>\'+\n    (list.length?\'<div class="grid" style="margin-top:18px">\'+list.map(s=>{\n      var pr=prog[s.id]; var label=pr!==undefined && pr<eps(s).length ? \'Continuer · épisode \'+(pr+1) : eps(s).length+\' épisodes\';\n      return \'<a class="card" href="#/serie/\'+esc(s.id)+\'"><div class="poster">\'+(s.affiche?\'<img loading="lazy" src="\'+esc(s.affiche)+\'" alt="">\':\'<div style="height:100%;display:grid;place-items:center;font-size:44px;font-weight:900;color:#8e8e96">\'+esc((s.titre||\'?\').charAt(0))+\'</div>\')+\'</div><div class="t">\'+esc(s.titre)+\'</div><div class="m">\'+esc(label)+\'</div></a>\';\n    }).join(\'\')+\'</div>\'\n    :\'<div class="empty" style="margin-top:18px">Aucune série suivie pour l’instant.<br>Ouvre une série puis touche « + Mes séries ».</div>\')+\'</div>\';\n}\nfunction searchResults(q){\n  q=(q||\'\').toLowerCase();\n  if(!q) return SERIES3;\n  return SERIES3.filter(s=>JSON.stringify([s.titre,s.titre_fr,s.titre_en,s.chaine,s.genre,s.casting,s.annees]).toLowerCase().indexOf(q)>=0);\n}\nfunction renderRecherche(){\n  app.innerHTML=\'<div class="wrap"><h1>Recherche</h1><input class="searchbox" id="q" type="search" placeholder="Une série, un acteur, une chaîne…" autocomplete="off">\'+\n    \'<div id="res" style="margin-top:18px"></div></div>\';\n  var input=document.getElementById(\'q\'); var res=document.getElementById(\'res\');\n  function draw(){\n    var list=searchResults(input.value.trim());\n    res.innerHTML=list.length?\'<div class="grid">\'+list.map(s=>card(s,badgeOf(s))).join(\'\')+\'</div>\':\'<div class="empty">Aucun résultat.</div>\';\n  }\n  input.addEventListener(\'input\',draw); draw();\n  setTimeout(()=>{try{input.focus({preventScroll:true});}catch(e){}},30);\n}\nfunction render(){\n  stopVideo();\n  var r=routes();\n  if(r[0]===\'series\') renderSeries();\n  else if(r[0]===\'serie\') renderDetail(r[1]);\n  else if(r[0]===\'voir\') renderWatch(r[1],r[2]);\n  else if(r[0]===\'mes-series\') renderMesSeries();\n  else if(r[0]===\'recherche\') renderRecherche();\n  else renderHome();\n  navState();\n}\nwindow.addEventListener(\'hashchange\',()=>{render(); window.scrollTo(0,0);});\ndocument.getElementById(\'headSearch\').addEventListener(\'click\',()=>{location.hash=\'#/recherche\';});\nrender();\n</script>\n</body>\n</html>\n'

def load_json(path, default):
    try:
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, type(default)) else default
    except Exception:
        return default

def parse_array_after(path, marker):
    try:
        txt = open(path, encoding='utf-8').read()
    except Exception:
        return []
    i = txt.find(marker)
    if i < 0:
        return []
    try:
        arr, _e = json.JSONDecoder().raw_decode(txt[txt.index('[', i):])
        return arr if isinstance(arr, list) else []
    except Exception:
        return []

def parse_var_map(path, name):
    try:
        txt = open(path, encoding='utf-8').read()
    except Exception:
        return {}
    m = re.search(r'var ' + re.escape(name) + r'\s*=\s*', txt)
    if not m:
        return {}
    try:
        obj, _e = json.JSONDecoder().raw_decode(txt[txt.index('{', m.end()):])
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}

def eps_from_file(slug, old_eps):
    """Épisodes frais depuis donnees/<slug>-episodes.json (format track_one),
    en préservant résumé/sous-titres/langues déjà connus par numéro."""
    path = os.path.join(DATA, f'{slug}-episodes.json')
    frais = load_json(path, None)
    if not isinstance(frais, dict) or not frais:
        return old_eps or []
    old_by_n = {e.get('n'): e for e in (old_eps or []) if isinstance(e, dict)}
    out = []
    for k in sorted(frais.keys(), key=lambda x: int(x) if str(x).isdigit() else 9999):
        e = frais[k] or {}
        if not e.get('id'):
            continue
        n = int(k) if str(k).isdigit() else (e.get('n') or 0)
        old = old_by_n.get(n) or {}
        out.append({'n': n, 'id': e.get('id'), 'titre': e.get('titre') or old.get('titre') or '',
                    'duree': e.get('duree') or old.get('duree'),
                    'resume': old.get('resume') or '',
                    'subfr': e.get('subfr') or old.get('subfr'),
                    'lang': e.get('lang') or old.get('lang')})
    return out or (old_eps or [])

def applique_langues(cat):
    """donnees/langues-episodes.json : clés vidéo ou 'slug:n' -> {'fr': ...}."""
    diag = load_json(os.path.join(DATA, 'langues-episodes.json'), {})
    amorce = load_json(os.path.join(BASE, 'langues-episodes.json'), {})
    if isinstance(amorce, dict):
        for k, v in amorce.items():
            diag.setdefault(k, v)
    if not isinstance(diag, dict):
        return
    by_vid = {}
    for s in cat:
        for e in s.get('episodes') or []:
            if isinstance(e, dict) and e.get('id'):
                by_vid[e['id']] = (s, e)
    for cle, val in diag.items():
        fr = val.get('fr') if isinstance(val, dict) else None
        if not fr:
            continue
        cibles = []
        if cle in by_vid:
            cibles = [by_vid[cle]]
        elif ':' in str(cle):
            slug, _s, n = str(cle).partition(':')
            for s in cat:
                if s.get('id') == slug:
                    for e in s.get('episodes') or []:
                        if str(e.get('n')) == n:
                            cibles = [(s, e)]
        for _s, e in cibles:
            lang = e.get('lang') if isinstance(e.get('lang'), dict) else {}
            lang['fr'] = True
            e['lang'] = lang
            if isinstance(fr, str) and fr.endswith('.json'):
                e['subfr'] = fr

def main():
    os.makedirs(os.path.dirname(SITE), exist_ok=True)
    os.makedirs(DATA, exist_ok=True)
    cat = load_json(CATALOG, [])
    if not cat:
        cat = parse_array_after(SITE, 'const SERIES3 = ')
    if not cat:
        cat = parse_array_after(os.path.join(BASE, 'index.html'), 'const SERIES3 = ')
    aff_old = parse_var_map(SITE, 'AFFICHES')
    by_id = {}
    for s in cat:
        if isinstance(s, dict) and s.get('id'):
            by_id[s['id']] = s
            if not s.get('affiche') and aff_old.get(s['id']):
                s['affiche'] = aff_old[s['id']]
    # ajouts automatiques (Elisa / scanner / découverte)
    auto = load_json(os.path.join(DATA, 'auto-series.json'), [])
    if isinstance(auto, list):
        for a in auto:
            if not isinstance(a, dict) or not a.get('slug'):
                continue
            s = by_id.get(a['slug'])
            if s is None:
                s = {'id': a['slug'], 'episodes': []}
                cat.append(s); by_id[a['slug']] = s
            for k in ('titre', 'titre_fr', 'titre_en', 'annees', 'chaine', 'genre',
                      'casting', 'synopsis', 'statut', 'note'):
                if a.get(k):
                    s[k] = a[k]
            if a.get('affiche'):
                s['affiche'] = a['affiche']
            if a.get('added'):
                s['added'] = a['added']
            if a.get('maj'):
                s['maj'] = a['maj']
            if a.get('badge'):
                s['badge'] = a['badge']
    # épisodes frais pour toutes les séries disposant d'un fichier de suivi
    for s in cat:
        if isinstance(s, dict) and s.get('id'):
            s['episodes'] = eps_from_file(s['id'], s.get('episodes') or [])
    applique_langues(cat)
    # nouveautés : ajouts récents (45 j) sinon ancien bloc, sinon plus grosses séries
    auj = datetime.now().date()
    recents = []
    for s in cat:
        d = None
        for k in ('added', 'maj'):
            try:
                d = datetime.fromisoformat(str(s.get(k) or '')[:10]).date()
                break
            except Exception:
                d = None
        if d and (auj - d).days <= 45:
            recents.append((str(d), s['id']))
    recents.sort(reverse=True)
    nouv = [i for _d, i in recents[:10]]
    if len(nouv) < 5:
        anciennes = parse_array_after(SITE, 'const NOUVEAUTES_IDS = ')
        for i in anciennes:
            if i in by_id and i not in nouv:
                nouv.append(i)
            if len(nouv) >= 10:
                break
    if len(nouv) < 5:
        for s in sorted(cat, key=lambda x: len(x.get('episodes') or []), reverse=True):
            if s['id'] not in nouv:
                nouv.append(s['id'])
            if len(nouv) >= 10:
                break
    html = TEMPLATE.replace('__DATA_JSON__', json.dumps(cat, ensure_ascii=False, separators=(',', ':')).replace('</', '<' + chr(92) + '/'))
    html = html.replace('__NOUV_JSON__', json.dumps(nouv, ensure_ascii=False))
    with open(SITE, 'w', encoding='utf-8') as f:
        f.write(html)
    with open(CATALOG, 'w', encoding='utf-8') as f:
        json.dump(cat, f, ensure_ascii=False, indent=1)
    print('v3 : %d séries, %d épisodes, nouveautés %s' % (len(cat), sum(len(s.get('episodes') or []) for s in cat), ','.join(nouv[:5])))
    return 0

if __name__ == '__main__':
    sys.exit(main())
