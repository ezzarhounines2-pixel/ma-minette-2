/* Module JS 90-sw.js — service worker. Decoupe de l'ancien template (ordre d'execution preserve). */
if('serviceWorker' in navigator){window.addEventListener('load',function(){navigator.serviceWorker.register('sw.js').catch(function(){});});}
