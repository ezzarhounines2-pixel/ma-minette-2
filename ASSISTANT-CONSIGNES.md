# Fiche de consignes pour l'assistant — Ma Minette

> Cette fiche contient les consignes permanentes de la propriétaire du site.
> L'assistant doit la relire avant chaque tâche et l'appliquer à la lettre.
> Elle vit dans le dépôt GitHub (racine, non visible des visiteuses) et dans
> l'espace de travail de l'assistant. Si une consigne ici contredit une
> demande du moment, la demande du moment gagne — et cette fiche est mise à jour.

## 1. Comment travailler avec elle (communication)

- **Un seul lien par action** : à chaque fois qu'on lui demande d'ouvrir ou
  télécharger quelque chose, envoyer LE lien direct (Drive en téléchargement
  direct, GitHub, dossier précis). Jamais lui demander de chercher. Le lien
  doit être **bien visible et facilement cliquable**, jamais noyé dans un
  paragraphe — elle doit pouvoir le toucher du premier coup.
- **Toujours les deux, jamais l'un sans l'autre** (28/12, à sa demande) :
  à chaque envoi, donner le fichier **téléchargeable ici dans la
  conversation** (présenté en pièce jointe) **et** le lien direct pour
  l'utiliser (téléchargement Drive, page GitHub d'envoi du fichier). Elle
  ne doit jamais avoir à réclamer un lien ou un fichier.
- **Une seule manipulation à la fois** : regrouper tout dans UN seul paquet,
  jamais des dizaines de fichiers ni des listes à rallonge. Rythme rapide
  mais complet : une séquence courte et claire par étape.
- **Paquet ZIP avec la structure du site** : le ZIP contient UN dossier qui
  reproduit l'arborescence du dépôt GitHub (ex. `site/index.html` dans un
  sous-dossier `site/`, les robots à la racine du paquet). En décompressant,
  tout reste rangé — jamais les fichiers à la racine de ses Téléchargements.
- **Aperçu avant envoi, toujours** : montrer le résultat (maquette) et
  attendre son « c'est bon » / « on balance » avant de déposer quoi que ce soit.
