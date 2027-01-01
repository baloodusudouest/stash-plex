"""Client Stash en LECTURE SEULE : uniquement des requêtes GraphQL « query », jamais « mutation »."""

from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass, field

import httpx


MOTIF_FILM_ENTIER = re.compile(r"(^|[/\\])movies[/\\]", re.I)


def normaliser(titre: str) -> str:
    """Comme app.fiche.normaliser (gardé ici pour ne pas lier les deux modules)."""
    return " ".join(re.sub(r"[^\w]+", " ", (titre or "").lower()).split())


class StashInjoignable(Exception):
    """Stash ne répond pas ou répond une erreur : Plex doit recevoir une erreur, pas une fiche vide."""


CHAMPS_SCENE = """
  id code title date rating100 details director created_at organized
  paths { screenshot }
  tags { id name }
  studio { id name image_path parent_studio { id name image_path } }
  performers { id name image_path stash_ids { endpoint stash_id } }
  files { path basename }
  urls
  groups { scene_index group { id name scene_count front_image_path tags { name }
    containing_groups { description group { id name urls front_image_path tags { name } } } } }
"""
REQ_NOMS_GROUPES = "query NomsGroupes { findGroups(filter: {per_page: -1}) { groups { name } } }"
REQ_REPRESENTANT = ("query Representant($id: ID!) { findGroup(id: $id) { id scenes { id files { path }"
                    " groups { scene_index group { id } } } } }")
REQ_SCENES_DU_GROUPE = ("query ScenesDuGroupe($id: ID!) { findGroup(id: $id) { id scenes { id }"
                        " sub_groups { group { scenes { id } } } } }")

REQ_PAR_CHEMIN = (
    "query ScenesParChemin($f: SceneFilterType) {"
    " findScenes(scene_filter: $f, filter: {per_page: 50}) { scenes {" + CHAMPS_SCENE + "} } }"
)
REQ_PAR_ID = "query SceneParId($id: ID) { findScene(id: $id) {" + CHAMPS_SCENE + "} }"
REQ_NOMS = (
    "query NomsDeFichiers($p: Int) { findScenes(filter: {per_page: 1000, page: $p, sort: \"id\", direction: ASC})"
    " { scenes { id files { basename } } } }"
)
REQ_GROUPE_URL = "query GroupeURL($u: String!) { scrapeGroupURL(url: $u) { name } }"
REQ_CAPTURES_STUDIO = (
    "query CapturesStudio($id: [ID!]) { findScenes(scene_filter: {studios: {value: $id, modifier: INCLUDES}},"
    " filter: {per_page: 6, sort: \"random\"}) { scenes { paths { screenshot } } } }"
)
REQ_SITES_DU_RESEAU = (
    "query SitesDuReseau($id: [ID!]) { findStudios(studio_filter: {parents: {value: $id, modifier: INCLUDES}},"
    " filter: {per_page: 30, sort: \"scenes_count\", direction: DESC}) { studios { image_path } } }"
)
REQ_COMPTE = "query Compte($f: SceneFilterType) { findScenes(scene_filter: $f, filter: {per_page: 0}) { count } }"
REQ_PERFORMERS_FAVORIS = (
    "query PerformersFavoris { findPerformers(performer_filter: {filter_favorites: true},"
    " filter: {per_page: -1}) { performers { id } } }"
)
REQ_TAGS_FAVORIS = (
    "query TagsFavoris { findTags(tag_filter: {favorite: true}, filter: {per_page: -1}) { tags { id name } } }"
)


# Relevé des noms (app/reperes.py) : tout ce dont le nom sert dans Plex.
REQ_RELEVE = (
    "query Releve { findTags(filter: {per_page: -1}) { tags { id name aliases favorite } }"
    " findStudios(filter: {per_page: -1}) { studios { id name aliases parent_studio { id name } } }"
    " findPerformers(filter: {per_page: -1}) { performers { id name alias_list favorite } } }"
)
REQ_SCENES_DES_FICHES = (
    "query ScenesDesFiches($f: SceneFilterType) { findScenes(scene_filter: $f, filter: {per_page: -1})"
    " { scenes { id } } }"
)


_SPECIAUX = re.compile(r"([.*+?^${}()|\[\]\\])")


def echapper(texte: str) -> str:
    """Échappe pour l'expression régulière de Stash (Go) : seulement les vrais caractères spéciaux.
    re.escape de Python échappe aussi l'espace, que Go refuse."""
    return _SPECIAUX.sub(r"\\\1", texte)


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


# Lance la tâche « Bobine : calculer (à blanc) » du plugin Bobine dans la file de Stash ; rend l'identifiant du travail.
MUT_CALCUL_BOBINE = ('mutation { runPluginTask(plugin_id: "Bobine", task_name: "Bobine : calculer (à blanc)") }')


