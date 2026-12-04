"""Jaquette d'un film reconstitué à partir de ses parties (« Titre Part 1 », « Titre Part 2 »…).

Ordre (choix de Julien, 04/12/2026), et seulement sur un titre IDENTIQUE (après normalisation) :
1. le film entier, s'il est dans le dossier « movies » de Stash (sa couverture, déjà au format affiche) ;
2. TMDB (clé v3, `include_adult=true`), si une clé est donnée ;
3. sinon rien : Plex garde l'image qu'il compose lui-même pour la collection.
ThePornDB viendra en 3e source une fois son API de films lue sur sa documentation (jamais devinée).
"""

from __future__ import annotations

import logging

import httpx

from .fiche import normaliser
from .stash import Stash, StashInjoignable

journal = logging.getLogger("stash-plex.jaquettes")
TMDB_RECHERCHE = "https://api.themoviedb.org/3/search/movie"
TMDB_IMAGES = "https://image.tmdb.org/t/p/w780"


class Jaquettes:
    def __init__(self, stash: Stash, tmdb_cle: str = "", client: httpx.Client | None = None):
        self.stash = stash
        self.tmdb_cle = tmdb_cle
        self.client = client or httpx.Client(timeout=10, follow_redirects=True)
        self.trouvees: dict[str, str] = {}   # titre de base normalisé → source (« movies » ou « tmdb »)

    def _tmdb(self, base: str) -> str | None:
        if not self.tmdb_cle:
            return None
        try:
            r = self.client.get(TMDB_RECHERCHE, params={"api_key": self.tmdb_cle, "query": base,
                                                         "include_adult": "true", "page": 1})
            r.raise_for_status()
            resultats = r.json().get("results") or []
        except (httpx.HTTPError, ValueError) as e:
            journal.warning("TMDB injoignable : %s", type(e).__name__)
            return None
        cible = normaliser(base)
        for film in resultats:
            titres = {normaliser(film.get("title") or ""), normaliser(film.get("original_title") or "")}
            if cible in titres and film.get("poster_path"):
                return TMDB_IMAGES + film["poster_path"]
        return None

    def image(self, base: str) -> tuple[bytes, str] | None:
        """(octets de la jaquette, source) ou None si aucune source sûre."""
        try:
            capture = self.stash.film_entier(base)
        except StashInjoignable:
            capture = None
        if capture:
            try:
                octets, _ = self.stash.image(capture)
                self.trouvees[normaliser(base)] = "movies"
                return octets, "movies"
            except StashInjoignable:
                pass
        url = self._tmdb(base)
        if url:
            try:
                r = self.client.get(url)
                r.raise_for_status()
                self.trouvees[normaliser(base)] = "tmdb"
                return r.content, "tmdb"
            except httpx.HTTPError as e:
                journal.warning("image TMDB illisible : %s", type(e).__name__)
        return None
