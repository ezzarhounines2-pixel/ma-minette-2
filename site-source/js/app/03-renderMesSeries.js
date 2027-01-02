/* Module app 03 — bloc contigu de l'ancien script principal, debute par renderMesSeries. Ordre d'origine conserve. */
function renderMesSeries(){
  var list=suivi().map(id=>byId[id]).filter(Boolean);
  var prog=progress();
  app.innerHTML='<div class="wrap"><div class="mmtype" data-t="serie"><i></i>MA LISTE</div><h1>Ma liste</h1><p class="lead">Tes séries et films suivis, dans ce navigateur.</p>'+
    (list.length?'<div class="grid" style="margin-top:18px">'+list.map(s=>{
      var pr=prog[s.id]; var _h=hist()[s.id];
      var label=_h?(_h.done?eps(s).length+' épisodes · terminé':'Reprendre · épisode '+_h.n+(_h.t?' à '+fmtH(_h.t):'')):(pr!==undefined && pr<eps(s).length ? 'Continuer · épisode '+(pr+1) : eps(s).length+' épisodes');
      var _bar=(_h&&_h.d&&_h.t)?'<div class="contbar"><i style="width:'+Math.min(100,Math.round(_h.t/_h.d*100))+'%"></i></div>':'';
      return '<a class="card" href="#/serie/'+esc(s.id)+'"><div class="poster">'+(s.affiche?'<img loading="lazy" src="'+esc(s.affiche)+'" alt="">':'<div style="height:100%;display:grid;place-items:center;font-size:44px;font-weight:900;color:#A0A0A0">'+esc((s.titre||'?').charAt(0))+'</div>')+_bar+(isFilm(s)?'<span class="filmtag">FILM</span>':(isManga(s)?'<span class="filmtag">MANGA</span>':''))+(seriesFR(s)?'<span class="frbadge">FR</span>':'')+'</div><div class="t">'+esc(s.titre)+'</div><div class="m">'+esc(label)+'</div></a>';
    }).join('')+'</div>'
    :'<div class="empty" style="margin-top:18px">Aucun titre suivi pour l’instant.<br>Ouvre une série ou un film puis touche « + Ma liste ».</div>')+'</div>';
}
function searchResults(q){
  q=(q||'').toLowerCase();
  if(!q) return SERIES3;
  return SERIES3.filter(s=>JSON.stringify([s.titre,s.titre_fr,s.titre_en,s.chaine,s.genre,s.casting,s.annees]).toLowerCase().indexOf(q)>=0);
}
function renderRecherche(){
  app.innerHTML='<div class="wrap"><div class="mmtype" data-t="actu"><i></i>RECHERCHE</div><h1>Recherche</h1><input class="searchbox" id="q" type="search" placeholder="Un titre, un acteur, une musique…" autocomplete="off"><div id="res"></div></div>';
  var input=document.getElementById('q'); var res=document.getElementById('res');
  function N(s){ return (window._mm9Norm?_mm9Norm(s):String(s||'').toLowerCase()); }
  function row(href,thumb,title,sub,pill,round){
    var th=thumb?'<img class="mmsh-thumb'+(round?' round':'')+'" loading="lazy" src="'+esc(thumb)+'" alt="">':'<span class="mmsh-thumb'+(round?' round':'')+'">'+esc((title||'?').charAt(0).toUpperCase())+'</span>';
    return '<a class="mmsh-row" href="'+href+'">'+th+'<span class="mmsh-tt"><span class="mmsh-t">'+esc(title)+'</span>'+(sub?'<span class="mmsh-s">'+esc(sub)+'</span>':'')+'</span><span class="mmsh-pill">'+pill+'</span></a>';
  }
  function group(lab,items){ return items.length?'<div class="mmsh-group"><div class="mmsh-gt">'+lab+'</div>'+items.join('')+'</div>':''; }
  function draw(){
    var q=input.value.trim(); var nq=N(q);
    if(!nq){
      var chips=SERIES3.slice(0,8).map(function(s){ return '<button type="button" class="mmsh-chip" data-q="'+esc(s.titre)+'">'+esc(s.titre)+'</button>'; }).join('');
      res.innerHTML='<p class="mmsh-hint">Tu cherches une série, un visage, une musique ou un article ? Commence à écrire, je trie pour toi.</p>'
        +'<div class="mmsh-cats">'
        +'<a class="mmsh-cat" href="#/series"><span class="mmsh-catic">🎬</span><b>Séries</b><span>Toutes les séries turques</span></a>'
        +'<a class="mmsh-cat" href="#/personnes"><span class="mmsh-catic">👤</span><b>Biographies</b><span>Acteurs et visages</span></a>'
        +'<a class="mmsh-cat" href="#/musiques"><span class="mmsh-catic">🎵</span><b>Musiques</b><span>Aperçus et clips des séries</span></a>'
        +'<a class="mmsh-cat" href="#/actualites"><span class="mmsh-catic">📰</span><b>Actualités</b><span>Le journal en français</span></a>'
        +'</div><h2 class="mmsh-sub">Recherches fréquentes</h2><div class="mmsh-chips">'+chips+'</div>';
      res.querySelectorAll('[data-q]').forEach(function(b){ b.addEventListener('click',function(){ input.value=b.getAttribute('data-q'); draw(); try{input.focus({preventScroll:true});}catch(e){} }); });
      return;
    }
    var gS=[],gA=[],gM=[],gT=[],gC=[];
    SERIES3.filter(function(s){ return N(s.titre).indexOf(nq)>=0||N(s.titre_fr).indexOf(nq)>=0||N(s.titre_en).indexOf(nq)>=0; }).slice(0,5).forEach(function(s){
      gS.push(row('#/serie/'+encodeURIComponent(s.id), s.affiche||'', s.titre, [s.titre_fr&&s.titre_fr!==s.titre?s.titre_fr:'', s.annees||'', s.chaine||''].filter(Boolean).join(' · '), 'SÉRIE', false));
    });
    ACTEURS3.filter(function(a){ return a.nom&&N(a.nom).indexOf(nq)>=0; }).slice(0,5).forEach(function(a){
      gA.push(row('#/acteur/'+encodeURIComponent(a.nom), a.photo||'', a.nom, 'Voir sa fiche complète', 'BIO', true));
    });
    var MO=window.MUSIQUES3||{};
    Object.keys(MO).forEach(function(slug){ if(gM.length>=5) return; var e=MO[slug]; if(!e) return;
      (e.albums||[]).forEach(function(al){ (al.titres||[]).forEach(function(t){ if(gM.length>=5) return;
        if(N(t.titre).indexOf(nq)>=0||N(t.artiste).indexOf(nq)>=0||N(e.titre).indexOf(nq)>=0)
          gM.push(row('#/musique/'+encodeURIComponent(slug), t.pochette||al.pochette||e.affiche||'', t.titre, (t.artiste?t.artiste+' · ':'')+(e.titre||slug), 'MUSIQUE', false));
      }); });
    });
    ACTUS3.forEach(function(a,idx){ if(gT.length>=5) return; if(N(a.titreFr||a.titre).indexOf(nq)>=0)
      gT.push(row('#/actu/'+idx, _actuAffiche(a), a.titreFr||a.titre||'Article', 'Lire dans le journal', 'ARTICLE', false)); });
    var seen={}; SERIES3.forEach(function(s){ var c=(s.chaine||'').trim(); if(c&&!seen[c]&&N(c).indexOf(nq)>=0){ seen[c]=1; if(gC.length<3) gC.push(row('#/chaine/'+encodeURIComponent(c),'',c,'Les séries de cette chaîne','CHAÎNE',false)); } });
    var html=group('Séries',gS)+group('Biographies',gA)+group('Musiques',gM)+group('Articles du journal',gT)+group('Chaînes',gC);
    res.innerHTML=html||('<div class="empty">Aucun résultat pour « '+esc(q)+' ».<br>Essaie un autre mot — titre, acteur, musique…</div>');
  }
  input.addEventListener('input',draw); draw();
  setTimeout(function(){ try{ input.focus({preventScroll:true}); }catch(e){} },30);
}
/* ---------- OUTILS : STUDIO SOUS-TITRES (navigateur) + ROBOT PAR LIEN ---------- */
var stVideoFile=null, stTranscriber=null, stSourceLang="";
function stEl(id){return document.getElementById(id);}
function stSetStatus(msg,isErr){var s=stEl("stStatus");if(s){s.textContent=msg;s.classList.toggle("err",!!isErr);}}
function stParseTemps(v,fallback){
 v=(v||"").trim().replace(",",".");
 if(!v)return fallback||0;
 if(/^\d+(\.\d+)?$/.test(v))return parseFloat(v);
 var p=v.split(":"),sec=0;
 for(var i=0;i<p.length;i++){var n=parseFloat(p[p.length-1-i]);if(isNaN(n))return fallback||0;sec+=n*Math.pow(60,i);}
 return sec;
}
function stFmt(sec,virgule){
 sec=Math.max(0,sec||0);
 var h=Math.floor(sec/3600),m=Math.floor(sec%3600/60),s2=Math.floor(sec%60),ms=Math.round((sec-Math.floor(sec))*1000);
 if(ms===1000){s2++;ms=0;}
 function p2(n){return (n<10?"0":"")+n;}
 return p2(h)+":"+p2(m)+":"+p2(s2)+(virgule?",":".")+("00"+ms).slice(-3);
}
function stNomBase(){
 if(!stVideoFile)return "sous-titres";
 return stVideoFile.name.replace(/\.[^.]+$/,"").replace(/[^\w\- ]+/g,"").trim().replace(/\s+/g,"-").toLowerCase()||"sous-titres";
}
function stLitCues(){
 var out=[];
 document.querySelectorAll(".st-cue").forEach(function(row){
  var t=row.querySelector(".ctext").value.trim();
  if(!t)return;
  var d=stParseTemps(row.querySelector(".cstart").value,0);
  var f=stParseTemps(row.querySelector(".cend").value,d+2);
  if(f<=d)f=d+0.5;
  out.push([d,f,t]);
 });
 out.sort(function(a,b){return a[0]-b[0];});
 return out;
}
function stTelecharge(nom,contenu,mime){
 var a=document.createElement("a");
 a.href=URL.createObjectURL(new Blob([contenu],{type:mime}));
 a.download=nom;
 document.body.appendChild(a);a.click();a.remove();
 setTimeout(function(){URL.revokeObjectURL(a.href);},4000);
}
function stExporte(type){
 var cues=stLitCues();
 if(!cues.length){stSetStatus("Ajoutez d’abord au moins une ligne de sous-titre.",true);return;}
 var txt;
 if(type==="srt"){
  txt=cues.map(function(c,i){return (i+1)+"\n"+stFmt(c[0],true)+" --> "+stFmt(c[1],true)+"\n"+c[2]+"\n";}).join("\n");
  stTelecharge(stNomBase()+".srt",txt,"text/plain;charset=utf-8");
 }else{
  txt="WEBVTT\n\n"+cues.map(function(c){return stFmt(c[0],false)+" --> "+stFmt(c[1],false)+"\n"+c[2]+"\n";}).join("\n");
  stTelecharge(stNomBase()+".vtt",txt,"text/vtt;charset=utf-8");
 }
 stSetStatus("✅ Fichier téléchargé : "+cues.length+" ligne(s). Il s’ajoute à votre vidéo dans presque tous les lecteurs.");
}
function stAjouteLigne(d,f,t){
 var row=document.createElement("div");row.className="st-cue";
 row.innerHTML='<input type="text" class="cstart" value="'+(d!=null?stFmt(d,true):"")+'" placeholder="00:00:00,000">'
  +'<input type="text" class="cend" value="'+(f!=null?stFmt(f,true):"")+'" placeholder="00:00:02,000">'
  +'<textarea class="ctext" rows="2" placeholder="Texte du sous-titre…">'+(t||"").replace(/</g,"&lt;")+'</textarea>'
  +'<button class="del" title="Supprimer">✕</button>';
 row.querySelector(".del").addEventListener("click",function(){row.remove();stMajOverlay();});
 row.querySelector(".ctext").addEventListener("input",stMajOverlay);
 row.querySelector(".cstart").addEventListener("focus",function(){var v=stEl("stPreview");if(v)v.currentTime=stParseTemps(row.querySelector(".cstart").value,0);});
 stEl("stCues").appendChild(row);
 return row;
}
function stMajOverlay(){
 var v=stEl("stPreview"),ov=stEl("stOverlay");
 if(!v||!ov)return;
 var t=v.currentTime||0,cues=stLitCues(),trouve=null;
 for(var i=0;i<cues.length;i++){if(t>=cues[i][0]&&t<cues[i][1]){trouve=cues[i][2];break;}}
 if(trouve){ov.textContent=trouve;ov.style.display="block";}else{ov.style.display="none";}
}
function stChargeFichier(file){
 if(!file||file.type.indexOf("video")!==0){stSetStatus("Ce fichier n’est pas une vidéo. Choisissez un MP4, WebM ou MOV.",true);return;}
 stVideoFile=file;
 stEl("stPreview").src=URL.createObjectURL(file);
 stEl("stVwrap").classList.add("on");
 stSetStatus("🎬 « "+file.name+" » chargé ("+(file.size/1048576).toFixed(1)+" Mo). Lancez la transcription automatique, ou écrivez vos lignes à la main.");
}
function stBindStudio(){
 var file=stEl("stFile"),drop=stEl("stDrop");
 if(!file)return;
 file.addEventListener("change",function(){stChargeFichier(this.files[0]);});
 ["dragover","dragenter"].forEach(function(ev){drop.addEventListener(ev,function(e){e.preventDefault();drop.classList.add("over");});});
 ["dragleave","drop"].forEach(function(ev){drop.addEventListener(ev,function(e){e.preventDefault();drop.classList.remove("over");});});
 drop.addEventListener("drop",function(e){if(e.dataTransfer.files&&e.dataTransfer.files[0])stChargeFichier(e.dataTransfer.files[0]);});
 stEl("stPreview").addEventListener("timeupdate",stMajOverlay);
 stEl("stPreview").addEventListener("seeked",stMajOverlay);
 stEl("stBtnAdd").addEventListener("click",function(){stAjouteLigne(null,null,"");var rows=document.querySelectorAll(".st-cue textarea");if(rows.length)rows[rows.length-1].focus();});
 stEl("stBtnSrt").addEventListener("click",function(){stExporte("srt");});
 stEl("stBtnVtt").addEventListener("click",function(){stExporte("vtt");});
 stEl("stBtnAuto").addEventListener("click",async function(){
  var btn=this;
  if(!stVideoFile){stSetStatus("Déposez d’abord une vidéo (votre fichier), puis lancez la transcription.",true);return;}
  stSourceLang=stEl("stLang").value;
  btn.disabled=true;stEl("stProg").style.display="block";
  try{
   stSetStatus("⏳ Préparation de l’écoute (modèle Whisper téléchargé au premier usage)…");
   if(!stTranscriber){
    var mod=await import("https://cdn.jsdelivr.net/npm/@xenova/transformers@2.17.2");
    mod.env.allowLocalModels=false;
    stTranscriber=await mod.pipeline("automatic-speech-recognition","Xenova/whisper-base",{progress_callback:function(p){if(p&&p.status==="progress"&&p.total)stEl("stProg").value=Math.round(100*p.loaded/p.total);}});
   }
   stSetStatus("🎧 Écoute de la bande-son… (quelques minutes pour un long film)");
   var ctx=new (window.AudioContext||window.webkitAudioContext)();
   var audio=await ctx.decodeAudioData(await stVideoFile.arrayBuffer());
   var off=new OfflineAudioContext(1,Math.ceil(audio.duration*16000),16000);
   var src=off.createBufferSource();src.buffer=audio;src.connect(off.destination);src.start();
   var rendu=await off.startRendering();
   var opts={sampling_rate:16000,chunk_length_s:30,stride_length_s:5,return_timestamps:true};
   var nomsLangue={tr:"turkish",en:"english",fr:"french",es:"spanish",ar:"arabic",de:"german",it:"italian",pt:"portuguese",ru:"russian",ko:"korean"};
   if(nomsLangue[stSourceLang])opts.language=nomsLangue[stSourceLang];
   var out=await stTranscriber(rendu.getChannelData(0),opts);
   var chunks=(out&&out.chunks)||[];
   if(!chunks.length)throw new Error("aucun segment détecté");
   stEl("stCues").innerHTML="";
   chunks.forEach(function(c){stAjouteLigne(c.timestamp[0],c.timestamp[1],(c.text||"").trim());});
   stSetStatus("✅ Transcription terminée : "+chunks.length+" lignes. Relisez-les, traduisez en français si besoin, puis téléchargez votre .srt.");
   stMajOverlay();
  }catch(e){
   stSetStatus("⚠️ Transcription impossible ici ("+(e&&e.message?e.message:e)+"). Sur téléphone ou sans réseau, écrivez vos lignes à la main — l’export .srt fonctionne toujours.",true);
  }finally{btn.disabled=false;stEl("stProg").style.display="none";stEl("stProg").value=0;}
 });
 stEl("stBtnTrad").addEventListener("click",async function(){
  var btn=this,cues=stLitCues();
  if(!cues.length){stSetStatus("Aucune ligne à traduire pour l’instant.",true);return;}
  var srcL=stSourceLang||stEl("stLang").value;
  if(srcL==="fr"){stSetStatus("Les lignes sont déjà en français.");return;}
  if(!srcL){stSetStatus("Choisissez d’abord la langue de la vidéo (menu ci-dessus), puis traduisez.",true);return;}
  btn.disabled=true;
  try{
   var rows=document.querySelectorAll(".st-cue"),fait=0;
   for(var i=0;i<cues.length;i++){
    stSetStatus("🌍 Traduction "+(i+1)+"/"+cues.length+"…");
    var r=await fetch("https://api.mymemory.translated.net/get?q="+encodeURIComponent(cues[i][2])+"&langpair="+encodeURIComponent(srcL+"|fr"));
    var j=await r.json();
    var t=(j&&j.responseData&&j.responseData.translatedText||"").trim();
    if(t&&!/QUERY LENGTH LIMIT|INVALID/i.test(t)){rows[i].querySelector(".ctext").value=t;fait++;}
    await new Promise(function(res){setTimeout(res,160);});
   }
   stMajOverlay();
   stSetStatus("✅ Traduction terminée : "+fait+"/"+cues.length+" lignes en français. Relisez avant de télécharger.");
  }catch(e){
   stSetStatus("⚠️ Traduction interrompue (réseau ?). Les lignes déjà traduites sont conservées ; relancez pour continuer.",true);
  }finally{btn.disabled=false;}
 });
 stEl("stBtnBurn").addEventListener("click",async function(){
  var btn=this;
  if(!stVideoFile){stSetStatus("Déposez d’abord une vidéo, puis lancez l’incrustation.",true);return;}
  var cues=stLitCues();
  if(!cues.length){stSetStatus("Il faut d’abord des lignes de sous-titres à incruster.",true);return;}
  btn.disabled=true;
  try{
   stSetStatus("🎬 Préparation de l’incrustation (ffmpeg, ordinateur recommandé)…");
   if(!window.FFmpeg){
    await new Promise(function(res,rej){
     var sc2=document.createElement("script");
     sc2.src="https://cdn.jsdelivr.net/npm/@ffmpeg/ffmpeg@0.11.6/dist/ffmpeg.min.js";
     sc2.onload=res;sc2.onerror=function(){rej(new Error("chargement du moteur vidéo impossible"));};
     document.head.appendChild(sc2);
    });
   }
   var ff=window.FFmpeg.createFFmpeg({log:false});
   await ff.load();
   var srt=cues.map(function(c,i){return (i+1)+"\n"+stFmt(c[0],true)+" --> "+stFmt(c[1],true)+"\n"+c[2]+"\n";}).join("\n");
   ff.FS("writeFile","in.mp4",new Uint8Array(await stVideoFile.arrayBuffer()));
   ff.FS("writeFile","in.srt",srt);
   stSetStatus("🎬 Incrustation en cours… (la durée dépend de la vidéo)");
   await ff.run("-i","in.mp4","-vf","subtitles=in.srt","-c:a","copy","out.mp4");
   var data=ff.FS("readFile","out.mp4");
   var a=document.createElement("a");
   a.href=URL.createObjectURL(new Blob([data.buffer],{type:"video/mp4"}));a.download=stNomBase()+"-st-fr.mp4";
   document.body.appendChild(a);a.click();a.remove();
   stSetStatus("✅ Vidéo sous-titrée téléchargée. Pensez aussi au fichier .srt séparé, plus léger à partager.");
  }catch(e){
   stSetStatus("⚠️ Incrustation impossible ici ("+(e&&e.message?e.message:e)+"). Sur mobile ou pour un gros fichier, téléchargez le .srt. Pour un lien en ligne, le robot du site génère la vidéo incrustée.",true);
  }finally{btn.disabled=false;}
 });
}
