/* Module JS 94-loupe.js — loupe photo plein ecran. Decoupe de l'ancien template (ordre d'execution preserve). */
/* mm-totale-v2-loupe : clic photo -> plein ecran assombri, zoom tactile */
(function(){
  var lb=document.createElement('div');
  lb.className='mmlb'; lb.setAttribute('role','dialog'); lb.setAttribute('aria-label','Photo agrandie');
  lb.innerHTML='<button type="button" class="mmlb-x" aria-label="Fermer">✕</button>'
    +'<img class="mmlb-img" alt="">'
    +'<div class="mmlb-cap"><div class="mmlb-title"></div>'
    +'<div class="mmlb-sub">Touche la photo pour la rapprocher, pince ou glisse pour la déplacer</div>'
    +'<button type="button" class="mmlb-go" hidden>Voir la fiche →</button></div>'
    +'<div class="mmlb-hint">Échap ou tape le fond sombre pour fermer</div>';
  document.body.appendChild(lb);
  var img=lb.querySelector('.mmlb-img'), title=lb.querySelector('.mmlb-title'),
      go=lb.querySelector('.mmlb-go'), route='', scale=1, tx=0, ty=0;
  function apply(){ img.style.transform='translate('+tx+'px,'+ty+'px) scale('+scale+')'; img.style.cursor=scale>1?'grab':'zoom-in'; }
  function open(src,cap,rt){
    scale=1; tx=0; ty=0;
    img.removeAttribute('src'); img.src=src; img.alt=cap||'';
    title.textContent=cap||''; route=rt||''; go.hidden=!route;
    lb.classList.add('open'); document.documentElement.classList.add('mmlock'); apply();
  }
  function close(){ lb.classList.remove('open'); document.documentElement.classList.remove('mmlock'); scale=1; tx=0; ty=0; }
  function openFrom(el){
    if(!el) return;
    var im = el.tagName==='IMG' ? el : el.querySelector('img'); if(!im) return;
    var a=el.closest ? el.closest('a') : null;
    var rt = a ? a.getAttribute('href') : '';
    var cap = im.alt || '';
    if(!cap){ var card=el.closest ? el.closest('.card') : null;
      var ht = card ? card.querySelector('h3,.mtitle,.titre,.cardtitle') : null;
      cap = ht ? ht.innerText.trim() : ''; }
    if(!cap){ var ph=el.closest ? el.closest('.acteur-head') : null;
      var h1 = ph ? ph.querySelector('h1') : null; cap = h1 ? h1.innerText.trim() : ''; }
    open(im.currentSrc||im.src, cap, (rt && rt.charAt(0)==='#') ? rt : '');
  }
  /* bouton loupe sur chaque affiche (decoration apres chaque rendu) */
  var app=document.getElementById('app'), ot=null;
  function decorate(){
    if(!app) return;
    app.querySelectorAll('.poster').forEach(function(p){
      if(p.querySelector('.mmzoomfab') || !p.querySelector('img')) return;
      var b=document.createElement('button');
      b.type='button'; b.className='mmzoomfab'; b.textContent='⤢';
      b.setAttribute('aria-label','Agrandir l’affiche'); b.setAttribute('title','Agrandir la photo');
      p.appendChild(b);
    });
  }
  if(app){
    new MutationObserver(function(){ if(ot) clearTimeout(ot); ot=setTimeout(decorate,60); }).observe(app,{childList:true,subtree:true});
    decorate();
  }
  document.addEventListener('click',function(ev){
    if(!ev.target.closest) return;
    var fab=ev.target.closest('.mmzoomfab');
    if(fab){ ev.preventDefault(); ev.stopPropagation(); openFrom(fab.closest('.poster')); return; }
    var ph=ev.target.closest('.acteur-photo');
    if(ph && ph.tagName==='IMG' && !ph.closest('a')){ ev.preventDefault(); openFrom(ph); }
  });
  lb.addEventListener('click',function(ev){ if(ev.target===lb) close(); });
  lb.querySelector('.mmlb-x').addEventListener('click',close);
  go.addEventListener('click',function(){ var r=route; close(); if(r) location.hash=r; });
  document.addEventListener('keydown',function(ev){ if(ev.key==='Escape' && lb.classList.contains('open')) close(); });
  /* zoom : tap = rapprocher/eloigner, glisser = deplacer, pince + molette */
  var pointers=new Map(), lastDist=0, moved=false, startX=0, startY=0, baseTx=0, baseTy=0;
  img.addEventListener('pointerdown',function(ev){
    try{ img.setPointerCapture(ev.pointerId); }catch(e){}
    pointers.set(ev.pointerId,{x:ev.clientX,y:ev.clientY});
    if(pointers.size===1){ moved=false; startX=ev.clientX; startY=ev.clientY; baseTx=tx; baseTy=ty; }
    if(pointers.size===2){ var pts=Array.from(pointers.values()); lastDist=Math.hypot(pts[0].x-pts[1].x,pts[0].y-pts[1].y); moved=true; }
  });
  img.addEventListener('pointermove',function(ev){
    if(!pointers.has(ev.pointerId)) return;
    pointers.set(ev.pointerId,{x:ev.clientX,y:ev.clientY});
    if(pointers.size===2){
      var pts=Array.from(pointers.values());
      var d=Math.hypot(pts[0].x-pts[1].x,pts[0].y-pts[1].y);
      if(lastDist>0){ scale=Math.min(3.5,Math.max(1,scale*d/lastDist)); if(scale===1){ tx=0; ty=0; } }
      lastDist=d; moved=true; apply(); return;
    }
    if(scale>1){ tx=baseTx+(ev.clientX-startX); ty=baseTy+(ev.clientY-startY);
      if(Math.abs(ev.clientX-startX)+Math.abs(ev.clientY-startY)>6) moved=true; apply(); }
  });
  function endP(ev){ pointers.delete(ev.pointerId); if(pointers.size<2) lastDist=0; }
  img.addEventListener('pointerup',function(ev){
    var was=moved; endP(ev);
    if(was || pointers.size>0) return;
    if(scale===1){
      var r=img.getBoundingClientRect();
      var ox=((ev.clientX-r.left)/r.width-0.5)*2, oy=((ev.clientY-r.top)/r.height-0.5)*2;
      scale=2; tx=-ox*r.width*0.25; ty=-oy*r.height*0.25;
    } else { scale=1; tx=0; ty=0; }
    apply();
  });
  img.addEventListener('pointercancel',endP);
  img.addEventListener('wheel',function(ev){
    ev.preventDefault();
    scale=Math.min(3.5,Math.max(1,scale*(ev.deltaY<0?1.12:0.9)));
    if(scale===1){ tx=0; ty=0; } apply();
  },{passive:false});
})();
