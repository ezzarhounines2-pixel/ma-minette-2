/* Module JS 96-liens.js — dictionnaire de liens. Decoupe de l'ancien template (ordre d'execution preserve). */
/* mm-liens-v9 : dictionnaire complet (noms, prénoms uniques, séries, chaînes), variantes sans accents, fiches liées partout */
(function(){
  function norm9(s){ return String(s||'').replace(/İ/g,'i').replace(/ı/g,'i').normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[’‘]/g,"'").replace(/\s+/g,' ').trim(); }
  function clean9(n){ return String(n||'').replace(/\s*\([^)]*\)\s*$/,'').replace(/\s+([şŞğĞüÜöÖçÇıİ])(\s|$)/g,'$1$2').replace(/\s+/g,' ').trim(); }
  function escRe9(s){ return String(s).replace(/[.*+?^${}()|[\]\\]/g,'\\$&'); }
  var CL9={a:'[aàáâäãå]',c:'[cç]',e:'[eèéêë]',g:'[gğ]',i:'[iıìíîï]',o:'[oòóôöõ]',s:'[sş]',u:'[uùúûü]',y:'[yýÿ]',n:'[nñ]'};
  function pat9(name){ var n=clean9(name).replace(/İ/g,'i').replace(/ı/g,'i'); return n.split('').map(function(ch){ if(ch===' '||ch==='\u00a0') return '(?:\\s|\\u00a0)+'; var low=ch.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase(); if(low.length===1&&CL9[low]) return CL9[low]; return escRe9(ch); }).join(''); }
  function canonChaine9(c){ var n=norm9(c); if(n==='trt1'||n==='trt 1') return 'TRT 1'; if(n==='atv') return 'ATV'; if(n==='kanal d') return 'Kanal D'; if(n==='show tv') return 'Show TV'; if(n==='star tv') return 'Star TV'; if(n==='now') return 'NOW'; return clean9(c); }
  var STOP_PRENOMS={anne:1,elle:1,avec:1,dans:1,pour:1,sur:1,pas:1,est:1,les:1,des:1,une:1,qui:1};
  var STOP_TITRES={anne:1,la:1,le:1,les:1,des:1,une:1,est:1,sur:1,pas:1};
  var STOP_NOMS={}; ['kanal d','show tv','star tv','atv','trt 1','now','ay yapim','ogm pictures','ntc medya','nouvel an','update ask'].forEach(function(k){ STOP_NOMS[k]=1; });
  var persons={};
  function addPerson(nom){ nom=clean9(nom); if(!nom) return; var k=norm9(nom); if(!k||persons[k]) return; persons[k]=nom; }
  try{
    (ACTEURS3||[]).forEach(function(a){ addPerson(a&&a.nom); });
    (SERIES3||[]).forEach(function(s){ var noms=[]; try{ noms=(typeof _castingNoms==='function')?_castingNoms(s):[]; }catch(e){} noms.forEach(addPerson); });
    (PROCH3||[]).forEach(function(x){ ((x&&x.casting_connu)||[]).forEach(addPerson); });
    (ACTUS3||[]).forEach(function(a){ ((a&&a.acteurs)||[]).forEach(addPerson); });
  }catch(e){}
  function nomValideIntro(nm){ nm=clean9(nm); var mots=nm.split(' ').filter(Boolean); if(mots.length<2||mots.length>3) return null; for(var i=0;i<mots.length;i++){ if(!/^[A-ZÀ-ÖØ-Þ]/.test(mots[i])) return null; } if(STOP_NOMS[norm9(nm)]) return null; return nm; }
  try{
    (ACTUS3||[]).forEach(function(a){
      var txt=((a&&a.texteFr)||[]).join(' ')+' '+((a&&a.titreFr)||'');
      var m1,re1=new RegExp("interprét[ée]s?\\s+par\\s+([A-ZÀ-ÖØ-Þ][\\wÀ-ÿ'’.\\-]*(?:\\s+[A-ZÀ-ÖØ-Þ][\\wÀ-ÿ'’.\\-]*){1,2})",'gi');
      while((m1=re1.exec(txt))!==null){ var v1=nomValideIntro(m1[1]); if(v1) addPerson(v1); if(re1.lastIndex===m1.index) re1.lastIndex++; }
      var m2,re2=new RegExp("réunit\\s+([^.]{5,140}?)\\s+dans les rôles",'gi');
      while((m2=re2.exec(txt))!==null){
        m2[1].split(/\s+et\s+|,\s+/).forEach(function(chunk){ var mm=chunk.match(/([A-ZÀ-ÖØ-Þ][\wÀ-ÿ'’.\-]*(?:\s+[A-ZÀ-ÖØ-Þ][\wÀ-ÿ'’.\-]*){1,2})\s*$/); if(mm){ var v2=nomValideIntro(mm[1]); if(v2) addPerson(v2); } });
        if(re2.lastIndex===m2.index) re2.lastIndex++;
      }
    });
  }catch(e){}
  var prenoms9={};
  Object.keys(persons).forEach(function(k){ var nom=persons[k]; var p9=nom.split(' ')[0]; var pk=norm9(p9); if(!pk) return; if(!prenoms9[pk]) prenoms9[pk]={debut:p9,noms:[]}; prenoms9[pk].noms.push(nom); });
  var dictC={}, dictP={}, listC=[], listP=[], vuC={}, vuP={};
  function addEntree(nom,href,type){
    nom=clean9(nom); if(!nom||!href) return; var cle=norm9(nom); if(!cle) return;
    if(type==='prenom'){ if(cle.length<3||STOP_PRENOMS[cle]) return; if(vuP[cle]) return; vuP[cle]=1; var e9={nom:nom,href:href,cle:cle,pat:pat9(nom)}; dictP[cle]=e9; listP.push(e9); }
    else { if(cle.length<3) return; if(STOP_TITRES[cle]&&type==='serie') return; if(vuC[cle]) return; vuC[cle]=1; var e9b={nom:nom,href:href,cle:cle,pat:pat9(nom)}; dictC[cle]=e9b; listC.push(e9b); }
  }
  Object.keys(persons).forEach(function(k){ var nom=persons[k]; if(nom.indexOf(' ')===-1){ var g9=prenoms9[norm9(nom)]; if(g9&&g9.noms.length>1) return; } addEntree(nom,'#/acteur/'+encodeURIComponent(nom),'complet'); });
  Object.keys(prenoms9).forEach(function(pk){ var g9=prenoms9[pk]; if(g9.noms.length!==1) return; addEntree(g9.debut,'#/acteur/'+encodeURIComponent(g9.noms[0]),'prenom'); });
  try{
    (SERIES3||[]).forEach(function(s){ if(!s) return; [s.titre,s.titre_fr,s.titre_en].forEach(function(tt){ if(tt) addEntree(tt,'#/serie/'+encodeURIComponent(s.id),'serie'); }); });
    var titresSeries9={}; (SERIES3||[]).forEach(function(s){ titresSeries9[norm9(s.titre)]=1; });
    (PROCH3||[]).forEach(function(x){ if(x&&x.titre&&!titresSeries9[norm9(x.titre)]) addEntree(x.titre,'#/prochainement/'+encodeURIComponent(x.titre),'serie'); });
    var chaines9={};
    (SERIES3||[]).forEach(function(s){ if(s&&s.chaine) chaines9[norm9(canonChaine9(s.chaine))]=canonChaine9(s.chaine); });
    (PROCH3||[]).forEach(function(x){ if(x&&x.diffuseur) chaines9[norm9(canonChaine9(x.diffuseur))]=canonChaine9(x.diffuseur); });
    Object.keys(chaines9).forEach(function(k){ var c9=chaines9[k]; addEntree(c9,'#/chaine/'+encodeURIComponent(c9),'chaine'); });
  }catch(e){}
  listC.sort(function(a,b){ return b.nom.length-a.nom.length; });
  listP.sort(function(a,b){ return b.nom.length-a.nom.length; });
  function makeRe9(list){ if(!list.length) return null; var pats=list.map(function(e){ return e.pat; }).join('|'); try{ return new RegExp('(?<![\\p{L}\\p{N}])(?:'+pats+')(?![\\p{L}\\p{N}])','giu'); }catch(e){ try{ return new RegExp('\\b(?:'+pats+')\\b','gi'); }catch(e2){ return null; } } }
  var reC=makeRe9(listC), reP=makeRe9(listP);
  function lienSurNoeud(node,re,dict){
    if(!re) return;
    var txt=node.nodeValue; re.lastIndex=0; if(!re.test(txt)) return; re.lastIndex=0;
    var frag=document.createDocumentFragment(), last=0, m, guard=0;
    while((m=re.exec(txt))!==null){
      if(++guard>60) break;
      var cle=norm9(m[0]); var ent=dict[cle];
      if(!ent){ if(re.lastIndex===m.index) re.lastIndex++; continue; }
      try{ var h=location.hash||''; if(h.indexOf('#/acteur/')===0){ var soi=norm9(decodeURIComponent(h.slice(9).split('/')[0])); if(soi&&soi===ent.cle) { if(re.lastIndex===m.index) re.lastIndex++; continue; } } }catch(e){}
      if(m.index>last) frag.appendChild(document.createTextNode(txt.slice(last,m.index)));
      var a=document.createElement('a'); a.className='mmkw'; a.href=ent.href; a.textContent=m[0]; a.title='Voir la fiche : '+ent.nom; a.setAttribute('aria-label','Voir la fiche de '+ent.nom);
      frag.appendChild(a); last=m.index+m[0].length;
      if(re.lastIndex===m.index) re.lastIndex++;
    }
    if(last<txt.length) frag.appendChild(document.createTextNode(txt.slice(last)));
    if(frag.childNodes.length&&last>0) node.parentNode.replaceChild(frag,node);
  }
  function linkifyEl(el,re,dict){
    if(!el||!re) return;
    var walker=document.createTreeWalker(el,NodeFilter.SHOW_TEXT,{acceptNode:function(n){
      if(!n.nodeValue||!n.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
      var p=n.parentElement; if(!p||p.closest('a,button,script,style,h1,h2,h3,textarea,input,select,.mmkw')) return NodeFilter.FILTER_REJECT;
      return NodeFilter.FILTER_ACCEPT;
    }});
    var nodes=[],cur; while((cur=walker.nextNode())) nodes.push(cur);
    nodes.forEach(function(n){ try{ lienSurNoeud(n,re,dict); }catch(e){} });
  }
  function enrichWatch(){
    try{
      var h=location.hash||''; if(h.indexOf('#/voir/')!==0) return;
      var sid=decodeURIComponent(h.slice(7).split('/')[0]||''); if(!sid||typeof byId==='undefined'||!byId[sid]) return;
      var cible=document.querySelector('.mmrail')||document.querySelector('.watchwrap'); if(!cible||cible.querySelector('.mm9-watchlinks')) return;
      var s=byId[sid]; var noms=[]; try{ noms=(typeof _castingNoms==='function')?_castingNoms(s):[]; }catch(e){}
      var aa={}; noms.slice(0,8).forEach(function(nm){ var canon=clean9(nm); try{ var f9=(typeof _acteurDe==='function')?_acteurDe(nm):null; if(f9&&f9.nom) canon=clean9(f9.nom); }catch(e){} aa[canon]=1; });
      var pills=Object.keys(aa).map(function(cn){ return '<a class="pill" href="#/acteur/'+encodeURIComponent(cn)+'">'+cn.replace(/&/g,'&amp;').replace(/</g,'&lt;')+'</a>'; }).join('');
      var nbArt=0; try{ nbArt=(ACTUS3||[]).filter(function(x){ return x.series===sid; }).length; }catch(e){}
      var d=document.createElement('div'); d.className='mm9-encadre mm9-watchlinks';
      d.innerHTML='<h2>Dans cette série</h2><p class="mm9-liensmag"><a class="pill" href="#/serie/'+encodeURIComponent(sid)+'">Fiche de la série →</a>'+pills+'</p>'+(nbArt?'<p><a href="#/actualites">Le journal — '+nbArt+' article(s) sur cette série →</a></p>':'<p><a href="#/actualites">Le journal des séries →</a></p>');
      cible.appendChild(d);
    }catch(e){}
  }
  function deco(){
    var appEl=document.getElementById('app'); if(!appEl) return;
    var h=location.hash||'';
    appEl.querySelectorAll('p').forEach(function(el){
      if(el.getAttribute('data-mmkw9')) return;
      el.setAttribute('data-mmkw9','1');
      linkifyEl(el,reC,dictC);
      var prenomOk=el.closest('.actu-body')||el.closest('.acteur-head')||h.indexOf('#/acteur/')===0;
      if(prenomOk) linkifyEl(el,reP,dictP);
    });
    enrichWatch();
  }
  var ot9=null;
  var appEl2=document.getElementById('app');
  if(appEl2&&window.MutationObserver){ new MutationObserver(function(){ if(ot9) clearTimeout(ot9); ot9=setTimeout(deco,90); }).observe(appEl2,{childList:true,subtree:true}); }
  deco();
  window.addEventListener('hashchange',function(){ setTimeout(deco,60); });
})();
