# stash-plex

Fournisseur de métadonnées pour **Plex Media Server 1.43+** (nouveau système « Custom Metadata Providers ») qui lit **Stash**, et plugin **PlexSync 2** qui fait relire une scène par Plex quand elle change dans Stash.

Remplace l'ancien agent `StashPlexAgent.bundle`, qui repose sur le système d'agents « legacy » que Plex retire.

## Ce qu'il fait
- **Correspondance** : le nom du fichier vu par Plex doit être *exactement* celui d'un fichier de Stash (sans le dossier). Zéro ou plusieurs scènes : aucune correspondance, et une ligne dans `/status`.
- **Fiche** : titre, résumé, date, année, studio, note (0-100 → 0-10), réalisateur, tags → genres, performers → rôles.
- **Photos des performers** : Plex n'affiche que des images publiques ; stash-plex demande la photo aux stash-box configurées dans Stash (StashDB, puis ThePornDB) avec les clés de Stash. Un performer sans lien vers une stash-box reste sans photo.
- **Affiche** : la capture de la scène, entière, au centre d'un fond flou tiré d'elle-même, au format 2:3 (Plex affiche les bibliothèques Films en hauteur), avec le logo du réseau en haut et celui du site en bas.
- **Pochettes des collections** : Site = mosaïque de ses scènes + son logo ; Studio (réseau) = logos de ses sites + son logo ; performer favori = sa photo.
- **Collections**, posées par l'API locale de Plex (champ verrouillé) : `Site: <studio>`, `Studio: <studio parent ou studio>`, `Performer: <nom>` pour les performers **favoris** de Stash (avec leur photo en pochette), `<nom>` pour les tags **favoris**.
- **Films reconstitués** (en pause, `STASH_PLEX_FILMS=1`) : les scènes « Titre Part 1 », « Titre Part 2 »… d'un même studio — ou une scène dont la fiche IAFD porte un autre titre que le sien — forment la collection `Film: Titre`, illustrée par la couverture du film entier s'il est dans le dossier `movies`, sinon par TMDB, sinon par ThePornDB (titre identique seulement). Le film entier rejoint la collection, en tête, suivi des parties dans l'ordre de leur numéro.
- **Noms changés** : un tag, un studio ou un performer renommé, fusionné ou supprimé, ou un site changé de réseau, ne déclenche aucun signal « scène modifiée » dans Stash. stash-plex compare donc les noms à son dernier relevé (sur un signal de PlexSync, et chaque heure), fait relire à Plex les seules scènes touchées, et retire de ces vidéos l'ancienne collection. Une collection faite ensuite à la main sous le même nom n'est pas touchée.
- **Gros lots la nuit** : une modification isolée part tout de suite ; au-delà de 50 scènes en 5 minutes, les suivantes attendent la nuit (`STASH_PLEX_NUIT`). Une scène n'est oubliée qu'une fois sa fiche relue par Plex.
- **Stash injoignable** : réponse 503 à Plex, jamais une fiche vide.
- **Lecture seule vers Stash** : aucune mutation GraphQL.

Limites connues : bibliothèques de type **Films** seulement (Plex n'accepte pas d'autre type pour un fournisseur personnalisé) ; collections jamais retirées quand un favori disparaît ; pas de photo pour un performer sans lien vers une stash-box.

## Installation

### 1. Conteneur
Voir `docker-compose.exemple.yml`. Variables :

