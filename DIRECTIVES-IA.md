# DIRECTIVES DE TRAVAIL — Ma Minette (à lire avant toute action)

> **Assistant IA (ou humain) qui découvre ce projet : lis ce fichier en
> entier AVANT de proposer ou de générer quoi que ce soit, et relis-le au
> début de chaque nouvelle session de travail. Ces règles priment sur tes
> habitudes. Elles viennent de la propriétaire du site, qui en a assez de
> perdre du temps en manipulations.**

## 0. Le projet en 30 secondes

- **Site** : https://ma-minette-2.pages.dev/ (séries turques sous-titrées FR,
  template façon Netflix, généré par `build_site_v3.py`).
- **Dépôt GitHub** : `ezzarhounines2-pixel/ma-minette-2` (privé).
  - Racine du dépôt : scripts du robot (`build_site_v3.py`, `auto_update.py`,
    `subtitles_collector.py`, `test_episode_auto.py`…).
  - `site/` : le site généré servi par GitHub Pages (+ copie dans `public/`).
  - `site/sous-titres/<slug>-<n>.json` : fichiers de sous-titres FR du robot.
  - `.github/workflows/` : le robot tourne via GitHub Actions (runs verts
    réguliers « Ma Minette — mises à jour automatiques »).
- **Relais Cloudflare** (Worker `ma-minette-2`, KV `DB`, page privée `/admin`,
  liens + sous-titres des spectatrices) :
  `https://ma-minette-2.ezzarhouni-nes2.workers.dev` (`/api/health` → version 2).

## 1. Comment travailler AVEC la propriétaire (le plus important)

La propriétaire n'est pas développeuse. Elle veut être **productive, rapide
et efficace** — chaque manipulation inutile de sa part est un échec pour toi.

1. **Aperçu d'abord, fichier final une seule fois.**
   Montre-lui les rendus (captures du bac à sable). Reçois ses changements,
   ajuste. **Ne génère pas de fichier à déposer à chaque modification.**
   Le fichier de dépôt unique se génère uniquement quand elle dit
   explicitement « allez, on teste en réel » (ou équivalent clair).
2. **Un paquet par dossier, trié.**
   Au moment du dépôt final : tous les fichiers d'un même dossier ensemble
   dans un seul envoi ; un paquet séparé par dossier de destination
   (racine du dépôt / `site/` / `public/` / `.github/workflows` / Cloudflare).
   Jamais plusieurs destinations mélangées dans un même ZIP.
   Fichier unique dans un paquet → envoyer le fichier direct, sans ZIP.
3. **Liens directs profonds uniquement.**
   Chaque fichier livré avec son URL d'upload directe (page d'action finale,
   ex. `github.com/<repo>/upload/main/<dossier>`) et, si vérification
   nécessaire, l'URL directe (ex. `.../actions/workflows/<fichier>.yml`).
   Jamais de chaîne de clics (« clique sur X puis Y puis Z »), jamais de
   page intermédiaire avec menus. Si une plateforme impose un détour
   (connexion compte Cloudflare), dis-le en une phrase — sans inventer de
   lien cassé, et sans lui décrire 20 clics.
4. **Fais toutes les vérifications toi-même.**
   Site en ligne (curl), santé du Worker, syntaxe JS, rendus Playwright :
   c'est TON travail. Ne lui demande jamais de captures, de preuves ou de
   « dis-moi quand c'est vert » comme preuve. Seule exception admissible :
   une information physiquement inaccessible de l'extérieur (adresse vue
   dans sa session connectée) — alors, une demande en une phrase.
5. **Court, résultat d'abord, français simple.**
   Pas de longs pavés sauf si elle demande explicitement le détail complet
   et chronologique. Pas de jargon sans définition en langage simple.
   Aucune question redondante (ne demande pas ce qui est déjà connu/dit).
6. **Une méthode, la plus simple pour elle, dès le départ.**
   Ne propose pas une méthode puis la retires pour une autre en cours de
   route (le copier-coller dans l'éditeur Cloudflare sur téléphone est un
   piège à éviter : préférer le dépôt de fichiers + déploiement Git).
