# Ma Minette — Hébergement en ligne (notes de déploiement)

## Lien public actuel (ship.page, gratuit sans compte)
- **URL : https://safe-gram-q7xb2.ship.place/**
- Déployé le 24/12/2026, vérifié en ligne (HTTP 200, titre « Ma Minette — Séries turques »).
- **Expire le 31/12/2026 à 22:05 UTC** (23:05 heure de Paris) — les dépôts anonymes gratuits sont limités à 7 jours.
- Redéploiement (nouvelle adresse aléatoire) :
  `curl -X POST https://ship.page/deploy -H "Content-Type: text/html" --data-binary @site/index.html`
- Prolongation possible : le « claim_url » du dépôt (transmis à l’utilisateur le 24/12/2026) — connexion au compte gratuit ship.page = 30 jours. Les adresses personnalisées exigent une clé API (compte).

## Copies maîtresses (Google Drive)
- Drive racine › dossier « Ma Minette » : index.html + README.md
- Drive › PromptForge › Ma Minette : index.html + README.md (copie identique)
- Test du 24/12/2026 : un fichier HTML public dans Drive **ne s’exécute pas** comme un site
  (Drive montre le fichier/code) → Drive ne peut pas servir d’adresse web pour ce site.

## Hébergeurs gratuits sans compte vérifiés le 24/12/2026
- Netlify Drop anonyme : protégé par mot de passe jusqu’à réclamation, supprimé ~1 semaine après.
- Tiiny.host : API bloquée par reCAPTCHA (« BAD_CAPTCHA »).
- Catbox : « Invalid uploader » pour l’HTML anonyme. 0x0.st : aucune réponse depuis le sandbox.
- → Pour un lien **permanent** et gratuit, il faudra un compte gratuit (Netlify, Cloudflare Pages
  ou GitHub Pages) créé avec l’utilisateur ; le déploiement du fichier est ensuite immédiat.

