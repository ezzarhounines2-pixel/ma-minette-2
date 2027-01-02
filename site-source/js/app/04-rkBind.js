/* Module app 04 — bloc contigu de l'ancien script principal, debute par rkBind. Ordre d'origine conserve. */
function rkBind(){
 var go=stEl("rkGo");if(!go)return;
 go.addEventListener("click",async function(){
  var url=stEl("rkUrl").value.trim();
  var st=stEl("rkStatus");
  var droit=stEl("rkDroits").checked;
  st.classList.remove("err");
  if(!/youtube\.com|youtu\.be/.test(url)&&!/^[A-Za-z0-9_-]{11}$/.test(url)){st.textContent="⚠️ Lien invalide : collez un lien YouTube public complet (ou un ID à 11 caractères).";st.classList.add("err");return;}
  if(!droit){st.textContent="⚠️ Cochez d’abord la confirmation des droits pour continuer.";st.classList.add("err");return;}
  st.textContent="⏳ Envoi au robot…";
  try{
   var r=await fetch(RELAY_URL.replace(/\/$/,'')+'/api/demande-gen',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({url:url,titre:stEl("rkTitre").value.trim(),langue:stEl("rkLang").value,sortie:stEl("rkSortie").value,droits:true})});
   var j={};try{j=await r.json();}catch(e){}
   if(!r.ok)throw new Error(j.message||('HTTP '+r.status));
   st.textContent="✅ "+(j.message||"Demande envoyée au robot.");
  }catch(e){
   st.textContent="⚠️ Envoi impossible pour le moment ("+(e&&e.message?e.message:e)+"). Réessayez dans quelques minutes.";
   st.classList.add("err");
  }
 });
}
function renderOutils(){
 
 var langOpts='<option value="">Choisir la langue…</option><option value="tr">Turc</option><option value="en">Anglais</option><option value="fr">Français (déjà)</option><option value="es">Espagnol</option><option value="ar">Arabe</option><option value="de">Allemand</option><option value="it">Italien</option><option value="pt">Portugais</option><option value="ru">Russe</option><option value="ko">Coréen</option>';
 var sortieOpts='<option value="les-deux">Les deux : sous-titres + vidéo incrustée</option><option value="srt">Fichier sous-titres seul (.srt/.vtt)</option><option value="video">Vidéo incrustée seule</option>';
 var html='<div class="wrap"><div class="mmtype" data-t="actu"><i></i>STUDIO — OUTILS</div><h1>Outils</h1><p class="lead">Des outils gratuits pour les visiteurs. Deux façons de fabriquer vos sous-titres en français : directement sur votre appareil (rien n’est envoyé ni stocké), ou par lien vidéo : le robot du site fabrique les sous-titres tout seul et les range dans la bibliothèque, sans que personne ait à valider.</p></div>';
 html+='<div class="outil-grid">';
 /* Studio navigateur */
 html+='<section class="outil-card"><h2>🎬 Générateur de sous-titres — sur votre appareil</h2>';
 html+='<p class="note">Déposez une vidéo de votre appareil (film, épisode, vidéo perso) : transcription Whisper dans le navigateur, aperçu avec les sous-titres par-dessus, puis téléchargement .srt/.vtt ou vidéo incrustée. Le fichier ne quitte jamais votre appareil.</p>';
 html+='<label class="st-drop" id="stDrop" for="stFile">📁 Glissez une vidéo ici, ou touchez pour choisir<br><small>MP4, WebM, MOV… tout reste sur votre appareil</small></label>';
 html+='<input type="file" id="stFile" accept="video/*" style="display:none">';
 html+='<div class="st-vwrap" id="stVwrap"><video id="stPreview" controls playsinline></video><div class="st-overlay" id="stOverlay"></div></div>';
 html+='<label class="lab" for="stLang">Langue de la vidéo</label><select id="stLang">'+langOpts+'</select>';
 html+='<progress id="stProg" max="100" value="0"></progress>';
 html+='<div class="actions"><button class="btn red" id="stBtnAuto">▶ Transcription automatique</button><button class="btn dark" id="stBtnTrad">Traduire en français</button></div>';
 html+='<div class="st-status" id="stStatus">En attente d’une vidéo…</div>';
 html+='<div class="st-cuehead"><span>Début</span><span>Fin</span><span>Texte</span><span></span></div>';
 html+='<div id="stCues"></div>';
 html+='<div class="actions"><button class="btn dark" id="stBtnAdd">＋ Ajouter une ligne</button></div>';
 html+='<div class="actions"><button class="btn" id="stBtnSrt">⬇ .srt</button><button class="btn" id="stBtnVtt">⬇ .vtt</button><button class="btn red" id="stBtnBurn">🎬 Vidéo incrustée (ordinateur)</button></div>';
 html+='<p class="note">Formats acceptés : <b>00:01:23,456</b>, <b>01:23,456</b> ou secondes (<b>83.5</b>). La transcription télécharge un modèle d’écoute (~150 Mo) au premier usage ; sur téléphone, préférez un ordinateur pour les longues vidéos.</p>';
 html+='</section>';
 /* Robot par lien */
 html+='<section class="outil-card"><h2>🔗 Générateur par lien — via le robot du site</h2>';
 html+='<p class="note">Pour une vidéo déjà en ligne (YouTube publique…) : collez le lien, c’est tout. Le robot transcrit, traduit en français, vérifie le résultat, range le fichier .srt dans la bibliothèque du site et prépare la vidéo incrustée si demandée — entièrement automatique, aucune validation nécessaire.</p>';
 html+='<label class="lab" for="rkUrl">Lien de la vidéo</label><input type="text" id="rkUrl" placeholder="https://www.youtube.com/watch?v=…">';
 html+='<label class="lab" for="rkTitre">Titre (optionnel, pour le nom des fichiers)</label><input type="text" id="rkTitre" placeholder="Nom de l’épisode ou du film">';
 html+='<label class="lab" for="rkLang">Langue de la vidéo</label><select id="rkLang"><option value="auto">Automatique (recommandé)</option><option value="tr">Turc</option><option value="en">Anglais</option><option value="es">Espagnol</option><option value="ar">Arabe</option><option value="de">Allemand</option></select>';
 html+='<label class="lab" for="rkSortie">Résultat souhaité</label><select id="rkSortie">'+sortieOpts+'</select>';
 html+='<label class="rkcheck"><input type="checkbox" id="rkDroits"><span>Je confirme disposer des droits sur cette vidéo, ou l’utiliser pour un usage personnel. Les vidéos payantes ou géo-bloquées ne sont pas traitées.</span></label>';
 html+='<div class="actions"><button class="btn red" id="rkGo">Envoyer ma demande</button></div>';
 html+='<div class="st-status" id="rkStatus">100 % automatique : le robot fabrique, vérifie le français du résultat, puis range le .srt dans la bibliothèque du site. Lien invalide, vidéo trop longue ou doublon = refus automatique, rien n’est publié.</div>';
 html+='<p class="note">🔒 Le robot ne stocke pas la vidéo : seuls les sous-titres fabriqués sont conservés puis lus par le lecteur du site (badge FR sur la fiche concernée). La vidéo incrustée, elle, vous est remise en téléchargement.</p>';
 html+='</section>';
 html+='</div></div>';
 app.innerHTML=html;
 stBindStudio();rkBind();
 
}

