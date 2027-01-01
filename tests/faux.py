"""Faux Stash et faux Plex (aucun réseau), écrits d'après les vraies réponses des API.

Données inventées : aucun nom réel.
"""

from __future__ import annotations

import io
import json
import re

import httpx
from urllib.parse import unquote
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
        self.releve: dict[str, list[dict]] | None = None   # {"tags", "studios", "performers"} (relevé des noms)
        self.iafd: dict[str, str] = {}                 # adresse IAFD → titre de la fiche (scraper IAFD de Stash)

    def _filtrer(self, f: dict) -> list[dict]:
        return _filtrer_scenes(self.scenes, f)

    def __call__(self, requete: httpx.Request) -> httpx.Response:
        if self.en_panne:
            return httpx.Response(502)
        if requete.method == "GET":
            return httpx.Response(200, content=image_test(), headers={"content-type": "image/jpeg"})
        corps = json.loads(requete.content)
        texte, var = corps["query"], corps.get("variables") or {}
        self.requetes.append(texte)
        if "query Releve" in texte:
            v = self.releve or {"tags": [], "studios": [], "performers": []}
            return httpx.Response(200, json={"data": {"findTags": {"tags": v["tags"]},
                                                      "findStudios": {"studios": v["studios"]},
                                                      "findPerformers": {"performers": v["performers"]}}})
        if "ScenesDesFiches" in texte:
            return httpx.Response(200, json={"data": {"findScenes": {"scenes": [
                {"id": s["id"]} for s in self.scenes if _porte(s, var["f"])]}}})
        if "NomsDeFichiers" in texte:
            page = var.get("p", 1)
            morceau = self.scenes[(page - 1) * 1000: page * 1000]
            return httpx.Response(200, json={"data": {"findScenes": {"scenes": morceau}}})
        if "findScenes" in texte:
            trouves = self._filtrer(var.get("f") or {})
            if "Compte(" in texte:
                return httpx.Response(200, json={"data": {"findScenes": {"count": len(trouves)}}})
            return httpx.Response(200, json={"data": {"findScenes": {"scenes": trouves}}})
        if "findScene(" in texte:
            s = next((s for s in self.scenes if s["id"] == var["id"]), None)
            return httpx.Response(200, json={"data": {"findScene": s}})
        if "CapturesStudio" in texte:
            ids = set(var.get("id") or [])
            sc = [{"paths": s["paths"]} for s in self.scenes if (s.get("studio") or {}).get("id") in ids][:6]
            return httpx.Response(200, json={"data": {"findScenes": {"scenes": sc}}})
        if "SitesDuReseau" in texte:
            ids = set(var.get("id") or [])
            studios = {}
            for s in self.scenes:
                st = s.get("studio") or {}
                if (st.get("parent_studio") or {}).get("id") in ids:
                    studios[st["id"]] = {"image_path": st.get("image_path") or f"http://stash.test/studio/{st['id']}/image"}
            return httpx.Response(200, json={"data": {"findStudios": {"studios": list(studios.values())}}})
        if "NomsGroupes" in texte:
            noms = {(x.get("group") or {}).get("name") for s in self.scenes for x in s.get("groups") or []}
            noms |= {(c.get("group") or {}).get("name") for s in self.scenes for x in s.get("groups") or []
                     for c in (x.get("group") or {}).get("containing_groups") or []}
            return httpx.Response(200, json={"data": {"findGroups": {"groups": [{"name": n} for n in noms if n]}}})
        if "Representant" in texte:
            gid = var["id"]
            sc = [{"id": s["id"], "files": s.get("files") or [], "groups": [
                {"scene_index": x.get("scene_index"), "group": {"id": (x.get("group") or {}).get("id")}}
                for x in s.get("groups") or []]} for s in self.scenes
                  if any(str((x.get("group") or {}).get("id")) == gid for x in s.get("groups") or [])]
            return httpx.Response(200, json={"data": {"findGroup": {"id": gid, "scenes": sc} if sc else None}})
        if "ScenesDuGroupe" in texte:
            gid = var["id"]
            dans = [{"id": s["id"]} for s in self.scenes
                    if any(str((x.get("group") or {}).get("id")) == gid for x in s.get("groups") or [])]
            sous = {str((c.get("group") or {}).get("id")) for s in self.scenes for x in s.get("groups") or []
                    for c in (x.get("group") or {}).get("containing_groups") or []}
            sous_groupes = []
            if gid in sous:
                ids = {str((x.get("group") or {}).get("id")) for s in self.scenes for x in s.get("groups") or []
                       if any(str((c.get("group") or {}).get("id")) == gid
                              for c in (x.get("group") or {}).get("containing_groups") or [])}
                for i in sorted(ids):
                    sous_groupes.append({"group": {"scenes": [{"id": s["id"]} for s in self.scenes if any(
                        str((x.get("group") or {}).get("id")) == i for x in s.get("groups") or [])]}})
            existe = bool(dans or sous_groupes) and gid not in getattr(self, "detruits", set())
            return httpx.Response(200, json={"data": {"findGroup": {"id": gid, "scenes": dans,
                                                                    "sub_groups": sous_groupes} if existe else None}})
        if "scrapeGroupURL" in texte:
            nom = self.iafd.get(var.get("u"), "invalid or outdated page")
            return httpx.Response(200, json={"data": {"scrapeGroupURL": {"name": nom}}})
        if "StashBoxes" in texte:
            return httpx.Response(200, json={"data": {"configuration": {"general": {"stashBoxes": [
                {"endpoint": "https://boite-b.test/graphql", "api_key": "cle-b"},
                {"endpoint": "https://stashdb.org/graphql", "api_key": "cle-a"}]}}}})
        if "findPerformers" in texte:
            return httpx.Response(200, json={"data": {"findPerformers": {"performers": [{"id": "7"}]}}})
        if "findTags" in texte:
            return httpx.Response(200, json={"data": {"findTags": {"tags": [{"id": "2", "name": "Tag Deux"}]}}})
        return httpx.Response(400, json={"errors": [{"message": "inconnu"}]})


