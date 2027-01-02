/* Module app 02 — bloc contigu de l'ancien script principal, debute par renderDetail. Ordre d'origine conserve. */
function renderDetail(id){
  var s=byId[id]; if(!s){app.innerHTML='<div class="wrap"><h1>Série introuvable</h1><p class="lead">Cette série n’existe plus dans le catalogue.</p></div>';return;}
  var list=eps(s); var prog=progress()[id]||0; var next=prog && prog<list.length ? list[prog].n : (list.length?list[0].n:1); var _hh=hist()[id]||null; var _resumeN=0; if(_hh&&list.length){ if(!_hh.done) _resumeN=_hh.n; else { var _nx=list.filter(function(e){return e.n>_hh.n;}); if(_nx.length) _resumeN=_nx[0].n; } if(_resumeN&&!list.some(function(e){return e.n===_resumeN;})) _resumeN=0; }
  var genres=Array.isArray(s.genre)?s.genre.join(', '):(s.genre||'');
  var _frn=list.filter(function(e){return hasFR(e);}).length;
  var casting=Array.isArray(s.casting)?s.casting.join(', '):(s.casting||'');
  var _noms=_castingNoms(s);
    var _rolesMap={}; try{ (Array.isArray(s.casting)?s.casting:String(s.casting||'').split(',')).forEach(function(it){ var m=String(it).match(/^\s*(.+?)\s*\(([^)]+)\)\s*$/); if(m) _rolesMap[_mm9Norm(_mm9CleanNom(m[1]))]=m[2]; }); }catch(e){}
    var _castHtml=_noms.length?'<h2 class="mmsec">Casting</h2><p class="mmsub">Les visages de la série — touche une personne pour ouvrir sa fiche complète.</p><div class="mmcastrow">'+_noms.map(function(nm){ return _mm9CartePersonne(nm, _rolesMap[_mm9Norm(nm)]||''); }).join('')+'</div>':'';
    var _liees=(typeof ACTUS3!=='undefined'?(ACTUS3||[]).filter(function(a){ if(a.series===id) return true; var nt=_mm9Norm(s.titre); if(_mm9Norm(a.serie_titre)===nt) return true; var tt=_mm9Norm((a.titreFr||'')+' '+(a.titre||'')+' '+((a.texteFr||[]).join(' '))); return !!nt&&tt.indexOf(nt)>=0; }):[]);
    var _actusHtml=_liees.length?'<h2 class="mmsec">Dans le journal</h2><p class="mmsub">Les articles qui parlent de cette série.</p><div class="grid">'+_liees.map(_actuCard).join('')+'</div>':'';
    var _mm9MemeChaine=s.chaine?SERIES3.filter(function(o){ return o.id!==id&&_mm9Norm(_mm9CanonChaine(o.chaine))===_mm9Norm(_mm9CanonChaine(s.chaine)); }):[];
    var _mm9Self={}; _noms.forEach(function(nm){ _mm9Self[_mm9Norm(nm)]=1; });
    var _mm9MemeVisages=SERIES3.filter(function(o){ return o.id!==id; }).map(function(o){ var c=0; _castingNoms(o).forEach(function(nm){ if(_mm9Self[_mm9Norm(nm)]) c++; }); return {o:o,c:c}; }).filter(function(x){ return x.c>0; }).sort(function(a,b){ return (b.c-a.c)||String(a.o.titre).localeCompare(String(b.o.titre),'fr'); }).map(function(x){ return x.o; }).slice(0,12);
    var _mm9DetailExtra=(_mm9MemeChaine.length?'<h2 class="mmsec">Sur '+esc(_mm9CanonChaine(s.chaine))+'</h2><p class="mmsub">Les autres séries de la même chaîne — touche une affiche pour y sauter.</p>'+row('',_mm9MemeChaine.slice(0,12)):'')+(_mm9MemeVisages.length?'<h2 class="mmsec">Mêmes visages, ailleurs</h2><p class="mmsub">Des séries du catalogue qui partagent au moins un acteur ou une actrice avec celle-ci.</p>'+row('',_mm9MemeVisages):'');
    var html='<section class="detailhero">'+(s.affiche?'<img class="bg" src="'+esc(s.affiche)+'" alt="">':'')+
    '<div class="inner"><button class="backbtn" type="button" data-back>← Retour</button>'+
    '<div class="mmtype" data-t="serie"><i></i>'+(isFilm(s)?'FILM':'SÉRIE TURQUE')+'</div><h1>'+esc(s.titre)+'</h1>'+
    (s.titre_fr?'<p class="lead" style="margin:0">'+esc(s.titre_fr)+'</p>':'')+
    '<div class="meta"><span class="match">'+(isFilm(s)?'Film':list.length+' épisodes')+'</span><span>'+esc(s.annees||'')+'</span>'+(s.chaine?'<span><a href="#/chaine/'+encodeURIComponent(_mm9CanonChaine(s.chaine))+'">'+esc(_mm9CanonChaine(s.chaine))+'</a></span>':'<span></span>')+'<span>'+esc(s.statut||'')+'</span>'+(_frn?'<span class="pill" style="color:#D9A93C;border-color:rgba(217,169,60,.45)">🇫🇷 '+_frn+' épisode'+(_frn>1?'s':'')+' en français</span>':'')+'</div>'+
    '<div class="meta">'+(genres?'<span class="pill">'+esc(genres).split(',').map(function(g){ g=g.trim(); return g?'<a href="#/tag/'+encodeURIComponent(g)+'">'+esc(g)+'</a>':''; }).join(', ')+'</span>':'')+''+'</div>'+
    '<p class="lead">'+esc(s.synopsis||'')+'</p>'+
    (s.dispo_label?'<span class="pill" style="'+(s.dispo_classe==='complet'?'color:#3ddc84;border-color:rgba(61,220,132,.45)':(s.dispo_classe==='encours'?'color:#7cc4ff;border-color:rgba(124,196,255,.45)':'color:#ffb84d;border-color:rgba(255,184,77,.5)'))+'">'+esc(s.dispo_label)+'</span>':'')+(s.note?'<p class="lead" style="margin:4px 0 0;font-size:13px;opacity:.75">'+esc(s.note)+'</p>':'')+
    '<div class="actions" style="display:flex;gap:10px;flex-wrap:wrap;margin-top:16px">'+
    (list.length?'<a class="btn" href="#/voir/'+esc(id)+'/'+next+'">Lecture</a>':'<span class="pill">Épisodes en cours de branchement — chaînes officielles</span><button class="btn dark" type="button" data-link-open="">🔗 Proposer un lien pour un épisode</button>')+
    (_resumeN?'<a class="btn" href="#/voir/'+esc(id)+'/'+_resumeN+'">↻ Reprendre — Épisode '+_resumeN+((_hh&&_hh.t&&!_hh.done)?' à '+fmtH(_hh.t):'')+'</a>':'')+'<button class="btn dark" type="button" data-follow="'+esc(id)+'">'+(isSuivi(id)?'✓ Dans ma liste':'+ Ma liste')+'</button></div></div></section>';
  html+='<div class="wrap" style="padding-top:10px"><h2>'+(isFilm(s)?'Film':'Épisodes')+'</h2><div class="eps">'+
    list.map(e=>(e.id||e.embed||e.lien)?'<a class="epbtn" href="#/voir/'+esc(id)+'/'+e.n+'"><span class="epn">'+e.n+'</span><span class="ept">'+(isFilm(s)?'Film complet':'Épisode '+e.n)+'</span>'+(hasFR(e)?'<span class="fr">FR</span>':'')+(vuEp(id,e.n)?'<span class="vu">✓</span>':'')+'</a>':'<div class="eprow"><span class="epbtn manquant"><span class="epn">'+e.n+'</span><span class="ept">'+(isFilm(s)?'Film complet':'Épisode '+e.n)+'</span><span class="fr">manquant</span></span><button type="button" class="epbtn linkbtn" data-link-open="'+e.n+'" aria-label="Proposer un lien pour l’épisode '+e.n+'">🔗</button></div>').join('')+
    '</div>'+_castHtml+_actusHtml+_mm9DetailExtra+mmLinkPopupHTML()+'</div>';   app.innerHTML=html;   bindBackFollow();   setupLinkPopup(s); }
