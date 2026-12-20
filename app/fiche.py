"""Traduction d'une scène Stash en fiche Plex et en liste de collections."""

from __future__ import annotations

import re
import unicodedata
from datetime import datetime

from .config import IDENTIFIANT, Reglages

MOTIF_CLE = re.compile(r"^stash-(\d+)$")
from .affiche import VERSION as VERSION_AFFICHE   # dans l'adresse de l'affiche : un nouveau dessin = Plex la retélécharge


# « Titre Part 2 », « Titre - Pt. 1 », « Titre: Partie II », « Titre Chapter 3 », « Titre Episode 4 »…
MOTS_PARTIE = r"(?:part|pt\.?|partie|chapter|chapitre|episode|ep\.?)"
MOTIF_PARTIE = re.compile(r"^(?P<base>.+?)[\s:,\-–—(]*\b" + MOTS_PARTIE + r"\s*(?P<num>\d+|[IVX]+)\b\)?\s*$", re.I)


def titre_de_base(titre: str | None) -> str | None:
    """« Forever Lukas Part 2 » → « Forever Lukas » ; None si le titre n'a pas de numéro de partie à la fin."""
    m = MOTIF_PARTIE.match((titre or "").strip())
    if not m:
        return None
    base = m.group("base").strip(" -–—:,(")
    return base if len(base) >= 3 else None


ROMAINS = {"I": 1, "V": 5, "X": 10}


def numero_partie(titre: str | None) -> int | None:
    """« … Part 2 » → 2, « … Partie IV » → 4 ; None sans numéro de partie."""
    m = MOTIF_PARTIE.match((titre or "").strip())
    if not m:
        return None
    num = m.group("num").upper()
    if num.isdigit():
        return int(num)
    total, precedent = 0, 0
    for lettre in reversed(num):
        v = ROMAINS[lettre]
        total, precedent = (total - v, precedent) if v < precedent else (total + v, v)
    return total


MOTIF_IAFD = re.compile(r"^https?://(?:www\.)?iafd\.com/title\.rme/", re.I)


def adresse_iafd(scene: dict) -> str | None:
    """Adresse IAFD de fiche de titre d'une scène, s'il y en a une."""
    return next((u for u in scene.get("urls") or [] if MOTIF_IAFD.match(str(u))), None)


def normaliser(titre: str) -> str:
    """Pour comparer deux titres : minuscules, sans ponctuation ni espaces multiples."""
    return " ".join(re.sub(r"[^\w]+", " ", (titre or "").lower()).split())


def cle_de(scene_id: str) -> str:
    return f"stash-{scene_id}"


def guid_de(scene_id: str) -> str:
    return f"{IDENTIFIANT}://movie/{cle_de(scene_id)}"


def scene_de_cle(rating_key: str) -> str | None:
    m = MOTIF_CLE.match(rating_key or "")
    return m.group(1) if m else None


def conteneur(metadonnees: list[dict]) -> dict:
    return {"MediaContainer": {"offset": 0, "totalSize": len(metadonnees), "identifier": IDENTIFIANT,
                               "size": len(metadonnees), "Metadata": metadonnees}}


