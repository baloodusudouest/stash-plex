"""Jaquette d'un film reconstitué à partir de ses parties (« Titre Part 1 », « Titre Part 2 »…).

Ordre (choix de Julien, 04/12/2026), et seulement sur un titre IDENTIQUE (après normalisation) :
1. le film entier, s'il est dans le dossier « movies » de Stash (sa couverture, déjà au format affiche) ;
2. TMDB (clé v3, `include_adult=true`), si une clé est donnée ;
3. ThePornDB (`GET /movies?parse=<titre>`, jeton `Bearer` : celui de la stash-box ThePornDB de Stash ; forme de la
   réponse lue dans un client public : `data[].title`, `posters.large`, `image`) ;
4. sinon rien : Plex garde l'image qu'il compose lui-même pour la collection.
IAFD n'a pas de pochettes ; GEVI, data18 et AdultEmpire n'offrent pas de recherche par titre (scrapers à adresse).
"""

from __future__ import annotations

import logging

import httpx

from .fiche import normaliser
from .stash import Stash, StashInjoignable

journal = logging.getLogger("stash-plex.jaquettes")
TMDB_RECHERCHE = "https://api.themoviedb.org/3/search/movie"
TMDB_IMAGES = "https://image.tmdb.org/t/p/w780"
TPDB_FILMS = "https://api.theporndb.net/movies"


class Jaquettes:
    def __init__(self, stash: Stash, tmdb_cle: str = "", client: httpx.Client | None = None, tpdb_cle=None):
        self.stash = stash
        self.tmdb_cle = tmdb_cle
        self.tpdb_cle = tpdb_cle or (lambda: "")       # fonction : la clé est lue dans Stash au moment voulu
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

    def _tpdb(self, base: str) -> str | None:
        cle = self.tpdb_cle()
        if not cle:
            return None
        try:
            r = self.client.get(TPDB_FILMS, params={"parse": base},
                                headers={"Authorization": f"Bearer {cle}", "Accept": "application/json"})
            r.raise_for_status()
            resultats = r.json().get("data") or []
        except (httpx.HTTPError, ValueError, AttributeError) as e:
            journal.warning("ThePornDB injoignable : %s", type(e).__name__)
            return None
        cible = normaliser(base)
        for film in resultats if isinstance(resultats, list) else []:
            if normaliser(film.get("title") or "") != cible:
                continue
            affiches = film.get("posters") or {}
            url = (affiches.get("large") or affiches.get("medium") or film.get("image")) if isinstance(affiches, dict) \
                else film.get("image")
            if url and str(url).startswith("https://"):
                return str(url)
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
        for source, chercher in (("tmdb", self._tmdb), ("tpdb", self._tpdb)):
            url = chercher(base)
            if not url:
                continue
            try:
                r = self.client.get(url)
                r.raise_for_status()
                self.trouvees[normaliser(base)] = source
                return r.content, source
            except httpx.HTTPError as e:
                journal.warning("image %s illisible : %s", source, type(e).__name__)
        return None
