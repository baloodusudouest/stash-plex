# Reprise — stash-plex

À lire en premier. La référence de l'installation réelle est le coffre « Maison » (privé), note « stash-plex ».

## Plugin Bobine (05/12/2026)
- Dossier et arbitrages : projet Claude `claude/bobine-dossier.md`, `claude/bobine-conseil.md` ; note du coffre « Bobine ».
- 0.1.0 = **étape 1, calcul à blanc** (aucune écriture dans Stash). **Jamais lancé sur le vrai Stash.**
- À faire par Julien : installer Bobine par la source de plugins, lancer la tâche, relever le résumé du journal (films par indice, mesure StashDB / ThePornDB / GEVI, temps). Premier calcul long : ~420 fiches IAFD à 1 par seconde (environ 10 min), ensuite en cache.
- Étape 2 (création d'un seul groupe : réglage « Autoriser les écritures » faux par défaut, sauvegarde `backupDatabase`, anti-doublon, journal et annulation) puis étape 3 (page, lots par studio, refus) : selon la mesure. Moins de 30 films : pas de page.
- Le module « Part N » de `bobine.py` est une copie de `app/fiche.py` : un test vérifie qu'ils donnent les mêmes résultats ; modifier les deux ensemble.
- `propositions.json` et `cache.json` vivent dans le dossier du plugin : une mise à jour du plugin par la source peut les effacer (le cache se refait).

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