function bindBackFollow(){
  document.querySelectorAll('[data-back]').forEach(b=>b.addEventListener('click',()=>history.back()));
  document.querySelectorAll('[data-follow]').forEach(b=>b.addEventListener('click',()=>{toggleSuivi(b.getAttribute('data-follow')); render();}));
}
function renderWatch(id,nStr){
  var s=byId[id]; var n=parseInt(nStr||'1',10)||1;
  if(!s){app.innerHTML='<div class="wrap"><h1>Série introuvable</h1></div>';return;}
  var list=eps(s); var ep=list.find(e=>e.n===n)||list[0]; if(!ep){app.innerHTML='<div class="wrap"><h1>Aucun épisode</h1></div>';return;}
  n=ep.n;
  var p=progress(); p[id]=Math.max(p[id]||0, list.indexOf(ep)); saveProgress(p);
  var prev=list[list.indexOf(ep)-1], next=list[list.indexOf(ep)+1];
  if(ep.embed){
    app.innerHTML='<div class="watchwrap"><button class="backbtn" type="button" data-back>← Retour</button>'
    +'<div class="mmtype" data-t="episode"><i></i>ÉPISODE '+n+'</div><h1 style="font-size:clamp(24px,4vw,40px)">'+esc(s.titre)+' — Épisode '+n+'</h1>'
    +'<div class="meta"><span>'+esc(s.chaine||'')+'</span><span>'+esc(s.annees||'')+'</span>'+(hasFR(ep)?'<span class="pill">🇫🇷 Audio français</span>':'')+'</div>'
    +'<div class="mmwatchgrid"><div class="mmmaincol"><div class="playerbox" id="player"><iframe src="'+esc(ep.embed)+'" title="'+esc(s.titre)+' épisode '+n+'" allow="autoplay; fullscreen; picture-in-picture" allowfullscreen></iframe></div>'
    +'</div><div class="mmrail">'+(ep.resume?'<p class="lead" style="margin-top:16px">'+esc(ep.resume)+'</p>':'')
    +'<h2>Épisodes</h2><div class="eps">'+list.map(e=>'<a class="epbtn '+(e.n===n?'cur':'')+'" href="#/voir/'+esc(id)+'/'+e.n+'"><span class="epn">'+e.n+'</span><span class="ept">'+(isFilm(s)?'Film complet':'Épisode '+e.n)+'</span>'+(hasFR(e)?'<span class="fr">FR</span>':'')+(vuEp(id,e.n)?'<span class="vu">✓</span>':'')+'</a>').join('')+'</div></div></div>';
    bindBackFollow(); return;
  }
  if(ep.lien){
    app.innerHTML='<div class="watchwrap"><button class="backbtn" type="button" data-back>← Retour</button>'
    +'<div class="mmtype" data-t="episode"><i></i>ÉPISODE '+n+'</div><h1 style="font-size:clamp(24px,4vw,40px)">'+esc(s.titre)+' — Épisode '+n+'</h1>'
    +'<div class="meta"><span>'+esc(s.chaine||'')+'</span><span>'+esc(s.annees||'')+'</span>'+(hasFR(ep)?'<span class="pill">🇫🇷 Audio français</span>':'')+'</div>'
    +'<div class="mmwatchgrid"><div class="mmmaincol"><div class="playerbox" style="background:#1B1B1B"><a href="'+esc(ep.lien)+'" target="_blank" rel="noopener noreferrer" style="display:grid;place-items:center;height:100%;text-decoration:none;cursor:pointer" aria-label="Lecture sur '+esc(ep.lien_label||'la plateforme officielle')+'"><div style="text-align:center;padding:20px">'+(s.affiche?'<img src="'+esc(s.affiche)+'" alt="" style="max-height:200px;border-radius:10px;margin:0 auto 16px;display:block">':'')+'<p class="lead" style="margin:0 0 16px">Cette vidéo se lit sur '+esc(ep.lien_label||'la plateforme officielle')+' — elle s’ouvrira dans un nouvel onglet, votre site reste ouvert ici. Touchez l’affiche pour regarder.</p><span class="btn red" style="font-size:17px;padding:14px 28px">▶ Lecture</span></div></a></div>'
    +'</div><div class="mmrail">'+(ep.resume?'<p class="lead" style="margin-top:16px">'+esc(ep.resume)+'</p>':'')
    +'<h2>Épisodes</h2><div class="eps">'+list.map(e=>'<a class="epbtn '+(e.n===n?'cur':'')+'" href="#/voir/'+esc(id)+'/'+e.n+'"><span class="epn">'+e.n+'</span><span class="ept">'+(isFilm(s)?'Film complet':'Épisode '+e.n)+'</span>'+(hasFR(e)?'<span class="fr">FR</span>':'')+(vuEp(id,e.n)?'<span class="vu">✓</span>':'')+'</a>').join('')+'</div></div></div>';
    bindBackFollow(); return;
  }
  if(!ep.id){
    app.innerHTML='<div class="watchwrap"><button class="backbtn" type="button" data-back>← Retour</button><div class="mmtype" data-t="episode"><i></i>ÉPISODE '+n+'</div><h1 style="font-size:clamp(24px,4vw,40px)">'+esc(s.titre)+' — Épisode '+n+'</h1><div class="meta"><span>'+esc(s.chaine||'')+'</span><span>'+esc(s.annees||'')+'</span></div><p class="lead" style="margin-top:18px">Cet épisode n’a pas encore de vidéo dans la bibliothèque. Tu connais un lien où le regarder ? Propose-le : après vérification, le robot le classera ici et l’épisode deviendra lisible.</p><div style="margin-top:14px"><button type="button" class="btn" data-link-open="'+n+'">🔗 Proposer un lien pour cet épisode</button></div>'+mmLinkPopupHTML()+'</div>';
    bindBackFollow(); setupLinkPopup(s); return;
  }
  var yt='https://www.youtube.com/embed/'+encodeURIComponent(ep.id)+'?rel=0&modestbranding=1&playsinline=1&cc_load_policy=1&cc_lang_pref=fr';
  var html='<div class="watchwrap"><button class="backbtn" type="button" data-back>← Retour</button>'+
    '<div class="mmtype" data-t="episode"><i></i>ÉPISODE '+n+'</div><h1 style="font-size:clamp(24px,4vw,40px)">'+esc(s.titre)+' — Épisode '+n+'</h1>'+
    '<div class="mmwatchgrid"><div class="mmmaincol"><div class="playerbox" id="player"><div id="ytHost" style="position:absolute;inset:0"></div>'+
    '<div id="mmShield"></div><div class="mmlogo" aria-hidden="true">M</div>'+
    '<button type="button" class="bigplay" id="mmBigPlay" aria-label="Lecture ou pause">▶</button>'+
    '<button type="button" class="mmskip mmskip-l" id="mmBackBtn" aria-label="Reculer de 10 secondes">↺10</button>'+
    '<button type="button" class="mmskip mmskip-r" id="mmFwdBtn" aria-label="Avancer de 10 secondes">10↻</button>'+
    '<div class="mmintro" id="mmIntro"><video id="mmIntroVideo" playsinline preload="auto" src="https://ma-minette-2.pages.dev/intro.mp4"></video><button type="button" id="mmIntroSound" class="mmintro-sound">🔊 Toucher pour le son</button><button type="button" id="mmIntroSkip" class="mmintro-skip">Passer ›</button></div>' +
    '<button type="button" id="mmSoundChip" class="mmsoundchip">🔊 Toucher pour le son</button>' +
    '<div class="ccline" id="ccLine"></div>'+
    '<div class="mmprogress"><i id="mmProgFill"></i></div>'+
    '<div class="mmpauseinfo" id="mmPauseInfo"></div>'+
    '<div class="mmarrival" id="mmArrival"><div class="mmarr-sky"></div><div class="mmarr-glow"></div><svg class="mmarr-skyline" viewBox="0 0 800 210" preserveAspectRatio="none" aria-hidden="true"><path fill="#0F0F0F" d="M0,210 L0,164 L44,164 L44,146 L78,146 L78,164 L128,164 L128,138 Q164,106 200,138 L200,164 L248,164 L248,124 L260,124 L260,90 L264,74 L268,90 L268,124 L280,124 L280,164 L338,164 L338,144 Q380,108 422,144 L422,164 L472,164 L472,134 L490,134 L490,68 L498,48 L506,68 L506,134 L524,134 L524,164 L580,164 L580,150 L628,150 L628,164 L680,164 L680,122 L686,122 L686,92 L690,76 L694,92 L694,122 L700,122 L700,164 L800,164 L800,210 Z"/></svg><div class="mmarr-brand"><span class="mmarr-bm">M</span> MA MINETTE</div><button type="button" class="mmfusion" id="mmFusionBtn" aria-label="Lire l’épisode"><span class="mmf-sun"></span><span class="mmf-m">M</span><svg class="mmf-tri" viewBox="0 0 60 60" aria-hidden="true"><path pathLength="100" d="M22 16 L46 30 L22 44 Z"/></svg><span class="mmf-ring"></span></button><div class="mmarr-info"><div class="mmarr-kick">CE SOIR SUR MA MINETTE</div><div class="mmarr-title">'+esc(s.titre)+'</div><div class="mmarr-sub">Épisode '+n+(hasFR(ep)?' <span class="mmfrpill">🇫🇷 FR</span>':'')+' <span id="mmArrResume"></span></div></div><button type="button" class="mmarr-skip" id="mmArrSkip">Passer ›</button></div>'+
    '<div class="mmend" id="mmEnd" hidden><div class="mmend-card"><div class="mmend-ico" aria-hidden="true">🎬</div><h3 id="mmEndTitle">Épisode terminé</h3><p id="mmEndText"></p><div class="mmend-count" id="mmEndCount"></div><div class="mmerr-btns"><button type="button" class="btn red" id="mmEndNext">Épisode suivant ▶</button><button type="button" class="btn dark" id="mmEndAgain">↻ Revoir</button><button type="button" class="btn dark" id="mmEndClose">Annuler</button></div></div></div>'+
    '<div id="mmSeekToast" aria-hidden="true"></div>'+
    '<div class="mmerr" id="mmErr" hidden><div class="mmerr-card"><div class="mmerr-ico" aria-hidden="true">⚠️</div><h3 id="mmErrTitle">Vidéo indisponible ici</h3><p id="mmErrText">Cette vidéo officielle ne peut pas être lue ici pour le moment.</p><div class="mmerr-btns"><button type="button" class="btn red" id="mmErrRetry">↻ Réessayer</button><a class="btn dark" id="mmErrYt" href="https://www.youtube.com/watch?v='+encodeURIComponent(ep.id)+'" target="_blank" rel="noopener noreferrer">Ouvrir sur YouTube ↗</a><button type="button" class="btn dark" id="mmErrLink">🔗 Proposer un lien</button></div></div></div>'+
    '<div class="mmtitle">'+esc(s.titre)+' — Épisode '+n+(ep.titre?' — '+esc(ep.titre):'')+'</div>'+
    '<div class="infopanel" id="mmInfoPanel"><div class="infocard"><button type="button" id="mmInfoClose" aria-label="Fermer">✕</button><h3 id="mmInfoTitle"></h3><p id="mmInfoMeta"></p><p id="mmInfoSubs"></p><p id="mmInfoNext" class="infonote"></p>'+
    '<p id="mmInfoResume"></p>'+
    '<button type="button" class="btn dark" data-link-open="'+n+'">🔗 Proposer un lien pour cet épisode</button>'+
    '<button type="button" class="btn dark" id="mmCustomBtn">Ajouter mes sous-titres (.srt / .vtt)</button>'+
    '<input type="file" id="mmCustomFile" accept=".srt,.vtt,text/plain" hidden>'+
    '<button type="button" class="btn dark" id="mmCreateBtn">Créer mes sous-titres en regardant</button>'+
    '<button type="button" class="btn dark" id="mmCcSizeBtn">Taille des sous-titres : normale</button>'+
    '<button type="button" class="btn dark" id="mmSpeedBtn">Vitesse de lecture : normale (1×)</button>'+
    '<button type="button" class="btn dark" id="mmCcBgBtn">Fond des sous-titres : activé</button>'+
    '<button type="button" class="btn dark" id="mmShareBtnTime">Copier le lien à 0:00</button><div id="mmCustomRow" hidden><span id="mmCustomName"></span><button type="button" id="mmOffMinus">−0,5 s</button><button type="button" id="mmOffPlus">+0,5 s</button><button type="button" id="mmCustomDel">Retirer</button></div></div></div>'+
    
    '<div class="mmcontrols" id="mmControls">'+
    '<button type="button" id="mmPlayBtn" aria-label="Lecture ou pause">▶</button>'+
    '<div class="mmseekwrap"><input type="range" id="mmSeek" min="0" max="1000" value="0" aria-label="Progression"><div id="mmCueMarks"></div></div>'+
    '<span class="mmtime" id="mmTime">0:00 / 0:00</span>'+
    '<button type="button" id="mmCcBtn" aria-label="Sous-titres français" aria-pressed="false">CC</button>'+
    '<button type="button" id="mmInfoBtn" aria-label="Informations">i</button>'+
    '<button type="button" id="mmFullBtn" aria-label="Plein écran">⛶</button>'+
    '</div></div>'+
    '<div class="mmcreate" id="mmCreateBar"><div class="row mainrow"><button type="button" id="mmCreateMark" class="primary">＋ Début</button><button type="button" id="mmCreateValidate">✓ Valider</button><button type="button" id="mmPreviewBtn">▶ Écouter</button><button type="button" id="mmCreatePlayBtn">▶ Lecture</button><button type="button" id="mmCreateClose">✕</button></div><textarea id="mmCreateText" rows="2" spellcheck="true" autocapitalize="sentences" placeholder="Tape la phrase que tu viens d’entendre…"></textarea><div id="mmCreateState">Touche « ＋ Début » au 1er mot, puis « ■ Fin » au dernier.</div><div id="mmCreateList"></div><div class="row"><button type="button" id="mmUndoBtn">↩ Annuler la dernière</button><button type="button" id="mmExportBtn">Exporter .srt</button><button type="button" id="mmExportVttBtn">Exporter .vtt</button><button type="button" id="mmShareBtn">Partager</button><button type="button" id="mmRobotBtn">🤖 Envoyer au robot</button></div></div>'+

    mmLinkPopupHTML()+'</div><div class="mmrail">'+'<h2>Épisodes</h2><div class="eps">'+list.map(e=>'<a class="epbtn '+(e.n===n?'cur':'')+'" href="#/voir/'+esc(id)+'/'+e.n+'"><span class="epn">'+e.n+'</span><span class="ept">'+(isFilm(s)?'Film complet':'Épisode '+e.n)+'</span>'+(hasFR(e)?'<span class="fr">FR</span>':'')+(vuEp(id,e.n)?'<span class="vu">✓</span>':'')+'</a>').join('')+'</div></div></div>';
  app.innerHTML=html;
  bindBackFollow();
  setupCC(s,ep);
  setupLinkPopup(s);
}
function setupCC(s,ep){
  var btn=document.getElementById('mmCcBtn')||document.getElementById('ccBtn'), line=document.getElementById('ccLine'), box=document.getElementById('player');
  if(!btn||!box) return;
  var playBtn=document.getElementById('mmPlayBtn'), bigBtn=document.getElementById('mmBigPlay'),
      ccBtnIn=document.getElementById('mmCcBtn'), muteBtn=document.getElementById('mmMuteBtn'),
      fullBtn=document.getElementById('mmFullBtn'), infoBtn=document.getElementById('mmInfoBtn'), seek=document.getElementById('mmSeek'),
      vol=document.getElementById('mmVol'), timeEl=document.getElementById('mmTime');
  var cues=null, timer=null, hideTimer=null, on=false, player=null, ready=false, seeking=false;
  var errEl=document.getElementById('mmErr'), errTitle=document.getElementById('mmErrTitle'), errText=document.getElementById('mmErrText'), errTimer=null;
  var ccSize='m', ccSizeLabels={s:'petite',m:'normale',l:'grande'};
  try{ var _ccs=localStorage.getItem('mm3-ccsize'); if(_ccs&&ccSizeLabels[_ccs]) ccSize=_ccs; }catch(e){}
  function applyCcSize(){
    if(line){ line.classList.remove('ccsize-s','ccsize-m','ccsize-l'); line.classList.add('ccsize-'+ccSize); }
    var b=document.getElementById('mmCcSizeBtn'); if(b) b.textContent='Taille des sous-titres : '+ccSizeLabels[ccSize];
  }
  function showVideoError(code){
    if(errEl&&!errEl.hidden) return;
    introDone=true;
    if(introEl) introEl.style.display='none';
    try{ if(introVideo) introVideo.pause(); }catch(e){}
    var msgs={
      '100':'Cette vidéo officielle a été supprimée de YouTube (ou déplacée). Le robot la recherchera à nouveau ; tu peux aussi proposer un lien vérifié ci-dessous.',
      '101':'La chaîne officielle n’autorise pas la lecture de cette vidéo sur un autre site. Essaie « Ouvrir sur YouTube », ou propose un autre lien officiel ci-dessous.',
      '150':'La chaîne officielle n’autorise pas la lecture de cette vidéo sur un autre site. Essaie « Ouvrir sur YouTube », ou propose un autre lien officiel ci-dessous.',
      '5':'Le lecteur YouTube n’a pas pu charger cette vidéo. Réessaie, ou ouvre-la sur YouTube.',
      '2':'L’identifiant de cette vidéo est invalide ici. Propose un lien vérifié au robot ci-dessous.',
      'timeout':'Le chargement prend trop de temps (connexion lente ou lecteur bloqué). Réessaie, ou ouvre la vidéo sur YouTube.'
    };
    if(errTitle) errTitle.textContent='Vidéo indisponible ici';
    if(errText) errText.textContent=msgs[String(code)]||'Cette vidéo officielle ne peut pas être lue ici pour le moment. Réessaie, ouvre-la sur YouTube, ou propose un autre lien officiel ci-dessous.';
    if(errEl) errEl.hidden=false;
    box.classList.add('mmhide');
  }
  function hideVideoError(){ if(errEl) errEl.hidden=true; }
  function showSeekToast(txt){
    var t=document.getElementById('mmSeekToast'); if(!t) return;
    t.textContent=txt; t.classList.add('show');
    if(window.__mmSeekToastT) clearTimeout(window.__mmSeekToastT);
    window.__mmSeekToastT=setTimeout(function(){ t.classList.remove('show'); },750);
  }
  function skipBy(d){
    if(!player||!player.seekTo) return;
    try{ var cur=player.getCurrentTime?player.getCurrentTime()||0:0; player.seekTo(Math.max(0,cur+d),true); }catch(e){ return; }
    showSeekToast(d>0?'+10 s':'−10 s');
    updateUI();
  }
  var arrEl=document.getElementById('mmArrival'), arrTimer=null, arrDone=false;
  function updateArrivalInfo(){
    var el=document.getElementById('mmArrResume'); if(!el) return;
    if(startAt){ el.textContent='· Départ à '+fmt(startAt); return; }
    var h=hist()[s.id];
    if(h&&h.n===ep.n&&!h.done&&h.t>=8) el.textContent='· Reprise à '+fmt(h.t);
    else el.textContent='';
  }
  function endArrival(){
    if(arrDone) return; arrDone=true;
    if(arrTimer){ clearTimeout(arrTimer); arrTimer=null; }
    if(arrEl) arrEl.style.display='none';
    finishIntro();
  }
  function startArrival(){
    if(!arrEl){ startIntro(); return; }
    var _red=false;
    try{ _red=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches; }catch(e){}
    if(_red){ endArrival(); return; }
    arrEl.style.display='block';
    requestAnimationFrame(function(){ arrEl.classList.add('play'); });
    updateArrivalInfo();
    arrTimer=setTimeout(endArrival,3100);
  }
  var speedRates=[1,1.25,1.5,2], playSpeed=1;
  try{ var _sp=parseFloat(localStorage.getItem('mm3-speed')); if(speedRates.indexOf(_sp)>=0) playSpeed=_sp; }catch(e){}
  function applySpeed(){
    var b=document.getElementById('mmSpeedBtn');
    if(b) b.textContent='Vitesse de lecture : '+(playSpeed===1?'normale (1×)':String(playSpeed).replace('.',',')+'×');
    if(player&&player.setPlaybackRate){ try{ player.setPlaybackRate(playSpeed); }catch(e){} }
  }
  var ccBg=true;
  try{ if(localStorage.getItem('mm3-ccbg')==='off') ccBg=false; }catch(e){}
  function applyCcBg(){
    if(line) line.classList.toggle('ccbg-off',!ccBg);
    var b=document.getElementById('mmCcBgBtn'); if(b) b.textContent='Fond des sous-titres : '+(ccBg?'activé':'désactivé');
  }
  var startAt=0;
  try{ var _tm=String(location.hash||'').match(/[?&]t=(\d+)/); if(_tm) startAt=parseInt(_tm[1],10)||0; }catch(e){}
  function updateShareLabel(){ var b=document.getElementById('mmShareBtnTime'); if(b) b.textContent='Copier le lien à '+fmt(nowT()||0); }
  function shareTimeLink(){
    var sec=Math.max(0,Math.round(nowT()||0));
    var url=String(location.href||'').split('#')[0]+'#/voir/'+encodeURIComponent(s.id)+'/'+ep.n+'?t='+sec;
    var done=function(){
      var st=document.getElementById('mmInfoSubs');
      if(st) st.textContent='Lien copié : la lecture démarrera à '+fmt(sec)+' ('+sec+' s). Partage-le à qui tu veux.';
      showSeekToast('Lien à '+fmt(sec)+' copié');
    };
    var fb=function(){ try{ window.prompt('Copie ce lien pour partager ce moment :',url); }catch(e){} };
    try{ if(navigator.clipboard&&navigator.clipboard.writeText){ navigator.clipboard.writeText(url).then(done,fb); } else fb(); }catch(e){ fb(); }
  }
  var endEl=document.getElementById('mmEnd'), endTitle=document.getElementById('mmEndTitle'), endText=document.getElementById('mmEndText'), endCount=document.getElementById('mmEndCount'), endNextBtn=document.getElementById('mmEndNext'), endShown=false, endTimer=null;
  function nextEpisode(){ var _l=eps(s), idx=_l.indexOf(ep); return (idx>=0&&idx<_l.length-1)?_l[idx+1]:null; }
  function hideEndCard(){ if(endTimer){ clearInterval(endTimer); endTimer=null; } if(endEl) endEl.hidden=true; if(box) box.classList.remove('mmhide'); }
  function showEndCard(){
    if(endShown||!endEl) return;
    var bar=document.getElementById('mmCreateBar'); if(bar&&bar.classList.contains('open')) return;
    endShown=true;
    var nxt=nextEpisode();
    if(endTitle) endTitle.textContent=nxt?('Épisode '+ep.n+' terminé'):(isFilm(s)?'Film terminé':'Dernier épisode terminé');
    if(endText) endText.textContent=nxt?('La suite : épisode '+nxt.n+(nxt.titre?' — '+nxt.titre:'')+'.'):'Tu as terminé ce qui est disponible pour le moment.';
    if(endNextBtn) endNextBtn.textContent=nxt?('▶ Épisode '+nxt.n):(isFilm(s)?'Voir la fiche':'Voir la série');
    endEl.hidden=false;
    box.classList.add('mmhide');
    var left=8;
    var renderLeft=function(){ if(endCount) endCount.textContent=nxt?('Lecture du prochain épisode dans '+left+' s…'):''; };
    renderLeft();
    if(endTimer){ clearInterval(endTimer); endTimer=null; }
    if(nxt){ endTimer=setInterval(function(){ left--; if(left<=0){ hideEndCard(); location.hash='#/voir/'+s.id+'/'+nxt.n; } else renderLeft(); },1000); }
  }
  var introEl=document.getElementById('mmIntro'), introVideo=document.getElementById('mmIntroVideo'),
      introSkip=document.getElementById('mmIntroSkip'), introSound=document.getElementById('mmIntroSound'),
      soundChip=document.getElementById('mmSoundChip');
  var introDone=false; var histLastSave=0, histEnded=false;
  function tickHist(force){
    try{
      if(!player||!player.getCurrentTime) return;
      var st=player.getPlayerState?player.getPlayerState():-1;
      var t=player.getCurrentTime()||0;
      var d=player.getDuration?player.getDuration()||0:0;
      if(st===0){ if(!histEnded){ histEnded=true; histMark(s.id,ep.n,t||d,d,true); showEndCard(); } return; }
      if(t<2) return;
      var now=Date.now();
      if(!force&&now-histLastSave<5000) return;
      histLastSave=now;
      histMark(s.id,ep.n,t,d,false);
    }catch(e){}
  }
  function applyResume(){
    var t=startAt||0;
    if(!t){
      var h=hist()[s.id]; if(!h||h.n!==ep.n||h.done) return;
      t=h.t||0; if(t<8) return; if(h.d&&t>h.d-20) return;
    }
    if(t<2) return;
    [400,1200,2500].forEach(function(ms){ setTimeout(function(){ try{ if(player&&player.seekTo){ var cur=player.getCurrentTime?player.getCurrentTime()||0:0; if(Math.abs(cur-t)>3) player.seekTo(t,true); } }catch(e){} },ms); });
  }
  function playEpisodeAuto(){
    if(!player) return;
    try{ var _p=player.playVideo&&player.playVideo(); if(_p&&_p.catch) _p.catch(function(){}); }catch(e){}
    applyResume();
    setTimeout(function(){
      try{
        var st=player.getPlayerState?player.getPlayerState():-1;
        var mut=player.isMuted?player.isMuted():false;
        if(st!==1||mut){
          if(st!==1){ try{ if(player.mute) player.mute(); if(player.playVideo) player.playVideo(); }catch(e){} }
          if(soundChip) soundChip.style.display='flex';
        }
      }catch(e){}
    },1200);
  }
  function finishIntro(){
    if(introDone) return; introDone=true;
    if(introEl) introEl.style.display='none';
    try{ if(introVideo) introVideo.pause(); }catch(e){}
    if(ready) playEpisodeAuto();
  }
  function startIntro(){
    if(!introEl||!introVideo){ introDone=true; return; }
    var _red=false;
    try{ _red=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches; }catch(e){}
    if(true){ finishIntro(); return; }
    introEl.style.display='block';
    try{
      var _pr=introVideo.play();
      if(_pr&&_pr.catch) _pr.catch(function(){
        try{ introVideo.muted=true; var _p2=introVideo.play(); if(_p2&&_p2.catch) _p2.catch(function(){}); if(introSound) introSound.style.display='block'; }catch(e){}
      });
    }catch(e){}
    introVideo.addEventListener('ended',finishIntro);
    introVideo.addEventListener('error',finishIntro);
  }
  if(introSkip) introSkip.addEventListener('click',function(ev){ ev.stopPropagation(); finishIntro(); });
  if(introSound) introSound.addEventListener('click',function(ev){ ev.stopPropagation(); try{ introVideo.muted=false; }catch(e){} introSound.style.display='none'; });
  if(introVideo) introVideo.addEventListener('click',function(){ try{ if(introVideo.muted){ introVideo.muted=false; if(introSound) introSound.style.display='none'; } }catch(e){} });
  if(soundChip) soundChip.addEventListener('click',function(ev){ ev.stopPropagation(); try{ if(player&&player.unMute) player.unMute(); }catch(e){} soundChip.style.display='none'; });
  var customCues=null, customName='', customOffset=0;
  var CUSTOM_KEY='mm3-custsubs-'+ep.id;
  try{ var _cs=localStorage.getItem(CUSTOM_KEY); if(_cs){ var _cj=JSON.parse(_cs); if(_cj&&_cj.cues&&_cj.cues.length){ customCues=_cj.cues; customName=_cj.name||''; customOffset=_cj.offset||0; } } }catch(e){}
  function saveCustom(){
    try{
      if(customCues&&customCues.length) localStorage.setItem(CUSTOM_KEY, JSON.stringify({name:customName,cues:customCues,offset:customOffset}));
      else localStorage.removeItem(CUSTOM_KEY);
    }catch(e){}
  }
  function parseSubs(txt){
    var out=[]; var lines=String(txt||'').replace(/\r\n/g,'\n').replace(/\r/g,'\n').split('\n');
    var cur=null;
    function ts(s){ var m=String(s||'').trim().match(/(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})/); if(!m) return null; return ((+m[1]||0)*3600+(+m[2])*60+(+m[3])) + (+(m[4]+'00').slice(0,3))/1000; }
    for(var i=0;i<lines.length;i++){
      var ln=lines[i];
      if(ln.indexOf('-->')>=0){
        var parts=ln.split('-->');
        cur={a:ts(parts[0]), b:ts(parts[1]), text:''};
        if(cur.a!==null&&cur.b!==null) out.push(cur);
        continue;
      }
      if(cur&&ln.trim()){ cur.text+=(cur.text?' ':'')+ln.replace(/<[^>]+>/g,'').trim(); }
      if(!ln.trim()) cur=null;
    }
    return out.filter(function(c){return c.text;}).map(function(c){ return [Math.round(c.a*100)/100, Math.round(c.b*100)/100, c.text.trim()]; });
  }
  function refreshCustomRow(){
    var row=document.getElementById('mmCustomRow'), nm=document.getElementById('mmCustomName'), add=document.getElementById('mmCustomBtn');
    var has=!!(customCues&&customCues.length);
    if(row) row.hidden=!has;
    if(add) add.hidden=has;
    if(nm&&has) nm.textContent=(customName||'Mes sous-titres')+' · décalage '+(customOffset>0?'+':'')+customOffset+' s';
    if(ccBtnIn&&!hasFR(ep)) ccBtnIn.classList.toggle('ccnone',!has);
  }
  function fmt(t){ t=Math.max(0,Math.floor(t||0)); var hh=Math.floor(t/3600), mm=Math.floor(t%3600/60), ss=t%60; return (hh?hh+':':'')+String(mm).padStart(2,'0')+':'+String(ss).padStart(2,'0'); }
  var createCues=[], pendingStart=null, pendingEnd=null, previewEnd=null, editingIdx=-1, marksSig='';
  var CREATE_KEY='mm3-createsubs-'+ep.id;
  try{ var _cc=JSON.parse(localStorage.getItem(CREATE_KEY)||'[]'); if(_cc&&_cc.length) createCues=_cc; }catch(e){}
  function fmtSrt(t){ t=Math.max(0,t||0); var hh=Math.floor(t/3600), mm=Math.floor(t%3600/60), ss=Math.floor(t%60), ms=Math.round((t-Math.floor(t))*1000); return String(hh).padStart(2,'0')+':'+String(mm).padStart(2,'0')+':'+String(ss).padStart(2,'0')+','+String(ms).padStart(3,'0'); }
  function cuesToSrt(list){ return list.map(function(c,i){ return (i+1)+'\n'+fmtSrt(c[0])+' --> '+fmtSrt(c[1])+'\n'+c[2]+'\n'; }).join('\n'); }
  function cuesToVtt(list){ return 'WEBVTT\n\n'+list.map(function(c){ return fmtSrt(c[0]).replace(',','.')+' --> '+fmtSrt(c[1]).replace(',','.')+'\n'+c[2]+'\n'; }).join('\n'); }
  function refreshCreateButtons(){
    var m=document.getElementById('mmCreateMark'), v=document.getElementById('mmCreateValidate');
    if(m) m.textContent=(pendingStart!==null&&pendingEnd===null)?'■ Fin':'＋ Début';
    if(v) v.textContent='✓ Valider';
    var pb=document.getElementById('mmCreatePlayBtn'); if(pb) pb.textContent=isPlaying()?'❚❚ Pause':'▶ Lecture';
  }
  function updateCreateState(msg){
    refreshCreateButtons();
    var st=document.getElementById('mmCreateState'); if(!st) return;
    if(msg){ st.textContent=msg; return; }
    st.textContent=pendingEnd!==null?('Début '+fmt(pendingStart)+' → fin '+fmt(pendingEnd)+' — tape la phrase, puis ✓ Valider.'+cpsInfo(((document.getElementById('mmCreateText')||{}).value||'')))
      :(pendingStart!==null?('Phrase commencée à '+fmt(pendingStart)+' — écoute jusqu’à la fin, puis touche « ■ Fin ».')
      :(createCues.length?(createCues.length+' ligne(s) créée(s). Reprends la lecture : « ＋ Début » au mot suivant.'):'Touche « ＋ Début » au 1er mot, puis « ■ Fin » au dernier.'));
  }
  function cpsInfo(txt){
    if(pendingStart===null||pendingEnd===null) return '';
    var dur=Math.max(0.1,pendingEnd-pendingStart), n=(txt||'').trim().length;
    if(!n) return '';
    var cps=n/dur;
    return ' · '+n+' car. · '+Math.round(cps)+' car./s'+(cps>20?' ⚠ trop rapide (standard 20 max) : rallonge la fin ou coupe le texte':(n>84?' ⚠ plus long que 2 lignes de 42 caractères':' ✓'));
  }
  function previewSegment(a,b2){
    previewEnd=b2;
    try{ if(player&&player.seekTo) player.seekTo(a,true); if(player&&player.playVideo) player.playVideo(); }catch(e){}
    updateCreateState('Écoute du segment '+fmt(a)+' → '+fmt(b2)+' — pause automatique à la fin.');
  }
  function loadCueForEdit(idx){
    var c=createCues[idx]; if(!c) return;
    closeInfo();
    var bar=document.getElementById('mmCreateBar'); if(bar) bar.classList.add('open');
    editingIdx=idx; pendingStart=c[0]; pendingEnd=c[1]; previewEnd=null;
    try{ if(player&&player.seekTo) player.seekTo(c[0],true); }catch(e){}
    pauseNow(function(){
      try{ if(player&&player.pauseVideo) player.pauseVideo(); }catch(e){}
      var txtEl=document.getElementById('mmCreateText');
      if(txtEl){ txtEl.value=c[2]; txtEl.focus(); }
      showControls();
      updateCreateState('Modification '+fmt(c[0])+' → '+fmt(c[1])+' — corrige le texte, ou retouche les heures avec Début/Fin, puis ✓ Valider.');
    });
  }
  function deleteCue(idx){
    createCues.splice(idx,1);
    editingIdx=-1; pendingStart=null; pendingEnd=null; previewEnd=null;
    var txtEl=document.getElementById('mmCreateText'); if(txtEl) txtEl.value='';
    saveCreate(); renderCreateList();
    updateCreateState('Ligne supprimée. Reste '+createCues.length+' ligne(s).');
  }
  function renderCueMarks(){
    var box=document.getElementById('mmCueMarks'); if(!box) return;
    var dur=0; try{ dur=player&&player.getDuration?player.getDuration()||0:0; }catch(e){}
    var sig=dur+'|'+createCues.length+'|'+(createCues.length?(createCues[0][0]+'-'+createCues[createCues.length-1][1]+'-'+createCues[0][2]):'');
    if(sig===marksSig) return; marksSig=sig;
    box.innerHTML='';
    if(!dur||!createCues.length) return;
    createCues.forEach(function(c){
      var s=document.createElement('span');
      s.style.left=(Math.max(0,c[0]/dur*100))+'%';
      s.style.width=(Math.max(0.5,(c[1]-c[0])/dur*100))+'%';
      s.title=fmt(c[0])+' → '+fmt(c[1])+' · '+c[2];
      box.appendChild(s);
    });
  }
  function renderCreateList(){
    var box=document.getElementById('mmCreateList'); if(!box) return;
    box.innerHTML='';
    createCues.forEach(function(c,idx){
      var row=document.createElement('div'); row.className='crow';
      var b=document.createElement('button'); b.type='button'; b.className='play';
      b.textContent=fmt(c[0])+' → '+fmt(c[1])+' · '+c[2];
      b.setAttribute('aria-label','Écouter la ligne');
      b.addEventListener('click',function(ev){ ev.stopPropagation(); closeInfo(); previewSegment(c[0],c[1]); });
      row.appendChild(b);
      var ed=document.createElement('button'); ed.type='button'; ed.className='mini'; ed.textContent='✎'; ed.setAttribute('aria-label','Modifier la ligne');
      ed.addEventListener('click',function(ev){ ev.stopPropagation(); loadCueForEdit(idx); });
      row.appendChild(ed);
      var del=document.createElement('button'); del.type='button'; del.className='mini'; del.textContent='🗑'; del.setAttribute('aria-label','Supprimer la ligne');
      del.addEventListener('click',function(ev){ ev.stopPropagation(); deleteCue(idx); });
      row.appendChild(del);
      box.appendChild(row);
    });
  }
  function saveCreate(){
    try{ localStorage.setItem(CREATE_KEY, JSON.stringify(createCues)); }catch(e){}
    if(createCues.length){ customCues=createCues; customName='Mes sous-titres créés'; customOffset=0; saveCustom(); }
    else if(customName==='Mes sous-titres créés'){ customCues=null; customName=''; customOffset=0; saveCustom(); }
    refreshCustomRow(); renderCreateList(); renderCueMarks(); updateCreateState();
  }
  function nowT(){ try{ return player&&player.getCurrentTime?player.getCurrentTime()||0:0; }catch(e){ return 0; } }
  function pauseNow(cb){ try{ if(player&&player.pauseVideo) player.pauseVideo(); }catch(e){} setTimeout(cb,120); }
  function finalizePending(endT){
    var txtEl=document.getElementById('mmCreateText');
    var txt=txtEl?txtEl.value.trim():'';
    if(pendingStart===null) return true;
    if(!txt){ updateCreateState('Tape d’abord la phrase, puis ✓ Valider.'); return false; }
    var end=Math.max(endT+0.5, pendingStart+1);
    var cue=[Math.round(pendingStart*100)/100, Math.round(end*100)/100, txt];
    if(editingIdx>=0&&createCues[editingIdx]) createCues[editingIdx]=cue; else createCues.push(cue);
    editingIdx=-1;
    createCues.sort(function(a,b){ return a[0]-b[0]; });
    for(var i=0;i<createCues.length-1;i++){
      var lim=Math.round((createCues[i+1][0]-0.08)*100)/100;
      if(createCues[i][1]>lim) createCues[i][1]=Math.max(createCues[i][0]+0.4,lim);
    }
    pendingStart=null; pendingEnd=null;
    if(txtEl) txtEl.value='';
    saveCreate();
    return true;
  }
  function captureCreateEnd(){
    previewEnd=null;
    pauseNow(function(){
      var t=nowT();
      pendingEnd=t;
      var txtEl=document.getElementById('mmCreateText');
      if(txtEl){ txtEl.value=''; txtEl.focus(); }
      updateCreateState('Phrase terminée à '+fmt(t)+' — tape la phrase que tu viens d’entendre, puis ✓ Valider.');
    });
  }
  function createMark(){
    var txtEl=document.getElementById('mmCreateText');
    if(pendingEnd!==null&&editingIdx<0){ if(txtEl) txtEl.focus(); updateCreateState('Heures déjà notées ('+fmt(pendingStart)+' → '+fmt(pendingEnd)+') — tape la phrase, puis ✓ Valider.'); return; }
    if(pendingEnd!==null&&editingIdx>=0){ pendingStart=nowT(); pendingEnd=null; previewEnd=null; try{ if(player&&player.playVideo) player.playVideo(); }catch(e){} updateCreateState('Nouveau début noté à '+fmt(pendingStart)+' — touche « ■ Fin » à la nouvelle fin.'); return; }
    if(pendingStart===null){
      pendingStart=nowT(); pendingEnd=null; previewEnd=null;
      if(txtEl) txtEl.value='';
      try{ if(player&&player.playVideo) player.playVideo(); }catch(e){}
      updateCreateState('Début '+fmt(pendingStart)+' noté — la vidéo continue : « ■ Fin » à la fin de la phrase.');
      return;
    }
    captureCreateEnd();
  }
  function createValidate(){
    if(pendingEnd!==null){ finalizePending(pendingEnd); return; }
    if(pendingStart!==null){ captureCreateEnd(); return; }
    updateCreateState('D’abord, touche « ＋ Début » au moment où la phrase commence.');
  }
  function exportSrt(){
    if(!createCues.length){ updateCreateState('Aucune ligne créée pour l’instant.'); return; }
    var blob=new Blob([cuesToSrt(createCues)],{type:'text/plain;charset=utf-8'});
    var a=document.createElement('a');
    a.href=URL.createObjectURL(blob); a.download='sous-titres-'+ep.id+'.srt';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function(){ URL.revokeObjectURL(a.href); },4000);
  }
  function exportVtt(){
    if(!createCues.length){ updateCreateState('Aucune ligne créée pour l’instant.'); return; }
    var blob=new Blob([cuesToVtt(createCues)],{type:'text/vtt;charset=utf-8'});
    var a=document.createElement('a');
    a.href=URL.createObjectURL(blob); a.download='sous-titres-'+ep.id+'.vtt';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function(){ URL.revokeObjectURL(a.href); },4000);
  }
  function subStatusText(){
    if(customCues&&customCues.length) return 'Sous-titres : les tiens ('+(customName||'fichier personnel')+'), synchronisés sur cet appareil.';
    if(ep.subfr) return 'Sous-titres : français synchronisé (fichier du robot).';
    var lang=ep.lang||{};
    if(lang.fr&&lang.fr_kind==='cc') return 'Sous-titres : français disponible dans le lecteur.';
    if(lang.fr) return 'Sous-titres : français automatique YouTube disponible.';
    return 'Sous-titres : aucune piste française détectée pour cet épisode.';
  }
  function fillInfo(){
    refreshCustomRow();
    renderCreateList();
    var t=document.getElementById('mmInfoTitle'), m=document.getElementById('mmInfoMeta'),
        st=document.getElementById('mmInfoSubs'), nx=document.getElementById('mmInfoNext');
    if(t) t.textContent=s.titre+' — Épisode '+ep.n;
    if(m) m.textContent=[s.chaine,s.annees,ep.duree?fmt(ep.duree):''].filter(Boolean).join(' · ');
    if(st) st.textContent=subStatusText();
    if(nx){
      var _l=eps(s), idx=_l.indexOf(ep), nxt=_l[idx+1];
      nx.textContent=nxt?('Prochain épisode : '+nxt.n+(nxt.titre?' — '+nxt.titre:'')):'Dernier épisode du catalogue.';
    }
    var rs=document.getElementById('mmInfoResume');
    if(rs){ if(ep.resume){ rs.textContent=ep.resume; rs.style.display=''; } else { rs.textContent=''; rs.style.display='none'; } }
  }
  function openInfo(){ fillInfo(); updateShareLabel(); var pn=document.getElementById('mmInfoPanel'); if(pn) pn.classList.add('open'); }
  function closeInfo(){ var pn=document.getElementById('mmInfoPanel'); if(pn) pn.classList.remove('open'); }
  function setLabel(){
    btn.setAttribute('aria-pressed',on?'true':'false');
    if(btn.id==='ccBtn') btn.textContent=on?'Sous-titres FR : activés':'Sous-titres FR : arrêt';
    if(ccBtnIn) ccBtnIn.setAttribute('aria-pressed',on?'true':'false');
  }
  async function loadCues(){
    if(cues!==null||!ep.subfr) return;
    var urls=[ep.subfr, 'https://ma-minette-2.pages.dev/'+String(ep.subfr).replace(/^\//,'')];
    for(var i=0;i<urls.length;i++){
      try{ var r=await fetch(urls[i]); if(r.ok){ var d=await r.json(); cues=(d&&d.cues)||[]; return; } }catch(e){}
    }
    cues=[];
  }
  function _fmtSrt(t){ t=Math.max(0,Math.round((t||0)*1000)); var h=Math.floor(t/3600000), m=Math.floor(t%3600000/60000), sec=Math.floor(t%60000/1000), ms=t%1000; function p2(x){ return String(x).padStart(2,'0'); } return p2(h)+':'+p2(m)+':'+p2(sec)+','+String(ms).padStart(3,'0'); }
    async function telechargerSrt(){
      await loadCues();
      if(!cues||!cues.length){ if(line) line.textContent='Aucun sous-titre FR du robot à télécharger pour cet épisode.'; return; }
      var txt=cues.map(function(c,i){ return (i+1)+'\n'+_fmtSrt(c[0])+' --> '+_fmtSrt(c[1])+'\n'+String(c[2]||'').replace(/\s+/g,' ').trim()+'\n'; }).join('\n');
      var blob=new Blob(['﻿'+txt],{type:'text/plain;charset=utf-8'});
      var a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download=(s.id||'episode')+'-'+(ep.n||'')+'.srt'; document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function(){ URL.revokeObjectURL(a.href); },4000);
    }
    function brancherBoutonSrt(){
      var b=document.getElementById('mmSrtBtn'); if(b||!ep.subfr) return;
      b=document.createElement('button'); b.id='mmSrtBtn'; b.type='button'; b.className='ccbtn'; b.textContent='⬇ Télécharger .srt';
      b.addEventListener('click',telechargerSrt);
      var zone=line?line.parentNode:null;
      if(zone) zone.appendChild(b); else if(btn.parentNode) btn.parentNode.appendChild(b);
    }
    brancherBoutonSrt();
    function selectFR(){
    if(!player||!player.setOption) return false;
    try{ player.setOption('captions','language','fr'); }catch(e){}
    var track={languageCode:'fr'};
    try{
      var list=player.getOption&&player.getOption('captions','tracklist');
      var found=(list||[]).find(function(t){return t&&t.languageCode==='fr';});
      if(found) track=found;
    }catch(e){}
    try{ player.setOption('captions','track',track); }catch(e){ return false; }
    try{ player.setOption('captions','reload',true); }catch(e){}
    return true;
  }
  function clearCaps(){ try{ if(player&&player.unloadModule) player.unloadModule('captions'); }catch(e){} }
  function isPlaying(){ try{ return player&&player.getPlayerState&&player.getPlayerState()===1; }catch(e){ return false; } }
  function showControls(){
    box.classList.remove('mmhide');
    if(hideTimer){ clearTimeout(hideTimer); hideTimer=null; }
    if(isPlaying()){ hideTimer=setTimeout(function(){ box.classList.add('mmhide'); },2800); }
  }
  function togglePlay(){
    previewEnd=null;
    if(!player) return;
    try{
      if(isPlaying()){ player.pauseVideo(); }
      else{
        if(player.getPlayerState&&player.getPlayerState()===0&&player.seekTo){ try{ player.seekTo(0,true); }catch(e){} }
        player.playVideo();
      }
    }catch(e){}
    setTimeout(updateUI,120);
  }
  function updateUI(){
    if(!player) return;
    var playing=false, dur=0, cur=0;
    try{ playing=isPlaying(); }catch(e){}
    try{ dur=player.getDuration?player.getDuration()||0:0; }catch(e){}
    try{ cur=player.getCurrentTime?player.getCurrentTime()||0:0; }catch(e){}
    box.classList.toggle('mmplaying',playing);
    try{ var _pf=document.getElementById('mmProgFill'); if(_pf&&dur>0) _pf.style.width=(cur/dur*100)+'%'; }catch(e){}
    try{ var _pi=document.getElementById('mmPauseInfo'); if(_pi){ var _st2=player.getPlayerState?player.getPlayerState():-1; if(ready&&!playing&&_st2!==0){ _pi.textContent='Pause à '+fmt(cur); _pi.style.opacity='1'; } else _pi.style.opacity='0'; } }catch(e){}
    if(playBtn) playBtn.textContent=playing?'❚❚':'▶'; var _cpb=document.getElementById('mmCreatePlayBtn'); if(_cpb) _cpb.textContent=playing?'❚❚ Pause':'▶ Lecture';
    if(bigBtn) bigBtn.textContent=(player.getPlayerState&&player.getPlayerState()===0)?'↻':'▶';
    if(timeEl&&!seeking) timeEl.textContent=fmt(cur)+' / '+fmt(dur);
    if(seek&&!seeking&&dur>0) seek.value=String(Math.round(cur/dur*1000));
  }
  function tickCC(){
    var list=(customCues&&customCues.length)?customCues:cues;
    if(!on||!list||!list.length||!player||!player.getCurrentTime) return;
    var t=0; try{ t=player.getCurrentTime()||0; }catch(e){ return; }
    if(list===customCues) t-=customOffset;
    var lo=0, hi=list.length-1, ans=-1;
    while(lo<=hi){ var mid=(lo+hi)>>1; if(list[mid][1]>=t){ ans=mid; hi=mid-1; } else lo=mid+1; }
    var c=ans>=0?list[ans]:null;
    var txt=(c&&t>=c[0])?c[2]:'';
    line.textContent=txt; line.style.display=txt?'block':'none';
  }
  function poll(){ if(previewEnd!==null&&nowT()>=previewEnd){ previewEnd=null; try{ if(player&&player.pauseVideo) player.pauseVideo(); }catch(e){} } tickCC(); updateUI(); renderCueMarks(); tickHist(); }
  if(ccBtnIn&&!hasFR(ep)) ccBtnIn.classList.add('ccnone');
  async function toggleCC(){
    if(!hasFR(ep)&&!(customCues&&customCues.length)){ openInfo(); return; }
    if(on){
      on=false; setLabel(); line.textContent=''; line.style.display='none';
      clearCaps();
      return;
    }
    await loadCues();
    if(!ready){
      await new Promise(function(res){ var t0=Date.now(); var iv=setInterval(function(){ if(ready||Date.now()-t0>8000){ clearInterval(iv); res(); } },200); });
    }
    var ok=false;
    if((customCues&&customCues.length)||(cues&&cues.length)){ clearCaps(); ok=true; }
    else if(selectFR()){ ok=true; }
    on=ok; setLabel();
    if(!ok){
      if(btn.id==='ccBtn') btn.textContent='Sous-titres FR : via CC du lecteur';
      setTimeout(setLabel,2600);
    }
  }
  function startPlayer(){
    if(window.__mm3player){ try{ window.__mm3player.destroy(); }catch(e){} window.__mm3player=null; }
    player=new YT.Player('ytHost',{ videoId:ep.id, width:'100%', height:'100%',
      playerVars:{controls:0,rel:0,modestbranding:1,playsinline:1,cc_load_policy:1,cc_lang_pref:'fr'},
      events:{
        onReady:function(){ ready=true; if(errTimer){ clearTimeout(errTimer); errTimer=null; } hideVideoError(); try{ if(player.setVolume) player.setVolume(80); }catch(e){} try{ if(player.setPlaybackRate) player.setPlaybackRate(playSpeed); }catch(e){} updateUI(); if(introDone) playEpisodeAuto(); },
        onStateChange:function(){ if(isPlaying()){ endShown=false; hideEndCard(); } updateUI(); if(isPlaying()) showControls(); },
        onError:function(ev){ showVideoError(ev&&ev.data); }
      } });
    window.__mm3player=player;
    if(errTimer){ clearTimeout(errTimer); } errTimer=setTimeout(function(){ if(!ready) showVideoError('timeout'); },15000);
  }
  if(window.YT&&YT.Player){ startPlayer(); }
  else{
    var prev=window.onYouTubeIframeAPIReady;
    window.onYouTubeIframeAPIReady=function(){ if(prev){ try{ prev(); }catch(e){} } startPlayer(); };
    var sc=document.createElement('script'); sc.src='https://www.youtube.com/iframe_api';
    sc.onerror=function(){ var host=document.getElementById('ytHost'); if(host) host.innerHTML='<div style="height:100%;display:grid;place-items:center;text-align:center;padding:16px"><div><p>Le lecteur n’a pas pu se charger.</p><a class="btn" href="https://www.youtube.com/watch?v='+encodeURIComponent(ep.id)+'" target="_blank" rel="noopener">Ouvrir sur YouTube</a></div></div>'; };
    document.head.appendChild(sc);
  }
  if(bigBtn) bigBtn.addEventListener('click',function(ev){ ev.stopPropagation(); togglePlay(); });
  if(playBtn) playBtn.addEventListener('click',function(ev){ ev.stopPropagation(); togglePlay(); });
  box.addEventListener('click',function(ev){
    if(ev.target.closest&&ev.target.closest('button,input,a')) return;
    if(box.classList.contains('mmhide')){ showControls(); return; }
    togglePlay();
  });
  ['mousemove','touchstart'].forEach(function(evt){ box.addEventListener(evt,function(){ showControls(); },{passive:true}); });
  if(ccBtnIn) ccBtnIn.addEventListener('click',function(ev){ ev.stopPropagation(); toggleCC(); });
  if(btn!==ccBtnIn) btn.addEventListener('click',toggleCC);
  if(muteBtn) muteBtn.addEventListener('click',function(ev){
    ev.stopPropagation();
    try{
      if(player.isMuted&&player.isMuted()){ player.unMute(); muteBtn.textContent='🔊'; }
      else{ player.mute(); muteBtn.textContent='🔇'; }
    }catch(e){}
  });
  if(vol) vol.addEventListener('input',function(){
    try{ if(player.setVolume) player.setVolume(parseInt(vol.value,10)||0); if(player.unMute&&player.isMuted&&player.isMuted()){ player.unMute(); if(muteBtn) muteBtn.textContent='🔊'; } }catch(e){}
  });
  if(seek){
    seek.addEventListener('input',function(){
      seeking=true;
      try{ var d=player.getDuration?player.getDuration()||0:0; if(timeEl) timeEl.textContent=fmt(d*(parseInt(seek.value,10)||0)/1000)+' / '+fmt(d); var _pf3=document.getElementById('mmProgFill'); if(_pf3) _pf3.style.width=((parseInt(seek.value,10)||0)/10)+'%'; }catch(e){}
    });
    seek.addEventListener('change',function(){ previewEnd=null;
      try{ var d=player.getDuration?player.getDuration()||0:0; if(player.seekTo) player.seekTo(d*(parseInt(seek.value,10)||0)/1000,true); }catch(e){}
      seeking=false; updateUI();
    });
  }
  var backBtn=document.getElementById('mmBackBtn'), fwdBtn=document.getElementById('mmFwdBtn'), errRetryBtn=document.getElementById('mmErrRetry'), errLinkBtn=document.getElementById('mmErrLink');
  if(backBtn) backBtn.addEventListener('click',function(ev){ ev.stopPropagation(); skipBy(-10); });
  if(fwdBtn) fwdBtn.addEventListener('click',function(ev){ ev.stopPropagation(); skipBy(10); });
  if(errRetryBtn) errRetryBtn.addEventListener('click',function(ev){ ev.stopPropagation(); hideVideoError(); ready=false; player=null; startPlayer(); });
  if(errLinkBtn) errLinkBtn.addEventListener('click',function(ev){ ev.stopPropagation(); try{ var lb=document.querySelector('[data-link-open]'); if(lb) lb.click(); }catch(e){} });
  if(fullBtn) fullBtn.addEventListener('click',function(ev){
    ev.stopPropagation();
    try{
      if(document.fullscreenElement){ document.exitFullscreen(); }
      else if(box.requestFullscreen){ var _fp=box.requestFullscreen(); if(_fp&&_fp.catch) _fp.catch(function(){}); try{ if(screen.orientation&&screen.orientation.lock&&window.matchMedia&&matchMedia('(orientation: portrait)').matches&&matchMedia('(pointer: coarse)').matches){ var _lp=screen.orientation.lock('landscape'); if(_lp&&_lp.catch) _lp.catch(function(){}); } }catch(e){} }
      else if(box.webkitRequestFullscreen){ box.webkitRequestFullscreen(); }
      else if(player&&player.getIframe&&player.getIframe().requestFullscreen){ player.getIframe().requestFullscreen(); }
    }catch(e){}
  });
  if(infoBtn) infoBtn.addEventListener('click',function(ev){ ev.stopPropagation(); openInfo(); });
  var infoClose=document.getElementById('mmInfoClose');
  if(infoClose) infoClose.addEventListener('click',function(ev){ ev.stopPropagation(); closeInfo(); });
  var infoPanel=document.getElementById('mmInfoPanel');
  if(infoPanel) infoPanel.addEventListener('click',function(ev){ if(ev.target===infoPanel) closeInfo(); });
  var ccSizeBtn=document.getElementById('mmCcSizeBtn');
  if(ccSizeBtn) ccSizeBtn.addEventListener('click',function(ev){ ev.stopPropagation(); ccSize=(ccSize==='s')?'m':(ccSize==='m'?'l':'s'); try{ localStorage.setItem('mm3-ccsize',ccSize); }catch(e){} applyCcSize(); });
  applyCcSize(); applySpeed(); applyCcBg();
  var fusionBtn=document.getElementById('mmFusionBtn'), arrSkipBtn=document.getElementById('mmArrSkip');
  if(fusionBtn) fusionBtn.addEventListener('click',function(ev){ ev.stopPropagation(); endArrival(); });
  if(arrSkipBtn) arrSkipBtn.addEventListener('click',function(ev){ ev.stopPropagation(); endArrival(); });
  var speedBtn=document.getElementById('mmSpeedBtn');
  if(speedBtn) speedBtn.addEventListener('click',function(ev){ ev.stopPropagation(); var _i=(speedRates.indexOf(playSpeed)+1)%speedRates.length; playSpeed=speedRates[_i]; try{ localStorage.setItem('mm3-speed',String(playSpeed)); }catch(e){} applySpeed(); });
  var ccBgBtn=document.getElementById('mmCcBgBtn');
  if(ccBgBtn) ccBgBtn.addEventListener('click',function(ev){ ev.stopPropagation(); ccBg=!ccBg; try{ localStorage.setItem('mm3-ccbg',ccBg?'on':'off'); }catch(e){} applyCcBg(); });
  var shareBtnTime=document.getElementById('mmShareBtnTime');
  if(shareBtnTime) shareBtnTime.addEventListener('click',function(ev){ ev.stopPropagation(); shareTimeLink(); });
  var endNextBtnEl=document.getElementById('mmEndNext'), endAgainBtn=document.getElementById('mmEndAgain'), endCloseBtn=document.getElementById('mmEndClose');
  if(endNextBtnEl) endNextBtnEl.addEventListener('click',function(ev){ ev.stopPropagation(); var nxt=nextEpisode(); hideEndCard(); location.hash=nxt?('#/voir/'+s.id+'/'+nxt.n):('#/serie/'+s.id); });
  if(endAgainBtn) endAgainBtn.addEventListener('click',function(ev){ ev.stopPropagation(); hideEndCard(); endShown=false; try{ if(player&&player.seekTo) player.seekTo(0,true); if(player&&player.playVideo) player.playVideo(); }catch(e){} showControls(); });
  if(endCloseBtn) endCloseBtn.addEventListener('click',function(ev){ ev.stopPropagation(); hideEndCard(); showSeekToast('Proposition d’épisode suivant annulée'); });
  var custBtn=document.getElementById('mmCustomBtn'), custFile=document.getElementById('mmCustomFile');
  if(custBtn&&custFile) custBtn.addEventListener('click',function(ev){ ev.stopPropagation(); custFile.click(); });
  if(custFile) custFile.addEventListener('change',async function(){
    var f=custFile.files&&custFile.files[0]; if(!f) return;
    try{
      var txt=await f.text();
      var parsed=parseSubs(txt);
      if(!parsed.length){ var st=document.getElementById('mmInfoSubs'); if(st) st.textContent='Sous-titres : fichier illisible (format .srt ou .vtt attendu).'; return; }
      customCues=parsed; customName=f.name; customOffset=0; saveCustom(); refreshCustomRow(); fillInfo();
      if(!on) toggleCC();
    }catch(e){}
    custFile.value='';
  });
  var offM=document.getElementById('mmOffMinus'), offP=document.getElementById('mmOffPlus'), custDel=document.getElementById('mmCustomDel');
  if(offM) offM.addEventListener('click',function(ev){ ev.stopPropagation(); customOffset=Math.round((customOffset-0.5)*10)/10; saveCustom(); refreshCustomRow(); });
  if(offP) offP.addEventListener('click',function(ev){ ev.stopPropagation(); customOffset=Math.round((customOffset+0.5)*10)/10; saveCustom(); refreshCustomRow(); });
  if(custDel) custDel.addEventListener('click',function(ev){ ev.stopPropagation(); customCues=null; customName=''; customOffset=0; saveCustom(); refreshCustomRow(); fillInfo(); });
  var createBtn=document.getElementById('mmCreateBtn'), createBar=document.getElementById('mmCreateBar');
  if(createBtn) createBtn.addEventListener('click',function(ev){
    ev.stopPropagation(); closeInfo();
    if(!createCues.length&&customCues&&customCues.length) createCues=customCues.map(function(c){ return [c[0],c[1],c[2]]; });
    if(createBar){ createBar.classList.add('open'); try{ createBar.scrollIntoView({block:'nearest'}); }catch(e){} }
    renderCreateList(); updateCreateState(); showControls();
  });
  var markBtn=document.getElementById('mmCreateMark');
  if(markBtn) markBtn.addEventListener('click',function(ev){ ev.stopPropagation(); createMark(); });
  var valBtn=document.getElementById('mmCreateValidate');
  if(valBtn) valBtn.addEventListener('click',function(ev){ ev.stopPropagation(); createValidate(); });
  var previewBtn=document.getElementById('mmPreviewBtn');
  if(previewBtn) previewBtn.addEventListener('click',function(ev){ ev.stopPropagation();
    if(pendingEnd!==null) previewSegment(pendingStart,pendingEnd);
    else if(createCues.length) previewSegment(createCues[createCues.length-1][0],createCues[createCues.length-1][1]);
    else updateCreateState('Touche d’abord « ＋ Début » puis « ■ Fin » pour pouvoir écouter un segment.');
  });
  var undoBtn=document.getElementById('mmUndoBtn');
  if(undoBtn) undoBtn.addEventListener('click',function(ev){ ev.stopPropagation();
    if(pendingStart!==null){ pendingStart=null; pendingEnd=null; editingIdx=-1; previewEnd=null; var _t=document.getElementById('mmCreateText'); if(_t) _t.value=''; updateCreateState(createCues.length?(createCues.length+' ligne(s) créée(s). Ligne en cours annulée.'):'Ligne en cours annulée.'); return; }
    if(createCues.length){ createCues.pop(); saveCreate(); updateCreateState('Dernière ligne annulée. Reste '+createCues.length+' ligne(s).'); }
    else updateCreateState('Aucune ligne à annuler.');
  });
  var exportVttBtn=document.getElementById('mmExportVttBtn');
  if(exportVttBtn) exportVttBtn.addEventListener('click',function(ev){ ev.stopPropagation(); exportVtt(); });
  var createTextEl=document.getElementById('mmCreateText');
  if(createTextEl) createTextEl.addEventListener('input',function(){ updateCreateState(); });
  if(window.__mmCreateKeys) document.removeEventListener('keydown',window.__mmCreateKeys);
  window.__mmCreateKeys=function(ev){
    var bar=document.getElementById('mmCreateBar'); if(!bar||!bar.classList.contains('open')) return;
    var tag=(ev.target&&ev.target.tagName)||'';
    if(tag==='TEXTAREA'||tag==='INPUT') return;
    var k=(ev.key||'').toLowerCase();
    if(k==='i'){ ev.preventDefault(); createMark(); }
    else if(k==='o'){ ev.preventDefault(); if(pendingStart!==null&&pendingEnd===null) captureCreateEnd(); }
    else if(k==='s'){ ev.preventDefault(); if(pendingEnd!==null) previewSegment(pendingStart,pendingEnd); }
  };
  document.addEventListener('keydown',window.__mmCreateKeys);
  var createPlayBtn=document.getElementById('mmCreatePlayBtn');
  if(createPlayBtn) createPlayBtn.addEventListener('click',function(ev){ ev.stopPropagation(); togglePlay(); setTimeout(refreshCreateButtons,150); });
  if(window.__mmFsHandler) document.removeEventListener('fullscreenchange',window.__mmFsHandler);
  window.__mmFsHandler=function(){
    try{ if(!document.fullscreenElement&&screen.orientation&&screen.orientation.unlock) screen.orientation.unlock(); }catch(e){}
    var bar=document.getElementById('mmCreateBar');
    if(document.fullscreenElement&&bar&&bar.classList.contains('open')){ pendingStart=null; pendingEnd=null; editingIdx=-1; previewEnd=null; bar.classList.remove('open'); refreshCreateButtons(); }
  };
  document.addEventListener('fullscreenchange',window.__mmFsHandler);
  var expBtn=document.getElementById('mmExportBtn');
  if(expBtn) expBtn.addEventListener('click',function(ev){ ev.stopPropagation(); exportSrt(); });
  async function sendToRobot(){
    if(!createCues.length){ updateCreateState('Crée d’abord quelques lignes, puis envoie-les au robot.'); return; }
    if(!RELAY_URL){ updateCreateState('Le relais robot n’est pas encore branché au site : exporte le .srt pour le garder — le bouton « Envoyer au robot » s’activera dès le branchement du relais.'); return; }
    updateCreateState('Envoi au robot en cours…');
    try{
      var r=await fetch(RELAY_URL.replace(/\/$/,'')+'/api/submit-subs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sid:s.id,n:ep.n,chaine:s.chaine||'',videoId:ep.id,format:'srt',text:cuesToSrt(createCues)})});
      var d=await r.json().catch(()=>({}));
      if(r.ok&&d.ok&&d.auto) updateCreateState('Envoyés au robot automatiquement ! '+createCues.length+' ligne(s) — en ligne au prochain passage du robot. Merci 🌸');
      else if(r.ok&&d.ok) updateCreateState('Envoyés au robot ! '+createCues.length+' ligne(s) attendent la validation de la propriétaire avant d’être en ligne. Merci 🌸');
      else if(r.status===409) updateCreateState('Ces sous-titres existent déjà pour cet épisode (en attente ou en ligne).');
      else if(r.status===429) updateCreateState('Trop d’envois d’un coup : réessaie dans une heure.');
      else updateCreateState('Envoi refusé par le robot ('+(d.error||r.status)+'). Tu peux toujours exporter le .srt et le partager.');
    }catch(e){ updateCreateState('Envoi impossible (pas de connexion ?) : exporte le .srt pour le garder.'); }
  }
  var shareBtn=document.getElementById('mmShareBtn');
  if(shareBtn) shareBtn.addEventListener('click',async function(ev){
    ev.stopPropagation();
    if(!createCues.length){ updateCreateState('Aucune ligne créée pour l’instant.'); return; }
    try{
      var file=new File([cuesToSrt(createCues)],'sous-titres-'+ep.id+'.srt',{type:'text/plain'});
      if(navigator.canShare&&navigator.canShare({files:[file]})){ await navigator.share({files:[file],title:'Sous-titres '+s.titre+' épisode '+ep.n}); return; }
    }catch(e){}
    exportSrt();
  });
  var robotBtn=document.getElementById('mmRobotBtn');
  if(robotBtn) robotBtn.addEventListener('click',function(ev){ ev.stopPropagation(); sendToRobot(); });
  var createClose=document.getElementById('mmCreateClose');
  if(createClose) createClose.addEventListener('click',function(ev){ ev.stopPropagation(); pendingStart=null; pendingEnd=null; editingIdx=-1; previewEnd=null; refreshCreateButtons(); if(createBar) createBar.classList.remove('open'); });
  if(window.__mmPlayerKeys) document.removeEventListener('keydown',window.__mmPlayerKeys);
  window.__mmPlayerKeys=function(ev){
    var tg=(ev.target&&ev.target.tagName)||'';
    if(tg==='INPUT'||tg==='TEXTAREA'||tg==='SELECT'||tg==='BUTTON'||(ev.target&&ev.target.isContentEditable)) return;
    var bar0=document.getElementById('mmCreateBar'); if(bar0&&bar0.classList.contains('open')) return;
    var lp0=document.getElementById('mmLinkPopup'); if(lp0&&!lp0.hidden) return;
    var k=(ev.key||'').toLowerCase();
    if(k===' '||k==='k'){ ev.preventDefault(); if(box.classList.contains('mmhide')){ showControls(); } else togglePlay(); }
    else if(k==='arrowright'){ ev.preventDefault(); skipBy(10); }
    else if(k==='arrowleft'){ ev.preventDefault(); skipBy(-10); }
    else if(k==='f'){ if(fullBtn) fullBtn.click(); }
    else if(k==='c'){ if(ccBtnIn) ccBtnIn.click(); }
  };
  document.addEventListener('keydown',window.__mmPlayerKeys);
  timer=setInterval(poll,250); window.__mm3ccTimer=timer;
  if(window.__mmHistVis) document.removeEventListener('visibilitychange',window.__mmHistVis);
  window.__mmHistVis=function(){ if(document.hidden) tickHist(true); };
  document.addEventListener('visibilitychange',window.__mmHistVis);
  loadCues().then(function(){ if(hasFR(ep)||(customCues&&customCues.length)) toggleCC(); });
  startArrival();
}
