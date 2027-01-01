# Changements

## 0.15.1 — 01/01/2027
- Traductions : sans consigne, aucun message « système » n'est envoyé (TranslateGemma attend un seul message) ; fenêtre de 4 096 jetons pour les textes courts, pour qu'un modèle de 8 Go tienne dans la carte graphique du PC.

## 0.15.0 — 01/01/2027
- **Relais de traduction** pour le plugin Générique : `POST /traduire` dépose des textes, `POST /traduire/resultats` rend les traductions, `GET /traduire/etat` donne les modèles (jeton obligatoire). File sur disque, une demande à la fois ; PC éteint : elle attend, sans rien perdre. Les textes d'origine sont effacés une fois traduits ; aucun texte dans le journal.
- Variables : `STASH_PLEX_OLLAMA_URL`, `STASH_PLEX_OLLAMA_URL_SECOURS`. `/health` : `traductions_en_attente`, `ia_joignable`.

## 0.14.1 — 01/01/2027
- Vu par Julien : un tag renommé juste après l'installation de la 0.14.0 ne changeait pas dans Plex. Le premier relevé des noms se fait deux minutes après le démarrage et servait de référence, nouveau nom compris.
- Une seule fois, au premier passage (y compris après une 0.14.0), stash-plex demande à Plex ses genres et ses acteurs, et fait relire les vidéos qui portent un nom inconnu de Stash. Au-delà de 50 vidéos : la nuit. Les collections ne sont pas touchées par ce rapprochement.
- `/health` : `a_relire` (demandées à Plex, pas encore relues) et `noms_de_stash` (résultat de la dernière comparaison : des nombres, aucun nom).
- Tests : 2 de plus.

## 0.14.0 et PlexSync 2.2.0 — 01/01/2027
Fondations du plugin Générique (étape 0a ; dossier et arbitrages : projet Claude `claude/generique-dossier.md`, `-conseil.md`).
- **Noms changés dans Stash** : tag, studio ou performer renommé, fusionné, supprimé, site changé de réseau. Stash n'envoie « Scene.Update » dans aucun de ces cas, et rien du tout pour une fusion de performers. stash-plex compare les noms à son dernier relevé (signal de PlexSync, puis chaque heure) et fait relire les seules scènes touchées. Le premier relevé ne touche à rien.
- **Anciennes collections** « Site: », « Studio: », « Performer: » et tags favoris retirées des vidéos qui s'y trouvaient au moment du changement, une seule fois ; une collection faite ensuite à la main n'est pas touchée.
- **Gros lots la nuit** : au-delà de 50 scènes en 5 minutes, les suivantes attendent 01:00-07:00 (une toutes les 3 secondes). Une modification isolée part tout de suite.
- **File sur disque** (`/donnees`, à monter en volume) : rien n'est perdu quand Plex, Stash ou stash-plex redémarre ; une scène n'est oubliée qu'une fois sa fiche relue par Plex, et redemandée sinon.
- `/health` : `file_nuit`, `memoire_durable` (faux si le volume manque). `/status` : `memoire`, `noms_de_stash`. `POST /stash/reperes/verifier` (jeton).
- Variables facultatives : `STASH_PLEX_NUIT`, `STASH_PLEX_NUIT_ECART`, `STASH_PLEX_LOT_SEUIL`, `STASH_PLEX_DONNEES`.
- **PlexSync 2.2.0** : signale aussi les tags, studios et performers.
- Revue d'Ultron, corrigé avant livraison : scènes perdues si Plex était arrêté, collection faite à la main retirée à tort, fiche acceptée mais jamais relue, disque plein qui empêchait de servir une fiche, liste des acteurs relue des centaines de fois.
- Ordre : l'image 0.14.0 d'abord, PlexSync 2.2.0 ensuite.
- Tests : 29 de plus.