def _porte(s: dict, f: dict) -> bool:
    """Filtre de Stash 0.32 par fiches ; le filtre des performers refuse « depth », comme le vrai schéma."""
    (champ, critere), = f.items()
    ids = set(critere["value"])
    if champ == "performers":
        assert "depth" not in critere
        return any(p["id"] in ids for p in s["performers"])
    if champ == "tags":
        return any(t["id"] in ids for t in s["tags"])
    st = s.get("studio") or {}
    return st.get("id") in ids or (critere["depth"] >= 1 and (st.get("parent_studio") or {}).get("id") in ids)


def _regex_go(motif: str) -> re.Pattern:
    """Les expressions de Stash (Go) commencent parfois par (?i) : même sens en Python."""
    return re.compile(motif)


def _filtrer_scenes(scenes: list[dict], f: dict) -> list[dict]:
    trouves = list(scenes)
    if "path" in f:
        if f["path"]["modifier"] == "MATCHES_REGEX":     # comme Stash : expression régulière sur le chemin
            motif = _regex_go(f["path"]["value"])
            trouves = [s for s in trouves if any(motif.search(x["path"]) for x in s["files"])]
        # INCLUDES : découpe en mots, beaucoup de faux candidats (tout est renvoyé)
    if "title" in f:
        motif = _regex_go(f["title"]["value"])
        trouves = [s for s in trouves if motif.search(s.get("title") or "")]
    if "studios" in f:
        ids = set(f["studios"]["value"])
        trouves = [s for s in trouves if (s.get("studio") or {}).get("id") in ids]
    return trouves


