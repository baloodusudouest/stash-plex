# Reprise — stash-plex

À lire en premier. La référence de l'installation réelle est le coffre « Maison » (privé), note « stash-plex ».

## 0.14.0 (01/01/2027) : fondations de Générique
- `app/memoire.py` (SQLite) : file sur disque, relevé des noms, collections à retirer par scène. `app/reperes.py` : comparaison des noms. `app/travaux.py` : `actualiser` (lot ou isolé), `traiter_nuit`, `fiche_servie` (seul endroit où une scène quitte le disque), relances.
- **Jamais essayé en vrai** : renommage réel d'un tag et d'un studio vu dans Plex (les anciens genres sont-ils remplacés ?), filtres `genre` et `actor` de l'API Plex, disparition d'une collection vidée, droits du volume `/donnees`, durée du relevé complet (limite 30 s), fenêtre de nuit.
- 0.15.0 : `app/traducteur.py`, relais vers Ollama pour `baloodusudouest/generique`. Essayé en vrai le 01/01/2027 : 80 traductions rendues. 0.15.1 : un seul message sans consigne, fenêtre courte ; jamais essayé en vrai.
- 0.14.1 : rapprochement unique Plex → Stash (`_perimees_dans_plex`), pour les noms changés avant le premier relevé. Une collection « Site: » / « Studio: » d'un nom changé avant ce relevé n'est pas retirée.
- Limites : une pochette posée à la main sur une collection renommée n'est pas reprise par la nouvelle ; un favori retiré garde sa collection (comme avant).
- Le plugin Générique aura son propre dépôt (`baloodusudouest/generique`, choix de Julien). Suite : étape 0b (calcul à blanc, traductions d'essai, lexique).

## Plugin Bobine (05/12/2026)
- Dossier et arbitrages : projet Claude `claude/bobine-dossier.md`, `claude/bobine-conseil.md` ; note du coffre « stash-plex » (section Bobine) et décision « 2026-12-05 — Bobine – groupes de films dans Stash ».
- 0.1.0 (calcul à blanc) **lancé sur le vrai Stash le 05/12** : 10 158 scènes, 568 films (Part N 561, IAFD 7, film entier 21), 17 min 37 s ; StashDB sans champ de film, ThePornDB 403, GEVI 0/28 par le scraper de scène.
- 0.2.0 = **étape 2** : tâches « créer le film de l'essai » et « annuler » ; **essayées en vrai le 05/12** sur un film éclaté entre trois studios (sauvegarde, ordre, couverture, ancien groupe gardé, annulation : OK) ; il manquait les scènes « Scene N ».
- 0.3.0 : « Scene N » peut créer (volume gardé), versions de deux studios gardées toutes les deux, GEVI lu sur la page d'épisode (mesure seulement). **Jamais lancée sur le vrai Stash** ; premier calcul long (~820 pages GEVI à 1 par seconde, environ 15 à 20 min). Mesure 0.3.0 en vrai : 594 films, « Scene N » 36 justes ; GEVI 0/802 (lien entre apostrophes non reconnu).
- 0.3.1 : GEVI lu sur la page d'épisode (« Found in this movie: ») puis sur la page du film (titre, numéro de scène) ; motifs vérifiés sur deux vraies pages (un épisode et son film) recopiées par Julien le 05/12. **Jamais lancée sur le vrai Stash** ; premier calcul long (~820 pages d'épisode + une page par film).
- 0.4.0 : GEVI crée (sûr seulement avec le film entier) ; recherche GEVI des films entiers seuls, scènes retrouvées par adresse ou par acteurs (jamais sûres). **Jamais lancée.** Recherche GEVI : 0.4.1 appelle `shtt` (tableau DataTables de la page de recherche, réponse JSON vue le 05/12 sur un vrai film) ; une réponse non reconnue est gardée dans `gevi-exemple.html`.
- 0.4.1 mesurée en vrai : 708 films (597 sûrs), 607/851 films entiers trouvés sur GEVI.
- 0.5.0 = **étape 3** : page « Regroupements » (`/plugin/bobine`, `bobine.js`, `bobine.css`), opérations `lire`, `creer` (scènes et positions choisies), `creer_lot`, `refuser`, `ne_plus_refuser`, `annuler` (numéro) ; refus dans `refus.json`. **Essayée en vrai le 06/12** (page, création avec choix, annulation, refus, lot d'un studio, état sans écritures : OK).
- Reste à relever : nombre d'appels reçus par stash-plex pendant un lot (hook PlexSync).
- Bobine 1.0.0 : fiche des groupes (réalisateur, résumé GEVI sinon IAFD, adresses, tags des scènes, pochettes ; champs vides seulement) à la création, en complétant, et par le bouton « Compléter les fiches des groupes ». Jamais lancée en vrai.
- Bobine 0.9.0 : pochettes GEVI puis IAFD à la création ; bouton « Ajouter les pochettes manquantes » (groupes existants, jamais remplacées). Jamais lancée en vrai (téléchargement des images GEVI non vérifié).
- Bobine 0.8.2 : film entier GEVI, scène confirmée par son nom (page d'épisode) avant le rapprochement par acteurs. Jamais lancée en vrai.
- Bobine 1.4.0, stash-plex 0.13.0, PlexSync 2.1.0 (20/12/2026) : Film / Scènes (tags des groupes), tag Collection, TMDB (affiche, résumé, recherche par titre), collections Plex Studio / Site / Collection / Film / Scènes, PlexSync sur les groupes. Jamais essayé en vrai : hooks `Group.*.Post` sur la version de Stash de Julien, retrait des anciennes collections « Film: » verrouillées dans Plex, TMDB depuis le conteneur Stash, volume d'actualisations Plex quand « Compléter les fiches » pose les tags sur tous les groupes existants.
- Bobine 1.3.1 : nom de collection vide corrigé. Collections vues en vrai le 20/12/2026 : créées et validées par Julien.
- Bobine 1.3.0 : collections de films par Whisparr (`/api/v3/movie`, chemin exact du fichier), groupe Collection avec sous-groupes, onglet Collections. Dossier : projet Claude `claude/bobine-collections-dossier.md` et `-conseil.md`. Jamais lancée en vrai (accès de Stash à Whisparr, sous-groupes sur la vraie version de Stash). Mesure locale sur la vraie réponse de Whisparr : 51 collections proposables. Reste : Film / Scènes (tags), affiche et résumé TMDB, recherche TMDB par titre, collections Plex (stash-plex 0.13.0, déclencheur PlexSync sur les groupes).
- Bobine 1.2.3 : « Compléter les fiches des groupes » ne recompte plus à chaque calcul les groupes dont les champs vides n'ont aucune source (mémoire `fiches.json`, 30 jours). Jamais lancée en vrai.
- Bobine 1.2.2 : trous de numéros d'un groupe sans GEVI lus par position, Part N ou Scene N. Jamais lancée en vrai.
- Bobine 1.2.1 : acteurs dans les résultats de « Lier… » (communs avec GEVI en vert). Jamais lancée en vrai.
- Bobine 1.2.0 : « Lier… » avec filtre studio (sites compris) et recherche dans le nom ou la description. Jamais lancée en vrai.
- Bobine 1.1.1 : recherche « Lier… » sans Part / Scene / Episode N. Jamais lancée en vrai.
- Bobine 1.1.0 : « Lier… » dans « Incomplets » (scène manquante ↔ scène de Stash non reconnue : groupe, adresse GEVI, date si vide). Jamais lancée en vrai.
- stash-plex 0.12.0 : ordre des collections (performers, tags favoris, studios, sites, films) sur la fiche et dans l'onglet Collections (titre de tri caché, aussi pour les collections existantes). Jamais essayé sur la vraie installation.
- stash-plex 0.11.0 : calcul de nuit de Bobine (`STASH_PLEX_BOBINE_HEURE`, défaut 03:00) lancé par stash-plex dans Stash ; état dans `/status` (`bobine_nuit`). Jamais essayé sur la vraie installation (premier passage : la nuit qui suit le redémarrage du conteneur).
- 0.8.1 : scène manquante retrouvée par nom + date et proposée en « Compléter » (jamais sûre) ; un groupe existant se complète dès une scène. Jamais lancée en vrai.
- 0.8.0 : onglet « Incomplets » (scènes manquantes des groupes : fiche GEVI + page de chaque épisode manquant, sinon trous dans les Part N). Jamais lancée en vrai : lecture de la page d'épisode vérifiée sur un exemple seulement ; photos chargées directement depuis GEVI (refus possible si GEVI bloque les images appelées d'ailleurs).
- 0.7.1 : après un recalcul, un film créé revient en « Compléter » si une scène s'ajoute ; groupe réuni à la main retrouvé par ses scènes (pas de second groupe). Jamais lancée en vrai.
- 0.7.0 : liens GEVI ↗ (film sur la carte, épisode sur chaque scène), adresse GEVI ajoutée aux URLs du groupe créé ; jamais lancée en vrai (recalcul nécessaire).
- 0.6.0 : réunion automatique des studios du même réseau (studio parent, numéros sans chevauchement) et réunion à la main sur la page (« Réunir avec… »). **Jamais lancée sur le vrai Stash** ; si les deux sites n'ont pas de studio parent dans Stash, seule la réunion à la main s'applique.
- Pas encore fait : collections Plex depuis les groupes (en pause, choix de Julien).
- Le module « Part N » de `bobine.py` est une copie de `app/fiche.py` : un test vérifie qu'ils donnent les mêmes résultats ; modifier les deux ensemble.
- `propositions.json`, `cache.json`, `creations.json`, `refus.json` et `fiches.json` vivent dans le dossier du plugin : une mise à jour par la source pourrait les effacer (jamais vérifié) ; sans `creations.json`, l'annulation n'est plus possible (la sauvegarde de Stash reste).

## Essais sur la vraie installation (04/12/2026, soir, 0.1.0)
- Fournisseur enregistré, bibliothèque d'essai « Stash 2 » (scanner Plex Movie, agent Stash) : fiches servies (titre, studio, genres, rôles), collections posées.
- Affiches : la moitié des éléments sans affiche choisie → corrigé en 0.1.1.
- Photos des acteurs : le transcodeur photo de Plex refuse toute adresse privée (réseau local, Tailscale) et accepte Internet et ses propres adresses relatives. Une adresse locale dans `Role.thumb` ne s'affichera jamais.
- Une actualisation passe par l'agent de la bibliothèque, pas par celui de la correspondance.

## État au 04/12/2026 (0.1.0)
- Code et tests (67, sans réseau) faits ; dossier et arbitrages dans le projet Claude (`claude/stash-plex-dossier.md`, `claude/stash-plex-conseil.md`).
- **Jamais essayé sur un vrai Plex ni un vrai Stash.**

## Inconnues à lever sur la vraie installation (dans cet ordre)
1. Plex accepte le fournisseur et l'agent (Réglages › Agents de métadonnées).
2. `GET /library/sections/<n>/all?includeGuids=1` renvoie bien le GUID `tv.plex.agents.custom.baloodusudouest.stash://movie/stash-<id>` (sinon l'index reste vide : `/health` montre `scenes_indexees: 0`).
3. Une collection posée par l'API survit à « Actualiser les métadonnées » de l'élément.
4. Le nom de fichier envoyé par Plex dans `filename` (chemin complet ou nom seul : les deux sont gérés).
5. L'affiche envoyée par `POST /library/metadata/<clé>/posters` s'affiche.
6. Une bibliothèque créée avec l'ancien scanner « Plex Video Files Scanner » accepte un agent personnalisé (sinon : passer au scanner « Plex Movie » dans Avancé, ou recréer la bibliothèque).

## Mesures sur une vraie installation (04/12/2026, Stash 0.32, ~10 000 scènes, Plex 1.43.6)
- Filtre `path` en `INCLUDES` : découpe en mots, 50 candidats et aucun exact → inutilisable. D'où l'index des noms.
- `MATCHES_REGEX` ancré : 2 à 10 s par recherche (secours seulement).
- 1000 scènes avec leurs fichiers : ≈ 7 s ; index complet ≈ 70 s au démarrage puis toutes les 30 min.

## Pièges connus
- Plex n'accepte un fournisseur personnalisé que pour les types film, série, saison, épisode : pas de bibliothèque Musique.
- La documentation des fournisseurs ne prévoit pas de champ Collection : d'où l'API locale.
- Les images `thumb`/`art` doivent être publiques selon la documentation : celles de stash-plex (réseau local) peuvent ne pas s'afficher, l'affiche envoyée directement prend le relais.

## Reste à faire
- Regroupement des films en pause depuis 0.9.0 (choix de Julien du 05/12/2026) : code et tests gardés, `STASH_PLEX_FILMS=1` pour le reprendre.
- 0.4.0 (films reconstitués, jaquettes) : jamais essayé sur la vraie installation ; requêtes vers Stash vérifiées en lecture seule (moins de 0,4 s).
- 0.8.0 (IAFD, ThePornDB) : jamais essayé sur la vraie installation ; la forme de la réponse de ThePornDB vient d'un client public (achenglike/theporndb-mcp), pas de sa documentation (page non lisible sans navigateur).
- Retirer une collection quand un favori disparaît (aujourd'hui : jamais retirée).
- 0.2.0 (photos des performers par les stash-box) : jamais essayé sur la vraie installation.
