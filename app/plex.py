"""Client de l'API locale de Plex : index scène → élément, affiche, collections, actualisation."""

from __future__ import annotations

import logging
import threading
import time

import httpx
from urllib.parse import quote

from .config import IDENTIFIANT
from .fiche import scene_de_cle

journal = logging.getLogger("stash-plex.plex")
TAILLE_PAGE = 500


class Plex:
    def __init__(self, url: str, jeton: str, lecture_seule: bool = False, client: httpx.Client | None = None):
        self.url = url.rstrip("/")
        self.jeton = jeton
        self.lecture_seule = lecture_seule
        self.client = client or httpx.Client(timeout=30)
        self.index: dict[str, tuple[str, str]] = {}   # scène Stash → (clé Plex, section)
        self.index_construit_a: float = 0.0
        self.ecritures: list[str] = []                # journal des écritures (100 dernières)
        self._verrou = threading.Lock()

    # -- bas niveau -----------------------------------------------------------------
    def _entetes(self, extra: dict | None = None) -> dict[str, str]:
        h = {"X-Plex-Token": self.jeton, "Accept": "application/json"}
        h.update(extra or {})
        return h

    def _get(self, chemin: str, params: dict | None = None, entetes: dict | None = None) -> dict:
        r = self.client.get(f"{self.url}{chemin}", params=params, headers=self._entetes(entetes))
        r.raise_for_status()
        return r.json().get("MediaContainer") or {}

    def _noter(self, texte: str) -> None:
        self.ecritures.append(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {texte}")
        del self.ecritures[:-100]
        journal.info(texte)

    # -- index ------------------------------------------------------------------------
    def construire_index(self) -> int:
        nouvel: dict[str, tuple[str, str]] = {}
        sections = self._get("/library/sections").get("Directory") or []
        for s in sections:
            if s.get("type") != "movie":
                continue
            debut = 0
            while True:
                mc = self._get(f"/library/sections/{s['key']}/all", {"type": 1, "includeGuids": 1},
                               {"X-Plex-Container-Start": str(debut), "X-Plex-Container-Size": str(TAILLE_PAGE)})
                elements = mc.get("Metadata") or []
                for e in elements:
                    guids = [e.get("guid") or ""] + [g.get("id", "") for g in e.get("Guid") or []]
                    for g in guids:
                        if g.startswith(IDENTIFIANT + "://"):
                            sid = scene_de_cle(g.rsplit("/", 1)[-1])
                            if sid:
                                nouvel[sid] = (str(e["ratingKey"]), str(s["key"]))
                if len(elements) < TAILLE_PAGE:
                    break
                debut += TAILLE_PAGE
        with self._verrou:
            self.index = nouvel
            self.index_construit_a = time.time()
        journal.info("index Plex : %d scènes", len(nouvel))
        return len(nouvel)

    def element(self, scene_id: str, reconstruire: bool = True, force: bool = False) -> tuple[str, str] | None:
        """Élément Plex d'une scène. L'index n'est reconstruit qu'une fois par minute au plus
        (sinon une bibliothèque entière qui se réapparie relirait tout Plex à chaque élément)."""
        e = self.index.get(scene_id)
        if e is None and reconstruire and (force or time.time() - self.index_construit_a > 60):
            self.construire_index()
            e = self.index.get(scene_id)
        return e

    # -- écritures ----------------------------------------------------------------------
    def actualiser(self, scene_id: str) -> bool:
        """Demande à Plex de relire la fiche ; un seul nouvel essai après reconstruction de l'index."""
        for essai in range(2):
            e = self.element(scene_id, reconstruire=True, force=essai > 0)
            if e is None:
                return False
            if self.lecture_seule:
                self._noter(f"[lecture seule] actualisation de la scène {scene_id} non envoyée")
                return True
            r = self.client.put(f"{self.url}/library/metadata/{e[0]}/refresh", headers=self._entetes())
            if r.status_code == 404 and essai == 0:
                self.index.pop(scene_id, None)
                continue
            r.raise_for_status()
            self._noter(f"actualisation de la scène {scene_id} (élément {e[0]})")
            return True
        return False

    def poser_collections(self, scene_id: str, noms: list[str]) -> bool:
        """Ajoute les collections (sans retirer celles posées à la main) et verrouille le champ."""
        if not noms:
            return True
        e = self.element(scene_id, reconstruire=False)
        if e is None:
            return False
        if self.lecture_seule:
            self._noter(f"[lecture seule] {len(noms)} collection(s) non posée(s) sur la scène {scene_id}")
            return True
        params: dict[str, str | int] = {"type": 1, "id": e[0], "collection.locked": 1}
        for i, nom in enumerate(noms):
            params[f"collection[{i}].tag.tag"] = nom
        r = self.client.put(f"{self.url}/library/sections/{e[1]}/all", params=params, headers=self._entetes())
        r.raise_for_status()
        self._noter(f"{len(noms)} collection(s) posée(s) sur la scène {scene_id}")
        return True

    def collections_element(self, scene_id: str, strict: bool = False) -> list[str]:
        """Collections actuellement posées sur l'élément de la scène (vide si Plex ne répond pas ; `strict` : erreur)."""
        e = self.element(scene_id, reconstruire=False)
        if e is None:
            return []
        try:
            meta = (self._get(f"/library/metadata/{e[0]}").get("Metadata") or [{}])[0]
        except Exception:
            if strict:
                raise
            return []
        return [str(c.get("tag")) for c in meta.get("Collection") or [] if c.get("tag")]

    def retirer_collections(self, scene_id: str, noms: list[str]) -> bool:
        """Retire de l'élément des collections que stash-plex avait posées et qui ne sont plus voulues (une par
        requête : un nom peut contenir une virgule)."""
        e = self.element(scene_id, reconstruire=False)
        if e is None or not noms:
            return False
        for nom in noms:
            if self.lecture_seule:
                self._noter(f"[lecture seule] collection « {nom} » non retirée de la scène {scene_id}")
                continue
            # Plex coupe la valeur aux virgules puis la décode : le nom est encodé une fois de plus (comme
            # python-plexapi), sinon « Scènes: A, B » ne serait jamais retiré (I2 d'Ultron).
            self.client.put(f"{self.url}/library/sections/{e[1]}/all",
                            params={"type": 1, "id": e[0], "collection[].tag.tag-": quote(nom, safe=""),
                                    "collection.locked": 1},
                            headers=self._entetes()).raise_for_status()
            self._noter(f"collection « {nom} » retirée de la scène {scene_id}")
        return True

    def affiches(self, scene_id: str) -> list[dict] | None:
        """Affiches connues de Plex pour l'élément (ratingKey = adresse interne, selected = choisie)."""
        e = self.element(scene_id, reconstruire=False)
        if e is None:
            return None
        return self._get(f"/library/metadata/{e[0]}/posters").get("Metadata") or []

    def lire(self, chemin: str) -> bytes:
        """Octets d'une image servie par Plex (clé « key » d'une affiche)."""
        r = self.client.get(f"{self.url}{chemin}", headers=self._entetes())
        r.raise_for_status()
        return r.content

    def choisir_affiche(self, scene_id: str, adresse: str) -> bool:
        """Marque une affiche comme choisie (Plex laisse parfois l'élément sans affiche choisie : image cassée)."""
        e = self.element(scene_id, reconstruire=False)
        if e is None:
            return False
        if self.lecture_seule:
            self._noter(f"[lecture seule] affiche de la scène {scene_id} non choisie")
            return True
        r = self.client.put(f"{self.url}/library/metadata/{e[0]}/poster", params={"url": adresse},
                            headers=self._entetes())
        r.raise_for_status()
        self._noter(f"affiche choisie pour la scène {scene_id}")
        return True

    # -- collections ----------------------------------------------------------------------
    def collection(self, section: str, titre: str) -> dict | None:
        """La collection de ce titre dans la section (comparaison exacte), ou None si Plex ne l'a pas encore créée."""
        mc = self._get(f"/library/sections/{section}/collections", {"title": titre})
        return next((c for c in mc.get("Metadata") or [] if c.get("title") == titre), None)

    def collections_section(self, section: str) -> list[dict]:
        """Toutes les collections d'une section (titre, titre de tri, clé)."""
        return self._get(f"/library/sections/{section}/collections").get("Metadata") or []

    def _sections(self) -> list[str]:
        return sorted({section for _, section in list(self.index.values())})

    def _scenes_des_elements(self, cles: set[str]) -> set[str]:
        return {sid for sid, (cle, _) in list(self.index.items()) if cle in cles}

    def scenes_de_collection(self, titre: str) -> set[str]:
        """Scènes de Stash dont l'élément est encore dans la collection de ce titre."""
        cles: set[str] = set()
        for section in self._sections():
            c = self.collection(section, titre)
            if c:
                cles |= {str(e["ratingKey"]) for e in self.enfants(str(c["ratingKey"]))}
        return self._scenes_des_elements(cles)

    def noms_connus(self, filtre: str) -> set[str]:
        """Tous les genres (« genre ») ou acteurs (« actor ») présents dans les bibliothèques de stash-plex."""
        return {str(v.get("title") or "") for section in self._sections()
                for v in self._get(f"/library/sections/{section}/{filtre}", {"type": 1}).get("Directory") or []} - {""}

    def scenes_par_noms(self, filtre: str, noms: set[str]) -> set[str]:
        """Scènes dont l'élément porte encore un de ces genres (« genre ») ou acteurs (« actor ») dans Plex. La liste
        complète n'est lue qu'une fois par section."""
        cles, voulus = set(), {n.casefold() for n in noms}
        for section in self._sections():
            valeurs = self._get(f"/library/sections/{section}/{filtre}", {"type": 1}).get("Directory") or []
            for v in valeurs:
                if str(v.get("title") or "").casefold() in voulus and str(v.get("key") or "").isdigit():
                    mc = self._get(f"/library/sections/{section}/all", {"type": 1, filtre: str(v["key"])})
                    cles |= {str(e["ratingKey"]) for e in mc.get("Metadata") or []}
        return self._scenes_des_elements(cles)

    def trier_collection(self, section: str, cle: str, titre_tri: str, titre: str) -> bool:
        """Pose le titre de tri (caché) d'une collection et le verrouille."""
        if self.lecture_seule:
            self._noter(f"[lecture seule] titre de tri de « {titre} » non posé")
            return True
        self.client.put(f"{self.url}/library/sections/{section}/all",
                        params={"type": 18, "id": cle, "titleSort.value": titre_tri, "titleSort.locked": 1},
                        headers=self._entetes()).raise_for_status()
        self._noter(f"titre de tri « {titre_tri} » posé sur la collection « {titre} »")
        return True

    def enfants(self, cle: str) -> list[dict]:
        """Éléments de la collection dans son ordre actuel."""
        return self._get(f"/library/collections/{cle}/children").get("Metadata") or []

    def ordonner_collection(self, cle: str, ordre: list[str], titre: str) -> bool:
        """Tri « personnalisé » puis place chaque élément après le précédent (le premier en tête)."""
        if self.lecture_seule:
            self._noter(f"[lecture seule] ordre de la collection « {titre} » non posé")
            return True
        self.client.put(f"{self.url}/library/metadata/{cle}/prefs", params={"collectionSort": 2},
                        headers=self._entetes()).raise_for_status()
        precedent = None
        for element in ordre:
            params = {"after": precedent} if precedent else {}
            self.client.put(f"{self.url}/library/collections/{cle}/items/{element}/move", params=params,
                            headers=self._entetes()).raise_for_status()
            precedent = element
        self._noter(f"ordre posé dans la collection « {titre} » ({len(ordre)} éléments)")
        return True

    def affiches_cle(self, cle: str) -> list[dict]:
        return self._get(f"/library/metadata/{cle}/posters").get("Metadata") or []

    def collection_illustree(self, cle: str) -> bool:
        """Vrai si la collection a déjà une affiche envoyée (la nôtre ou une posée à la main)."""
        affiches = self._get(f"/library/metadata/{cle}/posters").get("Metadata") or []
        return any(str(a.get("selected")) in ("1", "True", "true") and str(a.get("ratingKey") or "").startswith("upload://")
                   for a in affiches)

    def illustrer_collection(self, cle: str, image: bytes, titre: str) -> bool:
        if self.lecture_seule:
            self._noter(f"[lecture seule] jaquette de la collection « {titre} » non envoyée")
            return True
        r = self.client.post(f"{self.url}/library/metadata/{cle}/posters", content=image,
                             headers=self._entetes({"Content-Type": "image/jpeg"}))
        r.raise_for_status()
        affiches = self._get(f"/library/metadata/{cle}/posters").get("Metadata") or []
        envoyee = next((str(a["ratingKey"]) for a in reversed(affiches)
                        if str(a.get("ratingKey") or "").startswith("upload://")), None)
        if envoyee:
            self.client.put(f"{self.url}/library/metadata/{cle}/poster", params={"url": envoyee},
                            headers=self._entetes()).raise_for_status()
        self._noter(f"jaquette posée sur la collection « {titre} »")
        return True

    def envoyer_affiche(self, scene_id: str, image: bytes) -> bool:
        e = self.element(scene_id, reconstruire=False)
        if e is None:
            return False
        if self.lecture_seule:
            self._noter(f"[lecture seule] affiche de la scène {scene_id} non envoyée")
            return True
        r = self.client.post(f"{self.url}/library/metadata/{e[0]}/posters", content=image,
                             headers=self._entetes({"Content-Type": "image/jpeg"}))
        r.raise_for_status()
        self._noter(f"affiche envoyée pour la scène {scene_id}")
        return True