## 0.13.0, plugin Bobine 1.4.0 et PlexSync 2.1.0 — 20/12/2026
Demande de Julien : dans Plex, distinguer studios, sites, collections, films et regroupements de scènes (dossier et arbitrages : projet Claude `claude/bobine-collections-dossier.md`, `-conseil.md`).
- **Bobine 1.4.0** :
  - chaque groupe porte un tag « Bobine : Film » (les scènes forment un film : film entier ou fiche GEVI / IAFD) ou « Bobine : Scènes » (scènes regroupées). Il est choisi seul, modifiable sur la page : pastille Film / Scènes sur chaque proposition, bouton Film ⇄ Scènes dans « Créées par Bobine ». Il est posé à la création et, pour les groupes existants, par « Compléter les fiches des groupes » ;
  - un tag retiré par Julien n'est jamais remis (mémoire `_sortes` dans `fiches.json`) ;
  - le groupe Collection porte le tag « Bobine : Collection » (les tags Film / Scènes des films ne lui sont pas transmis). Les groupes « film seul » créés pour une collection portent Film ;
  - réglage « Clé TMDB » (jeton v4 dans l'en-tête, ou clé v3 jamais montrée dans un message) :
    - affiche et résumé de la collection (seulement s'ils sont vides), à la création et par « Compléter les fiches » ;
    - collection des films entiers que Whisparr ne connaît pas, cherchée par titre et année (toujours « à vérifier ») : 100 recherches nouvelles au plus par calcul, absence gardée 30 jours ;
  - réglages « Nom du tag Film / Scènes / Collection » ;
  - les groupes complétés par « Compléter les fiches » sont suivis par identifiant (M2 d'Ultron).
- **stash-plex 0.13.0** :
  - collections Plex tirées des groupes de Stash :
    - `Film: <groupe>` (tag Film) ;
    - `Scènes: <groupe>` (tag Scènes, ou aucun tag Bobine) ; au moins 2 scènes ;
    - `Collection: <collection>` sur le film entier de chaque groupe rangé dans un groupe Collection ;
  - ordre de l'onglet Collections : performers, tags favoris, studios, sites, **collections, films, scènes** (titres de tri `5`, `6`, `7` ; les anciens « Film: » passent de `5` à `6` au prochain démarrage) ;
  - ordre dans la collection : position des scènes dans le groupe, ou position des films dans la collection (Bobine) ;
  - pochette : l'image avant du groupe dans Stash, jamais sur une collection déjà illustrée ;
  - une collection à nos préfixes (`Film: `, `Scènes: `, `Collection: `) qui n'est plus voulue est retirée de la vidéo (anciens « Film: » des versions 0.4 à 0.8, groupe passé de Film à Scènes). Les autres collections ne sont jamais touchées ;
  - `POST /stash/groupe/{id}/actualiser` (jeton) : actualise les scènes d'un groupe et de ses sous-groupes ;
  - variables facultatives `STASH_PLEX_PREFIXE_COLLECTION`, `STASH_PLEX_PREFIXE_SCENES`, `STASH_PLEX_TAG_FILM`, `STASH_PLEX_TAG_SCENES`, `STASH_PLEX_TAG_COLLECTION`.
- **PlexSync 2.1.0** : prévient aussi stash-plex quand un groupe est créé, modifié ou supprimé (`Group.Create.Post`, `Group.Update.Post`, `Group.Destroy.Post`) ; stash-plex repose alors les collections des scènes du groupe et de ses sous-groupes (d'avant et d'après), sans relecture complète par Plex.
- Revue d'Ultron, corrigé avant livraison :
  - **retrait** :
    - seulement des collections à nos préfixes que stash-plex peut expliquer (nom d'un groupe de Stash, d'un groupe supprimé depuis le démarrage, ou ancien « Film: » tiré du titre) ; une collection faite à la main sous un autre nom n'est jamais touchée ;
    - comparaison sans casse ni espaces ;
    - noms à virgule encodés comme le fait python-plexapi ;
  - **Collection** : un film présent seulement en parties entre par sa première partie ;
  - **mémoires de Bobine** :
    - mémoire de la sorte notée seulement après une écriture réussie, et fusionnée avec ce qui a été écrit entre-temps ;
    - tag Collection retiré par Julien jamais remis ;
    - pastille Film / Scènes de la page appliquée même sur un groupe déjà tagué ;
  - **noms des tags** comparés de la même façon des deux côtés.
- **Ordre de mise à jour conseillé** :
  1. plugin Bobine 1.4.0 et PlexSync 2.1.0 ;
  2. « Recalculer », puis « Compléter les fiches des groupes » : le nombre monte d'un coup, puisque tous les groupes reçoivent leur sorte une fois ;
  3. ensuite seulement, l'image stash-plex 0.13.0 (sinon les collections naissent toutes en « Scènes: », puis basculent).
- Tests : 18 de plus.

## Plugin Bobine 1.3.1 — 20/12/2026
- Vu par Julien : une carte de collection nommée « (collection) », sans nom. Whisparr ne donne pas le titre de la collection pour certains films (3 sur 416), et Bobine prenait celui du dernier film lu. Le premier titre non vide est gardé ; sans aucun titre : « Collection TMDB <numéro> ».
- Tests : 1 de plus.

## Plugin Bobine 1.3.0 — 20/12/2026
- Demande de Julien : regrouper les films par collection (collections de TMDB connues de Whisparr).
- Deux réglages : « Adresse de Whisparr » et « Clé d'API de Whisparr ». La clé passe par l'en-tête `X-Api-Key`, n'est jamais renvoyée à la page ni écrite dans le journal.
- Au calcul : lecture de `/api/v3/movie` (films seulement). Un film est présent quand son fichier est celui d'une scène de Stash (chemin exact : sûr), ou quand un groupe de Stash porte son nom (en parties : à vérifier). `/api/v3/collection` n'est pas utilisé (incomplet sur la vraie installation).
- Au moins 2 films présents : proposition d'un groupe « Collection » (nom de la collection, « (collection) » ajouté s'il ne le dit pas déjà ; adresse TMDB de la collection, studio commun, tags des films). Ses **sous-groupes** sont les groupes des films, dans l'ordre de la suite (numéro du titre, puis année). Un film présent sans groupe reçoit le sien (film entier en position 0, adresse TMDB du film).
- Une collection déjà dans Stash est reconnue par son adresse TMDB (jamais par son nom) : « Compléter » ajoute les films nouveaux, garde les sous-groupes ajoutés à la main.
- Les groupes Collection sont exclus du calcul des films, des Incomplets et des fiches.
- Page : onglet **Collections** (cartes, films cochés et positions modifiables, Créer / Compléter, Refuser, films absents de Stash), collections incomplètes, refus et annulation (« Créées par Bobine »).
- Annulation : seulement si les sous-groupes n'ont pas changé ; les groupes « film seul » créés pour la collection sont supprimés s'ils n'ont qu'une scène.
- Revue d'Ultron : tout est vérifié avant la première écriture ; une panne en route reste notée et annulable ; une collection complétée garde l'ordre et les descriptions déjà posés (films ajoutés à la suite, annulation exacte) ; un groupe « film seul » n'est supprimé à l'annulation que s'il est intact ; un même groupe n'entre qu'une fois ; une réponse de Whisparr coupée ou illisible ne casse jamais le calcul des films ; pas de redirection avec la clé.
- Films absents d'une collection déjà dans Stash : dans l'onglet Incomplets.
- Pas encore : Film / Scènes, affiche et résumé de la collection (TMDB), recherche TMDB par titre, collections Plex (stash-plex 0.13.0).
- Tests : 17 de plus.

## Plugin Bobine 1.2.3 — 20/12/2026
- Vu par Julien : « Compléter les fiches des groupes (110) » revenait après chaque calcul (celui de la nuit ou « Recalculer »), toujours avec le même nombre.
- Cause : un groupe était compté dès qu'un champ de sa fiche était vide (réalisateur, résumé, pochette arrière…), même quand ni GEVI ni IAFD n'avaient l'information. Le bouton n'y trouvait rien, retirait le groupe de la liste, et le calcul suivant le remettait.
- Ce qui reste vide après un passage est retenu dans `fiches.json` (dossier du plugin : adresse GEVI, adresse IAFD, champs vides). Le groupe n'est plus recompté tant que rien de cela ne change ; il revient s'il gagne une source, si un tag de ses scènes est à ajouter, ou au bout de 30 jours.
- Le nombre ne baisse qu'après un premier passage du bouton sur un calcul 1.2.3 (le calcul 1.2.2 ne note pas les champs vides) : recalculer, cliquer une fois, puis recalculer.
- Tests : 2 de plus.

## Plugin Bobine 1.2.2 — 06/12/2026
- Vu par Julien : un groupe « Titre Scene 1 » + « Titre Part 2 » (sans fiche GEVI) montrait la scène 1 comme manquante (« 2 scènes sur 2, 1 manquante »).
- Groupe sans fiche GEVI : le numéro d'une scène est sa **position dans le groupe**, sinon « Part N », sinon « Scene N » (avant : seulement « Part N »).
- Tests : 1 de plus.

## Plugin Bobine 1.2.1 — 06/12/2026
- Demande de Julien : les noms des acteurs dans les résultats de « Lier… ».
- Chaque scène proposée affiche ses performers (Stash) ; ceux qui sont aussi crédités sur la page GEVI de la scène manquante sont mis en avant (vert, gras).

## Plugin Bobine 1.2.0 — 06/12/2026
- Demande de Julien : dans « Lier… », un champ pour filtrer par studio, et choisir si la recherche porte sur le nom ou sur la description.
- **Nom / Description** : deux boutons ; la recherche porte sur le titre de la scène ou sur sa description (filtre `title` ou `details` de Stash, « contient ») ; en mode description, un extrait de la description s'affiche sous chaque résultat.
- **Studio** : champ avec la liste des studios de Stash (un réseau inclut ses sites), bouton « studio du groupe » ; un studio seul suffit pour lister ses scènes.
- 30 résultats au plus, avec le nombre total quand il y en a plus.
- Test JavaScript complété (filtre envoyé à Stash).

## Plugin Bobine 1.1.1 — 06/12/2026
- Demande de Julien : « Lier… » commence la recherche avec le nom GEVI **sans** « Part N », « Scene N », « Episode N », « Pt. », « Chapter »… ni ce qui suit (ex. « Titre: Episode 1 » → « Titre ») ; le nom reste entier s'il n'est fait que de ça (« Scene 4 »).
- Test JavaScript lancé par la CI (`tests/js/texte_recherche.test.js`).

## Plugin Bobine 1.1.0 — 06/12/2026
- Demande de Julien : pouvoir lier une scène considérée comme absente à une scène qui est dans Stash mais n'a pas été reconnue.
- Onglet « Incomplets » : bouton **« Lier… »** sur chaque scène manquante → recherche dans Stash (champ prérempli avec le nom GEVI, 24 résultats avec vignette, durée, date, studio, groupes ; une scène déjà dans le groupe est grisée) → **« Lier »** après confirmation.
- Opération `lier` (choix de Julien) : la scène **entre dans le groupe** au numéro de la scène manquante (ses autres groupes gardés), l'**adresse GEVI de l'épisode** s'ajoute à ses adresses (reconnue aux calculs suivants), sa **date** est remplie si elle est vide. Sauvegarde de la base avant, journal des créations (origine « lien ») ; **Annuler** la retire du groupe (l'adresse et la date restent).
- Tests : 2 de plus.

## 0.12.0 — 06/12/2026 (ordre des collections)
- Demande de Julien : dans Plex, les performers, puis les tags favoris, puis les studios, puis les sites, puis les films.
- **Fiche d'une vidéo** : collections posées dans cet ordre (avant : site, studio, performers, tags, film).
- **Onglet Collections** : chaque collection de stash-plex reçoit un **titre de tri caché** et verrouillé (« 1 Performer: … », « 2 <tag favori> », « 3 Studio: … », « 4 Site: … », « 5 Film: … ») ; le titre affiché ne change pas. Posé une fois que Plex a créé la collection, et pour les collections déjà existantes au démarrage puis chaque nuit (reconnues par leur préfixe, ou par le nom d'un tag favori) ; une collection faite à la main n'est pas touchée.
- **Catégories** : rien à changer, tous les tags de chaque scène sont déjà envoyés comme genres, et l'onglet « Catégories » de Plex est fabriqué à partir des genres (Plex le met à jour de lui-même, souvent pendant la nuit).
- Tests : 2 de plus.

## Plugin Bobine 1.0.0 — 06/12/2026
- Demande de Julien : quand le film est connu, remplir le réalisateur, l'adresse, le résumé et les tags du groupe (tags tirés de ses scènes).
- **Fiche du groupe** (choix de Julien : seulement les champs vides) : **réalisateur** et **résumé** de la fiche GEVI du film (vu le 06/12/2026 : « Production Credits » → liens director/N ; paragraphes après « Description source: »), sinon ceux du scraper IAFD ; **adresses** GEVI et IAFD ajoutées à celles du groupe ; **tags** = tous les tags des scènes du groupe, ajoutés aux siens ; **pochettes** avant et arrière (comme en 0.9.0). Rien n'est jamais remplacé.
- Quand : à la création d'un groupe ; quand Bobine complète un groupe existant (relu juste avant) ; et bouton **« Compléter les fiches des groupes (N) »** (opération `fiches`, l'ancien nom `pochettes` reste accepté) pour tous les groupes de Stash dont la fiche peut gagner quelque chose (pochette, réalisateur, résumé, adresse GEVI, tags de scènes).
- Les scènes sont lues avec leurs tags ; les groupes avec réalisateur, résumé et tags. Fiche GEVI du film gardée 30 jours (`gevi-details1`).
- Tests : remplacent ceux de 0.9.0 (5 au total).

## Plugin Bobine 0.9.0 — 06/12/2026
- Demande de Julien : récupérer la pochette du film pour un groupe quand le film entier n'est pas dans Stash.
- À la création d'un groupe (choix de Julien : GEVI, puis IAFD) : image avant = capture du film entier s'il est dans Stash, sinon **pochette avant de la fiche GEVI** (vu le 06/12/2026 : `image='images/Covers/<n>/video<N>.jpg'`), sinon jaquette avant du scraper IAFD de Stash ; image arrière = pochette arrière GEVI (`…<N>b.jpg`), sinon celle d'IAFD. Une pochette GEVI est téléchargée par le plugin (1 par seconde, 8 Mo au plus, seulement une image).
- **Groupes existants sans pochette** (choix de Julien) : le calcul les repère (Stash marque `default=true` dans `front_image_path`) avec leur fiche GEVI (adresse du groupe ou de ses scènes) ou IAFD ; bouton **« Ajouter les pochettes manquantes (N) »** sur la page (tâche de fond `pochettes`) : revérifie chaque groupe juste avant, pose l'avant (et l'arrière s'il manque), **jamais une pochette remplacée** ; sauvegarde de la base avant.
- Nouvelle mutation `groupUpdate` (images seulement), cinquième et dernière constante `MUT_…`.
- Tests : 6 de plus.

## Plugin Bobine 0.8.2 — 06/12/2026
- Vu par Julien : une scène dont le nom est exactement celui de son épisode GEVI était rattachée à un film entier « par les acteurs » (pastille « acteurs : à vérifier ») au lieu de l'être par la scène.
- Film entier trouvé par la recherche GEVI : pour chaque scène de la fiche, les scènes du même studio qui partagent **au moins un acteur** sont d'abord confirmées par **leur nom** (page GEVI de l'épisode, lue seulement dans ce cas, cache 30 jours) et leur date ; trouvée ainsi, la scène compte comme retrouvée par la scène (indice « GEVI », **sûre** avec le film entier, sauf doublon). Deux fichiers du même nom : le second est marqué doublon possible.
- Le rapprochement par les seuls acteurs (au moins 2 noms, un seul candidat) ne sert plus qu'en dernier recours.
- Résumé : `par_nom` dans la recherche GEVI.
- Tests : 1 de plus.

