# Fiche de consignes pour l'assistant — Ma Minette

> Cette fiche contient les consignes permanentes de la propriétaire du site.
> L'assistant doit la relire avant chaque tâche et l'appliquer à la lettre.
> Elle vit dans le dépôt GitHub (racine, non visible des visiteuses) et dans
> l'espace de travail de l'assistant. Si une consigne ici contredit une
> demande du moment, la demande du moment gagne — et cette fiche est mise à jour.

## 1. Comment travailler avec elle (communication)

- **Un seul lien par action** : à chaque fois qu'on lui demande d'ouvrir ou
  télécharger quelque chose, envoyer LE lien direct (Drive en téléchargement
  direct, GitHub, dossier précis). Jamais lui demander de chercher.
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
- Ne jamais écraser le modèle complet (`site/index.html`) par une version nue :
  le robot recoud les données fraîches dans le modèle (affiches, page Séries,
  badges). Déposer les fichiers aux bons endroits : robots à la
  racine du dépôt, modèle dans `site/`, et fichiers de données lus par
  le robot (`veille.json`, `langues-episodes.json`) dans `donnees/`
  (une amorce à la racine est fusionnée automatiquement dans `donnees/`).

- **Protection anti-troncature** : la recouture du modèle réinjecte toujours les épisodes présents seulement dans le modèle et recalcule l'étiquette de disponibilité depuis les épisodes réels — une régénération incomplète ne doit jamais faire disparaître d'épisodes ni laisser une étiquette fausse.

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
- **Module « Prochainement »** : récupérer les séries annoncées pas encore
  diffusées, avec leur **affiche** et leur **résumé en français**, déposées
  automatiquement (TVMaze + traduction), y compris pour les futures annonces.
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
