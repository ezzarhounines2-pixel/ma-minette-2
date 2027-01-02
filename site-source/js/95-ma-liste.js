/* Module JS 95-ma-liste.js — Ma liste 2.0. Decoupe de l'ancien template (ordre d'execution preserve). */
/* mm-totale-v2-laliste : Ma liste complete (Reprendre + Suivies + Journal + Alertes) */
function mmmlWatched(s){
  var P=progress(), H=hist(), total=eps(s).length, w=0;
  if(P[s.id]!==undefined) w=P[s.id];
  else if(H[s.id]) w=H[s.id].done?total:Math.max(0,(H[s.id].n||1)-1);
  return Math.max(0,Math.min(w,total));
}
function mmmlResume(s){
  var H=hist(), h=H[s.id]||null, total=eps(s).length, w=mmmlWatched(s);
  if(total>0 && w>=total) return null;
  if(h && !h.done && h.n) return {h:h,next:Math.min(h.n,total||h.n),watched:w,total:total};
  if(w>0 && total>0) return {h:null,next:w+1,watched:w,total:total};
  if(h && !h.done) return {h:h,next:h.n||1,watched:w,total:total};
  return null;
}
function renderMesSeries(){
  var appEl=document.getElementById('app'); if(!appEl) return;
  var ids=suivi(), list=ids.map(function(id){return byId[id];}).filter(Boolean);
  var H=hist(), P=progress();
  var repr=[], seenR={};
  Object.keys(H).forEach(function(id){ var s=byId[id]; if(!s) return; var r=mmmlResume(s); if(r){ repr.push({s:s,r:r}); seenR[id]=1; } });
  Object.keys(P).forEach(function(id){ if(seenR[id]) return; var s=byId[id]; if(!s) return; var r=mmmlResume(s); if(r){ repr.push({s:s,r:r}); seenR[id]=1; } });
  var html='<div class="wrap"><div class="mmtype" data-t="serie"><i></i>MA LISTE</div><h1>Ma liste</h1><p class="lead">Reprends où tu t’étais arrêtée, retrouve tes séries suivies et les actualités qui les concernent.</p>';
  if(repr.length){
    html+='<div class="rowhead" style="margin-top:22px"><h2>Reprendre</h2></div><div class="row">'+repr.map(function(x){
      var s=x.s,r=x.r,h=r.h;
      var pctEp=(h&&h.d&&h.t)?Math.min(100,Math.round(h.t/h.d*100)):0;
      var pctSerie=r.total?Math.round(r.watched/r.total*100):0;
      var meta=(h&&h.d&&h.t)?('Il reste '+fmtH(Math.max(0,h.d-h.t))+' dans cet épisode'):(r.watched+' / '+r.total+' épisodes');
      return '<div class="contcard"><a href="#/voir/'+esc(s.id)+'/'+r.next+'"><div class="contthumb">'+(s.affiche?'<img loading="lazy" src="'+esc(s.affiche)+'" alt="">':'')+(pctEp?'<div class="contbar"><i style="width:'+pctEp+'%"></i></div>':'')+'</div><div class="t">'+esc(s.titre)+' — Épisode '+r.next+'</div><div class="m">'+esc(meta)+'</div><div class="mmml-bar"><i style="width:'+pctSerie+'%"></i></div></a><button type="button" class="contdel" data-mmhistdel="'+esc(s.id)+'" aria-label="Retirer de la reprise">✕</button></div>';
    }).join('')+'</div>';
  }
  if(list.length){
    html+='<div class="rowhead" style="margin-top:22px"><h2>Tes séries suivies</h2></div><div class="grid" style="margin-top:6px">'+list.map(function(s){
      var total=eps(s).length, w=mmmlWatched(s), unw=total?Math.max(0,total-w):0;
      var label;
      if(!total) label=esc(s.statut||'Bientôt')+' · aucun épisode en ligne';
      else if(unw>0) label='<span class="mmml-new">'+unw+' épisode'+(unw>1?'s':'')+' à voir</span>';
      else label=(H[s.id]&&H[s.id].done?'Terminé':'À jour')+' · '+total+' épisodes';
      var bar=total?'<div class="mmml-bar"><i style="width:'+Math.round(w/total*100)+'%"></i></div>':'';
      return '<a class="card" href="#/serie/'+esc(s.id)+'"><div class="poster">'+(s.affiche?'<img loading="lazy" src="'+esc(s.affiche)+'" alt="'+esc(s.titre||'')+'">':'<div style="height:100%;display:grid;place-items:center;font-size:44px;font-weight:900;color:var(--mut)">'+esc((s.titre||'?').charAt(0))+'</div>')+'<button type="button" class="mmml-del" data-unfollow="'+esc(s.id)+'" aria-label="Retirer de ma liste" title="Retirer de ma liste">✕</button></div><div class="t">'+esc(s.titre)+'</div><div class="m">'+label+'</div>'+bar+'</a>';
    }).join('')+'</div>';
  }
  var idSet={}; ids.forEach(function(id){idSet[id]=1;}); repr.forEach(function(x){idSet[x.s.id]=1;});
  var actus=[]; (ACTUS3||[]).forEach(function(a,i){ if(a && idSet[a.series]) actus.push({a:a,i:i}); });
  if(actus.length){
    html+='<div class="rowhead" style="margin-top:22px"><h2>Le Journal de tes séries</h2><a href="#/actualites">Toutes les actus</a></div>'+actus.slice(0,5).map(function(x){
      var a=x.a;
      return '<a class="mmml-actu" href="#/actu/'+x.i+'"><div class="mmml-actu-t">'+esc(a.titreFr||a.titre||'')+'</div><div class="mmml-actu-m">'+esc(a.serie_titre||'')+(a.date?' · '+esc(a.date):'')+(a.source?' · '+esc(a.source):'')+'</div></a>';
    }).join('');
  } else if(list.length||repr.length){
    html+='<div class="rowhead" style="margin-top:22px"><h2>Le Journal de tes séries</h2></div><p class="mmml-note">Aucun article pour tes séries pour l’instant. Quand le Journal écrira sur une série que tu suis ou que tu regardes, tu la retrouveras ici.</p>';
  }
  var soon={}; try{ soon=JSON.parse(localStorage.getItem('mm3-soon')||'{}'); }catch(e){}
  var soonKeys=Object.keys(soon);
  if(soonKeys.length){
    html+='<div class="rowhead" style="margin-top:22px"><h2>Tes alertes Bientôt</h2></div>'+soonKeys.map(function(titre){
      return '<div class="mmml-rowline"><a class="mmml-actu" style="flex:1;margin-top:0" href="#/prochainement/'+encodeURIComponent(titre)+'"><div class="mmml-actu-t">'+esc(titre)+'</div><div class="mmml-actu-m">🔔 Tu seras prévenue de la première diffusion</div></a><button type="button" class="mmml-del2" data-soondel="'+esc(titre)+'" aria-label="Retirer l’alerte">✕</button></div>';
    }).join('');
  }
  if(!list.length&&!repr.length&&!soonKeys.length){
    html+='<div class="empty" style="margin-top:18px">Rien pour le moment — et c’est normal au premier jour.<br>Ouvre une série puis touche « + Ma liste » : elle apparaîtra ici, avec ta progression quand tu regarderas des épisodes.</div>'
      +'<p class="mmml-note">Ici, tu retrouveras : où tu t’étais arrêtée dans chaque série (avec le bouton Reprendre), tes séries suivies et leurs épisodes non vus, leurs actualités du Journal, et tes alertes « Bientôt ».</p>';
  }
  html+='</div>';
  appEl.innerHTML=html;
}
function mmmlRefreshActuBtns(){
  document.querySelectorAll('[data-actufollow]').forEach(function(b){
    var id=b.getAttribute('data-actufollow'), on=suivi().indexOf(id)>=0;
    b.classList.toggle('on',on);
    b.textContent=on?'✓ Série suivie':'＋ Suivre cette série';
  });
}
document.addEventListener('click',function(ev){
  if(!ev.target.closest) return;
  var unf=ev.target.closest('[data-unfollow]');
  if(unf){ ev.preventDefault(); ev.stopPropagation(); var id=unf.getAttribute('data-unfollow'); saveSuivi(suivi().filter(function(x){return x!==id;})); renderMesSeries(); window.scrollTo(0,0); return; }
  var hd=ev.target.closest('[data-mmhistdel]');
  if(hd){ ev.preventDefault(); ev.stopPropagation(); var id2=hd.getAttribute('data-mmhistdel'); var hh=hist(); delete hh[id2]; saveHist(hh); var pp=progress(); delete pp[id2]; saveProgress(pp); renderMesSeries(); return; }
  var sd=ev.target.closest('[data-soondel]');
  if(sd){ ev.preventDefault(); var titre=sd.getAttribute('data-soondel'); var m={}; try{m=JSON.parse(localStorage.getItem('mm3-soon')||'{}');}catch(e){} delete m[titre]; try{localStorage.setItem('mm3-soon',JSON.stringify(m));}catch(e){} renderMesSeries(); return; }
  var af=ev.target.closest('[data-actufollow]');
  if(af){ var id3=af.getAttribute('data-actufollow'); var arr=suivi(); var ix=arr.indexOf(id3); if(ix>=0) arr.splice(ix,1); else arr.push(id3); saveSuivi(arr); mmmlRefreshActuBtns(); return; }
});
/* decoration actu : bouton suivre la serie concernee */
(function(){
  var appEl=document.getElementById('app'); if(!appEl) return;
  var ot2=null;
  function deco(){
    var m=(location.hash||'').match(/^#\/actu\/(\d+)/); if(!m) return;
    if(appEl.querySelector('.mmml-actufollow')) return;
    var a=(typeof ACTUS3!=='undefined'&&ACTUS3)?ACTUS3[parseInt(m[1],10)]:null; if(!a||!a.series||!byId[a.series]) return;
    var s=byId[a.series];
    var bar=document.createElement('div'); bar.className='mmml-actufollow';
    bar.innerHTML='<button type="button" class="mmml-fbtn" data-actufollow="'+esc(s.id)+'">＋ Suivre cette série</button><span class="mmml-fnote">« '+esc(s.titre)+' » — ses actualités viendront dans ta liste</span>';
    var rel=appEl.querySelector('.mmrel');
    if(rel&&rel.parentNode) rel.parentNode.insertBefore(bar,rel);
    else { var w=appEl.querySelector('.wrap'); if(w) w.insertBefore(bar,w.firstChild); }
    mmmlRefreshActuBtns();
  }
  new MutationObserver(function(){ if(ot2) clearTimeout(ot2); ot2=setTimeout(deco,80); }).observe(appEl,{childList:true,subtree:true});
  deco();
})();