## 0.11.0 — 06/12/2026 (calcul de nuit de Bobine)
- Demande de Julien : que Bobine relance sa recherche toutes les nuits. Stash ne lance pas une tâche de plugin à heure fixe : c'est stash-plex qui la déclenche (choix de Julien), puisqu'il connaît déjà l'adresse et la clé de Stash.
- Chaque jour à `STASH_PLEX_BOBINE_HEURE` (défaut **03:00**, heure du conteneur `TZ` ; vide ou « non » : coupé), stash-plex demande à Stash la tâche « Bobine : calculer (à blanc) » : propositions et groupes incomplets remis à jour, **rien n'est écrit dans Stash** ; Julien valide ensuite sur la page « Regroupements » (pas de notification, choix de Julien).
- Garde-fou du client Stash : toujours aucune mutation, sauf ce texte exact (`runPluginTask` de Bobine).
- `/status` : `bobine_nuit` (heure, prochain passage, dernier passage et son résultat).
- Tests : 15 de plus.

## Plugin Bobine 0.8.1 — 06/12/2026
- Vu par Julien : dans « Incomplets », deux scènes manquantes d'un groupe étaient pourtant dans Stash (même nom, même date, sans adresse GEVI) et Bobine ne les trouvait pas.
- Une scène manquante (fiche GEVI du groupe) est maintenant retrouvée dans Stash par **son nom** (celui de sa page GEVI) **et sa date** (écartée si les deux dates existent et diffèrent) ; pastille « dans Stash ↗ » (une par scène trouvée, ex. deux fichiers du même nom).
- Chaque scène retrouvée est **proposée en « Compléter » ce groupe** dans Propositions, à la position de son numéro GEVI, rangée au studio et au nom du groupe ; indice « GEVI (nom) », pastille « nom GEVI : à vérifier », **jamais sûre** (hors des lots). Deux fichiers du même numéro : le second est marqué doublon possible.
- Un groupe existant se complète dès **une** scène (avant : seuil de 2 scènes, une scène seule n'était pas proposée).
- Le calcul cherche les groupes incomplets avant le calcul final des propositions.
- Tests : 1 de plus.

## Plugin Bobine 0.8.0 — 06/12/2026
- Demande de Julien : un onglet pour voir les groupes incomplets, avec le détail des scènes qui manquent.
- Page : onglet **Incomplets** — pour chaque groupe de Stash auquel il manque des scènes : lien vers le groupe, « GEVI ↗ », studio, « N scènes sur M » ; pour chaque scène manquante : **photo** (chargée depuis GEVI par le navigateur, sans référent), **nom** (lien vers sa page GEVI), **position** (numéro de scène), **acteurs**, **studio**, date ; pastille « déjà dans Stash ↗ » quand la scène existe dans Stash hors du groupe ; recherche par groupe, scène ou acteur.
- Calcul (tous les groupes de Stash, choix de Julien) : fiche GEVI du groupe (adresse « video/N » du groupe, sinon celle que citent ses scènes) ; une scène de la fiche manque quand son numéro n'est ni sur une scène du groupe (numéro GEVI de la scène, sinon sa position dans le groupe, sinon « Part N ») ; la page GEVI de l'épisode n'est lue (1 par seconde, cache 30 jours) que pour une scène manquante : nom (vu sur GEVI le 06/12/2026 : le titre de la page de l'épisode), studio, date, acteurs (« (sc) » retiré). Sans fiche GEVI : trous dans les « Part N » du groupe (nom supposé « Titre Part N »).
- La relecture des fiches de films GEVI n'est finalement pas nécessaire : la date et le studio viennent de la page de l'épisode.
- Groupes lus avec leurs adresses et le nom du studio. Résumé : `groupes_incomplets`, `scenes_manquantes`.
- Tests : 5 de plus (pages GEVI inventées).

