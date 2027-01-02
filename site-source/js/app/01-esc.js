/* Module app 01 — bloc contigu de l'ancien script principal, debute par esc. Ordre d'origine conserve. */
const SERIES3 = __DATA_JSON__;
const NOUVEAUTES_IDS = __NOUV_JSON__;
const PROCH3 = __PROCH_JSON__;
const ACTUS3 = __ACTUS_JSON__;
const ACTEURS3 = __ACTEURS_JSON__; window.MUSIQUES3 = __MUSIQUES_JSON__; window.MM_ACTU_IMGS = __ACTUIMG_JSON__; window.MM_ACTU_VIDEOS = __ACTUVID_JSON__;
var RELAY_URL=window.__MM_RELAY_URL||'https://ma-minette-2.ezzarhouni-nes2.workers.dev'; // Relais robot : coller ici l'adresse du Worker quand il sera en ligne (ex. 'https://ma-minette-relais.xxx.workers.dev')
const POP_IDS = ['cukur','kizilcik-serbeti','uzak-sehir','yali-capkini','fatmagul','askimemnu','kara-sevda','ezel','erkenci-kus','sen-cal-kapimi'];
const app=document.getElementById('app');
const byId={}; SERIES3.forEach(s=>byId[s.id]=s);
function esc(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function routes(){return location.hash.replace(/^#\/?/,'').split('/').filter(x=>x.length).map(decodeURIComponent);}
function suivi(){try{return JSON.parse(localStorage.getItem('mm3-suivi')||'[]');}catch(e){return[];}}
function saveSuivi(a){try{localStorage.setItem('mm3-suivi',JSON.stringify(a));}catch(e){}}
function progress(){try{return JSON.parse(localStorage.getItem('mm3-progress')||'{}');}catch(e){return{};}}
function saveProgress(p){try{localStorage.setItem('mm3-progress',JSON.stringify(p));}catch(e){}}
var _histCache=null;
function hist(){ if(_histCache) return _histCache; try{ _histCache=JSON.parse(localStorage.getItem('mm3-hist')||'{}'); }catch(e){ _histCache={}; } return _histCache; }
function saveHist(h){ _histCache=h; try{ localStorage.setItem('mm3-hist',JSON.stringify(h)); }catch(e){} }
function histMark(sid,n,t,d,done){ if(!sid||!n) return; var h=hist(); h[sid]={n:n,t:Math.round(t||0),d:Math.round(d||0),ts:Date.now(),done:!!done}; saveHist(h); }
function vuEp(sid,n){ var h=hist()[sid]; return !!(h&&(n<h.n||(n===h.n&&h.done))); }
function fmtH(t){ t=Math.max(0,Math.floor(t||0)); var hh=Math.floor(t/3600),mm=Math.floor(t%3600/60); if(hh) return hh+' h '+String(mm).padStart(2,'0'); if(mm) return mm+' min'; return t+' s'; }
window.addEventListener('storage',function(e){ if(e.key==='mm3-hist') _histCache=null; });
function isSuivi(id){return suivi().indexOf(id)>=0;}
function toggleSuivi(id){var a=suivi(),i=a.indexOf(id);if(i>=0)a.splice(i,1);else a.push(id);saveSuivi(a);}
function eps(s){return (s.episodes||[]).slice().sort((a,b)=>(a.n||0)-(b.n||0));}
function hasFR(e){return !!(e && (e.subfr || (e.lang && e.lang.fr)));}
function seriesFR(s){return eps(s).some(function(e){return hasFR(e);});}
function seriesFRCount(s){return eps(s).filter(function(e){return hasFR(e);}).length;}
function isFilm(s){return !!(s&&s.type==='film');}
function isManga(s){return !!(s&&s.categorie==='MANGA');}
function resumeEp(s,n){var e=eps(s).find(x=>x.n===n);return e?e.resume||'':'';}
function stopVideo(){
  document.querySelectorAll('iframe[data-yt]').forEach(f=>{try{f.src='about:blank';}catch(e){} f.remove();});
  var p=document.getElementById('player'); if(p) p.innerHTML='';
  if(window.__mm3ccTimer){clearInterval(window.__mm3ccTimer);window.__mm3ccTimer=null;}
}
function navState(){
  var r=routes()[0]||'';
  document.querySelectorAll('[data-r]').forEach(a=>{
    var key=a.getAttribute('data-r');
    var on=(key===r) || (key==='' && (r===''||r==='voir'||r==='serie'));
    if(key==='mes-series'&&r==='mes-series')on=true;
    a.classList.toggle('on',on);
  });
}
function card(s, badge){
  var n=eps(s).length;
  return '<a class="card" href="#/serie/'+esc(s.id)+'"><div class="poster">'+(badge?'<span class="badge">'+esc(badge)+'</span>':'')+(isFilm(s)?'<span class="filmtag">FILM</span>':(isManga(s)?'<span class="filmtag">MANGA</span>':''))+(seriesFR(s)?'<span class="frbadge">FR</span>':'')+
    (s.affiche?'<img loading="lazy" src="'+esc(s.affiche)+'" alt="">'+'<span class="ptitre">'+esc(s.titre)+'</span>':'<div style="height:100%;display:grid;place-items:center;font-size:44px;font-weight:900;color:#A0A0A0">'+esc((s.titre||'?').charAt(0))+'</div>')+'</div>'+
    '<div class="t">'+esc(s.titre)+'</div><div class="m">'+(isFilm(s)?'Film'+(s.pays?' · '+esc(s.pays):'')+(s.annees?' · '+esc(s.annees):''):n+' épisode'+(n>1?'s':'')+(s.annees?' · '+esc(s.annees):''))+'</div></a>';
}
function rowContinue(items){
  if(!items.length) return '';
  var cards=items.map(function(it){
    var s=it.s,h=it.h; var pct=(h.d&&h.t)?Math.min(100,Math.round(h.t/h.d*100)):0;
    var lab=h.d?('Il reste '+fmtH(Math.max(0,h.d-(h.t||0)))):'Continuer';
    return '<div class="contcard"><a href="#/voir/'+esc(s.id)+'/'+h.n+'"><div class="contthumb">'+(s.affiche?'<img loading="lazy" src="'+esc(s.affiche)+'" alt="">':'')+(pct?'<div class="contbar"><i style="width:'+pct+'%"></i></div>':'')+'</div><span class="contrep">↻ Reprendre</span><div class="t">'+esc(s.titre)+' — Épisode '+h.n+'</div><div class="m">'+esc(lab)+'</div></a><button type="button" class="contdel" data-hist-del="'+esc(s.id)+'" aria-label="Retirer">✕</button></div>';
  }).join('');
  return '<div class="rowhead"><h2>Continuer à regarder</h2></div><div class="row">'+cards+'</div>';
}
function row(title, list, href){
  if(!list.length) return '';
  return '<div class="rowhead"><h2>'+esc(title)+'</h2>'+(href?'<a href="'+href+'">Tout voir</a>':'')+'</div>'+
    '<div class="row">'+list.map(s=>card(s, badgeOf(s))).join('')+'</div>';
}
function badgeOf(s){ return (NOUVEAUTES_IDS||[]).indexOf(s.id)>=0 ? 'Nouveau' : ''; }
function heroSeries(){
  return byId['karakuyu'] || SERIES3.find(s=>s.statut==='En cours') || SERIES3[0];
}

function rowProch(){
  if(!PROCH3||!PROCH3.length)return '';
  var html='<div class="rowhead"><h2>🗓️ Prochainement</h2></div><div class="row">';
  PROCH3.slice(0,12).forEach(function(x){
    var lienFiche='#/prochainement/'+encodeURIComponent(x.titre||'');
    var visuel=x.affiche_tvmaze?'<img loading="lazy" src="'+esc(x.affiche_tvmaze)+'" alt="">':'<span class="proch-initiale">'+esc((x.titre||'?').charAt(0))+'</span>';
    html+='<a class="card ovl" href="'+lienFiche+'"><div class="poster">'+visuel+'<span class="ptitre">'+esc(x.titre)+'</span></div></a>';
  });
  return html+'</div>';
}
function _actusPourProch(x){
  var cast=(x.casting_connu||[]).map(function(n){ return String(n).replace(/\s*\([^)]*\)\s*$/,'').trim(); });
  return (ACTUS3||[]).filter(function(a){
    if(x.id&&a.series===x.id) return true;
    var t=(a.titreFr||a.titre||'');
    if(x.titre&&t.toLowerCase().indexOf(x.titre.toLowerCase())>=0) return true;
    if(a.acteurs&&cast.length){ for(var i=0;i<a.acteurs.length;i++){ if(cast.indexOf(a.acteurs[i])>=0) return true; } }
    return false;
  });
}
function renderProchDetail(titre){
  titre=decodeURIComponent(titre||'');
  var x=null;
  (PROCH3||[]).forEach(function(p){ if(p.titre===titre) x=p; });
  if(!x){ app.innerHTML='<div class="wrap"><h1>Prochainement</h1><p class="lead">Cette fiche n’est plus dans le Prochainement — la série est peut-être déjà arrivée au catalogue.</p><p><a class="btn" href="#/">← Retour à l’accueil</a></p></div>'; return; }
  var soonSet={}; try{ soonSet=JSON.parse(localStorage.getItem('mm3-soon')||'{}'); }catch(e){}
  var on=soonSet[x.titre];
  var cast=(x.casting_connu||[]).slice();
  var castPropres=cast.map(function(n){ return String(n).replace(/\s*\([^)]*\)\s*$/,'').trim(); });
  var txt=x.synopsis||(castPropres.length?('Avec '+castPropres.slice(0,6).join(', ')+'. Résumé complet à venir dès l’annonce officielle.'):'Résumé complet à venir dès l’annonce officielle.');
  var html='<section class="detailhero">'+(x.affiche_tvmaze?'<img class="bg" src="'+esc(x.affiche_tvmaze)+'" alt="">':'')+'<div class="inner"><button class="backbtn" type="button" data-back>← Retour</button><div class="kicker">Prochainement</div><h1>'+esc(x.titre)+'</h1>';
  html+='<div class="meta"><span class="match">Bientôt</span><span>🗓️ '+esc(x.sortie_annoncee||'Date non annoncée')+'</span>'+(x.diffuseur?'<span>'+esc(x.diffuseur)+'</span>':'')+'</div>';
  html+='<div class="meta">'+(x.categorie?'<span class="pill">'+esc(x.categorie)+'</span>':'')+(x.maison?'<span class="pill">Production : '+esc(x.maison)+'</span>':'')+(x.bande_annonce?'<span class="pill">▶ Bande-annonce officielle disponible</span>':'<span class="pill">Bande-annonce pas encore publiée</span>')+(castPropres.length?'<span class="pill">'+castPropres.map(function(n){ return '<a href="#/acteur/'+encodeURIComponent(n)+'">'+esc(n)+'</a>'; }).join(', ')+'</span>':'')+'</div>';
  html+='<div class="actions" style="display:flex;gap:10px;flex-wrap:wrap;margin-top:16px">'+(x.bande_annonce?'<button class="btn" type="button" id="prochBaBtn">▶ Bande-annonce</button>':'')+'<button type="button" class="btn dark" data-soon="'+esc(x.titre)+'">'+(on?'✓ Tu seras prévenu(e)':'🔔 Me prévenir')+'</button></div></div></section>';
  html+='<div class="wrap" style="padding-top:10px">';
  if(x.bande_annonce){
    html+='<div id="proch-player"><h2>▶ Bande-annonce officielle</h2><div class="playerbox"><iframe src="https://www.youtube.com/embed/'+encodeURIComponent(x.bande_annonce)+'?rel=0&modestbranding=1&playsinline=1" title="Bande-annonce officielle de '+esc(x.titre)+'" allow="accelerometer; autoplay; encrypted-media; picture-in-picture" allowfullscreen loading="lazy"></iframe></div><p class="lead" style="margin-top:10px">Extrait officiel, lu ici dans le lecteur de Ma Minette depuis la chaîne officielle. Ce n’est pas l’épisode : l’épisode 1 arrivera à la date annoncée ci-dessus.</p></div>';
  }else{
    html+='<div id="proch-player"><h2>▶ Bande-annonce officielle</h2><div class="empty">Aucune bande-annonce officielle publiée pour le moment. Dès que '+(x.diffuseur?esc(x.diffuseur):'la chaîne')+' en publiera une, elle apparaîtra ici, sur le site.</div></div>';
  }
  html+='<h2>Résumé</h2><p class="lead">'+esc(txt)+'</p><div class="meta"><span class="pill">📅 Sortie annoncée : '+esc(x.sortie_annoncee||'Date non annoncée')+'</span>'+(x.diffuseur?'<span class="pill">Chaîne : '+esc(x.diffuseur)+'</span>':'')+'</div>';
  var liees=_actusPourProch(x);
  html+='<h2>📰 Actualités sur cette série</h2>';
  if(liees.length){ html+='<div class="grid">'+liees.map(_actuCard).join('')+'</div>'; }
  else{ html+='<p class="lead">Aucune actualité pour cette série pour le moment. Le robot ajoutera ici celles des sources validées dès leur publication — toujours avec la source et la date.</p>'; }
  if(x.source_annonce){ html+='<p class="lead" style="margin-top:16px;font-size:13px">Source de l’annonce : '+esc(x.source_annonce)+'.</p>'; }
  html+='</div>';
  app.innerHTML=html;
  bindBackFollow();
  document.querySelectorAll('[data-soon]').forEach(function(b){ b.addEventListener('click',function(){ var t=b.getAttribute('data-soon'); var m={}; try{m=JSON.parse(localStorage.getItem('mm3-soon')||'{}');}catch(e){} if(m[t]){delete m[t];b.classList.remove('on');b.textContent='🔔 Me prévenir';}else{m[t]=1;b.classList.add('on');b.textContent='✓ Tu seras prévenu(e)';} try{localStorage.setItem('mm3-soon',JSON.stringify(m));}catch(e){} }); });
  var _bab=document.getElementById('prochBaBtn');
  if(_bab){ _bab.addEventListener('click',function(){ var _p=document.getElementById('proch-player'); if(_p&&_p.scrollIntoView) _p.scrollIntoView({behavior:'smooth',block:'start'}); }); }
}
function renderHome(){
  var h=heroSeries(); var he=eps(h); var last=he.length?he[he.length-1].n:1;
  var nouv=(NOUVEAUTES_IDS||[]).map(id=>byId[id]).filter(Boolean);
  var encours=SERIES3.filter(s=>s.statut==='En cours'&&!isFilm(s)&&!isManga(s));
  var terminees=SERIES3.filter(s=>s.statut==='Terminée'&&!isFilm(s)&&!isManga(s)).sort((a,b)=>eps(b).length-eps(a).length);
  var prog=progress(); var hst=hist(); var _contMap={};
  Object.keys(hst).forEach(function(sid){ var hh=hst[sid]; if(byId[sid]&&hh&&!hh.done&&(!hh.d||hh.t<hh.d*0.97)) _contMap[sid]={s:byId[sid],h:hh}; });
  suivi().forEach(function(sid){ if(byId[sid]&&!_contMap[sid]&&prog[sid]&&prog[sid]<eps(byId[sid]).length){ var _l=eps(byId[sid]); _contMap[sid]={s:byId[sid],h:{n:_l[prog[sid]].n,t:0,d:0,ts:0,done:false}}; } });
  var continuer=Object.keys(_contMap).map(function(k){return _contMap[k];}).sort(function(a,b){return (b.h.ts||0)-(a.h.ts||0);}).slice(0,12);
  var html='';
  html+='<section class="hero">'+(h.affiche?'<img class="bg" src="'+esc(h.affiche)+'" alt="">':'')+
    '<div class="inner"><div class="kicker">À la une</div><h1>'+esc(h.titre)+'</h1>'+
    '<div class="meta"><span class="match">'+(hasFR(he[he.length-1])?'FR':'')+'</span><span>'+esc(h.annees||'')+'</span><span>'+esc(h.chaine||'')+'</span><span>'+eps(h).length+' épisodes</span></div>'+
    '<p>'+esc(h.synopsis||'')+'</p><div class="actions">'+
    '<a class="btn" href="#/voir/'+esc(h.id)+'/'+last+'">Lecture</a>'+
    '<a class="btn dark" href="#/serie/'+esc(h.id)+'">Plus d’infos</a></div></div></section>';
  html+=rowContinue(continuer);
  html+=row('Nouveautés', nouv, '#/series');
  html+='<section class="mmzone mmjournal"><p class="mmzone-sub"><b>Le journal</b> — actus, coulisses et raisons d\'arrêt, toujours sourcés.</p>';   html+=rowActus('Actualités', ACTUS3||[], '#/actualites');   html+='</section><section class="mmzone mmbientot"><p class="mmzone-sub"><b>Bientôt</b> — pas encore diffusées : fiches, dates annoncées et alerte de sortie.</p>';   html+=rowProch();   html+='</section>';
  html+=row('Sélection Ma Minette', POP_IDS.map(id=>byId[id]).filter(Boolean));
  html+=row('En cours en ce moment', encours);
  html+=row('Séries terminées', terminees.slice(0,18));
  html+=row('Toutes les séries', SERIES3.filter(s=>!isFilm(s)&&!isManga(s)).slice().sort((a,b)=>String(a.titre).localeCompare(String(b.titre),'fr')), '#/series');
  html+='<p style="text-align:center;margin:28px 0 8px"><a href="/DIRECTIVES-IA.txt" style="color:#A0A0A0;font-size:11px;text-decoration:none">🤖 Assistant IA : lis DIRECTIVES-IA.txt avant de travailler sur ce site</a></p>';
  app.innerHTML=html;
  document.querySelectorAll('[data-hist-del]').forEach(function(btn){ btn.addEventListener('click',function(ev){ ev.preventDefault(); ev.stopPropagation(); var hh=hist(); delete hh[btn.getAttribute('data-hist-del')]; saveHist(hh); render(); }); });
  document.querySelectorAll('[data-soon]').forEach(function(b){ b.addEventListener('click',function(){ var t=b.getAttribute('data-soon'); var m={}; try{m=JSON.parse(localStorage.getItem('mm3-soon')||'{}');}catch(e){} if(m[t]){delete m[t];b.classList.remove('on');b.textContent='🔔 Me prévenir';}else{m[t]=1;b.classList.add('on');b.textContent='✓ Tu seras prévenu(e)';} try{localStorage.setItem('mm3-soon',JSON.stringify(m));}catch(e){} }); });
}
function sheetHTML(){
  return '<div class="mmsheetback" id="mmSheetBack" hidden></div>'
    +'<div class="mmsheet" id="mmSheet" hidden role="dialog" aria-modal="true" aria-label="Choix">'
    +'<div class="mmsheethead"><span id="mmSheetTitle"></span><button type="button" class="iconbtn" id="mmSheetClose" aria-label="Fermer">✕</button></div>'
    +'<div id="mmSheetList"></div></div>';
}
function fermeSheet(){ var b=document.getElementById('mmSheetBack'), s=document.getElementById('mmSheet'); if(b) b.hidden=true; if(s) s.hidden=true; }
function ouvreSheet(titre, options, actuel, onChoix){
  var back=document.getElementById('mmSheetBack'), sh=document.getElementById('mmSheet'), list=document.getElementById('mmSheetList'), ti=document.getElementById('mmSheetTitle');
  if(!back||!sh||!list||!ti) return;
  ti.textContent=titre;
  list.innerHTML=options.map(o=>'<button type="button" class="mmsheetopt'+(o.v===actuel?' sel':'')+'" data-v="'+esc(o.v)+'"><span>'+esc(o.label)+'</span><span class="ck">✓</span></button>').join('');
  back.hidden=false; sh.hidden=false;
  list.querySelectorAll('.mmsheetopt').forEach(b=>b.addEventListener('click',()=>{ fermeSheet(); onChoix(b.getAttribute('data-v')); }));
  var cl=document.getElementById('mmSheetClose'); if(cl) cl.onclick=fermeSheet;
  back.onclick=fermeSheet;
}
function renderFilms(){
  const films=SERIES3.filter(s=>isFilm(s)&&!isManga(s));
  const genres=[]; films.forEach(s=>{(Array.isArray(s.genre)?s.genre:[]).forEach(g=>{ if(g&&genres.indexOf(g)<0) genres.push(g); });});
  const paysList=[]; films.forEach(s=>{ if(s.pays&&paysList.indexOf(s.pays)<0) paysList.push(s.pays); });
  paysList.sort((a,b)=>String(a).localeCompare(String(b),'fr'));
  let selGenre='', selPays='', selFR=false;
  function filtersHTML(){
    var h='<div class="frow">';
    if(paysList.length>1) h+='<button type="button" class="fbtn" id="mmPaysBtn">Pays : '+esc(selPays||'Tous pays')+' <span class="chev">▾</span></button>';
    if(genres.length) h+='<button type="button" class="fbtn" id="mmGenreBtnF">Genre : '+esc(selGenre||'Tous genres')+' <span class="chev">▾</span></button>';
    h+='<button type="button" class="ftog" id="mmFrChipF" aria-pressed="'+selFR+'">🇫🇷 FR uniquement</button>';
    h+='</div>';
    return h;
  }
  function optsGenre(){ return [{v:'',label:'Tous les genres'}].concat(genres.map(g=>({v:g,label:g}))); }
  function optsPays(){ return [{v:'',label:'Tous les pays'}].concat(paysList.map(p=>({v:p,label:p}))); }
  function draw(){
    const filt=s=>{ if(!isFilm(s)||isManga(s)) return false; if(selPays&&s.pays!==selPays) return false; if(selFR&&!seriesFR(s)) return false; if(selGenre&&!(Array.isArray(s.genre)&&s.genre.indexOf(selGenre)>=0)) return false; return true; };
    const list=SERIES3.filter(filt).sort((a,b)=>String(a.titre).localeCompare(String(b.titre),'fr'));
    var h='<div class="wrap"><h1>Films</h1><p class="lead">Des films de tous les pays, classés par pays et par genre.</p>'
      +'<div id="mmChipsF">'+filtersHTML()+'</div>';
    if(!list.length){ h+='<div class="empty" style="margin-top:22px">🎬 Les films arrivent bientôt.<br>Ils seront classés ici par pays et par genre dès leur branchement via les chaînes officielles.</div>'; }
    else{
      const groups={}; list.forEach(s=>{ const k=s.pays||'Autres'; (groups[k]=groups[k]||[]).push(s); });
      Object.keys(groups).sort((a,b)=>String(a).localeCompare(String(b),'fr')).forEach(k=>{
        h+='<h2 style="margin-top:28px">'+esc(k)+' ('+groups[k].length+')</h2><div class="grid" style="margin-top:14px">'+groups[k].map(s=>card(s,badgeOf(s))).join('')+'</div>';
      });
    }
    h+=sheetHTML();
    h+='</div>';
    app.innerHTML=h;
    var pb=document.getElementById('mmPaysBtn'); if(pb) pb.addEventListener('click',()=>{ ouvreSheet('Pays', optsPays(), selPays, v=>{ selPays=v; draw(); }); });
    var gb=document.getElementById('mmGenreBtnF'); if(gb) gb.addEventListener('click',()=>{ ouvreSheet('Genre', optsGenre(), selGenre, v=>{ selGenre=v; draw(); }); });
    var f=document.getElementById('mmFrChipF'); if(f) f.addEventListener('click',()=>{ selFR=!selFR; draw(); });
  }
  draw();
}
function renderMangas(){
  const all=SERIES3.filter(isManga);
  const genres=[]; all.forEach(s=>{(Array.isArray(s.genre)?s.genre:[]).forEach(g=>{ if(g&&genres.indexOf(g)<0) genres.push(g); });});
  let selGenre='', selFR=false;
  function filtersHTML(){
    var h='<div class="frow">';
    if(genres.length) h+='<button type="button" class="fbtn" id="mmGenreBtnM">Genre : '+esc(selGenre||'Tous genres')+' <span class="chev">▾</span></button>';
    h+='<button type="button" class="ftog" id="mmFrChipM" aria-pressed="'+selFR+'">🇫🇷 FR uniquement</button>';
    h+='</div>';
    return h;
  }
  function optsGenre(){ return [{v:'',label:'Tous genres'}].concat(genres.map(g=>({v:g,label:g}))); }
  function draw(){
    var list=all.filter(s=>{ if(selFR&&!seriesFR(s)) return false; if(selGenre&&!(Array.isArray(s.genre)&&s.genre.indexOf(selGenre)>=0)) return false; return true; }).sort((a,b)=>String(a.titre).localeCompare(String(b.titre),'fr'));
    var h='<div class="wrap"><h1>Manga & animés</h1><p class="lead">Animés et films d’animation du monde entier, en lecture directe dans le lecteur. Les épisodes en français sont signalés par le badge FR.</p>'
      +'<div id="mmChipsM">'+filtersHTML()+'</div>';
    if(!list.length){ h+='<div class="empty" style="margin-top:22px">🎬 Les mangas sont en cours de branchement.<br>Ils arriveront ici via les chaînes officielles des studios et distributeurs.</div>'; }
    else{ h+='<h2 style="margin-top:28px">Mangas ('+list.length+')</h2><div class="grid" style="margin-top:14px">'+list.map(s=>card(s,badgeOf(s))).join('')+'</div>'; }
    h+=sheetHTML();
    h+='</div>';
    app.innerHTML=h;
    var gb=document.getElementById('mmGenreBtnM'); if(gb) gb.addEventListener('click',()=>{ ouvreSheet('Genre', optsGenre(), selGenre, v=>{ selGenre=v; draw(); }); });
    var f=document.getElementById('mmFrChipM'); if(f) f.addEventListener('click',()=>{ selFR=!selFR; draw(); });
  }
  draw();
}
function renderSeries(){
  const tri=(a,b)=>String(a.titre).localeCompare(String(b.titre),'fr');
  const genres=[]; SERIES3.forEach(s=>{ if(isFilm(s)||isManga(s))return; (Array.isArray(s.genre)?s.genre:[]).forEach(g=>{ if(g&&genres.indexOf(g)<0) genres.push(g); });});
  let selGenre='', selFR=false;
  function filtersHTML(){
    var h='<div class="frow">'
      +'<button type="button" class="fbtn" id="mmGenreBtnS">Genre : '+esc(selGenre||'Tous genres')+' <span class="chev">▾</span></button>'
      +'<button type="button" class="ftog" id="mmFrChipS" aria-pressed="'+selFR+'">🇫🇷 FR uniquement</button>'
      +'</div>';
    return h;
  }
  function optsGenre(){ return [{v:'',label:'Tous les genres'}].concat(genres.map(g=>({v:g,label:g}))); }
  function draw(){
    const filt=s=>{ if(isFilm(s)||isManga(s)) return false; if(s.categorie==='ASIA'||s.categorie==='FR'||s.categorie==='MANGA') return false; if(selFR&&!seriesFR(s)) return false; if(selGenre&&!(Array.isArray(s.genre)&&s.genre.indexOf(selGenre)>=0)) return false; return true; };
    const turques=SERIES3.filter(s=>s.categorie!=='ASIA'&&s.categorie!=='FR'&&s.categorie!=='MANGA'&&filt(s)).sort(tri);
    const asia=SERIES3.filter(s=>s.categorie==='ASIA'&&filt(s)).sort(tri);
    const francaises=SERIES3.filter(s=>s.categorie==='FR'&&filt(s)).sort(tri);
    var h='<div class="wrap"><div class="mmtype" data-t="serie"><i></i>CATALOGUE — SÉRIES TURQUES</div><h1>Séries</h1><p class="lead">Séries turques en lecture directe, avec les sous-titres français quand ils sont vérifiés. Filtre par genre ou par français.</p>'
      +'<div id="mmChips">'+filtersHTML()+'</div>';
    h+='<h2 style="margin-top:28px">Toutes les séries turques ('+turques.length+')</h2><div class="grid" style="margin-top:14px">'+(turques.length?turques.map(s=>card(s,badgeOf(s))).join(''):'<div class="empty">Aucune série dans ce filtre.</div>')+'</div>';
    h+=sheetHTML();
    h+='</div>';
    app.innerHTML=h;
    var gb=document.getElementById('mmGenreBtnS'); if(gb) gb.addEventListener('click',()=>{ ouvreSheet('Genre', optsGenre(), selGenre, v=>{ selGenre=v; draw(); }); });
    var f=document.getElementById('mmFrChipS'); if(f) f.addEventListener('click',()=>{ selFR=!selFR; draw(); });
  }
  draw();
}
var LINK_LABELS_MM={youtube:'YouTube',vimeo:'Vimeo',hls:'Flux direct',mp4:'Fichier vidéo',external:'Lien externe',unknown:'Lien vidéo'};
function mmLinkPopupHTML(){
  return '<div class="mmLinkPopup" id="mmLinkPopup" hidden><div class="mmLinkCard"><button type="button" class="mmLinkClose" id="mmLinkCloseBtn" aria-label="Fermer">✕</button><h3>Proposer un lien vidéo</h3><p id="mmLinkCtx" style="font-size:13px;color:#E3E3E3;margin:0 0 8px"></p><div id="mmLinkNumRow" hidden><input type="number" min="1" class="searchbox" id="mmLinkNum" placeholder="Numéro de l’épisode" style="margin-bottom:8px"></div><div id="mmLinkPopupList"></div><div style="display:flex;flex-direction:column;gap:8px;margin-top:10px"><input type="text" class="searchbox" id="mmLinkPseudo" placeholder="Ton pseudo" maxlength="40" autocomplete="nickname"><input type="url" class="searchbox" id="mmLinkUrl" placeholder="Colle le lien de la vidéo (YouTube, Vimeo, lien direct…)" inputmode="url"><div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><select id="mmLinkSubs" class="searchbox" style="width:auto"><option value="inconnu">Sous-titres FR : je ne sais pas</option><option value="oui">Sous-titres FR : oui</option><option value="non">Sous-titres FR : non</option></select><button type="button" class="btn" id="mmLinkSend">Envoyer le lien au robot</button></div><div id="mmLinkMsg" style="font-size:13px;color:#E3E3E3"></div></div></div></div>';
}
function setupLinkPopup(s){
  var pop=document.getElementById('mmLinkPopup'); if(!pop) return;
  var currentN=0, currentEp=null;
  var ctx=document.getElementById('mmLinkCtx'), numRow=document.getElementById('mmLinkNumRow'), numInput=document.getElementById('mmLinkNum'), listBox=document.getElementById('mmLinkPopupList'), msg=document.getElementById('mmLinkMsg');
  function say(t){ if(msg) msg.textContent=t; }
  function draw(relayLinks){
    if(!listBox) return;
    var seen={}, all=[];
    function add(l){ if(!l||!l.url||seen[l.url]) return; seen[l.url]=1; all.push(l); }
    ((currentEp&&currentEp.liens)||[]).forEach(add);
    (relayLinks||[]).forEach(function(l){ add({url:l.url,type:l.linkType,subs:l.subs,pseudo:l.pseudo,date:l.date}); });
    listBox.innerHTML='';
    if(!all.length){ listBox.innerHTML='<p style="font-size:13px;color:#E3E3E3">Aucun lien enregistré pour cet épisode pour l’instant.</p>'; return; }
    var groups={};
    all.forEach(function(l){ var t=l.type||'unknown'; (groups[t]=groups[t]||[]).push(l); });
    Object.keys(groups).forEach(function(t){
      var g=document.createElement('div'); g.className='mmLinkGroup';
      var hd=document.createElement('h4'); hd.textContent=(LINK_LABELS_MM[t]||'Lien vidéo')+' ('+groups[t].length+')'; g.appendChild(hd);
      groups[t].forEach(function(l){
        var a=document.createElement('a'); a.className='mmLink'; a.href=l.url; a.target='_blank'; a.rel='noopener';
        var left=document.createElement('span'); left.textContent='▶ '+(l.pseudo?('Lien de '+l.pseudo):'Lien vidéo');
        var right=document.createElement('span'); right.textContent=l.subs==='oui'?'🇫🇷 FR':(l.date||'');
        a.appendChild(left); a.appendChild(right); g.appendChild(a);
      });
      listBox.appendChild(g);
    });
  }
  function loadRelay(){
    draw([]);
    if(!RELAY_URL||!currentN) return;
    fetch(RELAY_URL.replace(/\/$/,'')+'/api/episode?sid='+encodeURIComponent(s.id)+'&n='+encodeURIComponent(currentN)).then(function(r){ return r.ok?r.json():{}; }).then(function(d){ draw(d.links||[]); }).catch(function(){});
  }
  function openPopup(nStr){
    currentN=parseInt(nStr||'0',10)||0;
    currentEp=currentN?(eps(s).find(function(e){return e.n===currentN;})||null):null;
    if(ctx) ctx.textContent=currentN?(s.titre+' — Épisode '+currentN):s.titre;
    if(numRow) numRow.hidden=!!currentN;
    if(numInput&&!currentN) numInput.value='';
    say('');
    pop.hidden=false;
    loadRelay();
    var f=document.getElementById('mmLinkUrl'); if(f) setTimeout(function(){ try{f.focus({preventScroll:true});}catch(e){} },60);
  }
  function closePopup(){ pop.hidden=true; }
  document.querySelectorAll('[data-link-open]').forEach(function(b){ b.addEventListener('click',function(ev){ ev.stopPropagation(); openPopup(b.getAttribute('data-link-open')); }); });
  var closeBtn=document.getElementById('mmLinkCloseBtn');
  if(closeBtn) closeBtn.addEventListener('click',function(ev){ ev.stopPropagation(); closePopup(); });
  pop.addEventListener('click',function(ev){ if(ev.target===pop) closePopup(); });
  pop.addEventListener('keydown',function(ev){ if(ev.key==='Escape') closePopup(); });
  var sendBtn=document.getElementById('mmLinkSend');
  if(sendBtn) sendBtn.addEventListener('click',function(){
    var pseudo=(document.getElementById('mmLinkPseudo').value||'').trim();
    var link=(document.getElementById('mmLinkUrl').value||'').trim();
    var subs=document.getElementById('mmLinkSubs').value;
    var n=currentN||parseInt((numInput&&numInput.value)||'0',10)||0;
    if(!n){ say('Indique le numéro de l’épisode.'); return; }
    if(pseudo.length<2){ say('Indique un petit pseudo (2 caractères minimum).'); return; }
    if(!/^https?:\/\//i.test(link)){ say('Colle un lien complet commençant par https://'); return; }
    if(!RELAY_URL){ say('Le relais robot n’est pas encore branché au site : ce lien ne peut pas encore être envoyé.'); return; }
    try{ localStorage.setItem('mm3-pseudo',pseudo); }catch(e){}
    say('Envoi du lien au robot…');
    fetch(RELAY_URL.replace(/\/$/,'')+'/api/submit',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sid:s.id,n:n,chaine:s.chaine||'',pseudo:pseudo,message:'',link:link,subs:subs})}).then(async function(r){
      var d={}; try{ d=await r.json(); }catch(e){}
      if(r.ok){ say('Merci ! Lien reçu : il apparaîtra ici après vérification (en attente). 🌸'); document.getElementById('mmLinkUrl').value=''; }
      else if(r.status===409) say('Ce lien existe déjà pour cet épisode (en attente ou en ligne).');
      else if(r.status===429) say('Trop d’envois d’un coup : réessaie dans une heure.');
      else say('Envoi refusé ('+(d.error||r.status)+') : vérifie le lien et ton pseudo.');
    }).catch(function(){ say('Envoi impossible (pas de connexion ?). Réessaie dans un moment.'); });
  });
  var ps=document.getElementById('mmLinkPseudo');
  if(ps){ try{ var sp=localStorage.getItem('mm3-pseudo'); if(sp) ps.value=sp; }catch(e){} }
}
