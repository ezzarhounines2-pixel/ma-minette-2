/* Module JS 92-effets.js — effets 2026. Decoupe de l'ancien template (ordre d'execution preserve). */
/* mm-effets-2026-js : fondu des images, retour haptique doux,
   transitions de page natives (progressive, jamais obligatoire). */
(function(){
  try{ document.documentElement.classList.add('js-mmimg'); }catch(e){}
  function done(img){
    img.classList.add('mm-imgdone');
    var p=img.closest ? img.closest('.poster') : null;
    if(p){ p.classList.add('mmposterdone'); }
  }
  function scan(root){
    var scope = root && root.querySelectorAll ? root : document;
    var imgs = scope.querySelectorAll ? scope.querySelectorAll('#app img') : [];
    for(var i=0;i<imgs.length;i++){
      (function(img){
        if(img.dataset.mmdone){ return; }
        img.dataset.mmdone = '1';
        if(img.complete && img.naturalWidth > 0){ done(img); }
        else{
          img.addEventListener('load', function(){ done(img); }, {once:true});
          img.addEventListener('error', function(){ done(img); }, {once:true});
        }
      })(imgs[i]);
    }
  }
  try{
    scan(document);
    var app=document.getElementById('app');
    if(app && window.MutationObserver){
      var t=null;
      var mo=new MutationObserver(function(){ clearTimeout(t); t=setTimeout(function(){ scan(app); }, 60); });
      mo.observe(app, {childList:true, subtree:true});
    }
  }catch(e){}
  try{
    document.addEventListener('pointerdown', function(e){
      var b=e.target.closest ? e.target.closest('[data-follow],[data-soon],.amag-chip,.btn') : null;
      if(b && navigator.vibrate){ navigator.vibrate(8); }
    }, {capture:true, passive:true});
  }catch(e){}
  var vtBusy=false;
  document.addEventListener('hashchange', function(e){
    if(vtBusy || !document.startViewTransition){ return; }
    if(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches){ return; }
    var to=location.hash || '#/';
    if(to.indexOf('#/voir')===0){ return; }
    e.preventDefault(); e.stopPropagation();
    vtBusy=true;
    function run(){ if(typeof render==='function'){ render(); } window.scrollTo(0,0); }
    try{
      var tr=document.startViewTransition(run);
      if(tr && tr.finished){ tr.finished.finally(function(){ vtBusy=false; }); }
      else{ vtBusy=false; }
    }catch(err){ vtBusy=false; run(); }
  }, true);
})();
