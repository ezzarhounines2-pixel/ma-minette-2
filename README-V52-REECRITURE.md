# Ma Minette — réécriture v52 (02/01/2027)

Architecture modulaire, source unique, sans double maintenance.

## Principe

- **`build_site_v3.py`** (racine) : générateur unique du site publié.
  Il lit les données (`donnees/*.json`, catalogues racine, dossiers
  `site/sous-titres|liens|remplacements`) et assemble le HTML depuis
  **`site-source/`**. Bibliothèque standard Python seule, aucun appel réseau.
- **`site-source/`** : le code du site, séparé en fichiers lisibles :
  - `index.template.html` : squelette HTML (tokens `/*__CSS__*/`,
    `/*__JS_APP__*/`, `/*__JS_SW__*/`, `/*__JS_THEME__*/`, `/*__JS_EFFETS__*/`,
    `/*__JS_TOTALE__*/`, `/*__JS_LOUPE__*/`, `/*__JS_MALISTE__*/`,
    `/*__JS_LIENS__*/`, `/*__JS_ACTUSMUS__*/` et tokens de données
    `__DATA_JSON__`, `__NOUV_JSON__`, `__PROCH_JSON__`, `__ACTUS_JSON__`,
    `__ACTEURS_JSON__`, `__ACTUVID_JSON__`, `__ACTUIMG_JSON__`,
    `__MUSIQUES_JSON__`) ;
  - `css/01-base.css` → `13-actu-v39.css` : 13 modules, concaténés dans
    l'ordre (cascade d'origine conservée) ;
  - `js/app/01-esc.js` → `04-rkBind.js` : script principal découpé en
    4 tronçons contigus (réassemblage vérifié identique à l'original) ;
  - `js/90-sw.js` → `98-musiques.js` : service worker de génération, thème,
    effets, intro, loupe, ma liste, liens, actu vidéo, musiques.
- **Robots** (racine, inchangés dans leurs contrats) : `auto_update.py`
  choisit toujours `build_site_v3.py` en mode v3 ; les collecteurs écrivent
  les mêmes fichiers `donnees/*.json` ; l'extracteur de sous-titres v50
  (jetons PO) et le workflow `ma-minette.yml` v50 restent les versions du bac.
- **Workflows** (`.github/workflows/`) : `ma-minette.yml` (principal),
  `generateur-sous-titres.yml`, `sous-titres-test.yml`,
  `test-transcription.yml` (manuels), `depot-immediat.yml` et
  `fabrication-sous-titres.yml` (neutralisés : déclenchement manuel seul).

## Ce qui a disparu

- L'ancien `template.html` monolithique (4 003 lignes, résidu mort de
  385 caractères après `</html>` retiré) et la double maintenance
  template externe / repli embarqué dans le builder.
- Toute retouche front se fait désormais dans **un seul** fichier de
  `site-source/`, puis régénération.

## Contrats inchangés

Entrées : `donnees/v3-catalogue.json`, `auto-series.json`,
`catalogue-fr.json`, `catalogue-anime.json`, `<slug>-episodes.json`,
`langues-episodes.json`, `prochainement.json`, `actualites.json`,
`acteurs.json`, `actu-videos.json`, `actu-images.json`, `musiques.json`,
`sous-titres-generes.json`, dossiers de sous-titres/liens/remplacements.

Sorties : `site/index.html`, `site/manifest.webmanifest`, `site/sw.js`,
icônes PWA, `public/index.html` (+ mêmes fichiers PWA), `public/statut-robot.txt`,
copies `sous-titres/`, et réécriture de `donnees/v3-catalogue.json` enrichi
(comportement historique conservé). Catalogue public : séries uniquement
(films et mangas exclus, comme avant).

Fonctions visibles préservées à l'identique : accueil corrigé (hero sans
bouton « Reprendre » étranger, pastille « ↻ Reprendre » sur les cartes),
Musiques v50 façon vraie plateforme (56 albums, 1 101 titres, recherche
normalisée `ı`→`i`, clip par album, lecteur complet), actus vidéo/images,
acteurs, prochainement, sous-titres FR.

## Régénérer le site

```bash
python3 build_site_v3.py
```

## Validation v52 (bac, 02/01)

- Build sur clone : 226 séries / 3 038 épisodes.
- `node --check` : 9/9 blocs JS générés.
- Playwright mobile : accueil (hero = Lecture + Plus d'infos), fiche série,
  Musiques (56 cartes, 1 101 titres), page album + lecteur, page épisode —
  zéro erreur JS. Captures : `capture-v52-accueil.png`,
  `capture-v52-serie.png`, `capture-v52-musiques.png`.

## Dépôt

Aucun envoi tant que la propriétaire n'a pas dit « envoie ». Au moment du
dépôt : un paquet par destination (racine / `.github/workflows/` /
`donnees/` / `site/`), liens d'upload directs, puis vérification distante
et un seul lancement du workflow principal.
