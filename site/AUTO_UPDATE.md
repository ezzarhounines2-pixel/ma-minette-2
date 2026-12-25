# Ma Minette — Mises à jour automatiques (installé le 24/12/2026)

## Ce qui est automatisé
Un script local (`auto_update.py`, dans le projet de l’assistant) vérifie **toutes les 6 heures** :
1. la grille TVMaze de chaque série **en cours** suivie (Karakuyu + séries ajoutées automatiquement) ;
2. si un épisode diffusé manque sur le site, il cherche sa vidéo complète sur la chaîne officielle
   YouTube de la série et vérifie qu’elle est intégrable (test oEmbed) ;
3. il ajoute l’épisode aux données, régénère le site (`build_site.py`) et le redéploie sur ship.page.
   La nouvelle adresse est consignée dans `deployments.jsonl` et le journal `auto_update.log`.

**Découverte de nouvelles séries** (`discover_series.py`, veille quasi continue — à chaque passage de 6 h) : le script parcourt
les séries turques en cours sur les chaînes principales (Kanal D, Star TV, Show TV, ATV, NOW, TRT 1…),
vérifie qu’une chaîne officielle intégrable existe et cartographie les épisodes ; il n’ajoute la série
que si ≥ 75 % des épisodes diffusés sont intégrables. Exception « nouvelle série » (25/12/2026) : ≤ 4 épisodes diffusés ou première ≤ 60 jours → seuil abaissé à 50 % (au moins 1 épisode intégrable), pour ne pas manquer une série à ses débuts ; elle est ensuite complétée automatiquement. Une série partielle (ex. 3 épisodes sur 4 regardables) est acceptée à la demande de l’utilisateur, mais le site l’affiche « incomplète » avec la liste des épisodes manquants. 4 évaluations maximum par passage, séries
écartées réévaluées après 3 jours ; registre : `donnees/auto-series.json`. La veille suit aussi les nouveautés annoncées (premières dans les 30 prochains jours sur la grille TVMaze TR) dans `donnees/veille.json` jusqu'à ce qu'elles aient des épisodes diffusés et deviennent évaluables (ex. « Hamal », ATV, première le 01/01/2027, repérée le 25/12/2026). Ajouts automatiques du 25/12/2026 : **Altı Üstü İstanbul** (ATV, 26/26) et **Güller ve Günahlar** (Kanal D, 32/32).

**Si un épisode diffusé est indisponible** (pas encore en ligne, version officielle non intégrable, intégration bloquée par la chaîne…) : la recherche est **réessayée automatiquement à chaque passage (toutes les 6 h)** avec des requêtes élargies — d'abord ciblées sur la chaîne officielle (ex. « Kanal D Karakuyu 3. Bölüm »), puis variantes (« … Bölüm 3 », « … FULL », « … Bolum izle » jusqu'à 10 résultats par requête). Les candidats sont classés (chaîne officielle d'abord, durée d'épisode complet, hors bandes-annonces et extraits) puis vérifiés par oEmbed. Le nombre de tentatives par épisode est suivi dans `donnees/retry-state.json` et consigné dans `auto_update.log`. Si une version officielle existe mais n'est pas intégrable, elle est ajoutée en lien YouTube externe à partir de la 2e tentative (le site signale alors la série « incomplète » avec l'épisode concerné). Les résumés officiels turcs des séries suivies sont aussi récupérés/réessayés à chaque passage (`fetch_resumes.py` → `donnees/resumes-episodes-tr.json`) ; leur traduction française reste faite lors des passages de l'assistant.

**Dates de diffusion prises en compte (depuis le 25/12/2026)** : chaque épisode suivi a une date *et une heure* de diffusion dans la grille TVMaze (`airstamp`) ; un épisode n'est recherché qu'à partir de son heure de diffusion (30 min de marge). Le délai avant le prochain contrôle est calculé d'après ces dates (`compute_sleep_seconds`, boucle `python3 auto_update.py --loop`) : rythme normal de 6 h ; prochaine diffusion dans moins de 6 h → contrôle juste avant ; **jour de diffusion (date d'Istanbul) → contrôles toutes les 30 min** jusqu'à ce que la vidéo officielle soit publiée et ajoutée, afin que l'épisode apparaisse le jour même (la chaîne publie en général après la fin de la diffusion). Chaque décision est journalisée (« Prochain contrôle dans X min — … ») dans `auto_update.log`.