class FauxPlex:
    def __init__(self, elements: dict[str, str] | None = None):
        # clé Plex → identifiant de scène Stash
        self.elements = elements or {}
        self.appels: list[tuple[str, str, dict]] = []
        self.refresh_404_une_fois: set[str] = set()
        self.affiches: dict[str, list[dict]] = {}      # clé Plex → affiches (ratingKey, selected)
        self.collections: dict[str, str] = {}          # titre de collection → clé Plex (créées par le faux Plex)
        self.fichiers: dict[str, bytes] = {}           # chemin → image servie (clé « key » d'une affiche)
        self.details: dict[str, dict] = {}             # clé Plex → {"title", "file"} (pour les enfants d'une collection)
        self.membres: dict[str, list[str]] = {}        # clé de collection → éléments, dans l'ordre
        self.tri: dict[str, str] = {}                  # clé de collection → collectionSort
        self.genres: dict[str, list[str]] = {}         # nom de genre → éléments Plex qui le portent encore
        self.acteurs: dict[str, list[str]] = {}        # nom d'acteur → éléments Plex
        self.en_panne = False
        self.titres_tri: dict[str, str] = {}           # clé de collection → titre de tri

    def __call__(self, requete: httpx.Request) -> httpx.Response:
        chemin, params = requete.url.path, dict(requete.url.params)
        self.appels.append((requete.method, chemin, params))
        if self.en_panne:
            raise httpx.ConnectError("Plex arrêté")
        if chemin == "/library/sections/3/genre":
            return httpx.Response(200, json={"MediaContainer": {"Directory": [
                {"key": str(n), "title": g} for n, g in enumerate(self.genres, 1)]}})
        if chemin == "/library/sections/3/actor":
            return httpx.Response(200, json={"MediaContainer": {"Directory": [
                {"key": str(n), "title": g} for n, g in enumerate(self.acteurs, 1)]}})
        if chemin == "/library/sections/3/all" and "actor" in params:
            cles = list(self.acteurs.values())[int(params["actor"]) - 1]
            return httpx.Response(200, json={"MediaContainer": {"Metadata": [{"ratingKey": k} for k in cles]}})
        if chemin == "/library/sections/3/all" and "genre" in params:
            cles = list(self.genres.values())[int(params["genre"]) - 1]
            return httpx.Response(200, json={"MediaContainer": {"Metadata": [{"ratingKey": k} for k in cles]}})
        if requete.method == "GET" and chemin in self.fichiers:
            return httpx.Response(200, content=self.fichiers[chemin], headers={"content-type": "image/jpeg"})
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
            if params.get("type") == "18" and "titleSort.value" in params:
                self.titres_tri[params["id"]] = params["titleSort.value"]
                return httpx.Response(200)
            if "collection[].tag.tag-" in params:       # retrait : Plex coupe aux virgules puis décode (unquote)
                cle_c = self.collections.get(unquote(params["collection[].tag.tag-"]))
                if cle_c and params.get("id") in self.membres.get(cle_c, []):
                    self.membres[cle_c].remove(params["id"])
                return httpx.Response(200)
            for k, v in params.items():               # comme Plex : une collection naît quand on la pose
                if k.startswith("collection["):
                    if v not in self.collections:
                        self.collections[v] = str(5000 + len(self.collections))
                    liste = self.membres.setdefault(self.collections[v], [])
                    if params.get("id") not in liste:
                        liste.append(params.get("id"))
            return httpx.Response(200)
        if chemin.startswith("/library/metadata/") and chemin.count("/") == 3 and requete.method == "GET" \
                and chemin.split("/")[3] in self.elements:
            cle = chemin.split("/")[3]
            tags = [{"tag": t} for t, c in self.collections.items() if cle in self.membres.get(c, [])]
            return httpx.Response(200, json={"MediaContainer": {"Metadata": [{"ratingKey": cle, "Collection": tags}]}})
        if chemin.startswith("/library/collections/") and chemin.endswith("/children"):
            cle = chemin.split("/")[3]
            meta = [{"ratingKey": k, "title": self.details.get(k, {}).get("title", k),
                     "Media": [{"Part": [{"file": self.details.get(k, {}).get("file", "")}]}]}
                    for k in self.membres.get(cle, [])]
            return httpx.Response(200, json={"MediaContainer": {"Metadata": meta}})
        if chemin.startswith("/library/collections/") and chemin.endswith("/move"):
            _, _, _, cle, _, element, _ = chemin.split("/")
            liste = self.membres[cle]
            liste.remove(element)
            apres = params.get("after")
            liste.insert(liste.index(apres) + 1 if apres else 0, element)
            return httpx.Response(200)
        if chemin.endswith("/prefs") and requete.method == "PUT":
            self.tri[chemin.split("/")[3]] = params.get("collectionSort", "")
            return httpx.Response(200)
        if chemin == "/library/sections/3/collections":
            titre = params.get("title", "")
            meta = [{"ratingKey": c, "title": t, "collectionSort": self.tri.get(c, "0"),
                     **({"titleSort": self.titres_tri[c]} if c in self.titres_tri else {})}
                    for t, c in self.collections.items() if titre.lower() in t.lower()]
            return httpx.Response(200, json={"MediaContainer": {"Metadata": meta}})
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