function _actuAffiche(a){   try{ var mp=window.MM_ACTU_IMGS||{}; var key=a.titreFr||a.titre||''; if(mp[key]) return mp[key]; if(a.titre&&mp[a.titre]) return mp[a.titre];   var blob=key+' '+(a.titre||'')+' '+((a.texteFr||'')+''); var cast=(a.acteurs&&a.acteurs.length)?a.acteurs:[];   for(var j=0;j<ACTEURS3.length;j++){ var nm=ACTEURS3[j].nom; if(nm&&(cast.indexOf(nm)>=0||blob.indexOf(nm)>=0)&&ACTEURS3[j].photo) return ACTEURS3[j].photo; } }catch(e){}   if(a.series&&byId[a.series]&&byId[a.series].affiche) return byId[a.series].affiche;   if(a.acteurs&&a.acteurs.length){ for(var i=0;i<SERIES3.length;i++){ if(_castingNoms(SERIES3[i]).indexOf(a.acteurs[0])>=0&&SERIES3[i].affiche) return SERIES3[i].affiche; } }   return ''; }
function _actuRepli(a){ try{ if(a.series&&byId[a.series]&&byId[a.series].affiche) return byId[a.series].affiche; if(a.serie_titre){ var _nt=_mm9Norm(a.serie_titre); for(var m=0;m<SERIES3.length;m++){ if((_mm9Norm(SERIES3[m].titre)===_nt||_mm9Norm(SERIES3[m].titre_fr||'')===_nt)&&SERIES3[m].affiche) return SERIES3[m].affiche; } } if(a.acteurs&&a.acteurs.length){ var _na=_mm9Norm(a.acteurs[0]); for(var k2=0;k2<ACTEURS3.length;k2++){ if(ACTEURS3[k2].nom&&_mm9Norm(ACTEURS3[k2].nom)===_na&&ACTEURS3[k2].photo) return ACTEURS3[k2].photo; } } }catch(e){} return ''; } function _actuCard(a){
  var idx=(ACTUS3||[]).indexOf(a);
  var affiche=_actuAffiche(a);
  var _rep=_actuRepli(a); var visuel=affiche?'<img loading="lazy" src="'+esc(affiche)+'" alt=""'+((_rep&&_rep!==affiche)?' onerror="this.onerror=null;this.src=&quot;'+esc(_rep)+'&quot;"':'')+'>':'<span class="actu-initiale">'+esc((a.titreFr||a.titre||'A').charAt(0))+'</span>';
  var badge=a.categorie==='rumeur'?'<span class="badge actu-badge rum">RUMEUR · NON CONFIRMÉE</span>':'';
  return '<a class="card actu-card ovl" href="#/actu/'+idx+'"><div class="poster actu-poster" style="background:'+esc(a.couleur||'linear-gradient(150deg,#2C2C2C,#121212)')+'">'+visuel+badge+'<span class="ptitre">'+esc(a.titreFr||a.titre||'Actu Ma Minette')+'</span></div></a>';
}
var _AMAG_SKY='<svg class="amag-sky" viewBox="0 0 800 210" preserveAspectRatio="none" aria-hidden="true"><path fill="#05060a" d="M0,210 L0,164 L44,164 L44,146 L78,146 L78,164 L128,164 L128,138 Q164,106 200,138 L200,164 L248,164 L248,124 L260,124 L260,90 L264,74 L268,90 L268,124 L280,124 L280,164 L338,164 L338,144 Q380,108 422,144 L422,164 L472,164 L472,134 L490,134 L490,68 L498,48 L506,68 L506,134 L524,134 L524,164 L580,164 L580,150 L628,150 L628,164 L680,164 L680,122 L686,122 L686,92 L690,76 L694,92 L694,122 L700,122 L700,164 L800,164 L800,210 Z"/></svg>';
var _amagFilter='actu';
function _amagMins(a){ var c=((a.texteFr||[]).join(' ')).length; if(!c&&a.resume) c=String(a.resume).length; return Math.max(1,Math.round(c/850)); }
function _amagMeta(a){ var m=[]; if(a.source)m.push(a.source); if(a.date)m.push(a.date); m.push('~'+_amagMins(a)+' min de lecture'); return m.join(' · '); }
function _amagCover(a,hero){
  var affiche=_actuAffiche(a);
  var init=esc(((a.serie_titre||a.titreFr||'M')+'').charAt(0).toUpperCase());
  var lab=esc(a.serie_titre||'Ma Minette');
  var badge=a.categorie==='rumeur'?'<span class="amag-badge rum">Rumeur · non confirmée</span>':(hero?'<span class="amag-badge">🔥 À la une</span>':'');
  var _rep=_actuRepli(a); var real=affiche?'<img class="amag-blur" loading="lazy" src="'+esc(affiche)+'" alt="" aria-hidden="true" onerror="this.style.display=&quot;none&quot;"><img class="amag-real" loading="lazy" src="'+esc(affiche)+'" alt=""'+((_rep&&_rep!==affiche)?' onerror="this.onerror=null;this.src=&quot;'+esc(_rep)+'&quot;"':'')+'><span class="amag-veil"></span>':'';
  return '<div class="amag-cover'+(affiche?' hasreal':'')+'" style="background:'+esc(a.couleur||'linear-gradient(150deg,#2C2C2C,#121212)')+'">'+real+badge+'<span class="amag-sun"></span>'+_AMAG_SKY+'<span class="amag-init">'+init+'</span><span class="amag-serielab">'+lab+'</span></div>';
}
function _amagCard(a){
  var idx=(ACTUS3||[]).indexOf(a);
  var fr=((a.texteFr&&a.texteFr.length)||a.resume)?'<span class="mmact39-fr">FR</span>':'';
  return '<a class="mmact39-row mmact39-rv" href="#/actu/'+idx+'">'+_amagCover(a,false)+'<span class="mmact39-tx"><span class="mmact39-title">'+esc(a.titreFr||a.titre||'Actu Ma Minette')+'</span><span class="mmact39-meta">'+esc(_amagMeta(a))+'</span></span>'+fr+'<span class="mmact39-chev">›</span></a>';
}
function _amagHero(a){
  var idx=(ACTUS3||[]).indexOf(a);
  return '<a class="amag-hero mmact39-hero mmact39-rv" href="#/actu/'+idx+'">'+_amagCover(a,true)+'<div class="amag-herobody"><div class="amag-meta">'+esc(_amagMeta(a))+'</div><h2 class="amag-htitle">'+esc(a.titreFr||a.titre||'Actu Ma Minette')+'</h2><span class="amag-readbtn">Lire en français →</span></div></a>';
}
function renderActuDetail(idx){
  var a=(ACTUS3||[])[parseInt(idx,10)];
  var html='<div class="wrap" style="max-width:840px;margin:0 auto">';
  html+='<button class="backbtn" onclick="history.back()">← Retour</button>';
  if(!a){ html+='<h1>Actu introuvable</h1><p class="lead">Cette actu n’est plus dans la liste.</p></div>'; app.innerHTML=html; return; }
  var affiche=_actuAffiche(a);
  var titreA=esc(a.titreFr||a.titre||'Actu Ma Minette');
  html+=(a.categorie==='rumeur'?'':'<div class="mmtype" data-t="actu"><i></i>ARTICLE — LE JOURNAL</div>'); html+=_amagCover(a,false);
  if(a.categorie==='rumeur') html+='<p><span class="badge actu-badge rum" style="position:static">RUMEUR · NON CONFIRMÉE</span></p>';
  html+='<h1 class="amag-rtitle">'+titreA+'</h1>';
  var meta=[]; if(a.source) meta.push('Selon '+a.source); if(a.date) meta.push(a.date); meta.push('~'+_amagMins(a)+' min de lecture');
  html+='<div class="meta"><span class="pill">Actu Ma Minette</span><span class="pill">'+esc(meta.join(' · '))+'</span>'+(((a.texteFr&&a.texteFr.length)||a.resume)?'<span class="pill" style="color:#D9A93C;border-color:rgba(217,169,60,.55)">🇫🇷 Texte FR vérifié</span>':'')+'</div>';
  html+=''+(Array.isArray(a.acteurs)&&a.acteurs.length?'<div class="meta">'+a.acteurs.map(function(nm){return '<span class="pill">Personne : <a href="#/acteur/'+encodeURIComponent(nm)+'">'+esc(nm)+'</a></span>';}).join('')+'</div>':'')+'<div class="actu-body">';
  if(a.texteFr&&a.texteFr.length){ if(a.texteFr.length>1){ html+='<p class="mmdeck">'+esc(a.texteFr[0])+'</p>'; a.texteFr.slice(1).forEach(function(p){ html+='<p>'+esc(p)+'</p>'; }); } else { a.texteFr.forEach(function(p){ html+='<p>'+esc(p)+'</p>'; }); } }
  else if(a.resume){ html+='<p>'+esc(a.resume)+'</p>'; }
  else { html+='<p>Le texte complet en français est en cours de préparation par le robot. En attendant, tu peux lire l’article original sur le site de la source ci-dessous.</p>'; }
  html+='</div>';
  if(a.lien) html+='<p style="color:var(--mut);font-size:13px">Source : <a href="'+esc(a.lien)+'" target="_blank" rel="noopener">'+esc(a.source||'site source')+'</a></p>';
  var _srel=(a.series&&byId[a.series])?byId[a.series]:null;
  if(!_srel&&a.serie_titre){ var _nt=_mm9Norm(a.serie_titre); SERIES3.forEach(function(o){ if(!_srel&&_mm9Norm(o.titre)===_nt) _srel=o; }); }
  if(_srel){ html+='<div class="mmrel"><span class="mmrel-thumb">'+(_srel.affiche?'<img src="'+esc(_srel.affiche)+'" alt="">':'<span class="mmrel-init">'+esc((_srel.titre||'?').charAt(0))+'</span>')+'</span><span class="mmrel-txt"><span class="mmrel-k">SÉRIE CONCERNÉE</span><span class="mmrel-t">'+esc(a.serie_titre||_srel.titre||'')+'</span></span><a class="btn dark" href="#/serie/'+esc(_srel.id)+'">Voir la fiche →</a></div>'; }
  if(_srel&&window.MUSIQUES3&&window.MUSIQUES3[_srel.id]){ var _mu=window.MUSIQUES3[_srel.id]; var _nb=0,_nc=0,_poch=''; (_mu.albums||[]).forEach(function(al){ if(!_poch&&al.pochette) _poch=al.pochette; (al.titres||[]).forEach(function(t){ _nb++; if(t.clip) _nc++; }); });
    html+='<h2 class="mmsec">Les musiques de cette série</h2><p class="mmsub">La bande-son officielle — aperçus 30 s et clips intégrés.</p><a class="mmsh-row" href="#/musique/'+encodeURIComponent(_srel.id)+'">'+(_poch?'<img class="mmsh-thumb" loading="lazy" src="'+esc(_poch)+'" alt="">':'<span class="mmsh-thumb">🎵</span>')+'<span class="mmsh-tt"><span class="mmsh-t">'+esc(_srel.titre)+' — la musique</span><span class="mmsh-s">'+_nb+' titre(s)'+(_nc?(' · '+_nc+' clip(s)'):'')+'</span></span><span class="mmsh-pill">'+(_nc?'🎬 CLIP':'ÉCOUTER')+'</span></a>'; }
  if(a.acteurs&&a.acteurs.length){ html+='<h2 class="mmsec">Les personnes citées</h2><p class="mmsub">Leur fiche complète — séries, articles et partenaires à l’écran.</p><div class="mmcastrow">'+a.acteurs.map(function(nm){ return _mm9CartePersonne(nm,''); }).join('')+'</div>'; }
  var _mm9Idx=parseInt(idx,10);
  var _memeSujet=(ACTUS3||[]).filter(function(x,i){ if(i===_mm9Idx) return false; if(a.series&&x.series===a.series) return true; if(_srel&&x.series===_srel.id) return true; var xa=x.acteurs||[]; return xa.some(function(nm){ return (a.acteurs||[]).some(function(m){ return _mm9Norm(m)===_mm9Norm(nm); }); }); }).slice(0,6);
  if(_memeSujet.length) html+='<h2 class="mmsec">Sur le même sujet</h2><div class="grid">'+_memeSujet.map(_actuCard).join('')+'</div>';

  html+='</div>'; app.innerHTML=html;
}
function rowActus(titre, list, href){
  if(!list||!list.length) return '';
  var h='<div class="rowhead"><h2>'+esc(titre)+'</h2>'+(href?'<a href="'+href+'">Tout voir</a>':'')+'</div><div class="row">';
  list.slice(0,12).forEach(function(a){ h+=_actuCard(a); });
  return h+'</div>';
}
function _castingNoms(s){ var c=s&&s.casting; var noms=[]; if(Array.isArray(c)) noms=c.slice(); else if(typeof c==='string'&&c) noms=c.split(','); var vus={}; noms.forEach(function(n){ n=String(n).replace(/\s*\([^)]*\)\s*$/,'').trim(); if(n&&!vus[n]) vus[n]=1; }); return Object.keys(vus); }
function renderActualites(){
  var actus=(ACTUS3||[]).filter(function(a){return a.categorie!=='rumeur';});
  var rums=(ACTUS3||[]).filter(function(a){return a.categorie==='rumeur';});
  var list=_amagFilter==='rumeur'?rums:actus;
  var html='<div class="wrap"><div class="amag-kicker">Le journal de la communauté</div><h1 class="amag-pagetitle">Actualités</h1><p class="amag-sub">Les nouvelles des séries turques, traduites et lues en français ici même — toujours avec la source et la date.</p>';
  html+='<div class="amag-chips mmact39-chips"><button type="button" class="amag-chip'+(_amagFilter==='actu'?' on':'')+'" data-amag-chip="actu">Actualités<span class="n">'+actus.length+'</span></button><button type="button" class="amag-chip rum'+(_amagFilter==='rumeur'?' on':'')+'" data-amag-chip="rumeur">Rumeurs & People<span class="n">'+rums.length+'</span></button></div>';
  if(_amagFilter==='rumeur'&&rums.length) html+='<p class="amag-sub" style="margin-top:-8px">Magazine people : toujours sourcé et daté, clairement indiqué non confirmé. Aucune rumeur inventée.</p>';
  if(list.length){ html+=_amagHero(list[0]); if(list.length>1) html+='<div class="mmact39-list">'+list.slice(1).map(_amagCard).join('')+'</div>'; }
  else html+='<p class="amag-sub">Aucun article pour le moment. Le robot ira chercher les prochaines aux sources validées.</p>';
  if(_amagFilter==='actu'&&list.length){ var _mm9Vis={}; (ACTUS3||[]).forEach(function(a){ (a.acteurs||[]).forEach(function(nm){ var c=_mm9CleanNom(nm); var k=_mm9Norm(c); if(k&&!_mm9Vis[k]) _mm9Vis[k]=c; }); }); var _mm9Vl=Object.keys(_mm9Vis).sort().map(function(k){ return _mm9Vis[k]; }); if(_mm9Vl.length){ html+='<h2 class="mmsec">Les visages du journal</h2><p class="mmsub">Les personnes des articles ci-dessus — touche un visage pour ouvrir sa fiche complète.</p><div class="mmcastrow">'+_mm9Vl.map(function(nm){ return _mm9CartePersonne(nm,''); }).join('')+'</div><p class="mmsub"><a href="#/personnes">Annuaire complet des personnes →</a> · <a href="#/chaines">Les chaînes →</a></p>'; } }
  html+='</div>'; app.innerHTML=html;
  app.querySelectorAll('[data-amag-chip]').forEach(function(b){ b.addEventListener('click',function(){ _amagFilter=b.getAttribute('data-amag-chip'); renderActualites(); }); });
  if(window.IntersectionObserver){ var _io=new IntersectionObserver(function(es){ es.forEach(function(en){ if(en.isIntersecting){ en.target.classList.add('in'); _io.unobserve(en.target); } }); },{threshold:.08}); app.querySelectorAll('.mmact39-rv').forEach(function(el){ _io.observe(el); }); }
}
function _normNom(s){ return String(s||'').toLowerCase().replace(/ı/g,'i').normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/\s+/g,' ').trim(); }
function _acteurDe(nom){ var r=null; (ACTEURS3||[]).forEach(function(a){ if(_normNom(a.nom)===_normNom(nom)) r=a; }); return r; }
function _mm9Norm(s){ return String(s||'').replace(/İ/g,'i').replace(/ı/g,'i').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[’‘]/g,"'").replace(/\s+/g,' ').trim(); }
var _mm9PersLett='';
function _mm9CleanNom(n){ return String(n||'').replace(/\s*\([^)]*\)\s*$/,'').replace(/\s+([şŞğĞüÜöÖçÇıİ])(\s|$)/g,'$1$2').replace(/\s+/g,' ').trim(); }
function _mm9CanonChaine(c){ var n=_mm9Norm(c); if(n==='trt1'||n==='trt 1') return 'TRT 1'; if(n==='atv') return 'ATV'; if(n==='kanal d') return 'Kanal D'; if(n==='show tv') return 'Show TV'; if(n==='star tv') return 'Star TV'; if(n==='now') return 'NOW'; return String(c||'').trim(); }
function _mm9UniversPersonnes(){ var map={}, ordre=[]; function add(nom){ nom=_mm9CleanNom(nom); if(!nom) return; var k=_mm9Norm(nom); if(!k||map[k]) return; map[k]=nom; ordre.push(k); } (ACTEURS3||[]).forEach(function(a){ add(a&&a.nom); }); SERIES3.forEach(function(s){ _castingNoms(s).forEach(add); }); (PROCH3||[]).forEach(function(x){ (x.casting_connu||[]).forEach(add); }); (ACTUS3||[]).forEach(function(a){ (a.acteurs||[]).forEach(add); }); return ordre.map(function(k){ return map[k]; }); }
function _mm9TxtArticle(a){ return _mm9Norm([a&&a.titreFr,a&&a.titre,a&&a.serie_titre,((a&&a.texteFr)||[]).join(' '),a&&a.resume,((a&&a.acteurs)||[]).join(' ')].join(' ')); }
var _mm9ArtCache=null;
function _mm9ArtTxts(){ if(_mm9ArtCache) return _mm9ArtCache; _mm9ArtCache=(ACTUS3||[]).map(function(a){ return _mm9TxtArticle(a); }); return _mm9ArtCache; }
function _mm9ArticlesPour(nom){ var n=_mm9Norm(nom); var prenom=n.split(' ')[0]||''; var txts=_mm9ArtTxts(); var reP=null; if(prenom.length>=4){ try{ reP=new RegExp('(^|[^a-z0-9])'+prenom.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'([^a-z0-9]|$)'); }catch(e){ reP=null; } } return (ACTUS3||[]).filter(function(a,i){ var t=txts[i]||''; if(n&&t.indexOf(n)>=0) return true; if(reP&&reP.test(t)) return true; return false; }); }
function _mm9CartePersonne(nm, metaTxt){ var aa=null; try{ aa=_acteurDe(nm); }catch(e){} var canon=aa&&aa.nom?_mm9CleanNom(aa.nom):_mm9CleanNom(nm); var av=aa&&aa.photo?'<span class="mmpers-ph"><img class="mmpers-blur" loading="lazy" src="'+esc(aa.photo)+'" alt="" aria-hidden="true"><img class="mmpers-real" loading="lazy" src="'+esc(aa.photo)+'" alt=""></span>':'<span class="mmpers-ph mmpers-phinit"><span>'+esc(canon.charAt(0))+'</span></span>'; return '<a class="mmcast-card" href="#/acteur/'+encodeURIComponent(canon)+'">'+av+'<span class="mmcast-name">'+esc(canon)+'</span>'+(metaTxt?'<span class="mm9-pmeta">'+esc(metaTxt)+'</span>':'<span class="mmcast-go">Sa fiche →</span>')+'</a>'; }
function renderActeur(nom){
  nom=decodeURIComponent(nom||''); if(!nom) nom='Acteur';
  var cle=_mm9Norm(nom);
  var _a=null; try{ _a=_acteurDe(nom); }catch(e){}
  var nomAffiche=_a&&_a.nom?_mm9CleanNom(_a.nom):_mm9CleanNom(nom);
  var oeuvres=SERIES3.filter(function(s){ return _castingNoms(s).some(function(n){ return _mm9Norm(n)===cle; }); });
  var proches=(PROCH3||[]).filter(function(x){ return (x.casting_connu||[]).some(function(n){ return _mm9Norm(_mm9CleanNom(n))===cle; }); });
  var news=_mm9ArticlesPour(nomAffiche);
  var _motsCoeur=/copain|petit.?ami|fianc|mariage|épouse|epouse|amoureux|en couple|relation|sépar|divorc|célibataire|vie privée|enceinte|grossesse/i;
  var privees=news.filter(function(a){ var blob=(a.titreFr||'')+' '+((a.texteFr||[]).join(' '))+' '+(a.resume||''); return _motsCoeur.test(blob); });
  function _extrait(a){ var txts=(a.texteFr&&a.texteFr.length)?a.texteFr:(a.resume?[a.resume]:[]); for(var i=0;i<txts.length;i++){ var ps=String(txts[i]).split(/\.(?=\s)/); for(var j=0;j<ps.length;j++){ if(_motsCoeur.test(ps[j])) return ps[j].trim().slice(0,180); } } return ''; }
  var _comp={}, roles=[];
  oeuvres.forEach(function(s){
    var _raw=[]; try{ _raw=Array.isArray(s.casting)?s.casting:String(s.casting||'').split(','); }catch(e){}
    var _role='';
    _raw.forEach(function(it){ var m=String(it).match(/^\s*(.+?)\s*\(([^)]+)\)\s*$/); var nm=m?m[1]:String(it); if(_mm9Norm(_mm9CleanNom(nm))===cle&&m) _role=m[2]; });
    roles.push({serie:s, role:_role});
    _castingNoms(s).forEach(function(n){ var k=_mm9Norm(n); if(k===cle||!k) return; if(!_comp[k]) _comp[k]={nom:_mm9CleanNom(n),c:0,series:[]}; _comp[k].c++; if(_comp[k].series.indexOf(s.titre)<0) _comp[k].series.push(s.titre); });
  });
  var partenaires=Object.keys(_comp).map(function(k){ return _comp[k]; }).sort(function(a,b){ return b.c-a.c||String(a.nom).localeCompare(String(b.nom),'fr'); }).slice(0,14);
  var MO=window.MUSIQUES3||{};
  var musiques=oeuvres.filter(function(s){ return MO[s.id]; });
  function ligne(href,thumb,title,sub,pill,round){
    var th=thumb?'<img class="mmsh-thumb'+(round?' round':'')+'" loading="lazy" src="'+esc(thumb)+'" alt="">':'<span class="mmsh-thumb'+(round?' round':'')+'">'+esc((title||'?').charAt(0).toUpperCase())+'</span>';
    return '<a class="mmsh-row" href="'+href+'">'+th+'<span class="mmsh-tt"><span class="mmsh-t">'+esc(title)+'</span>'+(sub?'<span class="mmsh-s">'+esc(sub)+'</span>':'')+'</span>'+(pill?'<span class="mmsh-pill">'+pill+'</span>':'')+'</a>';
  }
  var html='<div class="wrap"><button class="backbtn" type="button" data-back>← Retour</button>';
  var _photo=_a&&_a.photo?'<span class="mmbio-ph"><img class="mmbio-real" loading="lazy" src="'+esc(_a.photo)+'" alt="'+esc(nomAffiche)+'"></span>':'<span class="mmbio-ph mmbio-phinit">'+esc(nomAffiche.charAt(0))+'</span>';
  var _paysMap={'Turkey':'Turquie','United States':'États-Unis','United Kingdom':'Royaume-Uni','Germany':'Allemagne','France':'France'};
  var _meta='';
  if(_a&&_a.naissance){ var _mois=['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre']; var _d=String(_a.naissance).split('-'); if(_d.length===3&&_mois[parseInt(_d[1],10)-1]){ var _jr=parseInt(_d[2],10); var _fem=(_a.bio&&/actrice/i.test(_a.bio))?'Née':'Né'; _meta+='<span class="pill">🎂 '+_fem+' le '+(_jr===1?'1er':_jr)+' '+_mois[parseInt(_d[1],10)-1]+' '+_d[0]+'</span>'; } }
  if(_a&&_a.pays) _meta+='<span class="pill">'+esc(_paysMap[_a.pays]||_a.pays)+'</span>';
  html+='<div class="mmbio-head">'+_photo+'<div class="mmbio-id"><div class="mmtype" data-t="personne"><i></i>PERSONNE</div><h1>'+esc(nomAffiche)+'</h1>'+(_meta?'<div class="meta">'+_meta+'</div>':'')
    +'<p class="mmbio-oneline">'+oeuvres.length+' série(s) au catalogue'+(partenaires.length?(' · '+partenaires.length+' partenaires'):'')+(news.length?(' · '+news.length+' article(s) dans le journal'):'')+(musiques.length?(' · '+musiques.length+' avec musiques'):'')+'</p>'
    +(_a&&_a.bio?'<p class="lead mmbio-bio">'+esc(_a.bio)+'</p>':'<p class="mmsub">Biographie en préparation — le robot l’ajoutera dès qu’une source fiable la fournira.</p>')
    +(_a?'<p class="prochnote" style="font-size:12px">Fiche sourcée'+(_a.photo_source?(' · photo : '+esc(_a.photo_source)):'')+(_a.bio?(' · bio : '+(_a.bio_url?'<a href="'+esc(_a.bio_url)+'" target="_blank" rel="noopener">'+esc(_a.bio_source||'Wikipédia')+'</a>':esc(_a.bio_source||'Wikipédia'))):'')+(_a.maj?(' · mise à jour '+esc(_a.maj)):'')+'.</p>':'')
    +'</div></div>';
  if(!_a){ html+='<div class="mm9-encadre"><h2>Fiche en construction</h2><p>Cette personne joue dans une série du catalogue ou dans les articles du journal, mais nous n’avons pas encore de portrait sourcé à afficher ici. Le robot enrichira cette fiche dès qu’une source fiable fournira sa photo et sa biographie. En attendant, ses rôles, partenaires et articles sont ci-dessous.</p></div>'; }
  var _tabs='<button type="button" class="mmbio-tab on" data-biotab="top">Aperçu</button>'+(roles.length?'<button type="button" class="mmbio-tab" data-biotab="bio-roles">Rôles · '+roles.length+'</button>':'')+(musiques.length?'<button type="button" class="mmbio-tab" data-biotab="bio-musiques">Musiques</button>':'')+(news.length?'<button type="button" class="mmbio-tab" data-biotab="bio-journal">Journal · '+news.length+'</button>':'')+(privees.length?'<button type="button" class="mmbio-tab" data-biotab="bio-privee">❤ Vie privée</button>':'')+(partenaires.length?'<button type="button" class="mmbio-tab" data-biotab="bio-partenaires">Partenaires</button>':'');
  html+='<nav class="mmbio-tabs" aria-label="Sections de la fiche">'+_tabs+'</nav>';
  if(roles.length){
    html+='<h2 class="mmsec" id="bio-roles">Ses rôles, série par série</h2><p class="mmsub">Chaque série du catalogue où elle ou il apparaît — avec le nom du personnage quand la chaîne le publie.</p>';
    html+='<div class="mmbio-roles">'; roles.forEach(function(r){ var s=r.serie; var sub=(r.role?('dans le rôle de '+r.role+' · '):'')+[s.annees||'',s.chaine||'',s.statut||''].filter(Boolean).join(' · ');
      html+=ligne('#/serie/'+encodeURIComponent(s.id), s.affiche||'', s.titre, sub, 'SÉRIE', false); }); html+='</div>';
  }
  if(musiques.length){
    html+='<h2 class="mmsec" id="bio-musiques">Les musiques de ses séries</h2><p class="mmsub">Bandes-son officielles des séries ci-dessus — aperçus 30 s et clips intégrés.</p>';
    musiques.forEach(function(s){ var e=MO[s.id]; var nb=0,nc=0,poch=''; (e.albums||[]).forEach(function(al){ if(!poch&&al.pochette) poch=al.pochette; (al.titres||[]).forEach(function(t){ nb++; if(t.clip) nc++; }); });
      html+=ligne('#/musique/'+encodeURIComponent(s.id), poch||e.affiche||'', s.titre+' — la musique', nb+' titre(s)'+(nc?(' · '+nc+' clip(s)'):'')+' · bande-son officielle', nc?'🎬 CLIP':'ÉCOUTER', false); });
  }
  if(proches.length){ html+='<h2 class="mmsec">Bientôt à l’écran</h2><p class="mmsub">Les prochaines séries annoncées qui comptent cette personne au casting.</p><div class="grid">'+proches.map(function(x){ var vis=x.affiche_tvmaze?'<img loading="lazy" src="'+esc(x.affiche_tvmaze)+'" alt="">':'<span class="proch-initiale">'+esc((x.titre||'?').charAt(0))+'</span>'; return '<a class="card ovl" href="#/prochainement/'+encodeURIComponent(x.titre||'')+'"><div class="poster">'+vis+'<span class="ptitre">'+esc(x.titre)+'</span></div></a>'; }).join('')+'</div>'; }
  if(news.length){
    html+='<h2 class="mmsec" id="bio-journal">Dans le journal — coulisses &amp; vie privée sourcés</h2><p class="mmsub">Les articles qui parlent de cette personne : interviews, annonces et coulisses, toujours avec la source et la date. Les rumeurs portent le badge « non confirmée » — rien n’est inventé.</p>';
    news.slice(0,10).forEach(function(a){ var idx=ACTUS3.indexOf(a); var href=idx>=0?('#/actu/'+idx):'#/actualites';
      var th=_actuAffiche(a);
      var thHtml=th?'<img class="mmsh-thumb" loading="lazy" src="'+esc(th)+'" alt="">':'<span class="mmsh-thumb">📰</span>';
      html+='<a class="mmsh-row mmbio-newrow" href="'+href+'">'+thHtml+'<span class="mmsh-tt"><span class="mmbio-nt">'+esc(a.titreFr||a.titre||'Article')+'</span><span class="mmsh-s">'+esc(_amagMeta(a))+'</span></span><span class="mmsh-pill">ARTICLE</span></a>'; });
  }
  if(privees.length){
    html+='<h2 class="mmsec" id="bio-privee">❤ Amour, mariage &amp; vie privée — dans le journal</h2><p class="mmsub">Les articles du journal qui parlent d’amour, de mariage ou de vie privée — des séries comme des vrais gens. Toujours avec la source et la date ; les rumeurs portent le badge rouge « non confirmée ». Ici, rien n’est inventé : quand le journal n’en parle pas, la rubrique reste vide et l’onglet n’apparaît pas.</p>';
    privees.slice(0,8).forEach(function(a){ var idx=ACTUS3.indexOf(a); var href=idx>=0?('#/actu/'+idx):'#/actualites'; var th=_actuAffiche(a); var ex=_extrait(a); var rum=a.categorie==='rumeur';
      html+='<a class="mmsh-row" href="'+href+'">'+(th?'<img class="mmsh-thumb" loading="lazy" src="'+esc(th)+'" alt="">':'<span class="mmsh-thumb">❤</span>')+'<span class="mmsh-tt"><span class="mmbio-nt">'+esc(a.titreFr||a.titre||'Article')+'</span>'+(ex?'<span class="mmsh-s mmbio-ex">« '+esc(ex)+' »</span>':'')+'<span class="mmsh-s">'+esc(_amagMeta(a))+'</span></span><span class="mmsh-pill'+(rum?' mmbio-rum':'')+'">'+(rum?'NON CONFIRMÉE':'ARTICLE')+'</span></a>'; });
  }
  if(partenaires.length){ html+='<h2 class="mmsec" id="bio-partenaires">Ses partenaires à l’écran</h2><p class="mmsub">Les personnes qui ont joué avec elle ou lui — touche un visage pour ouvrir sa fiche.</p><div class="mmcastrow">'+partenaires.map(function(p){ var meta=p.series.length?(p.series[0]+(p.series.length>1?(' +'+(p.series.length-1)):'')):''; return _mm9CartePersonne(p.nom, meta); }).join('')+'</div>'; }
  html+='<p class="mmsub"><a href="#/personnes">Annuaire complet des personnes →</a></p>';
  html+='</div>'; app.innerHTML=html;
  try{ bindBackFollow(); }catch(e){}
  try{
    var _btabs=document.querySelectorAll('[data-biotab]');
    _btabs.forEach(function(b){ b.addEventListener('click',function(){
      _btabs.forEach(function(x){ x.classList.toggle('on', x===b); });
      var t=b.getAttribute('data-biotab');
      if(t==='top'){ window.scrollTo({top:0,behavior:'smooth'}); }
      else { var el=document.getElementById(t); if(el) el.scrollIntoView({behavior:'smooth',block:'start'}); }
    }); });
    var _bioEl=document.querySelector('.mmbio-bio');
    if(_bioEl&&_a&&_a.bio&&_a.bio.length>280){
      var _full=_bioEl.textContent; _bioEl.textContent=_full.slice(0,280).trim()+'…';
      var _btn=document.createElement('button'); _btn.type='button'; _btn.className='mmbio-more'; _btn.textContent='Lire la suite ↓';
      _btn.addEventListener('click',function(){ _bioEl.textContent=_full; _btn.remove(); });
      _bioEl.parentNode.insertBefore(_btn,_bioEl.nextSibling);
    }
  }catch(e){}
}
function renderPersonnes(){
  var univers=_mm9UniversPersonnes().sort(function(a,b){ return String(a).localeCompare(String(b),'fr'); });
  var nbS={}; SERIES3.forEach(function(s){ _castingNoms(s).forEach(function(n){ var k=_mm9Norm(n); nbS[k]=(nbS[k]||0)+1; }); });
  var lettres=[], vus={};
  univers.forEach(function(nm){ var L=(_mm9Norm(nm).charAt(0)||'?').toUpperCase(); if(!vus[L]){ vus[L]=1; lettres.push(L); } });
  var liste=univers.filter(function(nm){ return !_mm9PersLett||_mm9Norm(nm).charAt(0).toUpperCase()===_mm9PersLett; });
  var html='<div class="wrap"><div class="mmtype" data-t="personne"><i></i>ANNUAIRE</div><h1>Personnes</h1><p class="lead">Toutes les personnes des séries et du journal — acteurs, actrices et visages du catalogue. Touche un visage pour ouvrir sa fiche : ses séries, ses articles, ses partenaires à l’écran.</p>';
  html+='<div class="mm9-letters"><button type="button" data-mm9lett="" class="'+(_mm9PersLett?'':'on')+'">Toutes</button>'+lettres.map(function(L){ return '<button type="button" data-mm9lett="'+esc(L)+'" class="'+(_mm9PersLett===L?'on':'')+'">'+esc(L)+'</button>'; }).join('')+'</div>';
  html+='<p class="mmsub">'+liste.length+' personne(s)'+(_mm9PersLett?(' — lettre '+esc(_mm9PersLett)):'')+'</p>';
  html+='<div class="mm9-persgrid">'+liste.map(function(nm){ var k=_mm9Norm(nm); var na=_mm9ArticlesPour(nm).length; var _ns=nbS[k]||0; var meta=(_ns?(_ns+' série(s)'):'')+(na?((_ns?' · ':'')+na+' article(s)'):''); return _mm9CartePersonne(nm,meta); }).join('')+'</div>';
  html+='</div>'; app.innerHTML=html;
  app.querySelectorAll('[data-mm9lett]').forEach(function(b){ b.addEventListener('click',function(){ _mm9PersLett=b.getAttribute('data-mm9lett')||''; renderPersonnes(); }); });
}
function renderChaines(){
  var map={};
  function ensure(c){ var canon=_mm9CanonChaine(c); if(!canon) return null; var k=_mm9Norm(canon); if(!map[k]) map[k]={nom:canon,series:[],proch:[]}; return map[k]; }
  SERIES3.forEach(function(s){ var e=ensure(s.chaine); if(e&&s.categorie!=='ASIA'&&s.categorie!=='FR') e.series.push(s); });
  (PROCH3||[]).forEach(function(x){ var e=ensure(x.diffuseur); if(e) e.proch.push(x); });
  var liste=Object.keys(map).map(function(k){ return map[k]; }).filter(function(e){ return (e.series.length||e.proch.length)&&!/non pr/i.test(e.nom); }).sort(function(a,b){ return b.series.length-a.series.length||String(a.nom).localeCompare(String(b.nom),'fr'); });
  var html='<div class="wrap"><div class="mmtype" data-t="serie"><i></i>CHAÎNES</div><h1>Chaînes</h1><p class="lead">Les chaînes turques du catalogue — touche une chaîne pour retrouver toutes ses séries, ses prochaines sorties et ses articles.</p><div class="mm9-persgrid">';
  html+=liste.map(function(e){ var pool=e.series.filter(function(s){return s.affiche;}).slice().sort(function(a,b){return String(b.annees||'').localeCompare(String(a.annees||''));}); var vis=pool.slice(0,3).map(function(s){return s.affiche;}); var mos=vis.length?'<span class="mmch-mos">'+vis.map(function(src){return '<img loading="lazy" src="'+esc(src)+'" alt="">';}).join('')+'</span>':(e.proch[0]&&e.proch[0].affiche_tvmaze?'<span class="mmch-mos"><img loading="lazy" src="'+esc(e.proch[0].affiche_tvmaze)+'" alt=""></span>':'<span class="mmch-init">'+esc(e.nom.charAt(0).toUpperCase())+'</span>'); var meta=[e.series.length?(e.series.length+' série'+(e.series.length>1?'s':'')):'',e.proch.length?(e.proch.length+' bientôt'):''].filter(Boolean).join(' · '); return '<a class="mmch-card" href="#/chaine/'+encodeURIComponent(e.nom)+'">'+mos+'<span class="mmch-name">'+esc(e.nom)+'</span>'+(meta?'<span class="mmch-meta">'+meta+'</span>':'')+'</a>'; }).join('');
  html+='</div></div>'; app.innerHTML=html;
}
function renderChaine(nom){
  nom=decodeURIComponent(nom||''); var canon=_mm9CanonChaine(nom); var cle=_mm9Norm(canon);
  var series=SERIES3.filter(function(s){ return _mm9Norm(_mm9CanonChaine(s.chaine))===cle; });
  var proches=(PROCH3||[]).filter(function(x){ return _mm9Norm(_mm9CanonChaine(x.diffuseur))===cle; });
  var ids={}; series.forEach(function(s){ ids[s.id]=1; });
  var titres={}; series.forEach(function(s){ titres[_mm9Norm(s.titre)]=1; });
  var articles=(ACTUS3||[]).filter(function(a){ return ids[a.series]||titres[_mm9Norm(a.serie_titre)]; });
  var html='<div class="wrap"><div class="mmtype" data-t="serie"><i></i>CHAÎNE</div><h1>'+esc(canon)+'</h1><p class="lead">Tout ce que Ma Minette suit sur '+esc(canon)+' : les séries au catalogue, les prochaines sorties annoncées et les articles du journal.</p>';
  html+='<div class="meta"><span class="pill">'+series.length+' série'+(series.length>1?'s':'')+' au catalogue</span>'+(proches.length?'<span class="pill">'+proches.length+' bientôt</span>':'')+(articles.length?'<span class="pill">'+articles.length+' article'+(articles.length>1?'s':'')+'</span>':'')+'</div>';
  if(series.length) html+='<h2 class="mmsec">Ses séries sur Ma Minette</h2>'+row('',series);
  else html+='<p class="lead">Aucune série au catalogue pour cette chaîne pour le moment.</p>';
  if(proches.length){ html+='<h2 class="mmsec">Bientôt sur '+esc(canon)+'</h2><div class="grid">'+proches.map(function(x){ var vis=x.affiche_tvmaze?'<img loading="lazy" src="'+esc(x.affiche_tvmaze)+'" alt="">':'<span class="proch-initiale">'+esc((x.titre||'?').charAt(0))+'</span>'; return '<a class="card ovl" href="#/prochainement/'+encodeURIComponent(x.titre||'')+'"><div class="poster">'+vis+'<span class="ptitre">'+esc(x.titre)+'</span></div></a>'; }).join('')+'</div>'; }
  if(articles.length) html+='<h2 class="mmsec">Dans le journal</h2><div class="grid">'+articles.map(_actuCard).join('')+'</div>';
  html+='<p class="mmsub"><a href="#/series">Toutes les séries →</a> · <a href="#/chaines">Toutes les chaînes →</a></p></div>'; app.innerHTML=html;
}