class Stash:
    def __init__(self, url: str, cle: str = "", client: httpx.Client | None = None, cache_secondes: int = 300):
        self.url = url.rstrip("/")
        self.cle = cle
        # Mesuré sur la vraie installation (déc. 2026) : 1000 scènes avec leurs fichiers ≈ 7 s,
        # recherche par expression régulière sur 10 000 chemins ≈ 2 à 10 s → délai large.
        self.client = client or httpx.Client(timeout=30)
        self.cache = _Cache(cache_secondes)
        self.cache_long = _Cache(7 * 86400)               # réponses des scrapers (sites externes) : 7 jours
        self.noms: dict[str, list[str]] | None = None   # nom de fichier → scènes ; None tant que non construit
        self.noms_construits_a: float = 0.0
        self._verrou_noms = threading.Lock()

    def _entetes(self) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.cle:
            h["ApiKey"] = self.cle
        return h

    def requete(self, texte: str, variables: dict | None = None) -> dict:
        # Garde-fou : ce client ne doit jamais modifier Stash. Seule exception : lancer le calcul à blanc du plugin
        # Bobine (une tâche de Stash qui n'écrit rien dans sa base), texte exact ci-dessous.
        if texte.lstrip().lower().startswith("mutation") and texte != MUT_CALCUL_BOBINE:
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

    def construire_noms(self) -> int:
        """Index nom de fichier → scènes (toute la bibliothèque, par pages de 1000)."""
        noms: dict[str, list[str]] = {}
        page = 1
        while True:
            scenes = self.requete(REQ_NOMS, {"p": page}).get("findScenes", {}).get("scenes") or []
            for s in scenes:
                for f in s.get("files") or []:
                    if f.get("basename"):
                        noms.setdefault(f["basename"], []).append(str(s["id"]))
            if len(scenes) < 1000:
                break
            page += 1
        with self._verrou_noms:
            self.noms, self.noms_construits_a = noms, time.time()
        return len(noms)

    def ids_par_nom(self, nom_fichier: str) -> list[str]:
        """Identifiants des scènes dont un fichier porte EXACTEMENT ce nom.

        Index en mémoire d'abord ; si le nom est absent (fichier récent) ou l'index pas encore prêt,
        recherche par expression régulière ancrée (l'opérateur INCLUDES de Stash découpe en mots
        et renvoie des dizaines de faux candidats : mesuré sur la vraie installation)."""
        if self.noms is not None and nom_fichier in self.noms:
            return list(dict.fromkeys(self.noms[nom_fichier]))
        motif = "(^|/)" + echapper(nom_fichier) + "$"
        f = {"path": {"value": motif, "modifier": "MATCHES_REGEX"}}
        scenes = self.requete(REQ_PAR_CHEMIN, {"f": f}).get("findScenes", {}).get("scenes") or []
        ids = [str(s["id"]) for s in scenes
               if any((fi.get("basename") or "") == nom_fichier for fi in s.get("files") or [])]
        for s in scenes:
            self.cache.ecrire(f"scene:{s['id']}", s)
        if ids and self.noms is not None:
            with self._verrou_noms:
                self.noms[nom_fichier] = ids
        return ids

    def scenes_par_nom(self, nom_fichier: str) -> list[dict]:
        """Scènes dont un fichier porte EXACTEMENT ce nom (sans dossier)."""
        return [s for s in (self.scene(i) for i in self.ids_par_nom(nom_fichier)) if s]

    def scene(self, scene_id: str) -> dict | None:
        cle = f"scene:{scene_id}"
        en_cache = self.cache.lire(cle)
        if en_cache is not None:
            return en_cache
        s = self.requete(REQ_PAR_ID, {"id": scene_id}).get("findScene")
        if s:
            self.cache.ecrire(cle, s)
        return s

    def parties(self, studio_id: str | None, base: str) -> int:
        """Nombre de scènes dont le titre est « <base> Part N » (ou Partie, Chapter, Episode…), du même studio
        (studio_id donné) ou de tous les studios (None : cas du film entier, dont le studio peut différer)."""
        cle = f"parties:{studio_id}:{base.lower()}"
        en_cache = self.cache.lire(cle)
        if en_cache is not None:
            return en_cache
        motif = ("(?i)^" + echapper(base) + r"[\s:,\-–—(]*\b(part|pt\.?|partie|chapter|chapitre|episode|ep\.?)"
                 r"\s*([0-9]+|[IVX]+)\b\)?\s*$")
        f = {"title": {"value": motif, "modifier": "MATCHES_REGEX"}}
        if studio_id:
            f["studios"] = {"value": [studio_id], "modifier": "INCLUDES"}
        n = self.requete(REQ_COMPTE, {"f": f}).get("findScenes", {}).get("count") or 0
        self.cache.ecrire(cle, n)
        return n

    def scene_film_entier(self, base: str) -> dict | None:
        """Le film entier du dossier « movies » portant exactement ce titre, s'il existe."""
        cle = f"entier:{base.lower()}"
        en_cache = self.cache.lire(cle)
        if en_cache is not None:
            return en_cache or None
        f = {"title": {"value": "(?i)^" + echapper(base) + r"\s*$", "modifier": "MATCHES_REGEX"},
             "path": {"value": "(^|/)movies/", "modifier": "MATCHES_REGEX"}}
        scenes = self.requete(REQ_PAR_CHEMIN, {"f": f}).get("findScenes", {}).get("scenes") or []
        trouve = scenes[0] if scenes else {}
        self.cache.ecrire(cle, trouve)
        return trouve or None

    def film_entier(self, base: str) -> str | None:
        """Capture (couverture) d'un film entier du dossier « movies » portant exactement ce titre, s'il existe."""
        sc = self.scene_film_entier(base)
        return ((sc or {}).get("paths") or {}).get("screenshot")

    def titre_iafd(self, url: str) -> str | None:
        """Titre de la fiche IAFD d'une adresse (scraper IAFD de Stash, lecture seule : rien n'est enregistré).

        Vu le 05/12/2026 : l'adresse IAFD d'une scène mène à la fiche du titre ; quand ce titre diffère de celui
        de la scène, c'est le film auquel elle appartient."""
        cle = f"iafd:{url}"
        en_cache = self.cache_long.lire(cle)
        if en_cache is not None:
            return en_cache or None
        try:
            g = self.requete(REQ_GROUPE_URL, {"u": url}).get("scrapeGroupURL") or {}
        except StashInjoignable:
            return None                                   # non mis en cache : nouvel essai plus tard
        nom = str(g.get("name") or "").strip()
        if "invalid or outdated" in nom.lower():
            nom = ""
        self.cache_long.ecrire(cle, nom)
        return nom or None

    def lancer_calcul_bobine(self) -> str:
        """Calcul à blanc de Bobine (rien n'est écrit dans Stash) ; identifiant du travail dans la file de Stash."""
        return str(self.requete(MUT_CALCUL_BOBINE).get("runPluginTask") or "")

    def scenes_du_groupe(self, groupe_id: str) -> tuple[list[str], bool]:
        """Scènes d'un groupe et de ses sous-groupes (un groupe Collection contient les groupes des films) ; et si le
        groupe existe encore. Les noms des groupes sont relus au prochain besoin."""
        self.cache.valeurs.pop("noms_groupes", None)
        self.cache.valeurs.pop(f"representant:{groupe_id}", None)
        g = self.requete(REQ_SCENES_DU_GROUPE, {"id": groupe_id}).get("findGroup")
        if not g:
            return [], False
        ids = [str(s["id"]) for s in g.get("scenes") or []]
        for sg in g.get("sub_groups") or []:
            ids += [str(s["id"]) for s in (sg.get("group") or {}).get("scenes") or []]
        return list(dict.fromkeys(ids)), True

    def noms_de_groupes(self) -> set[str]:
        """Noms (normalisés) de tous les groupes de Stash, gardés quelques minutes."""
        en_cache = self.cache.lire("noms_groupes")
        if en_cache is not None:
            return set(en_cache)
        g = self.requete(REQ_NOMS_GROUPES).get("findGroups", {}).get("groups") or []
        noms = sorted({normaliser(str(x.get("name") or "").strip()) for x in g if x.get("name")})
        self.cache.ecrire("noms_groupes", noms)
        return set(noms)

    def representant(self, groupe_id: str) -> str | None:
        """Scène qui représente le film d'un groupe dans sa collection : le film entier, sinon la première partie."""
        cle = f"representant:{groupe_id}"
        en_cache = self.cache.lire(cle)
        if en_cache is not None:
            return en_cache or None
        g = self.requete(REQ_REPRESENTANT, {"id": groupe_id}).get("findGroup") or {}
        rangs = []
        for s in g.get("scenes") or []:
            entier = any(MOTIF_FILM_ENTIER.search(f.get("path") or "") for f in s.get("files") or [])
            index = next((x.get("scene_index") for x in s.get("groups") or []
                          if str((x.get("group") or {}).get("id")) == str(groupe_id)), None)
            rangs.append((0 if entier else 1, index if isinstance(index, int) else 10**6, str(s["id"])))
        choisi = min(rangs)[2] if rangs else ""
        self.cache.ecrire(cle, choisi)
        return choisi or None

    def releve(self) -> tuple[dict[tuple[str, str], dict], dict[tuple[str, str], list[str]]]:
        """Noms actuels des tags, studios et performers, et leurs alias : {(genre, id): …}, {(genre, id): [alias]}."""
        d = self.requete(REQ_RELEVE)
        fiches, alias = {}, {}
        for genre, racine, liste, champ in (("tag", "findTags", "tags", "aliases"),
                                            ("studio", "findStudios", "studios", "aliases"),
                                            ("performer", "findPerformers", "performers", "alias_list")):
            for x in (d.get(racine) or {}).get(liste) or []:
                parent = x.get("parent_studio") or {}
                cle = (genre, str(x["id"]))
                fiches[cle] = {"nom": str(x.get("name") or ""), "parent_id": str(parent.get("id") or ""),
                               "parent_nom": str(parent.get("name") or ""), "favori": bool(x.get("favorite"))}
                alias[cle] = [str(a) for a in x.get(champ) or []]
        return fiches, alias

    def scenes_des_fiches(self, genre: str, ids: list[str], profondeur: int = 0) -> list[str]:
        """Scènes qui portent au moins une de ces fiches (profondeur 1 : les studios enfants aussi)."""
        critere: dict = {"value": ids, "modifier": "INCLUDES"}
        if genre != "performer":                          # seul le filtre des performers n'a pas de profondeur
            critere["depth"] = profondeur
        d = self.requete(REQ_SCENES_DES_FICHES, {"f": {genre + "s": critere}})
        return [str(s["id"]) for s in (d.get("findScenes") or {}).get("scenes") or []]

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
        self.cache.ecrire("tags_favoris_noms", {x.get("name") or "" for x in t} - {""})
        return resultat

    def tags_favoris_noms(self) -> set[str]:
        """Noms des tags favoris (pour reconnaître leurs collections dans Plex)."""
        noms = self.cache.lire("tags_favoris_noms")
        if noms is None:
            t = self.requete(REQ_TAGS_FAVORIS).get("findTags", {}).get("tags") or []
            noms = {x.get("name") or "" for x in t} - {""}
            self.cache.ecrire("tags_favoris_noms", noms)
        return noms

    def portrait(self, performer: dict) -> bytes | None:
        """Photo du performer dans Stash (None si Stash n'a que son image par défaut)."""
        return self._logo(performer.get("image_path"))

    def captures_studio(self, studio_id: str) -> list[bytes]:
        """Jusqu'à 6 captures de scènes du studio, tirées au hasard (fond de la pochette de sa collection)."""
        scenes = self.requete(REQ_CAPTURES_STUDIO, {"id": [studio_id]}).get("findScenes", {}).get("scenes") or []
        captures = []
        for sc in scenes:
            url = (sc.get("paths") or {}).get("screenshot")
            if url:
                try:
                    captures.append(self.image(url)[0])
                except StashInjoignable:
                    continue
        return captures

    def logos_des_sites(self, reseau_id: str) -> list[bytes]:
        """Logos des sites d'un réseau (les plus fournis d'abord), images par défaut écartées."""
        studios = self.requete(REQ_SITES_DU_RESEAU, {"id": [reseau_id]}).get("findStudios", {}).get("studios") or []
        return [l for l in (self._logo(st.get("image_path")) for st in studios) if l][:18]

    def logo_studio(self, studio: dict) -> bytes | None:
        return self._logo(studio.get("image_path"))

    def logos(self, scene: dict) -> tuple[bytes | None, bytes | None]:
        """(logo du réseau, logo du site) de la scène ; None quand Stash n'a que son image par défaut.

        Sans réseau parent, le studio est son propre réseau : seul le logo du site (en bas) est donné."""
        studio = scene.get("studio") or {}
        parent = studio.get("parent_studio") or {}
        return self._logo(parent.get("image_path")), self._logo(studio.get("image_path"))

    def _logo(self, url: str | None) -> bytes | None:
        if not url or "default=true" in url:
            return None
        cle = f"logo:{url}"
        en_cache = self.cache.lire(cle)
        if en_cache is not None:
            return en_cache or None
        try:
            octets, type_ = self.image(url)
        except StashInjoignable:
            return None
        octets = octets if type_.startswith("image/") else b""   # SVG compris : affiche.py le dessine
        self.cache.ecrire(cle, octets)
        return octets or None

    def image(self, url: str) -> tuple[bytes, str]:
        """Télécharge une image de Stash (capture d'une scène)."""
        try:
            r = self.client.get(url, headers=self._entetes())
            r.raise_for_status()
        except httpx.HTTPError as e:
            raise StashInjoignable(str(e)) from e
        return r.content, r.headers.get("content-type", "image/jpeg")