| Variable | Rôle |
|---|---|
| `STASH_PLEX_STASH_URL` | Adresse de Stash, ex. `http://stash:9999` |
| `STASH_PLEX_STASH_CLE` | Clé API de Stash (vide si pas d'authentification) |
| `STASH_PLEX_PLEX_URL` | Adresse de Plex, ex. `http://plex:32400` (affiches, collections, actualisation) |
| `STASH_PLEX_PLEX_JETON` | `X-Plex-Token` du serveur |
| `STASH_PLEX_ADRESSE` | Adresse de stash-plex vue par Plex ; vide : aucune image proposée et adresses d'images fermées |
| `STASH_PLEX_JETON` | Jeton de PlexSync et de `/status` ; vide : portes fermées |
| `STASH_PLEX_LECTURE_SEULE` | `1` : rien n'est écrit dans Plex (journal seulement) |
| `STASH_PLEX_FILMS` | `1` : regroupement des films (collections `Film: …`) ; défaut `0` (en pause) |
| `STASH_PLEX_TMDB_CLE` | Clé v3 de TMDB pour les jaquettes des films reconstitués ; vide : TMDB n'est pas interrogé |
| `STASH_PLEX_BOBINE_HEURE` | Heure du calcul de nuit du plugin Bobine (tâche « calculer (à blanc) » lancée dans Stash), heure du conteneur ; défaut `03:00`, vide ou `non` : coupé |
| `STASH_PLEX_DONNEES` | Dossier de la mémoire (file, relevé des noms) ; `/donnees` dans l'image : **à monter en volume**, accessible en écriture au compte du conteneur (10001, ou celui de `user:`) |
| `STASH_PLEX_NUIT` | Plage d'envoi des gros lots, heure du conteneur ; défaut `01:00-07:00`, vide ou `non` : tout part tout de suite |
| `STASH_PLEX_OLLAMA_URL`, `_SECOURS` | Adresses de l'IA (Ollama) relayée pour les plugins de Stash (`/traduire`, jeton) ; la seconde sert si la première ne répond pas ; vide : pas de traduction |
| `STASH_PLEX_NUIT_ECART` | Secondes entre deux scènes la nuit (3) |
| `STASH_PLEX_LOT_SEUIL` | Nombre de scènes en 5 minutes au-delà duquel c'est un lot (50) |
| `STASH_PLEX_PREFIXE_FILM` | Préfixe des collections « Film » : groupe de Stash tagué Film par Bobine, et films reconstitués (`Film: `) |
| `STASH_PLEX_PREFIXE_SCENES` | Préfixe des collections « Scènes » : groupe de scènes qui ne forment pas un film (`Scènes: `) |
| `STASH_PLEX_PREFIXE_COLLECTION` | Préfixe des collections de films de Bobine (suites de films, `Collection: `) |
| `STASH_PLEX_TAG_FILM`, `_TAG_SCENES`, `_TAG_COLLECTION` | Noms des tags posés par Bobine sur les groupes (`Bobine : Film`, `Bobine : Scènes`, `Bobine : Collection`) ; mêmes valeurs que les réglages « Nom du tag … » du plugin Bobine |
| `STASH_PLEX_PHOTOS_ACTEURS` | `0` : pas de photos des performers (aucun appel aux stash-box) ; défaut `1` |
| `STASH_PLEX_PREFIXE_STUDIO`, `_SITE`, `_PERFORMER`, `_TAG` | Préfixes des collections |
| `STASH_PLEX_DELAI` | Secondes de regroupement avant d'actualiser une scène (10) |
| `STASH_PLEX_CACHE` | Durée du cache des scènes et des favoris, en secondes (300) |

Ne publiez pas le port vers Internet.

### 2. Plex
1. Réglages › **Agents de métadonnées** › *Ajouter un fournisseur* : `http://<adresse>:8108`. Il apparaît sous le nom « Stash (stash-plex) ».
2. *Ajouter un agent* : fournisseur principal « Stash (stash-plex) », fournisseur supplémentaire « Plex Local Media » si voulu.
3. Bibliothèque de type **Films**, scanner « Plex Movie », agent celui créé ci-dessus.

**Avant de changer l'agent d'une bibliothèque existante** : sauvegardez la base de Plex et vérifiez que la sauvegarde se restaure. Plex refait toutes les correspondances.

### 3. Stash (PlexSync 2)
1. Désinstaller l'ancien « Plex Sync » s'il est présent (même identifiant `PlexSync`).
2. Réglages › Plugins › *Available Plugins* › **Add source** : nom au choix, adresse
   `https://raw.githubusercontent.com/baloodusudouest/stash-plex/index/index.yml`, puis installer « Plex Sync (stash-plex) ».
   (À la main : copier le dossier `plugin/PlexSync/` dans le dossier `plugins` de Stash, puis *Recharger*.)
3. Remplir **Adresse de stash-plex** et **Jeton de stash-plex** dans les réglages du plugin.

PlexSync n'écrit rien dans Stash : il prévient seulement stash-plex, qui retrouve l'élément dans Plex et demande sa relecture.

### 4. Stash (Bobine, facultatif)
Plugin de la même source : propose de ranger en **Groupes** les scènes d'un même film (« Titre Part N », « Episode N » ou « Scene N » d'un même studio, pages GEVI, fiche IAFD), avec le film entier du dossier `movies/` en position 0.