## Historique des déploiements (24/12/2026)
- safe-gram-q7xb2 — 22:05 UTC, expire 31/12/2026 22:05 UTC (13 séries)
- cooing-switch-5tr9f — 23:21 CET, expire 2026-12-31T22:21:06Z (ajout auto Ömür Usta, 14 séries)
- slime-pruner-x34ax — 23:22 CET, expire 2026-12-31T22:22:03Z (déploiement final du soir, claim_token dans SUIVI_INSTALLATION.md)
Commande : curl -X POST https://ship.page/deploy -H "Content-Type: text/html" --data-binary @site/index.html
- verbose-bread-wq93l — 24/12 23:32 CET, expire 2026-12-31T22:32:17Z (ajouts auto Susuz Yaz incomplète + Güneşin Doğduğu Yer, 16 séries)
- prism-lift-rc9qg — 24/12 23:32 CET, expire 2026-12-31T22:32:23Z (déploiement final du soir, claim_token dans SUIVI_INSTALLATION.md)
- sneaky-comma-1vm75 — 24/12 23:35 CET, expire 2026-12-31T22:35:09Z (fiche d'en-tête : état complète / en cours / incomplète sur les 16 séries)
- lovely-payment-la5se — 24/12 23:39 CET, expire 2026-12-31T22:39:51Z (bandeau Top 10 nouveautés/mises à jour défilant droite→gauche en en-tête)
- jolly-judge-09c51 — 24/12 23:42 CET, expire 2026-12-31T22:42:46Z (bandeau Top 10 : affiches défilantes droite→gauche au lieu du texte)
- forest-bowler-81n9n — 24/12 23:44 CET, expire 2026-12-31T22:44:57Z (rangée d'affiches statiques glissables à la main, étiquette Top 10 supprimée, plus de défilement auto)
- bygone-cloth-yud46 — 24/12 23:48 CET, expire 2026-12-31T22:48:04Z (affiches de la rangée épurées : image seule + titre dessous)
- swift-volcano-z87jy — 24/12 23:50 CET, expire 2026-12-31T22:50:40Z (banderole « dernières mises à jour » à la place du Top 10 + petit bandeau annonce de la dernière maj)
- pine-option-qp8oy — 24/12 23:52 CET, expire 2026-12-31T22:52:23Z (gain de place : banderole hors en-tête fixe, affiches 132×76, en-tête mobile allégé)
- unusual-caravel-u4hlc — 24/12 23:55 CET, expire 2026-12-31T22:55:56Z (résumés FR rédigés et concrets pour les 16 séries, fichier donnees/resumes.json)
- fresh-cheetah-yeo45 — 24/12 23:58 CET, expire 2026-12-31T22:58:04Z (ergonomie : accueil en 2 groupes en cours/terminées, cartes épurées, gros boutons, lecteur "Épisode X sur Y")
- phantom-gazelle-sgcug — 25/12 00:11 CET, expire 2026-12-31T23:10:59Z (résumés par épisode tranche 1 : encadré 📝 dans le lecteur ; Karakuyu, Susuz Yaz, Ömür Usta, Güneşin Doğduğu Yer, Siyah Beyaz Aşk = 65 épisodes FR ; 283 résumés officiels TR récupérés au total via fetch_resumes.py)

- puddle-mistake-mriqp — 25/12 00:26 CET, expire 2026-12-31T23:26:09Z (veille quasi continue : ajout auto Altı Üstü İstanbul, ATV, 26/26)
- blossom-nephew-6biiv — 25/12 00:28 CET, expire 2026-12-31T23:28:35Z (ajout auto Güller ve Günahlar, Kanal D, 32/32 ; veille à venir : Hamal, ATV, 01/01/2027)
- vaulted-slime-lq806 — 25/12 00:52 CET, expire 2026-12-31T23:52:29Z (lot ergonomie/graphisme n°1 : accessibilité, contrastes, tactile, épisode courant surligné ; catalogue inchangé 18 séries/791 épisodes)
- roan-shawl-6dl09 — 25/12 00:54 CET, expire 2026-12-31T23:54:47Z (recherche compactée en haut à droite, en-tête mobile en une seule ligne ; catalogue inchangé)
- maize-chive-l3na7 — 25/12 00:58 CET, expire 2026-12-31T23:58:20Z (trois catégories d'accueil : En production / Séries terminées / Prochainement via veille.json ; catalogue inchangé)
- stump-budget-09by9 — 25/12 01:02 CET, expire 2027-01-01T00:02:51.005Z (menu horizontal fixe sous le logo + recherche ancrée, une page par catégorie #/cat/..., recherche dédiée #/recherche ; catalogue inchangé)
- tan-fig-yoc36 — 25/12 01:06 CET, expire 2027-01-01T00:06:52.551Z (refonte clone de Netflix : thème sombre, héro à la une, rangées horizontales par catégorie, jauge de progression ; menu fixe et pages catégories conservés ; catalogue inchangé)
- lateral-dugong-db17n — 25/12 01:10 CET, expire 2027-01-01T00:10:47.529Z (typographie resserrée et alignée, relief par ombres ; catalogue inchangé)
- elderly-shirt-y6sow — 25/12 01:21 CET, expire 2027-01-01T00:21:50.705Z (PWA installable : bundle zip 6 fichiers accepté par ship.page — index, manifest.webmanifest, sw.js, icônes 180/192/512 ; boucle auto redémarrée avec déploiement bundle ; catalogue inchangé)
- notch-slug-bsx5l — 25/12 01:27 CET, expire 2027-01-01T00:27:09.574Z (titres/sous-titres en boutons noirs cadrés texte blanc, tailles minimisées ; bundle PWA ; catalogue inchangé)
- past-open-alfoz — 25/12 01:33 CET, expire 2027-01-01T00:33:57.790Z (structure globale : grille responsive épurée 2/3/4/5/6 colonnes, conteneur 1400 px, larges espaces sombres, vignettes portrait 2:3, accueil en sections grille au lieu de rangées ; bundle PWA ; catalogue inchangé)
- autumn-thumb-3ewjd — 25/12 01:40 CET, expire 2027-01-01T00:40:34.810Z (esthétique sombre ultra-épurée fond #0a0a0a, affiches qui ressortent ; grille tactile au millimètre, cibles ≥48 px ; zoom fluide au toucher + surcouche d'info instantanée .14 s ; séries/lecteur en fenêtres modales plein écran fond flouté blur 16 px, entrée .28 s, focus piégé, Échap ; bundle PWA ; catalogue inchangé)
- mica-poison-wj0ob — 25/12 01:45 CET, expire 2027-01-01T00:44:58.975Z (menu fixe toujours visible : logo + recherche + catégories collés en haut et au-dessus des fenêtres série/lecteur, z-index 70, en-tête opaque sous fenêtre ouverte, padding 152 px ; icônes catégories explicites 🏠 Accueil / 📺 En production / 🏁 Séries terminées / 📅 Prochainement harmonisées menu-sections-pages, aria-hidden ; fenêtres en dialog non modal ; bundle PWA ; catalogue inchangé)
- hulking-date-31xzf — 25/12 01:47 CET, expire 2027-01-01T00:47:31.843Z (lecteur : boutons Épisode précédent noir / Épisode suivant rouge déplacés juste sous la vidéo, bien avant le résumé de l'épisode ; gros 64 px min, alignés côte à côte largeur égale, désactivés grisés lisibles ; bundle PWA ; catalogue inchangé)
- fossil-shift-d0wlo — 25/12 01:54 CET, expire 2027-01-01T00:54:20.065Z (recherche langues : probe_langues.py + donnees/langues-episodes.json ; 91 épisodes des séries en production vérifiés, 88 FR trad-auto ; pastille 🇫🇷 FR sur les boutons d'épisodes + ligne d'aide CC dans le lecteur, audio turc conservé ; doublages FR francophones repérés (Fatmagül/Erkenci/Anne) non intégrés : découpage ~45 min différent, statut officiel non vérifié ; recherche reste du catalogue en arrière-plan ma-minette-recherche-langues-fr-c9841644 ; bundle PWA ; catalogue inchangé)
- plume-wrist-jb36s — 25/12 01:57 CET, expire 2027-01-01T00:57:20.699Z (priorité langues corrigée : utilisatrice vit en France depuis longtemps, FR prioritaire, SQ seulement en secours si aucun FR ; pas de résumés albanais ; logique FR>SQ dans pastilles/aide lecteur ; 127 épisodes FR marqués dont Anne 32/33 ; blocage anti-robot YouTube temporaire passé, recherche FR/SQ relancée au ralenti ma-minette-recherche-langues-fr--1b64f1f0 ; bundle PWA ; catalogue inchangé)
- nervous-case-ckfjb — 25/12 03:26 CET, expire 2027-01-01T02:26:57.569Z (sous-titres FR activés d’office : `cc_load_policy=1&cc_lang_pref=fr` sur les 175 épisodes FR confirmés uniquement ; SQ en secours auto seulement si aucun FR ; `hl=fr` dans le lecteur ; ligne d’aide adaptée ; bundle PWA ; catalogue inchangé)
- vaulted-ketchup-gfi88 — 25/12 03:30 CET, expire 2027-01-01T02:30:50.013Z (piste de sous-titres FR sélectionnée via l’API du lecteur `setOption captions/track` en plus des paramètres cc_*, les sous-titres auto-traduits ne démarraient pas seuls ; FR confirmés uniquement, SQ secours ; limite : réglage API non documenté par YouTube, geste CC manuel en secours ; bundle PWA ; catalogue inchangé)
- carpal-produce-sb1yx — 25/12 03:37 CET, expire 2027-01-01T02:37:52.333Z (recherche « FR »/« français » : séries avec épisodes FR confirmés uniquement, tri par nombre d’épisodes FR ; combinable avec un nom de série ; 8 séries au déploiement ; bundle PWA ; catalogue inchangé)
- lunar-nickel-t8hnq — 25/12 03:43 CET, expire 2027-01-01T02:43:52.999Z (français forcé partout où possible : cc_lang_pref=fr par défaut sur tous les lecteurs ; pastille 🇫🇷 FR discrète sur les affiches des séries FR (cartes + bandeau nouveautés) ; boutons 🇫🇷 Français (pré-choisi) / 🇦🇱 Albanais (si confirmé) sous le lecteur, 44 px, sélection de piste API au tap ; métadonnées fr_FR ; bundle PWA ; catalogue inchangé)
- sable-sweater-pm7p8 — 25/12 03:47 CET, expire 2027-01-01T02:47:04.166Z (drapeaux de langue uniquement si sous-titres confirmés par la détection : 🇫🇷 si FR confirmé ; 🇦🇱 seulement en secours si SQ confirmé sans FR — bouton lecteur rendu exclusif ; aucun drapeau sinon ; 175 FR / 0 SQ-sans-FR au déploiement ; bundle PWA ; catalogue inchangé)
- chrome-heron-ykddj — 25/12 03:50 CET, expire 2027-01-01T02:50:44.435Z (audit oEmbed 791 épisodes : 788 intégrables inchangés, 3 externes 401 inchangés, 0 écart, titres/numéros/auteurs OK ; repli automatique `onError` du lecteur vers l’écran lien YouTube officiel en cas de refus intégré/géo-blocage ; extraits officiels Ask77/78 non substitués aux épisodes complets ; bundle PWA ; catalogue inchangé)
- excited-tarn-tvi9j — 25/12 03:53 CET, expire 2027-01-01T02:53:40.837Z (chaîne sous-titres FR légers : `extract_subtitles.py` piste FR YouTube (manuelle/auto) -> cues compacts `site/sous-titres/<série>-<n>.json`, surimpression `#ccOverlay` synchronisée 250 ms dans le lecteur, CC natif coupé quand subfr présent, bundle incluant sous-titres, CI quotidienne bornée ; 0 fichier au déploiement — extraction bloquée par l’anti-robot YouTube depuis le sandbox (429, testé), activation automatique dès extraction ; bundle PWA ; catalogue inchangé)

## Migration vers une solution plus large (priorité espace disque — décision du 25/12/2026)
Tant que le site n'a pas migré, **l'espace disque est prioritaire** : garde-fou `disk_guard()` dans `auto_update.py` (contrôle à chaque passage, purge des caches régénérables > 500 Mo, suspension de la découverte sous 1 Go libre sur le disque principal). Aucune installation lourde (le moteur de traduction hors ligne ~500 Mo+ testé le 24/12 a été abandonné et nettoyé : 6,4 Go récupérés ; les traducteurs en ligne gratuits testés sont bloqués — quota MyMemory épuisé, LibreTranslate exige une clé, Google/Bing refusent les requêtes automatisées depuis ce serveur).
Options de migration, quand l'utilisateur décidera (création de compte avec lui) — le fichier `site/index.html` (189 823 octets au 25/12/2026) est portable tel quel, page unique sans dépendance serveur :
1. Réclamer le dépôt ship.page avec un compte gratuit via le lien privé de `SUIVI_INSTALLATION.md` : même adresse, prolongée 30 jours.
2. Netlify / Cloudflare Pages / GitHub Pages (permanent, gratuit) : déposer le même `index.html`, adresse stable.
3. Statu quo ship.page anonyme : renouvellement manuel tous les 7 jours (adresse qui change à chaque dépôt).
