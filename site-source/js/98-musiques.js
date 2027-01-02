/* Module JS 98 — rubrique Musiques (lecteur d'apercus, pages album/clip). Decoupe de l'ancien template. */
/* mm-musiques-v25 : rubrique Musiques des series + lecteur d'apercus */
(function(){
  var MO = window.MUSIQUES3 || {};
  function escM(s){
    var map = {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'};
    return String(s==null?'':s).replace(/[&<>"']/g, function(c){ return map[c]; });
  }
  function routeParts(){
    return String(location.hash||'').replace('#/','').split('/').filter(function(x){ return x.length>0; }).map(function(x){ try{ return decodeURIComponent(x); }catch(e){ return x; } });
  }
  function nbTitres(e){ var n=0; (e.albums||[]).forEach(function(a){ n += (a.titres||[]).length; }); return n; }

  /* ---------- lecteur d'apercus ---------- */
  var etat = { audio:new Audio(), liste:[], idx:-1, chaine:false };
  function bar(){
    var b = document.getElementById('mmusBar');
    if(b) return b;
    b = document.createElement('div');
    b.className = 'mmus-bar'; b.id = 'mmusBar';
    b.innerHTML = '<div class="mmus-bar-row"><img id="mmusBarImg" alt=""><div class="bt"><div class="btt" id="mmusBarT"></div><div class="bta" id="mmusBarA"></div></div><button type="button" class="mmus-bbtn" id="mmusBarPrev" aria-label="Titre précédent">⏮</button><button type="button" class="mmus-bbtn" id="mmusBarBtn" aria-label="Lecture ou pause">▶</button><button type="button" class="mmus-bbtn" id="mmusBarNext" aria-label="Titre suivant">⏭</button><button type="button" class="mmus-bx" id="mmusBarList" aria-label="Liste des titres de l’album" style="font-size:19px">☰</button><button type="button" class="mmus-bx" id="mmusBarX" aria-label="Fermer le lecteur">✕</button></div><input type="range" id="mmusBarProg" class="mmus45-prog" min="0" max="100" value="0" aria-label="Progression du titre">';
    document.body.appendChild(b);
    document.getElementById('mmusBarBtn').addEventListener('click', function(){
      if(etat.audio.paused){ etat.audio.play().catch(function(){}); } else { etat.audio.pause(); }
      majBar();
    });
    document.getElementById('mmusBarX').addEventListener('click', function(){
      try{ etat.audio.pause(); etat.audio.currentTime = 0; }catch(e){}
      etat.idx = -1; majBar(); majLignes();
    });
    document.getElementById('mmusBarPrev').addEventListener('click', function(){ if(etat.idx > 0) jouer(etat.idx - 1, true); });
    document.getElementById('mmusBarNext').addEventListener('click', function(){ if(etat.idx >= 0 && etat.idx + 1 < etat.liste.length) jouer(etat.idx + 1, true); });
    document.getElementById('mmusBarList').addEventListener('click', function(){ toggleSheet(); });
    document.getElementById('mmusBarProg').addEventListener('input', function(){
      if(etat.audio.duration) etat.audio.currentTime = (+this.value) / 100 * etat.audio.duration;
    });
    return b;
  }
  function majBar(){
    var b = bar(), t = etat.liste[etat.idx];
    if(!t || etat.idx < 0){ b.classList.remove('show'); document.querySelectorAll('[data-play]').forEach(function(bb){ bb.textContent = '▶'; }); var _sh = document.getElementById('mmusSheet'); if(_sh) _sh.style.display = 'none'; return; }
    b.classList.add('show');
    var img = document.getElementById('mmusBarImg');
    if(t.pochette){ img.src = t.pochette; img.style.display=''; } else { img.style.display='none'; }
    document.getElementById('mmusBarT').textContent = t.titre || '';
    document.getElementById('mmusBarA').textContent = t.artiste || '';
    document.getElementById('mmusBarBtn').textContent = etat.audio.paused ? '▶' : '⏸';
    var _pv = document.getElementById('mmusBarProg'); if(_pv && document.activeElement !== _pv) _pv.value = etat.audio.duration ? Math.round(100 * etat.audio.currentTime / etat.audio.duration) : 0;
    var _bp = document.getElementById('mmusBarPrev'); if(_bp) _bp.style.opacity = etat.idx > 0 ? '1' : '.35';
    var _bn = document.getElementById('mmusBarNext'); if(_bn) _bn.style.opacity = etat.idx + 1 < etat.liste.length ? '1' : '.35';
    document.querySelectorAll('[data-play]').forEach(function(bb){ bb.textContent = (bb.getAttribute('data-play') === etat.slug && etat.idx >= 0 && !etat.audio.paused) ? '⏸' : '▶'; });
    majSheet();
  }
  function sheetEl(){
    var s = document.getElementById('mmusSheet');
    if(s) return s;
    s = document.createElement('div'); s.className = 'mmus45-sheet'; s.id = 'mmusSheet';
    s.style.display = 'none'; document.body.appendChild(s); return s;
  }
  function majSheet(force){
    var s = sheetEl();
    if(s.style.display === 'none' && !force) return;
    if(!etat.liste.length){ s.style.display = 'none'; return; }
    var h = '<div class="mmus45-grip"></div><div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px"><b style="font-size:16px">'+escM(etat.contexte || 'Album')+'</b><button type="button" id="mmusSheetX" style="background:none;border:0;color:#fff;font-size:18px;cursor:pointer" aria-label="Fermer la liste">✕</button></div><div style="max-height:46vh;overflow:auto">';
    etat.liste.forEach(function(tr, i){
      var on = (i === etat.idx);
      h += '<button type="button" class="mmus45-track'+(on ? ' on' : '')+'" data-si="'+i+'"><span class="n">'+(on ? '♪' : (i + 1))+'</span><span class="tt"><b>'+escM(tr.titre || '')+'</b><span>'+escM(tr.artiste || '')+'</span></span><span>'+(on ? (etat.audio.paused ? '▶' : '⏸') : '▶')+'</span></button>';
    });
    h += '</div>';
    s.innerHTML = h;
    document.getElementById('mmusSheetX').addEventListener('click', function(){ s.style.display = 'none'; });
    s.querySelectorAll('[data-si]').forEach(function(btn){
      btn.addEventListener('click', function(){
        var i = +btn.getAttribute('data-si');
        if(i === etat.idx){ if(etat.audio.paused){ etat.audio.play().catch(function(){}); } else { etat.audio.pause(); } majBar(); }
        else jouer(i, false);
      });
    });
  }
  function toggleSheet(){
    var s = sheetEl();
    if(s.style.display === 'none'){ majSheet(true); var bb = document.getElementById('mmusBar'); if(bb) s.style.paddingBottom = (bb.offsetHeight + (window.innerWidth <= 760 ? 78 : 0) + 12) + 'px'; s.style.display = ''; }
    else s.style.display = 'none';
  }
  function majLignes(){
    document.querySelectorAll('.mmus-row').forEach(function(r){
      var on = (+r.getAttribute('data-i') === etat.idx);
      r.classList.toggle('on', on);
      var btn = r.querySelector('.mmus-play');
      if(btn) btn.textContent = (on && !etat.audio.paused) ? '⏸' : '▶';
    });
  }
  function jouer(i, chaine){
    var t = etat.liste[i]; if(!t) return;
    etat.idx = i; etat.chaine = !!chaine;
    if(etat.audio.getAttribute('src') !== t.preview){ etat.audio.setAttribute('src', t.preview); }
    etat.audio.play().catch(function(){});
    majBar(); majLignes();
  }
  function toggle(i){
    if(etat.idx === i){
      if(etat.audio.paused){ etat.audio.play().catch(function(){}); } else { etat.audio.pause(); }
      majBar(); majLignes();
    } else { jouer(i, false); }
  }
  etat.audio.addEventListener('ended', function(){
    if(etat.chaine && etat.idx + 1 < etat.liste.length){ jouer(etat.idx + 1, true); }
    else { majBar(); majLignes(); }
  });
  etat.audio.addEventListener('timeupdate', function(){
    var p = document.getElementById('mmusBarProg');
    if(p && etat.audio.duration && document.activeElement !== p) p.value = Math.round(100 * etat.audio.currentTime / etat.audio.duration);
  });
  etat.audio.addEventListener('play', function(){ majBar(); majLignes(); });
  etat.audio.addEventListener('pause', function(){ majBar(); majLignes(); });

  /* ---------- pages ---------- */
  /* mmus50 : accueil type vraie plateforme musicale (gabarit Spotify / YouTube Music, vertical mobile) */
  function mmus50Norm(s){ return String(s==null?'':s).toLowerCase().replace(/ı/g,'i').normalize('NFD').replace(/[\u0300-\u036f]/g,''); }
  function mmus50ListeAlbum(sl, ai){
    var e = MO[sl] || {}; var a = (e.albums || [])[ai] || { titres: [] };
    var liste = [];
    (a.titres || []).forEach(function(tr){ if(tr.preview) liste.push({ titre:tr.titre||'', artiste:tr.artiste||'', preview:tr.preview, pochette:tr.pochette||a.pochette||e.affiche||'' }); });
    return { e:e, a:a, liste:liste };
  }
  function mmus50JouerAlbum(sl, ai, depart){
    var r = mmus50ListeAlbum(sl, ai); if(!r.liste.length) return;
    if(etat.slug === sl && etat.albumIdx === ai && etat.idx >= 0){
      if(etat.audio.paused){ etat.audio.play().catch(function(){}); } else { etat.audio.pause(); }
      majBar(); majLignes(); return;
    }
    etat.liste = r.liste; etat.slug = sl; etat.albumIdx = ai; etat.contexte = (r.e.titre || sl);
    jouer(Math.min(depart || 0, r.liste.length - 1), true);
    mmus50MajTitres(sl, ai, etat.idx);
  }
  function mmus50MajTitres(sl, ai, ti){
    document.querySelectorAll('.mmus50-trow').forEach(function(row){
      var p = (row.getAttribute('data-trow') || '').split('|');
      row.classList.toggle('on', p[0] === sl && (+p[1]) === ai && (+p[2]) === ti && etat.idx >= 0 && !etat.audio.paused);
    });
  }

  window.renderMusiques = function(){
    var slugs = Object.keys(MO).sort();
    var h = '<div class="wrap"><div class="mmtype" data-t="musique"><i></i>MUSIQUES</div><h1>Musiques des séries</h1>';
    h += '<p class="lead">Les bandes-son officielles de tes séries, comme sur une vraie plateforme musicale : ouvre un album, touche un titre pour l’écouter.</p>';
    h += '<input class="mmus50-search" id="mmusSearch" type="search" placeholder="Rechercher un album, un titre, une série…" aria-label="Rechercher dans les musiques">';
    if(!slugs.length){
      h += '<p class="lead">Les premières bandes-son arrivent très bientôt, ma Minette.</p></div>';
      document.getElementById('app').innerHTML = h; window.scrollTo(0,0); majBar(); return;
    }
    /* --- Clip a la une --- */
    var feat = null;
    slugs.forEach(function(sl){ if(feat) return; var e = MO[sl];
      (e.albums||[]).forEach(function(a){ if(feat) return;
        (a.titres||[]).forEach(function(tr){ if(!feat && tr.clip) feat = { id:tr.clip, slug:sl, titre:tr.titre||'', artiste:tr.artiste||'', serie:e.titre||sl, vignette:tr.vignette||tr.pochette||a.pochette||('https://i.ytimg.com/vi/'+tr.clip+'/hqdefault.jpg') }; });
      });
    });
    if(feat){
      h += '<a class="mmus50-feat" href="#/clip/'+encodeURIComponent(feat.id)+'/'+encodeURIComponent(feat.slug)+'"><img loading="lazy" src="'+escM(feat.vignette)+'" alt=""><span class="mmus50-featshade"></span><span class="mmus50-featplay">▶</span><span class="mmus50-feattxt"><span class="mmus50-kick">🎬 Clip à la une</span><span class="mmus50-featt">'+escM(feat.titre)+(feat.artiste?(' — '+escM(feat.artiste)):'')+'</span><span class="mmus50-featm">'+escM(feat.serie)+' · Bande-son officielle</span></span></a>';
    }
    /* --- Albums (une carte par album, serie bien visible) --- */
    h += '<h2 class="mmus50-sec" id="mmus50SecAlb">Albums</h2><div class="mmus50-grid" id="mmus50Grid">';
    slugs.forEach(function(sl){
      var e = MO[sl];
      (e.albums||[]).forEach(function(a, ai){
        var hasClip = (a.titres||[]).some(function(tr){ return tr.clip; });
        var titresTxt = (a.titres||[]).map(function(tr){ return tr.titre||''; }).join(' ');
        var q = mmus50Norm((e.titre||sl)+' '+(a.titre||'')+' '+titresTxt);
        var img = a.pochette || e.affiche || '';
        h += '<div class="mmus50-card" data-q="'+escM(q)+'"><span class="mmus50-covwrap"><a class="mmus50-covlink" href="#/musique/'+encodeURIComponent(sl)+'" data-albt="'+escM(sl)+'|'+ai+'">';
        h += img ? '<span class="mmus50-cov"><img loading="lazy" src="'+escM(img)+'" alt="">' : '<span class="mmus50-cov"><span class="mmus50-init">'+escM((a.titre||e.titre||sl).charAt(0).toUpperCase())+'</span>';
        if(hasClip) h += '<span class="mmus50-clipb">🎬 Clip</span>';
        h += '</span></a>';
        h += '<button type="button" class="mmus50-play" data-playalb="'+escM(sl)+'|'+ai+'" aria-label="Écouter l’album '+escM(a.titre||'')+'">▶</button></span>';
        h += '<div class="mmus50-serie">'+escM(e.titre||sl)+'</div><div class="mmus50-at">'+escM(a.titre||'')+'</div><div class="mmus50-am">'+((a.titres||[]).length)+' titres'+(a.annee?(' · '+escM(a.annee)):'')+'</div></div>';
      });
    });
    h += '</div>';
    /* --- Tous les titres (liste verticale facon YouTube Music) --- */
    h += '<h2 class="mmus50-sec" id="mmus50SecTitres">Tous les titres</h2><div id="mmus50Titres">';
    slugs.forEach(function(sl){
      var e = MO[sl];
      (e.albums||[]).forEach(function(a, ai){
        (a.titres||[]).forEach(function(tr, ti){
          if(!tr.preview) return;
          var q = mmus50Norm((tr.titre||'')+' '+(tr.artiste||'')+' '+(e.titre||sl)+' '+(a.titre||''));
          var poch = tr.pochette || a.pochette || e.affiche || '';
          h += '<button type="button" class="mmus50-trow" data-trow="'+escM(sl)+'|'+ai+'|'+ti+'" data-q="'+escM(q)+'">';
          h += poch ? '<img class="mmus50-thumb" loading="lazy" src="'+escM(poch)+'" alt="">' : '<span class="mmus50-thumb mmus50-thumbinit">♫</span>';
          h += '<span class="mmus50-tt2"><span class="mmus50-titre">'+escM(tr.titre||'')+'</span><span class="mmus50-art">'+escM(tr.artiste||'')+' · '+escM(e.titre||sl)+'</span></span>';
          if(tr.clip) h += '<span class="mmus50-tclip">🎬</span>';
          h += '<span class="mmus50-tplay">▶</span></button>';
        });
      });
    });
    h += '</div><p class="mmus50-minus" id="mmus50Minus" hidden>Aucun album ni titre ne correspond à ta recherche.</p></div>';
    document.getElementById('app').innerHTML = h;
    window.scrollTo(0,0);
    document.querySelectorAll('[data-albt]').forEach(function(link){
      link.addEventListener('click', function(){ try{ localStorage.setItem('mmus50-cible', link.getAttribute('data-albt')); }catch(e){} });
    });
    document.querySelectorAll('[data-playalb]').forEach(function(btn){
      btn.addEventListener('click', function(ev){
        ev.preventDefault(); ev.stopPropagation();
        var p = (btn.getAttribute('data-playalb') || '').split('|');
        mmus50JouerAlbum(p[0], +p[1], 0);
      });
    });
    document.querySelectorAll('[data-trow]').forEach(function(row){
      row.addEventListener('click', function(){
        var p = (row.getAttribute('data-trow') || '').split('|');
        var was = row.classList.contains('on');
        mmus50JouerAlbum(p[0], +p[1], 0);
        /* la liste de lecture est celle de l’album : retrouver l’index du titre dedans */
        var r = mmus50ListeAlbum(p[0], +p[1]); var ti = -1;
        var src = ((MO[p[0]]||{}).albums||[])[+p[1]] || { titres:[] };
        var cible = (src.titres||[])[+p[2]] || {};
        r.liste.forEach(function(tr, i){ if(ti < 0 && tr.preview === cible.preview && tr.titre === cible.titre) ti = i; });
        if(ti >= 0 && !(etat.slug === p[0] && etat.albumIdx === (+p[1]) && etat.idx === ti)) jouer(ti, true);
        if(was && etat.idx === ti){ if(etat.audio.paused){ etat.audio.play().catch(function(){}); } else { etat.audio.pause(); } majBar(); }
        mmus50MajTitres(p[0], +p[1], ti);
      });
    });
    var search = document.getElementById('mmusSearch');
    if(search) search.addEventListener('input', function(){
      var q = mmus50Norm(search.value); var visible = 0;
      document.querySelectorAll('.mmus50-card').forEach(function(c){ var on = !q || (c.getAttribute('data-q')||'').indexOf(q) >= 0; c.style.display = on ? '' : 'none'; if(on) visible++; });
      document.querySelectorAll('.mmus50-trow').forEach(function(r){ var on = !q || (r.getAttribute('data-q')||'').indexOf(q) >= 0; r.style.display = on ? '' : 'none'; if(on) visible++; });
      var sa = document.getElementById('mmus50SecAlb'), st2 = document.getElementById('mmus50SecTitres'), mn = document.getElementById('mmus50Minus');
      var nbAlb = document.querySelectorAll('.mmus50-card:not([style*="none"])').length;
      var nbTit = document.querySelectorAll('.mmus50-trow:not([style*="none"])').length;
      if(sa) sa.style.display = nbAlb ? '' : 'none';
      if(st2) st2.style.display = nbTit ? '' : 'none';
      if(mn) mn.hidden = visible > 0;
    });
    if(etat.slug && etat.albumIdx !== undefined) mmus50MajTitres(etat.slug, etat.albumIdx, etat.idx);
    majBar();
  };

  window.renderMusique = function(slug){
    var e = MO[slug];
    if(!e){ location.hash = '#/serie/' + encodeURIComponent(slug||''); return; }
    var liste = [];
    var h = '<div class="wrap"><button class="backbtn" id="mmusBack">← Retour</button>';
    var cover0 = ((e.albums||[])[0] && (e.albums[0].pochette)) || e.affiche || '';
    h += '<div class="mmus50-albhead">';
    h += cover0 ? '<img class="mmus50-cover" loading="lazy" src="'+escM(cover0)+'" alt="">' : '<span class="mmus50-cover mmus50-init">♫</span>';
    h += '<div class="mmus50-hmeta"><div class="mmus50-serie">Bande-son officielle · '+escM(e.titre||slug)+'</div><h1 class="mmus50-h1">'+escM(e.titre||slug)+'</h1><div class="mmus50-am">'+nbTitres(e)+' titres · '+((e.albums||[]).length)+' album'+(((e.albums||[]).length)>1?'s':'')+' · Aperçus de 30 secondes</div>';
    h += '<div class="mmus50-hactions"><button type="button" class="mmus50-bigplay" id="mmusAll" aria-label="Tout écouter">▶</button><button type="button" class="mmus50-shuf" id="mmusShuf">🔀 Aléatoire</button></div></div></div>';
    var _pc = null;
    (e.albums||[]).forEach(function(a){ (a.titres||[]).forEach(function(t){ if(!_pc && t.clip) _pc = { id:t.clip, titre:t.titre||'', artiste:t.artiste||'' }; }); });
    if(_pc){
      h += '<div class="mmus38-clip"><div class="mmtype" data-t="musique"><i></i>CLIP OFFICIEL</div><div class="playerbox"><iframe src="https://www.youtube.com/embed/'+encodeURIComponent(_pc.id)+'?rel=0&modestbranding=1&playsinline=1" title="Clip officiel : '+escM(_pc.titre)+'" allow="accelerometer; autoplay; encrypted-media; picture-in-picture" allowfullscreen></iframe></div><p class="mmus38-capt">🎬 '+escM(_pc.titre)+(_pc.artiste?(' — '+escM(_pc.artiste)):'')+' · <a href="#/clip/'+encodeURIComponent(_pc.id)+'/'+encodeURIComponent(slug)+'">page du clip ↗</a></p></div>';
    }
    (e.albums||[]).forEach(function(a, ai){
      var debut = liste.length;
      h += '<div class="mmus50-albblk" id="mmalb-'+ai+'"><div class="mmus50-albrow">';
      h += a.pochette ? '<img class="mmus50-albimg" loading="lazy" src="'+escM(a.pochette)+'" alt="">' : '<span class="mmus50-albimg mmus50-thumbinit">♫</span>';
      h += '<div class="mmus50-albmeta"><div class="at">'+escM(a.titre)+'</div><div class="am">'+escM(a.annee||'')+' · '+((a.titres||[]).length)+' titres</div></div>';
      h += '<button type="button" class="mmus50-minibtn" data-albstart="'+debut+'" aria-label="Écouter cet album">▶</button></div><div class="mmus50-tracks">';
      (a.titres||[]).forEach(function(t, ti){
        var idx = liste.length;
        liste.push({ titre:t.titre||'', artiste:t.artiste||'', preview:t.preview||'', pochette:t.pochette||a.pochette||e.affiche||'' });
        var clipBtn = t.clip ? '<a class="mmus-clip" href="#/clip/'+encodeURIComponent(t.clip)+'/'+encodeURIComponent(slug)+'">🎬 Clip</a>' : '';
        h += '<div class="mmus-row" data-i="'+idx+'"><span class="mmus50-num">'+(ti+1)+'</span><button type="button" class="mmus-play" data-i="'+idx+'" aria-label="Écouter le titre">▶</button><div class="mmus-tt"><div class="tt">'+escM(t.titre)+'</div><div class="ta">'+escM(t.artiste)+'</div></div>' + clipBtn + '</div>';
      });
      h += '</div><div class="mmus-extrow">';
      if(a.apple) h += '<a class="mmus-ext" href="'+escM(a.apple)+'" target="_blank" rel="noopener">Apple Music ↗</a>';
      h += '<a class="mmus-ext" href="https://open.spotify.com/search/'+encodeURIComponent(a.titre||e.titre||'')+'" target="_blank" rel="noopener">Spotify ↗</a></div></div>';
    });
    h += '</div>';
    document.getElementById('app').innerHTML = h;
    window.scrollTo(0,0);
    etat.liste = liste; etat.idx = -1; etat.chaine = false; etat.slug = slug; etat.albumIdx = -1; etat.contexte = e.titre || slug;
    majBar(); majLignes();
    var all = document.getElementById('mmusAll');
    if(all) all.addEventListener('click', function(){ jouer(0, true); });
    var shuf = document.getElementById('mmusShuf');
    if(shuf) shuf.addEventListener('click', function(){ if(liste.length) jouer(Math.floor(Math.random() * liste.length), true); });
    var back = document.getElementById('mmusBack');
    if(back) back.addEventListener('click', function(){ history.back(); });
    document.querySelectorAll('.mmus-play').forEach(function(b){ b.addEventListener('click', function(){ toggle(+b.getAttribute('data-i')); }); });
    document.querySelectorAll('[data-albstart]').forEach(function(b){ b.addEventListener('click', function(){ jouer(+b.getAttribute('data-albstart'), true); }); });
    try{
      var cible = localStorage.getItem('mmus50-cible') || '';
      if(cible){
        localStorage.removeItem('mmus50-cible');
        var cp = cible.split('|');
        if(cp[0] === slug){
          var el = document.getElementById('mmalb-' + cp[1]);
          if(el) setTimeout(function(){ el.scrollIntoView({ behavior:'smooth', block:'start' }); }, 80);
        }
      }
    }catch(err){}
  };

  /* ---------- page clip (video officielle integree, lecteur du site) ---------- */
  window.renderClip = function(id, slug){
    var e = MO[slug] || {};
    var trouve = null, albumClip = null;
    (e.albums||[]).forEach(function(a){
      (a.titres||[]).forEach(function(t){
        if(t.clip === id){ trouve = t; albumClip = a; }
      });
    });
    var titre = trouve ? (trouve.titre||'') : 'Clip musical';
    var artiste = trouve ? (trouve.artiste||'') : '';
    var h = '<div class="wrap"><button class="backbtn" id="mmusBackClip">← Retour aux musiques</button>';
    h += '<div class="mmtype" data-t="musique"><i></i>CLIP OFFICIEL</div><h1>'+escM(titre)+'</h1>';
    if(artiste) h += '<p class="lead">'+escM(artiste)+'</p>';
    h += '<div class="playerbox"><iframe src="https://www.youtube.com/embed/'+encodeURIComponent(id)+'?rel=0&modestbranding=1&playsinline=1" title="Clip officiel : '+escM(titre)+'" allow="accelerometer; autoplay; encrypted-media; picture-in-picture" allowfullscreen></iframe></div>';
    if(albumClip){
      h += '<div class="mmus-album">' + (albumClip.pochette ? '<img loading="lazy" src="'+escM(albumClip.pochette)+'" alt="">' : '') + '<div><div class="at">'+escM(albumClip.titre)+'</div><div class="am">'+escM(albumClip.annee||'')+'</div></div></div>';
      h += '<div class="mmus-extrow">';
      if(albumClip.apple) h += '<a class="mmus-ext" href="'+escM(albumClip.apple)+'" target="_blank" rel="noopener">Apple Music ↗</a>';
      h += '<a class="mmus-ext" href="https://open.spotify.com/search/'+encodeURIComponent(albumClip.titre||titre)+'" target="_blank" rel="noopener">Spotify ↗</a></div>';
      var autres = (albumClip.titres||[]).filter(function(t){ return t.clip && t.clip !== id; });
      if(autres.length){
        h += '<h2 class="mmus-sous">Autres clips de cet album</h2>';
        autres.forEach(function(t){
          h += '<a class="mmus-row mmus-cliprow" href="#/clip/'+encodeURIComponent(t.clip)+'/'+encodeURIComponent(slug)+'"><span class="mmus-clipic">🎬</span><div class="mmus-tt"><div class="tt">'+escM(t.titre)+'</div><div class="ta">'+escM(t.artiste)+'</div></div><span class="mmus-ext">Voir →</span></a>';
        });
      }
    }
    h += '</div>';
    document.getElementById('app').innerHTML = h;
    window.scrollTo(0,0);
    var back = document.getElementById('mmusBackClip');
    if(back) back.addEventListener('click', function(){ location.hash = '#/musique/' + encodeURIComponent(slug||''); });
  };

  /* ---------- encart sur la fiche série ---------- */
  function scanSerie(){
    var p = routeParts();
    if(p[0] !== 'serie' || !p[1]) return;
    var e = MO[p[1]];
    if(!e) return;
    var hero = document.querySelector('.detailhero');
    if(!hero || hero.getAttribute('data-mmus') === '1') return;
    hero.setAttribute('data-mmus', '1');
    var wrap = document.createElement('div');
    wrap.innerHTML = '<a class="mmus-encart" href="#/musique/'+encodeURIComponent(p[1])+'"><span class="mmus-encart-ic">♫</span><span><b>Les musiques de '+escM(e.titre||p[1])+'</b><br>'+nbTitres(e)+' titres officiels à écouter</span><span class="mmus-encart-go">Écouter →</span></a>';
    if(hero.nextSibling) hero.parentNode.insertBefore(wrap.firstChild, hero.nextSibling);
    else hero.parentNode.appendChild(wrap.firstChild);
  }

  var app0 = document.getElementById('app');
  if(app0 && window.MutationObserver){
    var obs = new MutationObserver(function(){ scanSerie(); });
    obs.observe(app0, { childList:true, subtree:true });
  }
  window.addEventListener('hashchange', function(){
    scanSerie();
    var p = routeParts();
    if((p[0]==='musiques' || p[0]==='musique' || p[0]==='clip') && window.render){ try{ render(); }catch(e){} }
  });
  scanSerie();
  var p0 = routeParts();
  if((p0[0]==='musiques' || p0[0]==='musique' || p0[0]==='clip') && window.render){
    setTimeout(function(){ try{ render(); }catch(e){} }, 0);
  }
})();