- **Vérifier en ligne avant d'affirmer** : contrôler le site en ligne (curl
  daté) et donner les marqueurs précis. Jamais de fausse assurance
  (« c'est réglé ») avant la preuve en ligne.
- **Timing du robot** : les passages tournent à :17 et :47. Un fichier déposé
  est pris au passage suivant — l'expliquer calmement, avec l'heure.
- Téléphone : après re-téléchargement, il peut y avoir des doublons « (1) »,
  « (2) ». On prend toujours le fichier au nom exact, sans suffixe.

- **Proposer spontanément les améliorations** (28/12) : quand une chose peut aller plus vite ou mieux (déclenchement immédiat au dépôt, parallélisation, etc.), le proposer d'initiative, sans attendre qu'elle le demande.

## 2. Le site (à ne jamais casser)

- Site mobile, public surtout féminin : séries turques, épisodes complets.
- **Polices harmonisées** : Fraunces pour les grands titres, Inter pour le
  texte courant. Pas de police script pour les textes longs.
- Respecter le style sombre existant du site. **Pas d'accents de couleur
  ajoutés** (pas de vert, pas de dégradé rouge), **pas de grosse bordure
  blanche à gauche** des cartes. Cartes douces : bordure fine tout autour,
  coins très arrondis, reflet léger.
- **Résumés d'épisodes** : toujours visibles directement sous la vidéo,
  sans bouton à toucher. Bien écrits, en paragraphes. Sans résumé :
  carte sobre « pas encore disponible ».
- **Navigation** : 4 onglets en bas (Accueil, Séries, Mes séries, Recherche),
  mémoire du défilement par onglet, sous-titres explicatifs dans « Mes séries ».
  ⚠️ **Point 2 gelé** : l'indicateur de l'onglet actif reste la petite
  pilule soulignée actuelle — ne jamais y toucher.
- **Page d'accueil simplifiée** (28/12, à sa demande) : uniquement
  **Nouveautés**, **Bientôt en production** (fiche d'actualité au clic), **Collections** (+ la barre de
  navigation en bas). Les zones 3 à 7 du plan (résumé auto, héros
  « Reprendre », message du jour, Surprends-moi, Top 10) sont **retirées
  de l'accueil** — ne pas les réafficher.
- Ne jamais écraser le modèle complet (`site/index.html`) par une version nue :
  le robot recoud les données fraîches dans le modèle (affiches, page Séries,
  badges). Déposer les fichiers aux bons endroits : robots à la
  racine du dépôt, modèle dans `site/`, et fichiers de données lus par
  le robot (`veille.json`, `langues-episodes.json`) dans `donnees/`
  (une amorce à la racine est fusionnée automatiquement dans `donnees/`).

- **Protection anti-troncature** : la recouture du modèle réinjecte toujours les épisodes présents seulement dans le modèle et recalcule l'étiquette de disponibilité depuis les épisodes réels — une régénération incomplète ne doit jamais faire disparaître d'épisodes ni laisser une étiquette fausse. Même vigilance pour `veille.json` : la déduplication par titre ne doit jamais planter l'enrichissement (bug tuple/.get corrigé le 28/12, testé avec doublons).
- **Page vidéo organisée** (28/12) : titre regroupé une seule fois sous la
  vidéo, boutons d'épisodes **carrés 68 px** côte à côte (Précédent ·
  Épisodes · Suivant), barre sous-titres fine épurée (une info, pas de
  répétition libellé/état), lien YouTube en pastille dans la rangée quand
  l'épisode est externe. Commentaires sous le résumé : bouton 💬 sur la
  vidéo, pseudo libre sans e-mail, visible après validation, passerelle
  vers la chaîne de la série (relais Cloudflare + résumé hebdomadaire).
- **Communauté + liens vidéo** (28/12, procédure lancée par « Allez, lance
  la procédure ») : le cœur du site est une **communauté francophone**
  passionnée de séries turques qui s'entraide pour regarder en français.
  Sous chaque épisode : les visiteuses déposent un message **et/ou un lien
  vidéo** (MP4/WebM, M3U8/HLS, YouTube/Vimeo ; choix « sous-titres FR :
  inclus / aucun / je ne sais pas »). Tout part **en attente** (jamais
  public direct) ; la propriétaire valide dans sa page privée (mot de
  passe) avec **lecteur de test intégré** (mêmes conditions que les
  visiteuses), par e-mail en notification seulement. Validé → le lien
  devient un **serveur du lecteur** (rangée de pastilles sous la vidéo,
  Officiel par défaut) et s'affiche dans la section unique **« Autres
  liens 🎬 »** (le commentaire ne renvoie que dessus, jamais de doublon).
  Épisodes externes sans lecture intégrée : **affiche plein cadre**
  (variante A approuvée : vraie affiche de la série via AFFICHES, titre,
  explication, bouton YouTube dans l'affiche — pas de répétition dans la
  rangée). **Suivi quotidien automatique** des liens publiés : test
  serveur chaque jour, 1-2 échecs = « à surveiller » (page privée), 3
  échecs = masqué auto + e-mail, restaurable ; **403/429 = incertain,
  jamais compté comme échec** (les serveurs bloquent les robots) ; le
  lecteur signale ses vraies erreurs ; bouton « Signaler un lien cassé »
  (3 signalements = masqué). Messages publiés transmis **chaque semaine
  en résumé** aux chaînes : Kanal D + Show TV seulement (adresses
  spectateurs vérifiées le 28/12) — autres chaînes = résumé envoyé à la
  propriétaire à coller aux formulaires officiels. Ne jamais promettre
  « transmis » immédiatement ni une réponse des chaînes. Backend =
  Worker Cloudflare mono-fichier (`relais/worker.js`, KV binding `DB`,
  tests 13/13 le 28/12) ; le site v13 appelle `%%MM_API_BASE%%` remplacé
  par l'URL du Worker déployé. **Le paquet-7 (v12 seule) ne doit pas être
  déposé** : le paquet-8 regroupera v13 + robots. Feuille de route en 7
  étapes dans `apercu_etapes.html` (1 décisions ✓, 2 code ✓, 3 branchement
  Cloudflare guidé, 4 paquet-8, 5 dépôt, 6 test réel, 7 vie auto).
  **État branchement (28/12 soir, mis de côté sur demande)** : Worker
  déployé via GitHub sous `ma-minette-2.ezzarhouni-nes2.workers.dev` (le CI
  a imposé le nom `ma-minette-2` malgré le toml — wrangler.toml aligné sur
  ce nom dans le paquet-8), KV `mm-relais` lié, crons actifs, API publique
  OK ; secrets saisis en dashboard mais la page privée répond encore 500
  « non configurée » après redéploiement — **à re-vérifier/ré-appliquer
  plus tard sur demande, sans jamais bloquer le site pour ça.**