def fiche(scene: dict, reglages: Reglages, photos: dict[str, str] | None = None) -> dict:
    sid = str(scene["id"])
    m: dict = {
        "type": "movie",
        "ratingKey": cle_de(sid),
        "key": f"/library/metadata/{cle_de(sid)}",
        "guid": guid_de(sid),
        "title": scene.get("title") or scene.get("code") or (scene.get("files") or [{}])[0].get("basename", sid),
        "summary": scene.get("details") or "",
    }
    if reglages.adresse:
        m["thumb"] = f"{reglages.adresse}/stash/scene/{sid}/affiche?v={VERSION_AFFICHE}"
        # Pas d'« art » : vu le 05/12/2026, Plex prenait la capture en paysage proposée comme fond pour affiche
        # (image tronquée dans un cadre en hauteur).
    date = scene.get("date") or ""
    if date:
        m["originallyAvailableAt"] = date
        if date[:4].isdigit():
            m["year"] = int(date[:4])
    if scene.get("created_at"):
        try:
            m["addedAt"] = int(datetime.fromisoformat(scene["created_at"]).timestamp())
        except ValueError:
            pass
    if scene.get("code") and scene.get("code") != m["title"]:
        m["tagline"] = scene["code"]
    studio = scene.get("studio") or {}
    if studio.get("name"):
        m["studio"] = studio["name"]
    if scene.get("rating100") is not None:
        m["rating"] = round(int(scene["rating100"]) / 10.0, 1)
    if scene.get("director"):
        m["Director"] = [{"tag": scene["director"]}]
    genres = [{"tag": t["name"]} for t in scene.get("tags") or [] if t.get("name")]
    if genres:
        m["Genre"] = genres
    photos = photos or {}
    roles = []
    for p in scene.get("performers") or []:
        if not p.get("name"):
            continue
        role = {"tag": p["name"]}
        if photos.get(str(p.get("id"))):   # adresse publique (stash-box) : Plex refuse les adresses privées
            role["thumb"] = photos[str(p["id"])]
        roles.append(role)
    if roles:
        m["Role"] = roles
    return m


# Ordre voulu par Julien (06/12/2026, complété le 20/12/2026), sur la fiche d'une vidéo et dans l'onglet
# Collections : performers, tags favoris, studios (réseaux), sites, collections, films, scènes.
RANG_PERFORMER, RANG_TAG, RANG_STUDIO, RANG_SITE, RANG_COLLECTION, RANG_FILM, RANG_SCENES = 1, 2, 3, 4, 5, 6, 7
MOTIF_COLLECTION_TMDB = re.compile(r"themoviedb\.org/collection/\d+")
MOTIF_FILM_ENTIER = re.compile(r"(^|[/\\])movies[/\\]", re.I)


def est_film_entier(scene: dict) -> bool:
    return any(MOTIF_FILM_ENTIER.search(f.get("path") or "") for f in scene.get("files") or [])


def cle_tag(nom: str) -> str:
    """Même comparaison des noms de tags que Bobine (M2 d'Ultron) : sans accents, casse ni ponctuation."""
    sans_accents = unicodedata.normalize("NFKD", nom or "").encode("ascii", "ignore").decode()
    return normaliser(sans_accents)


def _tags(groupe: dict) -> set[str]:
    return {cle_tag(str(t.get("name") or "")) for t in groupe.get("tags") or []}


def est_collection(groupe: dict, reglages: Reglages) -> bool:
    return cle_tag(reglages.tag_collection) in _tags(groupe) or \
        any(MOTIF_COLLECTION_TMDB.search(str(u)) for u in groupe.get("urls") or [])


def groupes_de_scene(scene: dict, reglages: Reglages, representant=None) -> list[dict]:
    """Collections Plex tirées des groupes de Stash (Bobine 1.4.0) : « Film: » si le groupe porte le tag Film,
    sinon « Scènes: » (au moins 2 scènes : M5 d'Ultron) ; « Collection: » sur le film entier d'un groupe rangé
    dans un groupe Collection ; un film présent seulement en parties y entre par sa première partie
    (`representant(id du groupe)` → scène qui représente le film ; D2 du 20/12/2026). Chaque entrée garde de quoi
    ordonner la collection et l'illustrer."""
    res = []
    for lien in scene.get("groups") or []:
        g = lien.get("group") or {}
        nom = str(g.get("name") or "").strip()
        if not g.get("id") or not nom or est_collection(g, reglages):
            continue
        film = cle_tag(reglages.tag_film) in _tags(g)
        if (g.get("scene_count") or 0) >= 2:
            prefixe, rang = (reglages.prefixe_film, RANG_FILM) if film else (reglages.prefixe_scenes, RANG_SCENES)
            res.append({"nom": prefixe + nom, "rang": rang, "ordre": ("groupe", str(g["id"])),
                        "image": g.get("front_image_path"), "groupe": (str(g["id"]), nom)})
        parents = [c.get("group") or {} for c in g.get("containing_groups") or []]
        parents = [cg for cg in parents if str(cg.get("name") or "").strip() and est_collection(cg, reglages)]
        if parents and (est_film_entier(scene) or lien.get("scene_index") == 0
                        or (representant and representant(str(g["id"])) == str(scene.get("id")))):
            for cg in parents:
                nom_c = str(cg["name"]).strip()
                res.append({"nom": reglages.prefixe_collection + nom_c, "rang": RANG_COLLECTION,
                            "groupe": (str(cg["id"]), nom_c),
                                "ordre": ("collection", str(cg["id"])), "image": cg.get("front_image_path")})
    return res


