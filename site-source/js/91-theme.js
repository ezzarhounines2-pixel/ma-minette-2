/* Module JS 91-theme.js — theme clair/sombre. Decoupe de l'ancien template (ordre d'execution preserve). */
/* mm-harmonie-theme-js */
(function(){
  try{
    if(localStorage.getItem('mm-theme')==='light'){document.body.classList.add('mm-light');}
  }catch(e){}
  function majMeta(){
    var meta=document.querySelector('meta[name="theme-color"]');
    if(meta){meta.setAttribute('content',document.body.classList.contains('mm-light')?'#F6F6F4':'#121212');}
  }
  majMeta();
  var b=document.getElementById('mmThemeBtn');
  if(b){b.addEventListener('click',function(){
    var clair=document.body.classList.toggle('mm-light');
    try{localStorage.setItem('mm-theme',clair?'light':'dark');}catch(e){}
    majMeta();
  });}
})();