function renderTag(tag){
  tag=decodeURIComponent(tag||''); if(!tag) tag='Tag';
  var cle=_mm9Norm(tag);
  var list=SERIES3.filter(function(s){ var gs=Array.isArray(s.genre)?s.genre:String(s.genre||'').split(','); return gs.some(function(g){ return _mm9Norm(g)===cle; }); });
  var chaines={}, genres={};
  list.forEach(function(s){ if(s.chaine){ var c=_mm9CanonChaine(s.chaine); chaines[_mm9Norm(c)]=c; } });
  SERIES3.forEach(function(s){ (Array.isArray(s.genre)?s.genre:[]).forEach(function(g){ if(g&&_mm9Norm(g)!==cle) genres[_mm9Norm(g)]=String(g).trim(); }); });
  var html='<div class="wrap"><div class="mmtype" data-t="serie"><i></i>GENRE</div><h1>#'+esc(tag)+'</h1><p class="lead">'+list.length+' série(s) dans ce genre.</p>';
  var cl=Object.keys(chaines).map(function(k){ return chaines[k]; });
  if(cl.length) html+='<div class="meta">'+cl.map(function(c){ return '<span class="pill"><a href="#/chaine/'+encodeURIComponent(c)+'">'+esc(c)+'</a></span>'; }).join('')+'</div>';
  if(list.length) html+='<div class="grid" style="margin-top:14px">'+list.map(function(s){ return card(s); }).join('')+'</div>';
  else html+='<p class="lead">Aucune série au catalogue dans ce genre pour le moment.</p>';
  var gl=Object.keys(genres).map(function(k){ return genres[k]; }).sort();
  if(gl.length) html+='<h2 class="mmsec">Autres genres</h2><div class="mm9-liensmag">'+gl.map(function(g){ return '<a class="pill" href="#/tag/'+encodeURIComponent(g)+'">'+esc(g)+'</a>'; }).join('')+'</div>';
  html+='</div>'; app.innerHTML=html;
}