- **Bug v12 corrigé en v13** : le bouton 💬 était un `<a href="#zone-…">`
  que le routeur SPA prenait pour un hash inconnu → retour accueil.
  Toujours `scrollIntoView`, jamais d'ancre `#…` dans la page vidéo.

## 3. Sous-titres : objectif « tous les épisodes, automatiquement »

- Le site doit chercher et **générer** les sous-titres de **tous les épisodes
  présents et futurs**, automatiquement, sans action manuelle.
- Français d'abord, albanais en secours. Le robot, à chaque passage :
  sonde les pistes YouTube (manuelles + automatiques) de chaque épisode,
  et génère le fichier français maison (`site/sous-titres/<série>-<n>.json`)
  quand la piste FR existe. Réessaie au passage suivant si YouTube refuse.
- Dans le lecteur : barre sous-titres fine (34 px), toujours visible sur
  toutes les vidéos, bouton simple activé par défaut et choix mémorisé,
  boutons Français/Albanais quand ils existent, phrase d'aide sinon
  (jamais de bouton qui disparaît sans explication).

## 4. Contenu automatique

- **Tout mettre** : nouveaux épisodes et nouvelles séries entrent
  automatiquement (robot de suivi + découverte, descriptions et affiches).
- **Section « Bientôt en production »** (ex-Prochainement, renommée le
  28/12 pour être claire et simple) : les séries annoncées par les chaînes
  officielles pas encore diffusées, avec **affiche**, **résumé en français**,
  **casting** et **fiche d'actualité au clic** — un fil daté (tournage,
  casting confirmé, bande-annonce, date de première) mis à jour
  **automatiquement à chaque passage** (TVMaze + pages d'actualité type
  Dizilah / Birsen Altuntaş), stocké dans `veille.json` (`actu`, dédupliqué
  par titre, avec sources), y compris pour les futures annonces.
- Affiches : toujours installer la vraie affiche quand elle existe
  (chaîne, YouTube, TVMaze) plutôt qu'un dégradé.

- **Modules de l'accueil synchronisés** : « Nouveautés » et « Prochainement » sont régénérés à chaque passage du robot depuis les données fraîches (nouvelle série ajoutée = elle apparaît dans les modules, prochain épisode daté via TVMaze).

## 5. Envois et dépôts

- Les fichiers partent **par paquets**, quand elle dit « on balance ».
  Un paquet = un ZIP contenant un dossier miroir du dépôt (voir §1).
- Après dépôt, vérifier le site en ligne au passage du robot suivant et
  confirmer avec les marqueurs exacts (pas d'à-peu-près).
- En cas de doute ou de contradiction avec cette fiche : demander,
  ne pas improviser — et appliquer la consigne la plus récente de la fiche.

---
_Fiche créée le 28/12/2026 à sa demande. Toute nouvelle consigne durable
dite par la propriétaire doit être ajoutée ici par l'assistant._