## Plugin Bobine 0.7.1 — 06/12/2026
- Question de Julien : un film déjà créé revient-il après un recalcul, par exemple quand une scène s'ajoute ? Deux trous trouvés et corrigés :
  - la page cachait **pour toujours** toute proposition dont la clé était dans `creations.json` : une scène arrivée après la création n'était donc jamais proposée. Désormais une création ne cache sa proposition que pour le calcul sur lequel elle a été faite (champ `calcul`) ; après un recalcul, le film revient en **« Compléter »** avec seulement les scènes nouvelles ;
  - un groupe réuni à la main (au studio de l'autre site) n'était pas reconnu au recalcul : l'autre studio était reproposé en « nouveau groupe » et aurait créé un second groupe. Le calcul retrouve maintenant le groupe du même titre qui contient déjà une des scènes, quel que soit son studio, et le complète.
- Rien ne change pour un film complet : il n'est pas reproposé.
- La date du calcul est maintenant précise à la microseconde.
- Tests : 2 de plus.

## Plugin Bobine 0.7.0 — 06/12/2026
- Demande de Julien : un raccourci vers la fiche GEVI du film.
- Page : bouton **GEVI ↗** à côté du titre de chaque proposition (fiche du film, nouvel onglet) et pastille **GEVI ↗** sur chaque scène qui a une adresse GEVI (sa page d'épisode).
- Calcul : `adresse_gevi` = la fiche du film citée par le plus de scènes (pages d'épisode lues, recherche du film entier, ou adresse « video/N » déjà posée sur une scène) ; chaque scène garde son adresse GEVI (`gevi`). Un recalcul est nécessaire pour voir les liens.
- Création : l'adresse GEVI du film est ajoutée aux adresses (URLs) du groupe créé.
- Tests : 3 de plus.

## Plugin Bobine 0.6.0 — 06/12/2026
- Page 0.5.0 essayée en vrai le 06/12 (création, annulation, refus, lot, sans écritures : OK). Vu par Julien : un même film coupé entre deux sites d'un même réseau (parties 1, 2, 3, 5, 6, 7 chez l'un, 4 et 8 chez l'autre) donnait deux propositions.
- **Réunion automatique** (choix de Julien) : même titre chez des studios qui ont le **même studio parent** dans Stash, et **aucun numéro de partie en double** → une seule proposition, au studio qui a le plus de scènes ; elle reste sûre ; pastilles « studios réunis » et « même réseau ». Les scènes sont lues avec le studio parent de leur studio.
- **Réunion à la main** sur la page : bouton « Réunir avec <studio> (N) » sur une carte quand un autre studio a une proposition du même titre ; la carte réunie montre toutes les scènes et le studio du groupe, « Séparer » pour revenir ; l'opération `creer` reçoit `avec` (clés réunies) ; les deux propositions disparaissent une fois créées ; les propositions réunies à la main restent hors des lots (`sauf`).
- Tests : 5 de plus.

## Plugin Bobine 0.5.0 — 05/12/2026 (étape 3 : page « Regroupements »)
- Mesure 0.4.1 en vrai : 708 films (597 sûrs), 607 films entiers sur 851 trouvés sur GEVI, 129 scènes retrouvées par les acteurs (74 films), 215 scènes au titre sans rapport rangées ; création et annulation d'un film d'essai déjà vérifiées en 0.2.0.
- **Page « Regroupements »** dans Stash (`/plugin/bobine`, bouton bobine dans la barre du haut ; `bobine.js` et `bobine.css`, React de Stash sans outil de construction) :
  - propositions rangées par studio (repliées quand il y en a beaucoup), recherche, filtre « sûres seulement » ;
  - carte par film : scènes avec vignette, durée, date, indice, groupes déjà posés ; case à cocher par scène (doublons possibles décochés), **position modifiable** ; pastilles « sûr », « nouveau groupe » / « compléter », indices, « doublon possible », « série ? », « acteurs : à vérifier » ;
  - boutons **Créer / Compléter** et **Refuser** ; **Créer les propositions sûres de ce studio** (lot dans la file des tâches de Stash, avec sa progression) ;
  - onglet **Refusées** (« Ne plus refuser ») et onglet **Créées par Bobine** (lien vers le groupe, **Annuler** une création précise) ;
  - **Recalculer** lance la tâche de calcul et suit sa progression ; l'état du réglage « Autoriser les écritures » est affiché, les boutons d'écriture sont grisés sans lui ; une seule écriture à la fois.
- Script : opérations `lire`, `creer` (clé, scènes et positions choisies, vérifiées), `creer_lot` (studio : sûres, ni refusées ni déjà créées ; continue après un échec, s'arrête après 3 erreurs de Stash de suite), `refuser` / `ne_plus_refuser` (`refus.json`, rien n'est écrit dans Stash ; gardés après un recalcul), `annuler` par numéro de création. Les garde-fous de 0.2.0 restent (réglage, sauvegarde, anti-doublon, ajout seulement, journal).
- Tests : 13 de plus (page sans réseau : choix invalides refusés sans écrire, refus, lot, annulation par numéro) ; page essayée dans un navigateur sur PC et téléphone avec des données inventées (aucune erreur, aucun débordement).

## Plugin Bobine 0.4.2 — 05/12/2026
- Mesure 0.4.0 en vrai (51 min) : 634 films, 597 sûrs ; GEVI par les épisodes : 200 épisodes sur 820 avec leur film, 43 films, 90 scènes au titre sans rapport rangées ; **recherche des films entiers : 0 trouvé sur 851, sans erreur**.
- Recherche GEVI : l'appel `shtt` part avec les en-têtes d'un appel de la page elle-même (`X-Requested-With`, `Referer`, `Accept` JSON) ; nouvelle clé de cache (les absences de 0.4.0 sont ignorées) ; le journal compte les réponses JSON, celles avec au moins un film et les autres ; la première réponse sans film reconnu est gardée dans `gevi-recherche-exemple.txt`.
- Dépôt public : vrais titres et studios retirés du CHANGELOG, de REPRISE, des commentaires et des tests (exemples inventés) ; fichiers écrits par Bobine dans son dossier ignorés par git.

## Plugin Bobine 0.4.1 — 05/12/2026
- Recherche GEVI corrigée d'après la vraie page envoyée par Julien : la page « search » ne contient pas les résultats, son tableau est rempli par un appel séparé (`shtt`, DataTables côté serveur). Bobine appelle directement `shtt` (« movie titles », « starting with »), lit la réponse JSON (lien du film en colonne 1, studio en colonne 3) ; plusieurs films du même titre : celui du studio du film entier s'il est seul, sinon aucun. Forme de la réponse vérifiée sur un vrai film.

## Plugin Bobine 0.4.0 — 05/12/2026
- Demande de Julien : pour les films entiers du dossier `movies/`, retrouver par GEVI les scènes au **titre sans rapport** avec le film (« Untel Impales Untel » dans « Titre du film »). Choix :
  - **GEVI peut créer** : chaque scène liée à une page d'épisode GEVI rejoint le film de cet épisode, à son numéro de scène ; proposition **sûre seulement avec le film entier**, sinon « pas sûre » ;
  - **recherche GEVI** du titre d'un film entier qu'aucune proposition ne contient (titre identique, précision finale entre parenthèses ignorée ; plusieurs films du même titre : aucun) ; sur la page du film, scènes retrouvées par l'adresse de leur épisode, sinon par les **noms des acteurs** (au moins 2 noms communs, même studio que le film entier, un seul candidat) ; ces dernières ne sont **jamais sûres** ;
  - acteurs lus sur la page du film, scène par scène (« Untel (sc) » = « Untel ») ; scènes lues avec leurs performers.
- Résumé : « GEVI » et « acteurs » par indice, scènes rangées par GEVI, films entiers seuls / trouvés sur GEVI / scènes retrouvées par adresse ou par acteurs, exemples.

## Plugin Bobine 0.3.1 — 05/12/2026
- GEVI : la mesure 0.3.0 lisait 802 pages d'épisode sans reconnaître aucun film (le lien est écrit entre apostrophes, `href='/video/N'`, sous « Found in this movie: »). D'après deux vraies pages envoyées par Julien (épisode et film) :
  - le numéro du film est lu sur la page de l'épisode, puis la **page du film** (une fois par film) donne son titre et le **numéro de scène** de chaque épisode (« Scene N: » suivi du lien de l'épisode) ;
  - nouvelle clé du cache (les absences gardées 7 jours par 0.3.0 sont ignorées) ;
  - une page sans film reconnu est gardée dans `gevi-exemple.html` (dossier du plugin) pour l'examiner.
- Toujours mesure seulement : films de 2 scènes ou plus, scènes avec leur numéro, scènes que les autres indices n'ont pas trouvées.

## Plugin Bobine 0.3.0 — 05/12/2026
- Essai réel de 0.2.0 sur un film éclaté entre trois studios : création et annulation fonctionnent, mais il manquait les scènes « Scene N » d'autres studios. Choix de Julien :
  - **« Scene N » / « Sc. N » peut créer**, comme « Part N » ; le numéro de volume est gardé (« Titre 5 » ≠ « Titre 23 », « Titre 2 » ≠ « Titre ») ; une scène trouvée par IAFD dont le titre porte « Scene N » prend ce numéro ;
  - **deux versions d'une même scène chez deux studios entrent toutes les deux** au même numéro ; seuls les doublons d'un même studio restent écartés ;
  - **GEVI** : le lien vers le film est lu sur la page de l'épisode (820 de 837 adresses sont des épisodes, et le scraper de groupe de Stash échoue sur elles) ; mesure seulement (films de 2 scènes ou plus, scènes que les autres indices n'ont pas trouvées, exemples). 1 page par seconde, cache 30 jours.
- Mesure du 05/12 (0.2.0, second calcul : 3 min 42 s grâce au cache) : 564 films, 4 avec studios réunis ; « Scene N » 31 films en plus (22 avec film entier).

## Plugin Bobine 0.2.0 — 05/12/2026 (étape 2 : création d'un film d'essai)
- D'après la mesure du 05/12 sur le vrai Stash (568 films en 17 min 37 s) et les choix de Julien :
  - un film entier partagé par deux studios réunit leurs scènes dans **une seule proposition** (studio du film entier, sinon celui qui a le plus de scènes) ;
  - « Episode N » est **sûr** quand le film entier du même titre existe ;
  - doublon possible aussi pour deux scènes de **même titre sans numéro** (durées à moins de 5 %) ;
  - « & » vaut « and » pour comparer les titres ;
  - **« Scene N » / « Sc. N »** mesuré seulement (films en plus, exemples) ;
  - **GEVI** mesuré par l'adresse (sortes d'adresse, adresses partagées par plusieurs scènes) et par le scraper de groupe sur 30 adresses ;
  - StashDB (aucun champ de film) et ThePornDB (lecture du schéma refusée, 403) retirés.