function render(){
  stopVideo();
  var r=routes();
  if(r[0]==='series') renderSeries();
  else if(r[0]==='actualites') renderActualites();
  else if(r[0]==='acteur') renderActeur(r[1]);
  else if(r[0]==='personnes') renderPersonnes();
  else if(r[0]==='chaines') renderChaines();
  else if(r[0]==='chaine') renderChaine(r[1]);
  else if(r[0]==='tag') renderTag(r[1]);
  else if(r[0]==='serie') renderDetail(r[1]);
  else if(r[0]==='actu') renderActuDetail(r[1]);
  else if(r[0]==='prochainement') renderProchDetail(r[1]);
  else if(r[0]==='voir') renderWatch(r[1],r[2]);
  else if(r[0]==='mes-series') renderMesSeries();
  else if(r[0]==='outils') renderOutils();
  else if(r[0]==='clip'&&window.renderClip) renderClip(r[1],r[2]);   else if(r[0]==='musiques'&&window.renderMusiques) renderMusiques();   else if(r[0]==='musique'&&window.renderMusique) renderMusique(r[1]);   else if(r[0]==='recherche') renderRecherche();
  else renderHome();
  navState();
}
window.addEventListener('hashchange',()=>{render(); window.scrollTo(0,0);});
document.getElementById('headSearch').addEventListener('click',()=>{location.hash='#/recherche';});
render();
