# Changements

## 0.1.0 — 04/12/2026
- Fournisseur de métadonnées Plex (identifiant `tv.plex.agents.custom.baloodusudouest.stash`) : déclaration, correspondance par nom de fichier exact, fiche.
- Index des noms de fichiers de Stash en mémoire (démarrage, puis toutes les 30 min) ; secours par expression régulière ancrée pour un fichier récent.
- Stash injoignable : 503, jamais de réponse vide. Aucune mutation vers Stash (garde-fou et test).
- Affiche 2:3 et collections (site, studio, performers favoris, tags favoris) posées par l'API locale de Plex, une écriture à la fois, champ verrouillé.
- Index scène → élément Plex en mémoire, reconstruit au démarrage, sur « introuvable » (une fois par minute au plus) et chaque nuit.
- PlexSync 2 (plugin Stash, bibliothèque standard) : prévient stash-plex, qui regroupe les demandes et fait relire la scène par Plex.
- `/health`, `/status` (jeton), mode lecture seule, image Docker multi-étapes, utilisateur non root.