- Réglages **Autoriser les écritures** (décoché par défaut) et **Film à créer (essai)**.
- Tâche **créer le film de l'essai** : sauvegarde `backupDatabase` avant la première écriture de chaque calcul, revérification anti-doublon juste avant `groupCreate` (bascule en « compléter »), nom, studio, date, couverture du film entier (base64), puis scraper IAFD sur les champs vides (jamais son nom ni son studio) ; ajout des scènes avec leur position en gardant les groupes déjà posés ; doublons non ajoutés ; journal `creations.json`.
- Tâche **annuler la dernière création** : supprime un groupe créé par Bobine resté intact, ou retire seulement les scènes que Bobine a ajoutées ; sinon refus motivé.
- Toute mutation passe par `Connexion.ecrire`, qui refuse sans le réglage.

## Plugin Bobine 0.1.0 — 05/12/2026 (étape 1 : calcul à blanc)
- Nouveau plugin Stash `plugin/Bobine/`, publié par la même source que PlexSync 2 (`index.yml` contient désormais PlexSync et Bobine).
- Tâche « Bobine : calculer (à blanc) » : lit toutes les scènes et les groupes, propose les films (« Part N » + même studio, fiche IAFD par le scraper IAFD de Stash, film entier du dossier `movies/` en position 0), repère les groupes existants à compléter, les doublons possibles (même numéro, durées à moins de 5 %) et les séries possibles (« Episode »).
- Mesure seulement, sur un échantillon de 30 scènes : StashDB et ThePornDB (le type Scene de la stash-box a-t-il un champ de film ?), GEVI (le scraper renvoie-t-il un groupe ?).
- Sorties : `propositions.json` dans le dossier du plugin, résumé et 30 exemples dans le journal de Stash, critère d'abandon (moins de 30 films) signalé. Cache des sources externes 30 jours (absence 7 jours), 1 requête par seconde.
- **Aucune mutation** vers Stash (garde-fou et tests). L'image Docker de stash-plex ne change pas.