Ajouts automatiques le 24/12/2026 : **Ömür Usta** (NOW, 13/13 intégrables), **Güneşin Doğduğu Yer** (ATV, 14/14 intégrables), **Susuz Yaz** (Kanal D, 3/4 dans le lecteur + épisode 1 en lien YouTube officiel — série signalée « incomplète » sur le site, décision de l’utilisateur).
Test du 24/12/2026 : « Karakuyu diffusés [1, 2] ; Ömür Usta diffusés [1…13] — site à jour »
(Karakuyu ép. 3 prévu le 31/12/2026).
Les séries terminées du site n’ont pas besoin de mises à jour.
Nouvelles épisodes des séries en cours : le script `fetch_resumes.py` (projet local) récupère aussi le résumé officiel turc de chaque nouvel épisode (Kanal D, NOW, ATV) dans `donnees/resumes-episodes-tr.json` ; la version française est rédigée/traduite dans `donnees/resumes-episodes.json` et s’affiche dans le lecteur (« 📝 Résumé de cet épisode », source indiquée). Couverture française au 25/12/2026 : Karakuyu, Susuz Yaz, Ömür Usta, Güneşin Doğduğu Yer, Siyah Beyaz Aşk (65 épisodes). Les textes turcs de Fatmagül, Aşk-ı Memnu et Vatanım Sensin (218 épisodes) sont déjà récupérés, en attente de traduction par tranches. Star TV bloque l’accès automatique (403) : pour ces séries, aucun résumé d’épisode tant qu’une source fiable n’est pas validée. La traduction des nouveaux épisodes reste une étape manuelle de l’assistant lors de ses passages (le script automatique seul ne traduit pas).
L’accueil est rangé en deux groupes — « En cours de réalisation » puis « Séries terminées » (la recherche affiche un résultat plat avec le nombre de séries trouvées) ; les cartes sont épurées (titre, années, nombre d’épisodes, état, reprise), les boutons d’épisodes sont plus grands, le titre du lecteur indique « Épisode X sur Y » et les boutons précédent/suivant sont pleine largeur sur mobile.
La fiche d’en-tête de chaque série (accueil et page série) indique automatiquement son état : terminée ou en cours de réalisation, complète ou incomplète — avec la liste des épisodes hors lecteur intégré (lien YouTube) ou absents. Calculé à chaque génération du site (`dispo_info`).
En haut de page, une rangée horizontale d’affiches (vignettes 132×76 px avec juste le titre de la série en dessous, sans numéro ni date en surimpression, placées sous l’en-tête fixe pour ne pas prendre de place pendant la lecture) présente, de la plus récente à la plus ancienne, toutes les séries ajoutées ou mises à jour (date « maj »), et un petit bandeau juste en dessous annonce la ou les dernières séries mises à jour avec leur date : affiches statiques que l’on fait glisser soi-même (glisser-déposer à la souris, balayage tactile), sans défilement automatique ni étiquette « Top 10 ». Les résumés affichés sur les fiches sont rédigés en français dans `donnees/resumes.json` (prioritaires sur les synopsis par défaut des séries). La date de mise à jour (`maj`) vient de l’ajout automatique (`discovery`) ou du dernier épisode ajouté par `auto_update.py` (consignée dans `donnees/maj.json`) ; un appui sur une affiche ouvre sa fiche.

## Priorité espace disque (tant qu'il n'y a pas de migration vers une solution plus large)
Décision du 25/12/2026 : **l'espace disque est prioritaire** tant que le site n'a pas migré vers une solution d'hébergement plus large/permanente.
- À chaque passage (toutes les 6 h), `disk_guard()` dans `auto_update.py` mesure l'espace libre (disque principal et zone temporaire) et l'écrit dans `auto_update.log`.
- Si les caches régénérables (`~/.cache/pip`, `~/.cache/tmp`) dépassent 500 Mo, ils sont purgés automatiquement.
- Si l'espace principal passe sous 1 Go libre, la découverte de nouvelles séries est suspendue (les tâches légères continuent) jusqu'à libération d'espace ou migration.
- Règles de sobriété : aucune installation lourde (le moteur de traduction hors ligne testé le 24/12, ~500 Mo et plus, a été abandonné — il remplissait les caches et a été nettoyé : 6,4 Go récupérés) ; le site reste une page unique légère (189 823 octets au 25/12/2026) ; les gros téléchargements temporaires sont évités.
- État au 25/12/2026 après nettoyage : disque principal 21,45 Go libres sur 21,5 Go ; zone temporaire ~0,97 Go libre ; projet complet ~1 Mo.

## Limites honnêtes
- Le script tourne **dans l’environnement de l’assistant** (processus « Ma Minette — Mises à jour auto »),
  pas sur un serveur permanent indépendant : si cet environnement s’arrête, la surveillance s’arrête aussi.
  Pour un vrai 24 h/24 définitif, il faudrait planifier la même vérification ailleurs
  (ex. GitHub Actions gratuit, une fois un compte créé avec l’utilisateur).
- Chaque redéploiement ship.page donne une **nouvelle adresse** (les adresses personnalisées exigent un compte) :
  le raccourci de Ma Minette devra être mis à jour à chaque nouvel épisode — l’assistant communiquera la nouvelle adresse.
- Le script ne peut pas écrire dans Drive (le connecteur Drive passe par l’assistant) :
  les copies Drive sont rafraîchies à la reconnexion, avec la nouvelle adresse notée dans `SUIVI_INSTALLATION.md`.

## À lire pour se reconnecter
`SUIVI_INSTALLATION.md` (adresse en ligne, expiration, copies Drive) + ce fichier.
Commande de contrôle immédiat : `python3 auto_update.py` dans le projet.