**Page « Regroupements »** : bouton bobine dans la barre du haut de Stash (adresse `/plugin/bobine`). Propositions du dernier calcul rangées par studio ; pour chaque film, cocher les scènes, corriger les positions, puis **Créer** (ou **Compléter**) ou **Refuser** ; **Réunir avec…** quand un autre studio a le même titre (les studios d'un même réseau, sans numéro en double, sont réunis d'office) ; **Créer les propositions sûres de ce studio** en un lot ; onglets **Refusées** (*Ne plus refuser*) et **Créées par Bobine** (*Annuler*) ; **Recalculer**. Les boutons d'écriture restent grisés tant que *Autoriser les écritures* n'est pas coché (Réglages › Plugins › Bobine).

Réglages › Tâches › *Plugin Tasks* :
- **Bobine : calculer (à blanc)** : rien n'est écrit dans Stash ; résumé (films par indice, scènes rangées par GEVI, films entiers retrouvés par la recherche GEVI, 30 exemples, temps) dans le journal de Stash, détail dans `propositions.json` (dossier du plugin).
- **Bobine : créer le film de l'essai** : crée le groupe du film écrit dans le réglage *Film à créer (essai)* (titre, ou clé `studio|titre` si deux studios ont le même titre), ou complète le groupe existant. Seulement si *Autoriser les écritures* est coché ; sauvegarde de la base de Stash avant la première écriture de chaque calcul ; les groupes déjà posés sur une scène sont gardés.
- **Bobine : annuler la dernière création** : supprime le dernier groupe créé par Bobine (ou retire les scènes qu'il a ajoutées à un groupe existant), seulement si personne n'y a touché depuis.

Journal des créations : `creations.json` ; refus : `refus.json` (dossier du plugin, rien dans Stash).

## Suivi
- `GET /health` : état, version, nombres (aucun nom).
- `POST /stash/affiches/revoir` avec l'en-tête `X-Stash-Plex-Jeton` : après un changement de dessin, remplace les anciennes affiches de stash-plex sans attendre Plex.
- `GET /status` avec l'en-tête `X-Stash-Plex-Jeton` : file d'attente, dernière erreur, correspondances douteuses, écritures récentes.

## Développement
```
pip install -r requirements-dev.txt
python -m pytest -q
```
Tests sans réseau : faux Stash et faux Plex dans `tests/faux.py`, données inventées.

## Licence et crédits
AGPL-3.0. Idée et premier PlexSync : [stashapp/CommunityScripts](https://github.com/stashapp/CommunityScripts/tree/main/plugins/PlexSync) (AGPL-3.0) ; agent d'origine : [Darklyter/StashPlexAgent.bundle](https://github.com/Darklyter/StashPlexAgent.bundle). Le fournisseur est écrit d'après la [documentation de Plex](https://developer.plex.tv/pms/#section/API-Info/Metadata-Providers), sans reprendre de code non licencié.