## 0.10.0 — 05/12/2026
- Pochette des collections **Site** : mosaïque de 6 scènes du site (tirées au hasard) assombrie en fond, logo du site bien visible au centre (sur une bande sombre ; pastille claire sous un logo sombre ; le nom écrit à défaut de logo).
- Pochette des collections **Studio** (réseau) : logos des sites du réseau en fond (atténués), logo du réseau bien visible au centre. Un studio sans réseau parent prend la pochette d'un site.
- Posées une fois par collection ; une pochette posée à la main est respectée ; nos anciennes pochettes (dessin plus ancien) seront remplacées. Logos PNG, WebP et SVG.

## 0.9.0 — 05/12/2026
- Regroupement des films (parties « Part N », IAFD, film entier, pochettes TMDB et ThePornDB, ordre) mis en pause : coupé par défaut, réactivé par `STASH_PLEX_FILMS=1`. Restent : collections Site, Studio (réseau), performers favoris avec leur photo, affiches, photos des acteurs.

## 0.8.0 — 05/12/2026
- Film d'une scène par IAFD : quand une scène sans « Part N » a une adresse IAFD de fiche de titre, stash-plex demande au scraper IAFD de Stash (lecture seule) le titre de cette fiche ; s'il diffère du titre de la scène, c'est son film (`Film: …`). Réponses gardées 7 jours. Mesuré sur une vraie installation : 420 scènes avec une adresse IAFD, 0,2 à 1 s par fiche.
- Le film entier du dossier `movies` (titre identique) est ajouté à la collection dès qu'une de ses scènes y entre.
- Pochettes : ThePornDB en 3e source après le film entier et TMDB (`/movies?parse=`, jeton de la stash-box ThePornDB configurée dans Stash, titre identique seulement).
- Non retenus, essais à l'appui : GEVI (le scraper ne renvoie pas le film d'un épisode), data18 et AdultEmpire (aucune adresse dans Stash, pas de recherche par titre), IAFD pour les pochettes (il n'en a pas).

## 0.7.1 — 05/12/2026
- Affiche : plus d'image de fond (`art`) dans la fiche ; vu sur une vraie installation, Plex prenait cette capture en paysage pour affiche (tronquée). Une affiche en paysage venue du fournisseur et choisie par Plex est remplacée par celle de stash-plex ; l'affiche envoyée par stash-plex passe avant celle téléchargée chez le fournisseur.

## 0.7.0 — 05/12/2026
- Collections des performers favoris : leur photo en pochette (celle de Stash, sinon celle de leur stash-box), mise au format 2:3 ; une seule fois par collection ; une pochette posée à la main est respectée.

## 0.6.0 — 05/12/2026
- Film entier et parties ensemble : un film du dossier `movies` dont les parties existent (au moins deux, tous studios) rejoint la collection `Film: Titre` ; la collection prend sa couverture.
- Ordre de la collection : tri personnalisé de Plex, film entier en tête (position 0), puis les parties dans l'ordre de leur numéro (chiffres ou romains). Reposé à chaque nouvel élément, seulement s'il a changé.

## 0.5.1 — 05/12/2026
- Logos en SVG (cas courant des studios venus de StashDB, vu sur une vraie installation) : dessinés par resvg (`resvg-py`, sans dépendance système). Dessin d'affiche version 4.
- `POST /stash/affiches/revoir` (jeton) : revoit l'affiche de toutes les scènes connues de Plex, une par seconde, sans attendre une actualisation de Plex (sa file peut rester bloquée par le scan d'une autre bibliothèque).