def prefixes_de_groupes(reglages: Reglages) -> tuple[str, ...]:
    """Préfixes des collections que stash-plex tire des groupes : les siennes, qu'il peut retirer d'une vidéo."""
    return tuple(p for p in (reglages.prefixe_film, reglages.prefixe_scenes, reglages.prefixe_collection) if p)


def collections_rangees(scene: dict, reglages: Reglages, performers_favoris: set[str], tags_favoris: set[str],
                        film: str | None = None, representant=None) -> list[tuple[str, int]]:
    """Collections voulues pour une scène avec leur rang, sans doublon, dans l'ordre voulu."""
    noms: list[tuple[str, int]] = []
    studio = scene.get("studio") or {}
    for p in scene.get("performers") or []:
        if str(p.get("id")) in performers_favoris and p.get("name"):
            noms.append((reglages.prefixe_performer + p["name"], RANG_PERFORMER))
    for t in scene.get("tags") or []:
        if str(t.get("id")) in tags_favoris and t.get("name"):
            noms.append((reglages.prefixe_tag + t["name"], RANG_TAG))
    if studio.get("name"):
        parent = (studio.get("parent_studio") or {}).get("name") or studio["name"]
        noms.append((reglages.prefixe_studio + parent, RANG_STUDIO))
        noms.append((reglages.prefixe_site + studio["name"], RANG_SITE))
    noms += [(x["nom"], x["rang"]) for x in groupes_de_scene(scene, reglages, representant)]
    if film:
        noms.append((reglages.prefixe_film + film, RANG_FILM))
    vus: set[str] = set()
    uniques = [(n, r) for n, r in noms if not (n in vus or vus.add(n))]
    return sorted(uniques, key=lambda x: x[1])          # tri stable : l'ordre de chaque rang est gardé


def collections(scene: dict, reglages: Reglages, performers_favoris: set[str], tags_favoris: set[str],
                film: str | None = None) -> list[str]:
    """Noms des collections voulues pour une scène, dans l'ordre voulu."""
    return [n for n, _ in collections_rangees(scene, reglages, performers_favoris, tags_favoris, film)]


def titre_de_tri(nom: str, rang: int) -> str:
    """Titre de tri (caché) d'une collection : « 1 Performer: X », « 3 Studio: Y »… (Plex trie l'onglet Collections
    par ce titre)."""
    return f"{rang} {nom}"


def rang_par_prefixe(titre: str, reglages: Reglages, tags_favoris_noms: set[str]) -> int | None:
    """Rang d'une collection existante d'après son titre (préfixes de stash-plex, ou nom d'un tag favori)."""
    for prefixe, rang in ((reglages.prefixe_performer, RANG_PERFORMER), (reglages.prefixe_studio, RANG_STUDIO),
                          (reglages.prefixe_site, RANG_SITE), (reglages.prefixe_collection, RANG_COLLECTION),
                          (reglages.prefixe_film, RANG_FILM), (reglages.prefixe_scenes, RANG_SCENES)):
        if prefixe and titre.startswith(prefixe):
            return rang
    if titre[len(reglages.prefixe_tag):] in tags_favoris_noms and titre.startswith(reglages.prefixe_tag):
        return RANG_TAG
    return None
