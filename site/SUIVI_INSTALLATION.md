# Ma Minette — Suivi d’installation (trace pour reconnexion future)

_Installé le 24/12/2026. À relire en premier par l’assistant pour reprendre le projet._

## Site en ligne actuel
- **Adresse publique : https://excited-tarn-tvi9j.ship.place/** (mise à jour le 25/12/2026 à 03:53)
- Hébergeur : ship.page (dépôt gratuit anonyme, sans compte, sans mot de passe pour les visiteurs)
- Déployé le 25/12/2026 à 03:53 (heure de Paris), vérifié en ligne (HTTP 200, 303 420 octets en local / 303 787 octets servis, bundle PWA 6 fichiers) — **chaîne de sous-titres FR légers prête (extraction en pause forcée)** : nouveau `extract_subtitles.py` — pour les épisodes FR confirmés (175, hors audio doublé), récupère la piste française YouTube (manuelle « fr » si elle existe, sinon auto-traduction FR YouTube en json3), la convertit en cues compacts `[[début, fin, texte]]` avec dédoublonnage des lignes ASR roulantes (test unitaire OK) et l’écrit dans `site/sous-titres/<série>-<n>.json` (reprise auto, pause 1 s, arrêt propre anti-robot, `--limit`). Le lecteur affiche ces cues en surimpression `#ccOverlay` synchronisée par `getCurrentTime` (toutes les 250 ms, recherche binaire) ; quand `subfr` est présent, le CC natif YouTube n’est plus forcé (pas de double sous-titre) et le bouton 🇫🇷 bascule la surimpression ; `build_site.py` n’injecte `subfr` que si le fichier existe ; `auto_update.deploy()` inclut `sous-titres/*.json` au bundle ; workflow CI : extraction quotidienne bornée (40) + copie vers `public/`. **Au déploiement : 0 fichier extrait** — extraction impossible depuis le sandbox (yt-dlp « not a bot », timedtext direct 429/liste vide, testés) : la surimpression s’activera automatiquement épisode par épisode dès la levée du blocage. Drapeaux/repli lecteur inchangés. Catalogue inchangé : 18 séries, 791 épisodes.
- **Expire le 01/01/2027 à 02:53 UTC (soit 01/01/2027 à 03:53 heure de Paris)**
- Lot ergonomie/graphisme n°1 (25/12/2026, 00:52) : contrastes des petits textes renforcés, banderole « dernières mises à jour » utilisable au clavier (flèches), libellés d'accessibilité ajoutés (recherche, cartes, épisodes), épisode repris en dernier surligné dans la fiche série, focus déplacé sur le titre à chaque changement de vue, survols adoucis et respect de `prefers-reduced-motion`, suppression du délai tactile mobile. Aucun changement de contenu.
- Historique des adresses : `safe-gram-q7xb2` (24/12 22:05), `cooing-switch-5tr9f` (24/12 23:21), `slime-pruner-x34ax` (24/12 23:22), `verbose-bread-wq93l` (24/12 23:32), `prism-lift-rc9qg` (24/12 23:32), `sneaky-comma-1vm75` (24/12 23:35), `lovely-payment-la5se` (24/12 23:39), `jolly-judge-09c51` (24/12 23:42), `forest-bowler-81n9n` (24/12 23:44), `bygone-cloth-yud46` (24/12 23:48), `swift-volcano-z87jy` (24/12 23:50), `pine-option-qp8oy` (24/12 23:52), `unusual-caravel-u4hlc` (24/12 23:55), `fresh-cheetah-yeo45` (24/12 23:58), `phantom-gazelle-sgcug` (25/12 00:11, résumés par épisode — tranche 1), `puddle-mistake-mriqp` (25/12 00:26, ajout auto Altı Üstü İstanbul), `blossom-nephew-6biiv` (25/12 00:28, ajout auto Güller ve Günahlar), `vaulted-slime-lq806` (25/12 00:52, lot ergonomie/graphisme n°1), `roan-shawl-6dl09` (25/12 00:54, recherche compacte en haut à droite), `maize-chive-l3na7` (25/12 00:58, catégories d'accueil + « Prochainement »), `stump-budget-09by9` (25/12 01:02, menu fixe par catégories + pages dédiées), `tan-fig-yoc36` (25/12 01:06, refonte clone de Netflix), `lateral-dugong-db17n` (25/12 01:10, typographie resserrée + relief), `elderly-shirt-y6sow` (25/12 01:21, PWA installable, bundle 6 fichiers), `notch-slug-bsx5l` (25/12 01:27, titres en boutons noirs cadrés), `past-open-alfoz` (25/12 01:33, structure globale : grille épurée, espaces sombres, vignettes 2:3), `autumn-thumb-3ewjd` (25/12 01:40, esthétique sombre ultra-épurée, tactile au millimètre, surcouche d'info instantanée, fenêtres série/lecteur modales floutées), `mica-poison-wj0ob` (25/12 01:45, menu fixe toujours visible au-dessus des fenêtres, icônes de catégories explicites 🏠 📺 🏁 📅), `hulking-date-31xzf` (25/12 01:47, gros boutons précédent noir / suivant rouge sous le lecteur, avant le résumé), `fossil-shift-d0wlo` (25/12 01:54, recherche langues FR : pastille 🇫🇷 FR sur 88 épisodes vérifiés des séries en production, recherche du reste en arrière-plan), `plume-wrist-jb36s` (25/12 01:57, priorité corrigée FR d'abord / SQ secours, 127 épisodes FR marqués dont Anne, recherche FR/SQ relancée au ralenti), `nervous-case-ckfjb` (25/12 03:26, sous-titres FR activés d’office sur les épisodes FR confirmés), `vaulted-ketchup-gfi88` (25/12 03:30, piste FR sélectionnée via l’API du lecteur — les sous-titres auto-traduits ne démarraient pas avec les seuls paramètres), `carpal-produce-sb1yx` (25/12 03:37, recherche « FR » = séries avec épisodes FR confirmés), `lunar-nickel-t8hnq` (25/12 03:43, FR forcé partout où possible + pastille 🇫🇷 discrète sur affiches + boutons de choix FR/SQ dans le lecteur), `sable-sweater-pm7p8` (25/12 03:47, drapeaux FR/SQ uniquement si sous-titres confirmés, SQ en secours exclusif), `chrome-heron-ykddj` (25/12 03:50, audit 791 épisodes + repli automatique du lecteur vers YouTube en cas de refus intégré), `excited-tarn-tvi9j` (25/12 03:53, chaîne sous-titres FR légers : extracteur + surimpression synchronisée prêts, extraction en pause anti-robot YouTube). Journal complet : `deployments.jsonl` du projet local.
- Redéploiement (nouvelle adresse aléatoire, ~1 minute) :
  `curl -X POST https://ship.page/deploy -H "Content-Type: text/html" --data-binary @index.html`
- **Lien privé de prolongation (30 jours avec compte gratuit ship.page)** — ne pas partager :
  https://ship.page/claim?slug=excited-tarn-tvi9j&token=spc_9usqikmvuh04re38xzjgnjpl&via=api
  (Ce lien permet de réclamer le site ; seul l’utilisateur doit l’utiliser.)
- Adresses personnalisées type `ma-minette.ship.place` : exigent une clé API (compte) — non utilisées.

## Copies du site dans ce Drive
- **Dossier racine Ma Minette** (id `1fqDii0JIHJTRp1CmJ4BpAkMGy7Hrkg6w`) :
  - `index.html` (id `1HU7O605Y2ArPhyBxF4lP323RLo4bEPVi`, 303 420 octets)
  - `README.md` (id `1NZzW-R4QyHvQxB2XNF0amvYWXrNqGnlV`)
  - ce fichier `SUIVI_INSTALLATION.md`
- **Dossier PromptForge › Ma Minette** (même endroit que le site PromptForge de l’utilisateur ;
  id `1cmsSrH_HRC6vAgoYGZsHscMJwi93ni-A`) :
  - `index.html` (id `1JnRQYGjQXfDk2O25Gl0DUeqVicX2Td09`, 303 420 octets)
  - `README.md` (id `1uTiqzMhxbK_rk96cnlYnOQAwqJj7ZCeJ`)
  - `AUTO_UPDATE.md` (id `16lgnFXBFFk5fk7AZuCol0D248jdU-Y7K`)
  - ce fichier `SUIVI_INSTALLATION.md`
- PromptForge est intact (son propre index.html de 7 112 octets n’a pas été touché).

## Projet local (espace de travail de l’assistant : `/home/user/ma-minette/`)
- `build_site.py` — génère le site ; à relancer après toute mise à jour des données.
- `donnees/*.json` — cartographies vérifiées des épisodes (les fichiers `*-episodes.json` = séries complètes intégrables).
- `site/index.html` — le fichier du site (page unique, ~190 Ko).
- `liste-series.md`, `recherches-contenu.md`, `karakuyu.md`, `hebergement.md` — dossiers de recherche.
- Mise à jour type : actualiser les JSON → `python3 build_site.py` → remplacer les `index.html`
  Drive (les deux dossiers) → redéployer avec le curl ship.page ci-dessus → noter la nouvelle adresse ici.

## Contenu actuel du site
- 18 séries, 791 épisodes listés : 788 intégrables + 3 en ouverture YouTube.
- Karakuyu (en cours, badge « Nouveau » : ép. 1–2 au 24/12/2026, nouvel épisode chaque semaine),
  Ömür Usta (en cours, ajoutée automatiquement le 24/12/2026 : 13 épisodes intégrables),
  Susuz Yaz (en cours, ajoutée le 24/12/2026 à titre incomplet : ép. 1 en lien YouTube officiel, ép. 2–4 dans le lecteur ; mention « série incomplète » affichée sur le site),
  Güneşin Doğduğu Yer (en cours, ajoutée automatiquement le 24/12/2026 : 14/14 intégrables),
  Altı Üstü İstanbul (ATV, en cours, ajoutée automatiquement le 25/12/2026 : 26/26 intégrables),
  Güller ve Günahlar (Kanal D, en cours, ajoutée automatiquement le 25/12/2026 : 32/32 intégrables),
  Fatmagül’ün Suçu Ne ? (80), Aşk-ı Memnu (79 ; ép. 77–78 en lien YouTube officiel, intégration bloquée par la chaîne),
  Kara Sevda (74), Erkenci Kuş (51 ; ép. 26–51 sous-titrés anglais), Kiralık Aşk (69, sous-titres anglais),
  İstanbullu Gelin (87), Ezel (71), Vatanım Sensin (59), Anne (33), Siyah Beyaz Aşk (32), İçerde (39), Dolunay (26).
- Sources : chaînes officielles YouTube (Kanal D, Star TV, Show TV, ATV) ; aucune vidéo hébergée.

## Résumés par épisode (ajoutés le 25/12/2026, en progression)
- Affichage : dans le lecteur, sous la vidéo, encadré « 📝 Résumé de cet épisode » (résumé officiel du diffuseur, traduit en français, avec la source indiquée). Sur la page de la série, les boutons d’épisodes disposant d’un résumé portent un petit 📝 en haut à gauche.
- Tranche 1 en ligne (65 épisodes) : Karakuyu (2), Susuz Yaz (4), Ömür Usta (13), Güneşin Doğduğu Yer (14), Siyah Beyaz Aşk (32).
- Textes officiels turcs déjà récupérés pour 283 épisodes (Kanal D : Fatmagül 80, Aşk-ı Memnu 79, Vatanım Sensin 59 inclus) dans le projet local : `donnees/resumes-episodes-tr.json` ; les traductions françaises vivent dans `donnees/resumes-episodes.json`. Récupération relançable : `python3 fetch_resumes.py`.
- Automatisation renforcée le 25/12/2026 : si un épisode diffusé est indisponible, la recherche vidéo est réessayée à chaque passage de 6 h avec des requêtes élargies (ciblées chaîne officielle puis variantes ; tentatives suivies dans `donnees/retry-state.json`, journal `auto_update.log`) ; version officielle non intégrable ajoutée en lien YouTube externe dès la 2e tentative. Résumés officiels turcs des séries suivies récupérés/réessayés à chaque passage (`fetch_resumes.py`).
- Veille quasi continue depuis le 25/12/2026 : à chaque passage de 6 h, `discover_series.py` repère les séries en cours (10 jours en arrière) et les nouveautés annoncées (30 jours en avant, suivies dans `donnees/veille.json` — ex. « Hamal », ATV, première le 01/01/2027) ; jusqu'à 4 évaluations par passage ; séries écartées réévaluées après 3 jours. Premiers résultats du 25/12/2026 : + Altı Üstü İstanbul et + Güller ve Günahlar ; écartées pour le moment (réexamen dans 3 jours) : Sevdan Bir Ateş (0 épisode cartographié), Tuzlu Kahve (3/16 intégrables), Daha 17 et Yeraltı (pas de chaîne officielle intégrable trouvée).
- Dates de diffusion pilotées depuis le 25/12/2026 : la boucle de mises à jour utilise la date + heure de diffusion de chaque épisode (TVMaze `airstamp`) — 6 h en rythme normal, toutes les 30 min le jour de diffusion pour un épisode le jour même ; décisions journalisées dans `auto_update.log` (« Prochain contrôle dans … »). Prochaines dates connues au 25/12/2026 (grille TVMaze, fuseau d'Istanbul) : Güller ve Günahlar ép.15 le 26/12 20:00, Ömür Usta ép.14 le 27/12 20:00, Altı Üstü İstanbul ép.27 le 28/12 20:00, Susuz Yaz ép.5 le 29/12 20:00, Karakuyu ép.3 le 31/12 (heure indicative).
- Restent à traduire/intégrer (tranches suivantes) : Fatmagül (80), Aşk-ı Memnu (79), Vatanım Sensin (59) — sources Kanal D prêtes. Star TV (Kara Sevda, Erkenci Kuş, Kiralık Aşk, İstanbullu Gelin, Anne, Dolunay) : site du diffuseur bloqué (403), source alternative à valider. İçerde (Show TV) et Ezel (ATV, numérotation différente du catalogue) : en étude, rien d’affiché tant que la correspondance épisode↔résumé n’est pas sûre.

## Priorité espace disque et migration (décision du 25/12/2026)
- **Priorité : l'espace disque**, tant que le site n'a pas migré vers une solution plus large.
- Serveur de travail : ~21,45 Go libres sur 21,5 Go (principal), ~0,97 Go libre (temporaire `/tmp`) — après nettoyage des caches laissés par une installation de traduction automatique interrompue le 24/12 (6,4 Go récupérés).
- Garde-fou automatique : `disk_guard()` dans `auto_update.py` (contrôle à chaque passage de 6 h, purge des caches > 500 Mo, suspension de la découverte sous 1 Go libre, journal `auto_update.log`).
- Site public : page unique de 189 823 octets sur ship.page — aucun problème de place côté hébergement.
- **Migration vers une solution plus large/permanente (en attente d'une décision de l'utilisateur, avec son compte)** : le fichier `index.html` est portable tel quel (page unique, aucune dépendance serveur). Options : réclamer le dépôt ship.page avec un compte gratuit (30 jours, lien privé dans ce fichier) ou déposer le même fichier sur Netlify / Cloudflare Pages / GitHub Pages (permanent et gratuit). Détails dans `hebergement.md` du projet local.
- En attendant la migration : rester sobre — pas d'installation lourde, pas de gros fichiers temporaires, caches purgés régulièrement.

## Ce qui a été vérifié (24/12/2026)
- Google Drive ne peut pas héberger ce site : un lien Drive public montre le fichier, pas la page exécutée
  (test fait, fichier remis en privé ensuite).
- Netlify Drop anonyme : mot de passe imposé + suppression ~1 semaine sans réclamation.
- Tiiny.host : API bloquée par reCAPTCHA. Catbox : HTML anonyme refusé. 0x0.st : pas de réponse.
- → Pour une adresse **permanente** gratuite : créer un compte gratuit (Netlify, Cloudflare Pages ou
  GitHub Pages) avec l’utilisateur, puis y déposer le même `index.html`.

## Décision de l’utilisateur (24/12/2026)
« Pour le moment on va le laisser ici » — le site reste en ligne tel quel jusqu’au 31/12/2026 ;
garder ces traces sur Drive pour pouvoir se reconnecter et redéployer à l’avenir.