## 0.5.0 — 05/12/2026
- Affiche des scènes : logo du réseau (studio parent) dans la bande du haut, logo du site (studio) dans celle du bas ; un logo sombre reçoit une pastille claire ; logos lus dans Stash (image par défaut et SVG ignorés). Une couverture déjà en hauteur (film entier) remplit le cadre, sans logo.
- Dessin d'affiche version 3 : les affiches 2 (fond flou seul) envoyées par stash-plex sont remplacées ; adresse `?v=3`.

## 0.4.1 — 05/12/2026
- Affiches : stash-plex reconnaît ses propres anciennes affiches (0.1, bandes noires, ou marque de version plus ancienne dans le commentaire JPEG) et les remplace par le dessin actuel (fond flou) ; une affiche posée à la main ou par un autre agent reste intacte. Vu sur une vraie installation : les affiches à bandes noires restaient choisies après la 0.3.0.

## 0.4.0 — 04/12/2026
- Films reconstitués : une scène « Titre Part N » (ou Pt., Partie, Chapter, Episode) dont le studio a au moins deux parties de ce titre entre dans la collection `Film: Titre` (`STASH_PLEX_PREFIXE_FILM`).
- Jaquette de la collection, sur un titre identique seulement : couverture du film entier s'il est dans le dossier `movies` de Stash, sinon TMDB (`STASH_PLEX_TMDB_CLE`, `include_adult`), sinon l'image composée par Plex. Une collection déjà illustrée (à la main ou par nous) n'est pas touchée.
- Journaux : plus aucune adresse appelée n'est écrite par httpx (la clé TMDB passe dans l'adresse).

