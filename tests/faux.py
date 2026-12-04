"""Faux Stash et faux Plex (aucun réseau), écrits d'après les vraies réponses des API.

Données inventées : aucun nom réel.
"""

from __future__ import annotations

import io
import json
import re

import httpx
from PIL import Image

from app.config import IDENTIFIANT


def image_test() -> bytes:
    sortie = io.BytesIO()
    Image.new("RGB", (160, 90), (40, 80, 120)).save(sortie, "JPEG")
    return sortie.getvalue()


def scene(sid: str, nom: str, **autres) -> dict:
    s = {
        "id": sid, "code": "", "title": f"Titre {sid}", "date": "2024-05-06", "rating100": 80,
        "details": "Résumé inventé.", "director": "", "created_at": "2024-05-07T10:00:00+02:00",
        "organized": True, "paths": {"screenshot": f"http://stash.test/scene/{sid}/screenshot"},
        "tags": [{"id": "1", "name": "Tag Un"}, {"id": "2", "name": "Tag Deux"}],
        "studio": {"id": "10", "name": "Site Test", "parent_studio": {"id": "11", "name": "Réseau Test"}},
        "performers": [
            {"id": "7", "name": "Personne Sept", "stash_ids": [
                {"endpoint": "https://boite-b.test/graphql", "stash_id": "b-7"},
                {"endpoint": "https://stashdb.org/graphql", "stash_id": "a-7"}]},
            {"id": "8", "name": "Personne Huit", "stash_ids": [
                {"endpoint": "https://boite-b.test/graphql", "stash_id": "b-8"}]},
            {"id": "9", "name": "Personne Neuf", "stash_ids": []}],
        "files": [{"path": f"/donnees/{nom}", "basename": nom}],
    }
    s.update(autres)
    return s


class FauxStash:
    def __init__(self, scenes: list[dict] | None = None):
        self.scenes = scenes or []
        self.requetes: list[str] = []
        self.en_panne = False

    def __call__(self, requete: httpx.Request) -> httpx.Response:
        if self.en_panne:
            return httpx.Response(502)
        if requete.method == "GET":
            return httpx.Response(200, content=image_test(), headers={"content-type": "image/jpeg"})
        corps = json.loads(requete.content)
        texte, var = corps["query"], corps.get("variables") or {}
        self.requetes.append(texte)
        if "NomsDeFichiers" in texte:
            page = var.get("p", 1)
            morceau = self.scenes[(page - 1) * 1000: page * 1000]
            return httpx.Response(200, json={"data": {"findScenes": {"scenes": morceau}}})
        if "findScenes" in texte:
            filtre = var["f"]["path"]
            if filtre["modifier"] == "MATCHES_REGEX":   # comme Stash : expression régulière sur le chemin
                motif = re.compile(filtre["value"])
                trouves = [s for s in self.scenes if any(motif.search(f["path"]) for f in s["files"])]
            else:                                        # INCLUDES : découpe en mots, beaucoup de faux candidats
                trouves = list(self.scenes)
            return httpx.Response(200, json={"data": {"findScenes": {"scenes": trouves}}})
        if "findScene(" in texte:
            s = next((s for s in self.scenes if s["id"] == var["id"]), None)
            return httpx.Response(200, json={"data": {"findScene": s}})
        if "StashBoxes" in texte:
            return httpx.Response(200, json={"data": {"configuration": {"general": {"stashBoxes": [
                {"endpoint": "https://boite-b.test/graphql", "api_key": "cle-b"},
                {"endpoint": "https://stashdb.org/graphql", "api_key": "cle-a"}]}}}})
        if "findPerformers" in texte:
            return httpx.Response(200, json={"data": {"findPerformers": {"performers": [{"id": "7"}]}}})
        if "findTags" in texte:
            return httpx.Response(200, json={"data": {"findTags": {"tags": [{"id": "2"}]}}})
        return httpx.Response(400, json={"errors": [{"message": "inconnu"}]})


class FauxPlex:
    def __init__(self, elements: dict[str, str] | None = None):
        # clé Plex → identifiant de scène Stash
        self.elements = elements or {}
        self.appels: list[tuple[str, str, dict]] = []
        self.refresh_404_une_fois: set[str] = set()
        self.affiches: dict[str, list[dict]] = {}      # clé Plex → affiches (ratingKey, selected)

    def __call__(self, requete: httpx.Request) -> httpx.Response:
        chemin, params = requete.url.path, dict(requete.url.params)
        self.appels.append((requete.method, chemin, params))
        if chemin == "/library/sections":
            return httpx.Response(200, json={"MediaContainer": {"Directory": [
                {"key": "3", "type": "movie"}, {"key": "4", "type": "artist"}]}})
        if chemin == "/library/sections/3/all" and requete.method == "GET":
            debut = int(requete.headers.get("X-Plex-Container-Start", "0"))
            meta = [{"ratingKey": k, "guid": f"{IDENTIFIANT}://movie/stash-{sid}"} for k, sid in self.elements.items()]
            meta.append({"ratingKey": "999", "guid": "plex://movie/autre"})
            return httpx.Response(200, json={"MediaContainer": {"Metadata": meta if debut == 0 else []}})
        if chemin.endswith("/refresh"):
            cle = chemin.split("/")[3]
            if cle in self.refresh_404_une_fois:
                self.refresh_404_une_fois.discard(cle)
                return httpx.Response(404)
            return httpx.Response(200)
        if chemin == "/library/sections/3/all" and requete.method == "PUT":
            return httpx.Response(200)
        if chemin.endswith("/posters"):
            cle = chemin.split("/")[3]
            liste = self.affiches.setdefault(cle, [])
            if requete.method == "POST":
                liste.append({"ratingKey": f"upload://posters/{len(liste)}", "selected": False})
                return httpx.Response(200)
            return httpx.Response(200, json={"MediaContainer": {"Metadata": liste}})
        if chemin.endswith("/poster") and requete.method == "PUT":
            cle = chemin.split("/")[3]
            for a in self.affiches.get(cle, []):
                a["selected"] = a["ratingKey"] == params.get("url")
            return httpx.Response(200)
        return httpx.Response(404)

    def ecritures(self) -> list[tuple[str, str, dict]]:
        return [a for a in self.appels if a[0] in ("PUT", "POST")]


class FausseStashBox:
    """StashDB / ThePornDB : findPerformer(id) avec des alias p0, p1…"""

    def __init__(self):
        self.requetes: list[tuple[str, str, str]] = []
        self.en_panne = False

    def __call__(self, requete: httpx.Request) -> httpx.Response:
        if self.en_panne:
            return httpx.Response(503)
        texte = json.loads(requete.content)["query"]
        self.requetes.append((requete.url.host, requete.headers.get("ApiKey"), texte))
        donnees = {}
        for alias, ident in re.findall(r'(p\d+): findPerformer\(id: "([^"]+)"\)', texte):
            if ident.startswith("a-"):
                donnees[alias] = {"images": [{"url": f"https://cdn.test/{ident}-large.jpg", "width": 800, "height": 400},
                                             {"url": f"https://cdn.test/{ident}.jpg", "width": 400, "height": 600}]}
            elif ident == "b-8":
                donnees[alias] = {"images": [{"url": "https://cdn.test/b-8.jpg", "width": 300, "height": 450}]}
            else:
                donnees[alias] = None
        return httpx.Response(200, json={"data": donnees})
