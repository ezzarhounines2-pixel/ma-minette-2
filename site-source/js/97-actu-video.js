/* Module JS 97 — videos d'actus (v23). Decoupe de l'ancien template. */
/* mm-actu-video-file-v23 : couverture d'actu en vraie vidéo générée (robot) */
(function(){
  if(typeof ACTUS3 === 'undefined') return;
  function init(cover){
    var m = (location.hash || '').match(/^#\/actu\/(\d+)/);
    if(!m) return;
    var srcs = window.MM_ACTU_VIDEOS || {};
    var src = srcs[m[1]];
    if(!src || cover.dataset.avv) return;
    cover.dataset.avv = '1';
    var a = ACTUS3[+m[1]] || {};
    var poster = '';
    try{ var im0 = cover.querySelector('img.amag-real'); if(im0) poster = im0.getAttribute('src') || ''; }catch(e){}
    if(!poster){
      try{ for(var j = 0; j < SERIES3.length; j++){ if(SERIES3[j].id === a.series && SERIES3[j].affiche){ poster = SERIES3[j].affiche; break; } } }catch(e){}
    }
    poster = String(poster).replace(/"/g, '&quot;');
    cover.innerHTML = '<video class="avv-video" playsinline preload="metadata" poster="' + poster + '" controls><source src="' + src + '" type="video/mp4"></video>'
      + '<div class="avv-badge">🎬 ACTU EN VIDÉO</div>'
      + '<button type="button" class="avv-play"><span class="tri"></span><span>Écouter l’actu</span></button>';
    var v = cover.querySelector('video');
    var btn = cover.querySelector('.avv-play');
    btn.addEventListener('click', function(){ try{ v.play(); }catch(e){} });
    v.addEventListener('playing', function(){ btn.style.display = 'none'; });
    v.addEventListener('ended', function(){
      btn.style.display = 'flex';
      var sp = btn.querySelector('span:last-child');
      if(sp) sp.textContent = '↺ Réécouter l’actu';
    });
  }
  function scan(){
    var app = document.getElementById('app');
    if(!app) return;
    var c = app.querySelector('.amag-cover');
    if(c) init(c);
  }
  var app0 = document.getElementById('app');
  if(app0 && window.MutationObserver){ new MutationObserver(scan).observe(app0, {childList:true, subtree:true}); }
  window.addEventListener('hashchange', scan);
  scan();
})();