## 0.3.0 — 04/12/2026
- Affiche : capture entière sur un fond flou et assombri tiré d'elle-même (au lieu de bandes noires), environ 0,1 s par image.
- Adresse de l'affiche versionnée (`?v=2`) pour que Plex retélécharge le nouveau dessin ; l'affiche téléchargée par Plex chez le fournisseur est choisie avant celle envoyée (moins d'envois).

## 0.2.0 — 04/12/2026
- Photos des performers : adresse publique demandée aux stash-box configurées dans Stash (StashDB d'abord, puis ThePornDB), une requête par stash-box et par fiche, cache 7 jours (1 jour pour une absence). Le transcodeur photo de Plex refuse les adresses privées : une photo locale de Stash ne s'afficherait pas. Clés lues dans Stash, jamais écrites dans un journal ni dans `/status`. `STASH_PLEX_PHOTOS_ACTEURS=0` coupe tout appel aux stash-box.

## 0.1.1 — 04/12/2026
- Affiche : stash-plex vérifie qu'une affiche est **choisie** dans Plex (vu sur une vraie installation : Plex gardait l'affiche du fournisseur et celle envoyée sans en choisir aucune, d'où une image cassée). Une affiche choisie à la main est respectée ; l'envoi de la capture n'a lieu que si Plex n'a aucune affiche. Nouvelle vérification 2 min après chaque fiche servie.
- Collections : jusqu'à 6 essais (30 s à 8 min) le temps que Plex crée l'élément ; au-delà, ligne « douteuse » dans `/status`.

## 0.1.0 — 04/12/2026
- Fournisseur de métadonnées Plex (identifiant `tv.plex.agents.custom.baloodusudouest.stash`) : déclaration, correspondance par nom de fichier exact, fiche.
- Index des noms de fichiers de Stash en mémoire (démarrage, puis toutes les 30 min) ; secours par expression régulière ancrée pour un fichier récent.
- Stash injoignable : 503, jamais de réponse vide. Aucune mutation vers Stash (garde-fou et test).
- Affiche 2:3 et collections (site, studio, performers favoris, tags favoris) posées par l'API locale de Plex, une écriture à la fois, champ verrouillé.
- Index scène → élément Plex en mémoire, reconstruit au démarrage, sur « introuvable » (une fois par minute au plus) et chaque nuit.
- PlexSync 2 (plugin Stash, bibliothèque standard) : prévient stash-plex, qui regroupe les demandes et fait relire la scène par Plex.
- `/health`, `/status` (jeton), mode lecture seule, image Docker multi-étapes, utilisateur non root.