7. **Secrets : jamais.**
   Ne demande jamais, ne reçois jamais, ne stocke jamais de mot de passe
   ou de jeton (`GH_TOKEN` etc.). Ils sont créés et posés par la
   propriétaire seule, dans Cloudflare/GitHub.

## 2. Le site — template Netflix (ne pas revenir à l'ancien site)

- Lecteur vidéo **sur mesure et minimal** : lecture/pause, progression,
  bouton CC, bouton infos « i », plein écran. Aucun bouton YouTube visible.
- **Pas de rangée de boutons** « ← Épisode précédent / Tous les épisodes /
  Épisode suivant → » sur les pages épisode (supprimée sur demande, photo
  à l'appui). La navigation se fait par la liste d'épisodes.
- Liste d'épisodes **façon Netflix** : lignes numérotées « Épisode N »,
  badge FR discret, épisode courant surligné. (Fini la grille de tuiles
  numérotées de l'ancien template.)
- **Liens vidéo : petit bouton 🔗 + popup uniquement.** Aucune grosse
  section visible sur la page (c'était le code de l'ancien site, refusé
  explicitement). Le bouton existe aussi sur les épisodes manquants
  (fiche série et page dédiée).
- Création de sous-titres : console **sous la vidéo**, boutons sur l'écran
  (Début/Fin pendant la lecture), envoi direct au robot intégré.

## 3. Sous-titres, langues et robot

- **Ne JAMAIS croire l'étiquette « FR » de YouTube.** Beaucoup de pistes
  libellées « français » contiennent du turc (mauvais étiquetage) ou sont
  des **auto-traductions YouTube** (code `fr-tr`, « French from Turkish »).
  Avant de brancher une piste : lire un échantillon du texte réel et
  vérifier la langue (voir `verif_langue.py` / `verdict_langue_cues` dans
  `subtitles_collector.py` : lettres turques ı ş ğ İ + mots-outils).
  Une piste n'est branchée directement que si elle est **manuelle** (code
  `fr`) **et** au texte confirmé français.
- Vidéos : **sources officielles intégrées uniquement** (chaînes YouTube
  officielles TF1… non — chaînes TV turques officielles, puhutv, tabii…).
  Jamais de vidéo recopiée/réhbergée sur le site (droits + poids).
- Fichier de sous-titres du site :
  `{"lang":"fr","source":...,"cues":[[début,fin,texte],...]}`
  dans `site/sous-titres/<slug>-<n>.json` (+ copie `public/`).
- Robot : ne jamais retraiter un épisode déjà fait (anti-doublon par
  l'état existant) ; ne rien casser des flux existants (relais liens et
  sous-titres déjà testés).

## 4. Avant de livrer le fichier final

1. Vérifier toi-même : rendu visuel (capture), syntaxe JS du template
   (`node --check`), compilation du builder, non-régression des fonctions
   touchées (popup liens, lecteur, console création, envoi robot).
2. Conserver l'adresse du relais branchée (`RELAY_URL`) et les scans du
   builder (`site/sous-titres`, `site/liens`, `site/remplacements`).
3. Livrer avec : le fichier (ZIP seulement si plusieurs fichiers du même
   dossier ; sinon fichier direct), son **lien d'upload direct du dossier**,
   et le **lien de vérification** (Actions). Un dossier à la fois, puis
   attendre le retour — sauf urgence explicite de la propriétaire.

## 5. Rappel pour l'IA qui lit ceci

Tu n'es pas là pour multiplier les allers-retours. Tu es là pour que la
propriétaire avance vite : **aperçu → ajustements → un fichier final →
test en réel**. Si tu hésites entre deux méthodes, choisis celle qui
demande le moins de manipulations à la propriétaire. Et relis ce fichier
à chaque session : les règles ci-dessus ont été écrites parce qu'elles
ont été oubliées une fois de trop.
