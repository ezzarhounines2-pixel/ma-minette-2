# Ma Minette — branchement gratuit et durable (GitHub + Cloudflare Pages)

Ce dossier est déjà préparé. Il ne vous reste que les étapes avec vos comptes
(GitHub et Cloudflare sont gratuits). **Ne donnez jamais vos mots de passe ni de
jetons (tokens) à qui que ce soit, y compris à l'assistant** : vous créez les
comptes et vous autorisez les connexions vous-même dans votre navigateur.

## Ce qui est déjà prêt dans ce dossier

- `.github/workflows/ma-minette.yml` : toutes les 30 minutes, GitHub lance
  `auto_update.py --ci` (épisodes, résumés turcs, découverte, génération du
  site), puis commite automatiquement les changements. Une fois par jour, il
  lance aussi la vérification des langues FR/SQ (40 épisodes maximum).
  GitHub désactive les planifications après 60 jours sans activité : le
  workflow fait un « battement de cœur » mensuel automatique si besoin.
- `public/` : uniquement la page du site et ses fichiers pour l'application
  installable (PWA). C'est ce dossier que Cloudflare publiera — aucun document
  interne ni lien privé n'y entre.
- `.gitignore` : le lien privé ship.page (`donnees/last-deploy.json`, qui
  contient un jeton de prolongation) est exclu du dépôt.
- Le dépôt doit rester **privé** : il contient le document de suivi avec ce
  même lien privé. Les quotas gratuits privés sont surveillés (voir étape 5).

## Étape 1 — Publier le projet sur GitHub (privé)

1. Téléchargez et décompressez le zip fourni par l'assistant (`ma-minette/`).
2. Créez un compte gratuit sur **github.com** (si ce n'est pas déjà fait).
3. Installez **GitHub Desktop** (desktop.github.com, gratuit, le plus simple
   pour débuter) — ou utilisez Git en ligne de commande si vous préférez.
4. Dans GitHub Desktop : **File → Add local repository** → choisissez le
   dossier `ma-minette` décompressé → **Publish repository** :
   - Nom : `ma-minette`
   - Cochez **« Keep this code private »**
   - Branche : `main`
5. Sur github.com, ouvrez le dépôt `ma-minette` → onglet **Actions** :
   le workflow « Ma Minette — mises à jour automatiques » doit apparaître.
   Cliquez dessus → **Run workflow** pour un premier test manuel.
   S'il passe au vert, tout est branché côté GitHub.

## Étape 2 — Publier le site sur Cloudflare Pages

1. Créez un compte gratuit sur **cloudflare.com**.
2. **Workers & Pages → Create → Pages → Connect to Git** → autorisez GitHub →
   choisissez le dépôt `ma-minette`.
3. Réglages de construction :
   - Framework preset : **None**
   - Build command : **vide**
   - Build output directory : **`public`**
4. **Save and Deploy.** Cloudflare affiche votre adresse stable
   (quelque chose comme `https://ma-minette.pages.dev`).
5. Testez cette adresse : le site doit s'afficher normalement.
   Réinstallez l'icône PWA depuis cette adresse : elle ne bougera plus.

## Étape 3 — Vérifier que tout tourne

- À chaque commit automatique du robot dans GitHub, Cloudflare redéploie
  le site tout seul (500 déploiements/mois en gratuit : très large).
- **Quotas GitHub (dépôt privé)** : surveillez dans
  github.com → Settings → Billing and plans → onglet Actions.
  GitHub envoie un courriel à 90 % puis 100 % du quota gratuit.
  Si le quota approche : on peut ralentir la planification (toutes les
  2 heures au lieu de 30 min) en modifiant une ligne du workflow —
  les épisodes apparaissent de toute façon sur YouTube dans l'heure.
- Si un passage échoue : onglet **Actions** du dépôt → le passage en rouge →
  copiez le message d'erreur (jamais de mot de passe, jamais de lien privé)
  et collez-le dans la conversation avec l'assistant.

## Après la bascule réussie

- L'adresse Cloudflare devient l'adresse définitive du site (et de l'icône PWA).
- La boucle locale actuelle (ship.page) pourra être arrêtée proprement.
- Les sauvegardes restent : le dépôt GitHub privé + vos copies Drive.
- L'assistant continue de s'occuper, en session, des traductions françaises
  des résumés, des validations de nouvelles séries et du design.
