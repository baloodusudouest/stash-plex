"""Client Stash en LECTURE SEULE : uniquement des requêtes GraphQL « query », jamais « mutation »."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import httpx


class StashInjoignable(Exception):
    """Stash ne répond pas ou répond une erreur : Plex doit recevoir une erreur, pas une fiche vide."""


CHAMPS_SCENE = """
  id code title date rating100 details director created_at organized
  paths { screenshot }
  tags { id name }
  studio { id name parent_studio { id name } }
  performers { id name }
  files { path basename }
"""

REQ_PAR_CHEMIN = (
    "query ScenesParChemin($f: SceneFilterType) {"
    " findScenes(scene_filter: $f, filter: {per_page: 50}) { scenes {" + CHAMPS_SCENE + "} } }"
)
REQ_PAR_ID = "query SceneParId($id: ID) { findScene(id: $id) {" + CHAMPS_SCENE + "} }"
REQ_PERFORMERS_FAVORIS = (
    "query PerformersFavoris { findPerformers(performer_filter: {filter_favorites: true},"
    " filter: {per_page: -1}) { performers { id } } }"
)
REQ_TAGS_FAVORIS = (
    "query TagsFavoris { findTags(tag_filter: {favorite: true}, filter: {per_page: -1}) { tags { id } } }"
)


@dataclass
class _Cache:
    duree: int
    valeurs: dict = field(default_factory=dict)

    def lire(self, cle):
        v = self.valeurs.get(cle)
        if v and time.monotonic() - v[0] < self.duree:
            return v[1]
        return None

    def ecrire(self, cle, valeur):
        self.valeurs[cle] = (time.monotonic(), valeur)


class Stash:
    def __init__(self, url: str, cle: str = "", client: httpx.Client | None = None, cache_secondes: int = 300):
        self.url = url.rstrip("/")
        self.cle = cle
        self.client = client or httpx.Client(timeout=10)
        self.cache = _Cache(cache_secondes)

    def _entetes(self) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.cle:
            h["ApiKey"] = self.cle
        return h

    def requete(self, texte: str, variables: dict | None = None) -> dict:
        # Garde-fou : ce client ne doit jamais modifier Stash.
        if texte.lstrip().lower().startswith("mutation"):
            raise ValueError("stash-plex ne modifie jamais Stash")
        try:
            r = self.client.post(f"{self.url}/graphql", json={"query": texte, "variables": variables or {}},
                                 headers=self._entetes())
            r.raise_for_status()
            donnees = r.json()
        except (httpx.HTTPError, ValueError) as e:
            raise StashInjoignable(str(e)) from e
        if donnees.get("errors"):
            raise StashInjoignable(str(donnees["errors"])[:300])
        return donnees.get("data") or {}

    def scenes_par_nom(self, nom_fichier: str) -> list[dict]:
        """Scènes dont un fichier porte EXACTEMENT ce nom (sans dossier)."""
        f = {"path": {"value": nom_fichier, "modifier": "INCLUDES"}}
        scenes = self.requete(REQ_PAR_CHEMIN, {"f": f}).get("findScenes", {}).get("scenes") or []
        return [s for s in scenes if any((fi.get("basename") or "") == nom_fichier for fi in s.get("files") or [])]

    def scene(self, scene_id: str) -> dict | None:
        cle = f"scene:{scene_id}"
        en_cache = self.cache.lire(cle)
        if en_cache is not None:
            return en_cache
        s = self.requete(REQ_PAR_ID, {"id": scene_id}).get("findScene")
        if s:
            self.cache.ecrire(cle, s)
        return s

    def oublier(self, scene_id: str) -> None:
        self.cache.valeurs.pop(f"scene:{scene_id}", None)

    def favoris(self) -> tuple[set[str], set[str]]:
        """(identifiants des performers favoris, identifiants des tags favoris)."""
        en_cache = self.cache.lire("favoris")
        if en_cache is not None:
            return en_cache
        p = self.requete(REQ_PERFORMERS_FAVORIS).get("findPerformers", {}).get("performers") or []
        t = self.requete(REQ_TAGS_FAVORIS).get("findTags", {}).get("tags") or []
        resultat = ({x["id"] for x in p}, {x["id"] for x in t})
        self.cache.ecrire("favoris", resultat)
        return resultat

    def image(self, url: str) -> tuple[bytes, str]:
        """Télécharge une image de Stash (capture d'une scène)."""
        try:
            r = self.client.get(url, headers=self._entetes())
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise StashInjoignable(str(e)) from e
        return r.content, r.headers.get("content-type", "image/jpeg")
