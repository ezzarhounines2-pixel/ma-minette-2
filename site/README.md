# Ma Minette — Site de séries turques

Site statique en un seul fichier (`index.html`, ~110 Ko, aucun autre fichier nécessaire).
Conçu pour une utilisation très simple : grandes affiches, gros boutons, lecteur intégré,
épisodes qui s’enchaînent automatiquement, reprise là où on s’était arrêté (sur l’appareil utilisé).

## Contenu installé (24/12/2026)

- **13 séries, 702 épisodes listés** — 700 épisodes en lecture intégrée vérifiée, + 2 en ouverture YouTube.
- Karakuyu (nouveauté, en cours : épisodes 1–2, la suite chaque semaine), Fatmagül’ün Suçu Ne ? (80),
  Aşk-ı Memnu (79), Kara Sevda (74), Erkenci Kuş (51), Kiralık Aşk (69), İstanbullu Gelin (87),
  Ezel (71), Vatanım Sensin (59), Anne (33), Siyah Beyaz Aşk (32), İçerde (39), Dolunay (26).
- Aşk-ı Memnu épisodes 77–78 : la chaîne officielle bloque l’intégration → le site ouvre la vidéo
  officielle YouTube en un toucher (signalé dans le site).
- Kiralık Aşk : sous-titres anglais (chaîne internationale officielle).
  Erkenci Kuş : ép. 1–25 en turc, ép. 26–51 sous-titrés anglais.

Toutes les vidéos sont lues depuis les **chaînes officielles YouTube** des diffuseurs
(Kanal D, Star TV, Show TV, ATV) : aucun fichier vidéo n’est hébergé ici.

## Pour ouvrir le site

Le plus simple : télécharger `index.html` et l’ouvrir dans un navigateur (Chrome/Edge/Firefox/Safari),
ou le déposer tel quel sur n’importe quel hébergeur statique / WordPress (page HTML), à la racine.

En local, comme pour PromptForge :

```bash
python3 -m http.server 8000 --bind 0.0.0.0
# puis ouvrir http://localhost:8000
```

## Mettre à jour (nouveaux épisodes de Karakuyu, nouvelles séries)

1. Ajouter/actualiser les cartographies dans le dossier `donnees/` du projet.
2. Régénérer la page (le fichier `index.html` est un fichier unique généré).
3. Remplacer `index.html` dans ce dossier Drive par la nouvelle version.

## Remarques

- La progression (épisode en cours, minute de reprise, épisodes vus) est stockée
  dans le navigateur de l’appareil utilisé (localStorage) : rien n’est envoyé sur un serveur.
- Les miniatures des affiches sont les vignettes YouTube des premiers épisodes ;
  sans Internet, le site affiche un fond coloré avec l’initiale de la série.
