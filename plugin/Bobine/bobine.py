"""Bobine : propose de ranger en Groupes de Stash les scènes d'un même film.

Version 1.1.0 : lier à la main une scène manquante (onglet « Incomplets ») à une scène de Stash non reconnue :
opération « lier » — la scène entre dans le groupe au numéro de la scène manquante, l'adresse GEVI de l'épisode
s'ajoute à ses adresses, sa date est remplie si elle est vide (choix du 06/12/2026) ; annulable (retrait du groupe).

Version 1.4.0 : Film / Scènes (tag « Bobine : Film » ou « Bobine : Scènes » sur chaque groupe, choisi tout seul —
Film si le groupe a le film entier ou une fiche GEVI / IAFD — et modifiable sur la page ; un tag que Julien retire
n'est jamais remis) ; tag « Bobine : Collection », affiche et résumé TMDB des collections (réglage « Clé TMDB ») ;
recherche TMDB par titre des films entiers que Whisparr ne connaît pas (toujours à vérifier). Lus par stash-plex 0.13.0
pour les collections Plex Studio / Site / Collection / Film / Scènes.

Version 1.3.1 : nom de la collection pris sur le premier film qui le donne (Whisparr ne le donne pas toujours).

Version 1.3.0 : collections de films (choix de Julien du 20/12/2026). Whisparr (`/api/v3/movie`, réglages « Adresse de
Whisparr » et « Clé d'API de Whisparr ») dit à quelle collection TMDB appartient chaque film ; un film est présent quand
son fichier est celui d'une scène de Stash (chemin exact, sûr), ou quand un groupe de Stash porte son nom (en parties, à
vérifier). Au moins 2 films présents : proposition d'un groupe « Collection » (adresse TMDB de la collection) dont les
sous-groupes sont les groupes des films, dans l'ordre de la suite ; un film sans groupe reçoit le sien. Onglet
« Collections » sur la page (Créer / Compléter, Refuser, ordre modifiable), collections incomplètes, annulation. Les
groupes Collection ne sont jamais traités comme des films.

Version 1.2.3 : « Compléter les fiches des groupes (N) » ne repropose plus, à chaque calcul, les groupes dont un champ
reste vide faute de source (réalisateur, résumé ou pochette que ni GEVI ni IAFD n'ont) : ce qui manque encore après un
passage est retenu dans `fiches.json` (adresse GEVI, adresse IAFD, champs vides) ; le groupe revient si l'une change,
si un tag de ses scènes est à ajouter, ou au bout de 30 jours.

Version 1.0.0 : fiche du groupe remplie quand le film est connu (seulement les champs vides, choix du 06/12/2026) :
réalisateur et résumé de la fiche GEVI (sinon IAFD), adresses GEVI et IAFD ajoutées, tags = tous les tags des scènes
du groupe, pochettes ; à la création, quand Bobine complète un groupe, et par le bouton « Compléter les fiches des
groupes » (opération « fiches », ex-« pochettes ») pour les groupes existants.

Version 0.9.0 : pochette du groupe quand le film entier n'est pas dans Stash : avant et arrière de la fiche GEVI du
film, sinon la jaquette du scraper IAFD ; opération « pochettes » (bouton de la page) qui ajoute les pochettes aux
groupes existants qui n'en ont pas (jamais une pochette remplacée).

Version 0.8.2 : film entier trouvé sur GEVI : une scène qui partage au moins un acteur avec une scène de la fiche est
confirmée par son nom (page GEVI de l'épisode, même date) et compte alors comme retrouvée par la scène (sûre avec le
film entier) ; le rapprochement par les seuls acteurs ne sert plus qu'en dernier recours.

Version 0.8.1 : une scène manquante d'un groupe (fiche GEVI) est retrouvée dans Stash par son nom (celui de sa page
GEVI) et sa date ; elle est proposée en « Compléter » ce groupe (indice « GEVI (nom) », jamais sûr). Un groupe
existant se complète dès une scène.

Version 0.8.0 : groupes incomplets (onglet « Incomplets » de la page) : pour chaque groupe de Stash, les scènes de sa
fiche GEVI qui n'y sont pas (nom, studio, date, acteurs et photo lus sur la page GEVI de chaque épisode), ou, sans
fiche GEVI, les trous dans les numéros « Part N ».

Version 0.7.1 : après un recalcul, un film déjà créé revient en « Compléter » quand une scène nouvelle lui
appartient (avant, la page le cachait pour toujours) ; un groupe réuni à la main (studio différent) est retrouvé par
ses scènes et complété au lieu d'être recréé.

Version 0.7.0 : lien de la fiche GEVI du film sur la proposition (`adresse_gevi`) et de la page GEVI de chaque scène
(`gevi`) ; l'adresse GEVI du film est ajoutée aux adresses d'un groupe créé.

Version 0.6.0 : même titre chez deux studios du même réseau (même studio parent), numéros de partie sans
chevauchement → un seul film, au studio qui a le plus de scènes, toujours sûr ; réunion à la main sur la page
(« Réunir avec… », argument `avec` de l'opération creer) pour les autres cas.

Version 0.5.0 (étape 3) :
  - page « Regroupements » dans Stash (bobine.js) : propositions rangées par studio, création d'un film (scènes et
    positions choisies), création des propositions sûres d'un studio en un lot, refus mémorisés, annulation ;
  - opérations appelées par la page (runPluginOperation / runPluginTask, argument « mode ») : lire, calculer,
    creer (cle, scenes), creer_lot (studio), refuser (cle), ne_plus_refuser (cle), annuler (numero) ;
  - tâches de Stash gardées : « calculer (à blanc) », « créer le film de l'essai », « annuler la dernière création ».

Indices :
  - « Part N » / « Episode N » + même studio ............................ peut créer
  - « Scene N » / « Sc. N » + même studio (depuis 0.3.0) .................. peut créer
  - fiche IAFD (titre du film par le scraper IAFD de Stash) ............. peut créer
  - film entier du dossier « movies/ », même titre, position 0 ........... complète une proposition (et réunit
    les studios quand il est partagé)
  - GEVI : film de l'épisode et numéro de scène (pages GEVI) ............. peut créer ; sûr seulement avec le
    film entier (scènes au titre sans rapport, ex. « Untel Impales Untel » dans « Titre du film »)
  - GEVI par recherche du titre d'un film entier, scènes retrouvées par les noms des acteurs ... jamais sûr

Garde-fous des écritures : réglage « Autoriser les écritures » faux par défaut ; sauvegarde de la base de Stash
(backupDatabase) avant la première écriture de chaque calcul ; revérification anti-doublon juste avant la création ;
ajout seulement (les groupes déjà posés sur une scène sont gardés) ; journal `creations.json` ; annulation limitée
à ce que Bobine a créé et que personne n'a modifié. Les refus (`refus.json`) ne touchent pas Stash.

Bibliothèque standard seule (le script tourne dans le conteneur de Stash, comme PlexSync 2).
Stash lance le script avec, sur l'entrée standard, un JSON : {"server_connection": {...}, "args": {...}}.
"""

from __future__ import annotations

import base64
import html
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

VERSION = "1.4.0"
ID_PLUGIN = "Bobine"
DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER_PROPOSITIONS = os.path.join(DOSSIER, "propositions.json")
FICHIER_CACHE = os.path.join(DOSSIER, "cache.json")
FICHIER_CREATIONS = os.path.join(DOSSIER, "creations.json")
FICHIER_REFUS = os.path.join(DOSSIER, "refus.json")
# Fiches de groupes essayées sans tout trouver (1.2.3) : pas reproposées tant que rien ne change, 30 jours au plus.
FICHIER_FICHES = os.path.join(DOSSIER, "fiches.json")

SEUIL_ABANDON = 30            # moins de 30 films : pas de page (choix de Julien, porte 2)
NB_EXEMPLES = 30
UA_NAVIGATEUR = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
CACHE_JOURS = 30
CACHE_ABSENCE_JOURS = 7
PAUSE_EXTERNE = 1.0           # 1 requête par seconde au plus vers une source externe
TAILLE_PAGE = 1000

# ---------------------------------------------------------------------------------------------------------
# Journal et progression (protocole de Stash : \x01 + niveau + \x02 + message ; niveau « p » = progression)


def journal(niveau: str, texte: str) -> None:
    sys.stderr.write(f"\x01{niveau}\x02{texte}\n")
    sys.stderr.flush()


def progression(fraction: float) -> None:
    journal("p", f"{max(0.0, min(1.0, fraction)):.3f}")


# ---------------------------------------------------------------------------------------------------------
# Règles de titre (« Part N » : copie de stash-plex app/fiche.py ; test commun dans tests/test_bobine.py)

MOTS_PARTIE = r"part|pt\.?|partie|chapter|chapitre|episode|ep\.?"
MOTIF_PARTIE = re.compile(
    r"^(?P<base>.+?)[\s:,\-–—(]*\b(?P<mot>" + MOTS_PARTIE + r")\s*(?P<num>\d+|[IVX]+)\b\)?\s*$", re.I)
MOTS_SERIE = {"episode", "ep", "ep."}
# « Titre Scene 2 », « Titre 1, Scene 5 », « Titre, Sc. 6-1: … » : peut créer depuis 0.3.0.
MOTIF_SCENE = re.compile(r"^(?P<base>.+?)[\s:,\-–—(]*\b(?:scene|sc\.?)\s*(?P<num>\d+)(?:-\d+)?\b.*$", re.I)
ROMAINS = {"I": 1, "V": 5, "X": 10}
MOTIF_ANNEE = re.compile(r"\(\s*(?:19|20)\d{2}\s*\)")
MOTIF_IAFD = re.compile(r"^https?://(?:www\.)?iafd\.com/title\.rme/", re.I)
MOTIF_GEVI = re.compile(r"^https?://(?:www\.)?gayeroticvideoindex\.com/", re.I)


def titre_de_base(titre: str | None) -> str | None:
    """« Titre Part 2 » → « Titre » ; None sans numéro de partie ou si la base fait moins de 3 caractères."""
    m = MOTIF_PARTIE.match((titre or "").strip())
    if not m:
        return None
    base = m.group("base").strip(" -–—:,(")
    return base if len(base) >= 3 else None


def numero_partie(titre: str | None) -> int | None:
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


def est_serie(titre: str | None) -> bool:
    """« … Episode 3 » ou « … Ep. 3 » : peut-être une série, pas un film."""
    m = MOTIF_PARTIE.match((titre or "").strip())
    return bool(m) and m.group("mot").lower() in MOTS_SERIE


def base_scene(titre: str | None) -> tuple[str, int] | None:
    """« Titre Scene 2 » → (« Titre », 2) ; le numéro de volume est gardé (« Titre 5 » ≠ « Titre 23 »)."""
    m = MOTIF_SCENE.match((titre or "").strip())
    if not m:
        return None
    base = m.group("base").strip(" -–—:,(").strip()
    return (base, int(m.group("num"))) if len(base) >= 3 else None


def normaliser(titre: str | None) -> str:
    """Pour comparer deux titres : sans année entre parenthèses, accents, ponctuation, casse ni espaces doubles ;
    « & » vaut « and »."""
    t = MOTIF_ANNEE.sub(" ", titre or "").replace("&", " and ")
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+", " ", t.lower()).split())


def adresse(scene: dict, motif: re.Pattern) -> str | None:
    return next((str(u) for u in scene.get("urls") or [] if motif.match(str(u))), None)


def est_film_entier(scene: dict) -> bool:
    return any(re.search(r"(^|[/\\])movies[/\\]", f.get("path") or "", re.I) for f in scene.get("files") or [])


def duree(scene: dict) -> float:
    return max((float(f.get("duration") or 0) for f in scene.get("files") or []), default=0.0)


def proches(a: float, b: float) -> bool:
    """Durées à moins de 5 % l'une de l'autre."""
    return bool(a and b and abs(a - b) / max(a, b) < 0.05)


# ---------------------------------------------------------------------------------------------------------
# Connexions


class Injoignable(Exception):
    pass


class Refus(Exception):
    """Écriture refusée par un garde-fou ; le message dit pourquoi."""


def graphql(url: str, entetes: dict, texte: str, variables: dict | None = None, delai: int = 20) -> dict:
    corps = json.dumps({"query": texte, "variables": variables or {}}).encode()
    derniere = None
    for essai in range(2):
        try:
            req = urllib.request.Request(url, data=corps, headers=entetes)
            with urllib.request.urlopen(req, timeout=delai) as r:
                donnees = json.load(r)
            if donnees.get("errors"):
                raise Injoignable(str(donnees["errors"])[:300])
            return donnees.get("data") or {}
        except (urllib.error.URLError, OSError, ValueError) as e:
            derniere = e
            time.sleep(1 + essai)
    raise Injoignable(str(derniere)[:300])


class Connexion:
    """Client GraphQL de Stash. `requete` lit seulement ; `ecrire` est la seule porte vers une mutation."""

    def __init__(self, server_connection: dict):
        schema = server_connection.get("Scheme", "http")
        hote = server_connection.get("Host") or "localhost"
        if hote == "0.0.0.0":
            hote = "localhost"
        self.base = f"{schema}://{hote}:{server_connection.get('Port', 9999)}"
        self.url = f"{self.base}/graphql"
        self.entetes = {"Content-Type": "application/json"}
        cookie = server_connection.get("SessionCookie") or {}
        if cookie.get("Name"):
            self.entetes["Cookie"] = f"{cookie['Name']}={cookie.get('Value', '')}"
        self.ecritures_autorisees = False

    def requete(self, texte: str, variables: dict | None = None) -> dict:
        if texte.lstrip().lower().startswith("mutation"):
            raise ValueError("lecture seulement : passer par Connexion.ecrire")
        return graphql(self.url, self.entetes, texte, variables, delai=60)

    def ecrire(self, texte: str, variables: dict | None = None) -> dict:
        if not self.ecritures_autorisees:
            raise Refus("« Autoriser les écritures » n'est pas coché dans les réglages de Bobine")
        journal("i", f"Bobine : écriture — {texte.split('(')[0].split()[-1]} {json.dumps(_court(variables))}")
        return graphql(self.url, self.entetes, texte, variables, delai=120)

    def image(self, chemin: str) -> str | None:
        """Image servie par Stash (capture d'une scène), en adresse de données base64."""
        try:
            req = urllib.request.Request(self.base + chemin, headers={k: v for k, v in self.entetes.items()
                                                                       if k == "Cookie"})
            with urllib.request.urlopen(req, timeout=30) as r:
                corps, type_ = r.read(), r.headers.get_content_type() or "image/jpeg"
        except (urllib.error.URLError, OSError):
            return None
        if not corps or not type_.startswith("image/"):
            return None
        return f"data:{type_};base64,{base64.b64encode(corps).decode()}"


def _court(variables: dict | None) -> dict:
    """Variables d'une écriture pour le journal, sans les images."""
    def couper(v):
        if isinstance(v, dict):
            return {k: ("<image>" if "image" in k and v[k] else couper(x)) for k, x in v.items()}
        return v
    return couper(variables or {})


# ---------------------------------------------------------------------------------------------------------
# Fichiers du plugin (cache, propositions, journal des créations)


def lire_json(chemin: str, defaut):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def ecrire_json(chemin: str, valeur, indent: int | None = None) -> None:
    temporaire = chemin + ".tmp"
    with open(temporaire, "w", encoding="utf-8") as f:
        json.dump(valeur, f, ensure_ascii=False, indent=indent)
    os.replace(temporaire, chemin)


class Cache:
    """Réponses des sources externes : gardées 30 jours, absence 7 jours."""

    def __init__(self, chemin: str | None = None):
        self.chemin = chemin or FICHIER_CACHE
        self.valeurs = lire_json(self.chemin, {})

    def lire(self, cle: str, absence_jours: int | None = None):
        v = self.valeurs.get(cle)
        if not v:
            return None
        jours = CACHE_JOURS if v.get("valeur") else (absence_jours or CACHE_ABSENCE_JOURS)
        if time.time() - v.get("t", 0) > jours * 86400:
            return None
        return v

    def ecrire(self, cle: str, valeur) -> None:
        self.valeurs[cle] = {"t": time.time(), "valeur": valeur}

    def enregistrer(self) -> None:
        ecrire_json(self.chemin, self.valeurs)


# ---------------------------------------------------------------------------------------------------------
# Requêtes Stash

REQ_VERSION = "query { version { version } }"
REQ_REGLAGES = "query R($p: [ID!]) { configuration { plugins(include: $p) } }"
REQ_SCENES = (
    "query Scenes($p: Int!, $n: Int!) { findScenes(filter: {page: $p, per_page: $n, sort: \"id\", direction: ASC})"
    " { count scenes { id title date studio { id name parent_studio { id name } } urls files { path duration }"
    " groups { group { id name } scene_index } performers { name } tags { id } } } }"
)
REQ_GROUPES = ("query { findGroups(filter: {per_page: -1}) { groups { id name urls studio { id name }"
               " front_image_path back_image_path director synopsis tags { id }"
               " sub_groups { group { id } description } } } }")
REQ_GROUPE_COLLECTION = ("query G($id: ID!) { findGroup(id: $id) { id name urls"
                         " sub_groups { group { id } description } } }")
REQ_GROUPE_URL = "query GroupeURL($u: String!) { scrapeGroupURL(url: $u) { name } }"
REQ_GROUPE_URL_COMPLET = ("query GroupeURL($u: String!) { scrapeGroupURL(url: $u) { name duration date director"
                          " synopsis urls front_image back_image } }")
REQ_GROUPE_FICHE = ("query G($id: ID!) { findGroup(id: $id) { id name front_image_path back_image_path director"
                    " synopsis urls tags { id } } }")
REQ_GROUPE = ("query G($id: ID!) { findGroup(id: $id) { id name studio { id } scene_count"
              " scenes { id } } }")
REQ_GROUPES_NOM = ("query N($n: String!) { findGroups(group_filter: {name: {value: $n, modifier: EQUALS}},"
                   " filter: {per_page: -1}) { groups { id name studio { id } } } }")
REQ_GROUPES_SCENE = "query S($id: ID!) { findScene(id: $id) { id groups { group { id } scene_index } } }"
REQ_SCENE_LIEN = "query S($id: ID!) { findScene(id: $id) { id title date urls groups { group { id } scene_index } } }"
MUT_SAUVEGARDE = "mutation { backupDatabase(input: {download: false}) }"
MUT_GROUPE = "mutation C($i: GroupCreateInput!) { groupCreate(input: $i) { id name } }"
MUT_SCENE = "mutation U($i: SceneUpdateInput!) { sceneUpdate(input: $i) { id } }"
MUT_DETRUIRE = "mutation D($i: GroupDestroyInput!) { groupDestroy(input: $i) }"
MUT_FICHE = "mutation P($i: GroupUpdateInput!) { groupUpdate(input: $i) { id } }"


def lire_scenes(stash: Connexion, part_progression: float = 0.4) -> list[dict]:
    scenes, page = [], 1
    while True:
        r = stash.requete(REQ_SCENES, {"p": page, "n": TAILLE_PAGE}).get("findScenes") or {}
        lot = r.get("scenes") or []
        scenes.extend(lot)
        total = r.get("count") or len(scenes) or 1
        progression(part_progression * min(1.0, len(scenes) / total))
        if len(lot) < TAILLE_PAGE:
            return scenes
        page += 1


def lire_reglages(stash: Connexion) -> dict:
    try:
        tout = stash.requete(REQ_REGLAGES, {"p": [ID_PLUGIN]}).get("configuration", {}).get("plugins") or {}
    except Injoignable:
        return {}
    return tout.get(ID_PLUGIN) or {}


def nom_groupe_par_url(stash: Connexion, cache: Cache, prefixe: str, url: str, etat: dict) -> str | None:
    """Nom du film par le scraper de groupe de Stash sur une adresse (IAFD, GEVI) ; rien n'est enregistré."""
    cle = f"{prefixe}:{url}"
    v = cache.lire(cle)
    if v is not None:
        return v["valeur"] or None
    time.sleep(PAUSE_EXTERNE)
    etat["appels"] += 1
    try:
        nom = str((stash.requete(REQ_GROUPE_URL, {"u": url}).get("scrapeGroupURL") or {}).get("name") or "").strip()
    except Injoignable:
        etat["erreurs"] += 1
        return None                                   # pas mis en cache : nouvel essai au prochain calcul
    if "invalid or outdated" in nom.lower():
        nom = ""
    cache.ecrire(cle, nom)
    return nom or None


def titre_iafd(stash: Connexion, cache: Cache, url: str, etat: dict) -> str | None:
    """Titre de la fiche IAFD : quand il diffère de celui de la scène, c'est le film auquel elle appartient."""
    return nom_groupe_par_url(stash, cache, "iafd", url, etat)


# ---------------------------------------------------------------------------------------------------------
# Calcul des propositions (pur : aucun appel réseau, c'est ce que testent les tests)


def resume_scene(s: dict, indice: str, numero: int | None = None) -> dict:
    return {
        "id": str(s["id"]), "titre": s.get("title") or "", "date": s.get("date") or "",
        "duree": round(duree(s)), "indice": indice, "numero": numero,
        "serie": est_serie(s.get("title")), "doublon": False,
        "groupes": [g["group"]["name"] for g in s.get("groups") or [] if g.get("group")],
        "studio": (s.get("studio") or {}).get("name") or "",
        "gevi": adresse(s, MOTIF_GEVI),
        "tags": [str(x["id"]) for x in s.get("tags") or []],
    }


def video_gevi(scene: dict) -> str | None:
    """Numéro du film GEVI quand l'adresse de la scène est déjà une fiche de film (« …/video/N »)."""
    m = re.search(r"/video/(\d+)", adresse(scene, MOTIF_GEVI) or "")
    return m.group(1) if m else None


def marquer_doublons(liste: list[dict]) -> None:
    """Doublon possible : même studio, même numéro (ou même titre sans numéro) et durées à moins de 5 % ; la 1re
    reste. Deux versions d'une même scène chez deux studios entrent toutes les deux (choix du 05/12/2026)."""
    vus: dict[object, dict] = {}
    for sc in liste:
        numero = sc["numero"] if sc["numero"] is not None else ("titre", normaliser(sc["titre"]))
        cle = (sc.get("studio") or "", numero)
        if cle in vus and proches(vus[cle]["duree"], sc["duree"]):
            sc["doublon"] = True
            continue
        vus.setdefault(cle, sc)


def numeros(paquet: dict) -> set[int] | None:
    """Numéros de partie d'un paquet ; None si une scène n'a pas de numéro (réunion automatique impossible)."""
    nums = [sc["numero"] for sc in paquet["scenes"].values()]
    if not nums or any(n is None for n in nums):
        return None
    return set(nums) if len(set(nums)) == len(nums) else None


def calculer(scenes: list[dict], groupes: list[dict], titres_iafd: dict[str, str],
             gevi: dict[str, dict] | None = None) -> list[dict]:
    """Propositions à partir des scènes, des groupes existants, des titres IAFD déjà lus (id de scène → titre) et des
    films GEVI (id de scène → {titre, numero, indice « gevi » ou « gevi_acteurs »})."""
    par_id = {str(s["id"]): s for s in scenes}
    films_entiers: dict[str, dict] = {}
    for s in scenes:
        if est_film_entier(s) and normaliser(s.get("title")):
            films_entiers.setdefault(normaliser(s.get("title")), s)

    paquets: dict[tuple[str, str], dict] = {}

    def paquet(studio: dict, titre: str) -> dict:
        cle = (str(studio["id"]), normaliser(titre))
        return paquets.setdefault(cle, {"titre": titre.strip(), "studio": {"id": str(studio["id"]),
                                         "name": studio.get("name") or ""}, "scenes": {}, "indices": set(),
                                         "reseau": str((studio.get("parent_studio") or {}).get("id") or "")})

    for s in scenes:
        if est_film_entier(s) or not s.get("studio"):
            continue
        base = titre_de_base(s.get("title"))
        if base:
            p = paquet(s["studio"], base)
            p["scenes"][str(s["id"])] = resume_scene(s, "part", numero_partie(s.get("title")))
            p["indices"].add("part")
            continue
        bs = base_scene(s.get("title"))
        if bs:
            p = paquet(s["studio"], bs[0])
            p["scenes"][str(s["id"])] = resume_scene(s, "scene", bs[1])
            p["indices"].add("scene")
            continue
        g = (gevi or {}).get(str(s["id"]))
        if g and g.get("groupe"):
            # Retrouvée par son nom pour un groupe incomplet : rangée au studio et au nom de ce groupe.
            gr = g["groupe"]
            p = paquet({"id": gr.get("studio_id") or "", "name": gr.get("studio") or ""}, gr["name"])
            p["scenes"][str(s["id"])] = resume_scene(s, g["indice"], g.get("numero"))
            p["indices"].add(g["indice"])
            continue
        if g and normaliser(g.get("titre")):
            p = paquet(s["studio"], g["titre"])
            p["scenes"][str(s["id"])] = resume_scene(s, g["indice"], g.get("numero"))
            p["indices"].add(g["indice"])
            continue
        film = titres_iafd.get(str(s["id"]))
        if film and normaliser(film) and normaliser(film) != normaliser(s.get("title")):
            p = paquet(s["studio"], film)
            p["scenes"].setdefault(str(s["id"]), resume_scene(s, "iafd"))
            p["indices"].add("iafd")

    # Film entier partagé par plusieurs studios : même film, une seule proposition (choix du 05/12/2026),
    # au studio du film entier s'il en a un, sinon à celui qui a le plus de scènes.
    par_titre: dict[str, list[tuple[str, str]]] = {}
    for cle in paquets:
        par_titre.setdefault(cle[1], []).append(cle)
    for titre, cles in par_titre.items():
        entier = films_entiers.get(titre)
        if not entier or len(cles) < 2:
            continue
        studio_entier = str((entier.get("studio") or {}).get("id") or "")
        cles.sort(key=lambda c: (c[0] != studio_entier, -len(paquets[c]["scenes"])))
        garde = paquets[cles[0]]
        if entier.get("studio") and cles[0][0] != studio_entier:
            garde["studio"] = {"id": studio_entier, "name": entier["studio"].get("name") or ""}
        for c in cles[1:]:
            autre = paquets.pop(c)
            garde["scenes"].update({k: v for k, v in autre["scenes"].items() if k not in garde["scenes"]})
            garde["indices"] |= autre["indices"]
        garde["indices"].add("studios_reunis")
        if cles[0][0] != str(garde["studio"]["id"]):
            paquets[(str(garde["studio"]["id"]), titre)] = paquets.pop(cles[0])

    # Même titre chez deux studios du même réseau (même studio parent dans Stash), numéros de partie sans
    # chevauchement : un seul film (choix du 06/12/2026), au studio qui a le plus de scènes ; reste sûr.
    par_titre = {}
    for cle in paquets:
        par_titre.setdefault(cle[1], []).append(cle)
    for titre, cles in par_titre.items():
        if len(cles) < 2:
            continue
        par_reseau: dict[str, list[tuple[str, str]]] = {}
        for c in cles:
            if paquets[c]["reseau"]:
                par_reseau.setdefault(paquets[c]["reseau"], []).append(c)
        for groupe_cles in par_reseau.values():
            if len(groupe_cles) < 2:
                continue
            groupe_cles.sort(key=lambda c: (-len(paquets[c]["scenes"]), paquets[c]["studio"]["name"]))
            garde = paquets[groupe_cles[0]]
            pris = numeros(garde)
            if pris is None:
                continue
            for c in groupe_cles[1:]:
                autres = numeros(paquets[c])
                if autres is None or autres & pris:
                    continue
                autre = paquets.pop(c)
                garde["scenes"].update(autre["scenes"])
                garde["indices"] |= autre["indices"] | {"studios_reunis", "meme_reseau"}
                pris |= autres

    index_groupes = {}
    for g in groupes:
        index_groupes.setdefault((str((g.get("studio") or {}).get("id") or ""), normaliser(g.get("name"))), g)

    propositions = []
    for (studio_id, cle_titre), p in sorted(paquets.items(), key=lambda kv: (kv[1]["studio"]["name"], kv[0][1])):
        entier = films_entiers.get(cle_titre)
        liste = sorted(p["scenes"].values(), key=lambda x: (x["numero"] is None, x["numero"] or 0, x["date"], x["id"]))
        marquer_doublons(liste)
        # Positions : film entier 0, parties = leur numéro, scènes sans numéro ensuite (ordre de date).
        suivante = max([sc["numero"] or 0 for sc in liste] + [0]) + 1
        for sc in liste:
            if sc["numero"] is not None:
                sc["position"] = sc["numero"]
            else:
                sc["position"], suivante = suivante, suivante + 1
        if entier:
            fe = resume_scene(entier, "film_entier")
            fe["position"], fe["film_entier"] = 0, True
            liste.insert(0, fe)
            p["indices"].add("film_entier")
        # Groupe existant du même studio, ou sans studio (posé à la main) : on le complète.
        existant = index_groupes.get((studio_id, cle_titre)) or index_groupes.get(("", cle_titre))
        if not existant:
            # Groupe du même titre qui contient déjà une de ces scènes, quel que soit son studio (réunion à la main,
            # groupe posé à la main) : on le complète au lieu d'en créer un second.
            existant = next((g["group"] for sc in liste for g in par_id.get(sc["id"], {}).get("groups") or []
                             if g.get("group") and normaliser(g["group"].get("name")) == cle_titre), None)
        # Seuil : 2 scènes, ou 1 scène + le film entier ; une seule suffit pour compléter un groupe existant.
        if len([sc for sc in liste if not sc["doublon"]]) < (1 if existant else 2):
            continue
        # Fiche GEVI du film : celle que citent le plus de scènes (pages d'épisode lues, recherche du film entier,
        # ou adresse « video/N » déjà posée sur une scène).
        videos: dict[str, int] = {}
        for sc in liste:
            v = ((gevi or {}).get(sc["id"]) or {}).get("video") or video_gevi(par_id.get(sc["id"], {}))
            if v:
                videos[str(v)] = videos.get(str(v), 0) + 1
        video = max(videos, key=lambda v: (videos[v], v)) if videos else None
        mode = "nouveau"
        if existant:
            liste = [sc for sc in liste if existant["name"] not in sc["groupes"]]
            if not liste:
                continue                               # déjà complet
            mode = "completer"
        # « Episode » : sûr quand le film entier du même titre existe (choix du 05/12/2026).
        serie = any(sc["serie"] for sc in liste) and not entier
        # GEVI : sûr seulement avec le film entier ; retrouvé par les acteurs : jamais sûr (choix du 05/12/2026).
        gevi_seul = (not entier and bool(p["indices"] & {"gevi", "gevi_acteurs", "gevi_nom"})
                     and not p["indices"] & {"part", "scene", "iafd"})
        douteux = gevi_seul or bool(p["indices"] & {"gevi_acteurs", "gevi_nom"})
        propositions.append({
            "cle": f"{studio_id}|{cle_titre}",
            "titre": entier.get("title").strip() if entier else p["titre"],
            "studio": p["studio"],
            "mode": mode,
            "groupe_existant": {"id": str(existant["id"]), "name": existant["name"]} if existant else None,
            "indices": sorted(p["indices"]),
            "sure": not serie and not douteux and not any(sc["doublon"] for sc in liste),
            "film_entier": {"id": str(entier["id"]), "titre": entier.get("title") or ""} if entier else None,
            "adresse_iafd": next((adresse(s, MOTIF_IAFD) for s in scenes if str(s["id"]) in p["scenes"]
                                  and p["scenes"][str(s["id"])]["indice"] == "iafd" and adresse(s, MOTIF_IAFD)),
                                 None),
            "adresse_gevi": f"{GEVI}video/{video}" if video else None,
            "scenes": liste,
        })
    return propositions


GEVI = "https://gayeroticvideoindex.com/"
# Liens GEVI : entre apostrophes ou guillemets, relatifs (« video/12345 ») ou absolus (page réelle vue le 05/12/2026).
MOTIF_LIEN_FILM_GEVI = re.compile(r"""href=['"](?:https?://(?:www\.)?gayeroticvideoindex\.com)?/?video/(\d+)['"]""", re.I)
MOTIF_TITRE_GEVI = re.compile(r"<title>\s*(.*?)\s*:\s*Gay Erotic Video Index\s*</title>", re.I | re.S)
MOTIF_SCENE_OU_EPISODE_GEVI = re.compile(
    r"""Scene\s+(?P<num>\d+)\s*:"""
    r"""|href=['"](?:https?://(?:www\.)?gayeroticvideoindex\.com)?/?episode/(?P<ep>\d+)['"]"""
    r"""|href=['"](?:https?://(?:www\.)?gayeroticvideoindex\.com)?/?performer/\d+['"][^>]*>\s*(?:<span[^>]*>)?"""
    r"""(?P<acteur>[^<]{2,80})<""", re.I)
MOTIF_RESULTAT_GEVI = re.compile(
    r"""href=['"](?:https?://(?:www\.)?gayeroticvideoindex\.com)?/?video/(\d+)['"][^>]*>\s*(?:<[^>]+>\s*)*([^<]{2,200})<""",
    re.I)
FICHIER_EXEMPLE_GEVI = os.path.join(DOSSIER, "gevi-exemple.html")
FICHIER_EXEMPLE_RECHERCHE = os.path.join(DOSSIER, "gevi-recherche-exemple.txt")
# En-têtes d'un appel fait par la page de recherche elle-même (jQuery / DataTables).
ENTETES_RECHERCHE = {"Accept": "application/json, text/javascript, */*; q=0.01", "X-Requested-With": "XMLHttpRequest",
                     "Referer": "https://gayeroticvideoindex.com/search"}


def page_gevi(url: str, delai: int = 20, donnees: dict | None = None, entetes: dict | None = None) -> str:
    """Page GEVI lue directement (aucun scraper de Stash ne lit le film d'un épisode). Le contenu est dans la page ;
    l'avertissement « 18 ans » ne fait que le masquer à l'affichage."""
    corps = urllib.parse.urlencode(donnees).encode() if donnees else None
    req = urllib.request.Request(url, data=corps, headers={"User-Agent": UA_NAVIGATEUR, "Accept": "text/html",
                                                           **(entetes or {})})
    with urllib.request.urlopen(req, timeout=delai) as r:
        return r.read(2_000_000).decode("utf-8", "replace")


def lire_page(cache: Cache, cle: str, url: str, etat: dict, analyser, lire=None):
    """Lit une page GEVI (1 par seconde), l'analyse, garde le résultat 30 jours (absence 7 jours)."""
    v = cache.lire(cle)
    if v is not None:
        return v["valeur"] or None
    time.sleep(PAUSE_EXTERNE)
    etat["appels"] += 1
    try:
        html = (lire or page_gevi)(url)
    except (urllib.error.URLError, OSError, ValueError) as e:
        etat["erreurs"] += 1
        etat.setdefault("derniere_erreur", str(e)[:120])
        return None
    valeur = analyser(html)
    if not valeur and not etat.get("exemple_garde"):
        etat["exemple_garde"] = url
        try:
            with open(FICHIER_EXEMPLE_GEVI, "w", encoding="utf-8") as f:
                f.write(f"<!-- {url} -->\n{html}")
        except OSError:
            pass
    cache.ecrire(cle, valeur)
    return valeur or None


def film_d_episode(html: str) -> str:
    """Numéro du film (« video/N ») cité sur une page d'épisode."""
    m = MOTIF_LIEN_FILM_GEVI.search(html)
    return m.group(1) if m else ""


def fiche_film(html: str) -> dict | str:
    """Titre du film, numéro de scène de chaque épisode et acteurs de chaque scène, lus sur la page du film."""
    m = MOTIF_TITRE_GEVI.search(html)
    titre = " ".join(m.group(1).split()) if m else ""
    scenes, acteurs, numero = {}, {}, None
    for x in MOTIF_SCENE_OU_EPISODE_GEVI.finditer(html):
        if x.group("num"):
            numero = int(x.group("num"))
            acteurs.setdefault(str(numero), [])
        elif x.group("ep") and numero is not None and x.group("ep") not in scenes:
            scenes[x.group("ep")] = numero
        elif x.group("acteur") and numero is not None:
            nom = " ".join(x.group("acteur").split())
            if nom not in acteurs[str(numero)]:
                acteurs[str(numero)].append(nom)
    return {"titre": titre, "scenes": scenes, "acteurs": acteurs} if titre else ""


MOTIF_H1 = re.compile(r"<h1\b[^>]*>(.*?)</h1>", re.I | re.S)
MOTIF_SOCIETE_GEVI = re.compile(r"""href=['"](?:https?://(?:www\.)?gayeroticvideoindex\.com)?/?company/\d+['"][^>]*>\s*([^<]{1,120})<""", re.I)
MOTIF_DATE_GEVI = re.compile(r"Date:\s*(?:</span>)?\s*(\d{4}-\d{2}-\d{2})", re.I)
MOTIF_ACTEUR_GEVI = re.compile(
    r"""href=['"](?:https?://(?:www\.)?gayeroticvideoindex\.com)?/?performer/\d+['"][^>]*>\s*(?:<span[^>]*>)?([^<]{2,80})<""", re.I)


def fiche_episode(html: str) -> dict | str:
    """Page GEVI d'un épisode : nom de la scène (titre de la page de l'épisode), studio, date,
    acteurs. Vu le 06/12/2026 : le nom est le dernier <h1> de la page (le premier est le bandeau du site)."""
    titres = [" ".join(re.sub(r"<[^>]+>", " ", x).split()) for x in MOTIF_H1.findall(html)]
    titres = [x for x in titres if x and "online episode" not in x.lower() and "gay erotic video index" not in x.lower()]
    nom = titres[-1] if titres else ""
    if not nom:
        m = MOTIF_TITRE_GEVI.search(html)
        nom = " ".join(m.group(1).split()) if m else ""
    if not nom:
        return ""
    debut = html.find(nom.split()[0]) if nom.split() else 0
    reste = html[max(0, debut):]
    societe = MOTIF_SOCIETE_GEVI.search(reste)
    date = MOTIF_DATE_GEVI.search(reste)
    acteurs = []
    for a in MOTIF_ACTEUR_GEVI.findall(reste):
        a = " ".join(re.sub(r"\(sc\)", " ", a, flags=re.I).split())
        if a not in acteurs:
            acteurs.append(a)
    return {"nom": nom, "studio": " ".join(societe.group(1).split()) if societe else "",
            "date": date.group(1) if date else "", "acteurs": acteurs}


MOTIF_POCHETTE_GEVI = re.compile(r"""image=['"](images/Covers/[^'"]*?video(\d+)(b?)\.jpg)['"]""", re.I)


MOTIF_REALISATEUR_GEVI = re.compile(r"""href=['"](?:https?://(?:www\.)?gayeroticvideoindex\.com)?/?director/\d+['"][^>]*>\s*([^<]{2,80})<""", re.I)


def texte_html(fragment: str) -> str:
    sans = re.sub(r"<br\s*/?>|</p>", "\n", fragment, flags=re.I)
    sans = re.sub(r"<[^>]+>", " ", sans)
    lignes = [" ".join(html.unescape(x).split()) for x in sans.split("\n")]
    return "\n\n".join(x for x in lignes if x)


def details_film(html: str) -> dict | str:
    """Page GEVI d'un film (vu le 06/12/2026) : pochettes (attribut image='images/Covers/<n>/video<N>.jpg', …b.jpg
    pour l'arrière), réalisateurs (« Production Credits », liens director/N), résumé (paragraphes qui suivent
    « Description source: », avant la liste des scènes)."""
    res: dict = {}
    for chemin, _num, b in MOTIF_POCHETTE_GEVI.findall(html):
        res.setdefault("arriere" if b else "avant", GEVI + chemin)
    debut = html.find("Production Credits")
    if debut >= 0:
        bloc = html[debut:debut + 3000]
        fin = bloc.find("<section")
        noms_r = []
        for n in MOTIF_REALISATEUR_GEVI.findall(bloc[:fin] if fin > 0 else bloc):
            n = " ".join(n.split())
            if n not in noms_r:
                noms_r.append(n)
        if noms_r:
            res["realisateurs"] = noms_r
    debut = html.find("Description source")
    if debut >= 0:
        bloc = html[debut:]
        fin = min([i for i in (bloc.find("<!-- scenes"), bloc.find('id="scenes"'), bloc.find("Scene source")) if i > 0]
                  or [len(bloc)])
        paras = re.findall(r"<p\b[^>]*class=['\"]mb-2['\"][^>]*>(.*?)(?=<p\b|</div>)", bloc[:fin], re.S | re.I)
        resume = "\n\n".join(x for x in (texte_html(p_) for p_ in paras) if x)
        if resume:
            res["resume"] = resume
    return res if res else ""


def details_gevi(cache: Cache, video: str, etat: dict, lire=None) -> dict | None:
    return lire_page(cache, f"gevi-details1:{video}", f"{GEVI}video/{video}", etat, details_film, lire)


def image_externe(url: str, lire_octets=None) -> str | None:
    """Image d'un site externe (pochette GEVI) en adresse de données base64 ; None si illisible ou trop lourde."""
    try:
        if lire_octets:
            corps, type_ = lire_octets(url)
        else:
            time.sleep(PAUSE_EXTERNE)
            req = urllib.request.Request(url, headers={"User-Agent": UA_NAVIGATEUR, "Referer": GEVI,
                                                       "Accept": "image/*"})
            with urllib.request.urlopen(req, timeout=30) as r:
                corps, type_ = r.read(8_000_001), r.headers.get_content_type() or "image/jpeg"
    except (urllib.error.URLError, OSError, ValueError):
        return None
    if not corps or len(corps) > 8_000_000 or not str(type_).startswith("image/"):
        return None
    return f"data:{type_};base64,{base64.b64encode(corps).decode()}"


def video_du_groupe(groupe: dict, scenes_du_groupe: list[dict], correspondances: dict) -> str | None:
    """Fiche GEVI d'un groupe : son adresse « video/N », sinon celle que citent le plus ses scènes."""
    for u in groupe.get("urls") or []:
        m = re.search(r"gayeroticvideoindex\.com/video/(\d+)", str(u))
        if m:
            return m.group(1)
    votes: dict[str, int] = {}
    for s in scenes_du_groupe:
        v = (correspondances.get(str(s["id"])) or {}).get("video") or video_gevi(s)
        if v:
            votes[str(v)] = votes.get(str(v), 0) + 1
    return max(votes, key=lambda v: (votes[v], v)) if votes else None


def episode_gevi(cache: Cache, episode: str, etat: dict, lire=None) -> dict | None:
    return lire_page(cache, f"gevi-episode1:{episode}", f"{GEVI}episode/{episode}", etat, fiche_episode, lire)


def fiche_gevi(cache: Cache, video: str, etat: dict, lire=None) -> dict | None:
    return lire_page(cache, f"gevi-film3:{video}", f"{GEVI}video/{video}", etat, fiche_film, lire)


def recherche_gevi(cache: Cache, titre: str, etat: dict, lire=None, studio: str = "") -> str | None:
    """Numéro du film GEVI dont le titre est exactement celui du film entier. La page de recherche de GEVI remplit
    son tableau par un appel séparé (« shtt », tableau DataTables côté serveur, vu le 05/12/2026) : Bobine appelle
    directement cette adresse, recherche « movie titles » « starting with ». Réponse JSON : chaque ligne porte le
    lien du film (colonne 1) et celui du studio (colonne 3)."""
    requete = " ".join(re.sub(r"[^\w]+", " ", MOTIF_ANNEE.sub(" ", titre)).split())
    if len(requete) < 3:
        return None
    voulu = normaliser(titre)
    parametres = {"draw": "1", "start": "0", "length": "50", "search[value]": requete, "search[regex]": "false",
                  "columns[1][data]": "1", "columns[1][name]": "title",
                  "columns[1][search][value]": "starting with"}
    url = f"{GEVI}shtt?{urllib.parse.urlencode(parametres)}"

    def analyser(texte: str) -> str:
        try:
            reponse = json.loads(texte)
            lignes = reponse.get("data") or []
            etat["recherches_json"] = etat.get("recherches_json", 0) + 1
            etat["recherches_resultats"] = etat.get("recherches_resultats", 0) + (1 if lignes else 0)
        except (ValueError, AttributeError):
            lignes = [[0, texte, "", ""]]
            etat["recherches_autres"] = etat.get("recherches_autres", 0) + 1
        trouves = {}
        for ligne in lignes:
            cellules = [str(c or "") for c in ligne]
            for video, nom in MOTIF_RESULTAT_GEVI.findall(cellules[1] if len(cellules) > 1 else ""):
                # Titre identique ; une précision finale entre parenthèses (studio, année) est ignorée.
                if normaliser(re.sub(r"\([^)]*\)\s*$", "", nom)) == voulu:
                    societe = re.sub(r"<[^>]+>", " ", cellules[3]) if len(cellules) > 3 else ""
                    trouves[video] = normaliser(societe)
        if len(trouves) > 1 and studio:
            # Plusieurs films du même titre : celui du studio du film entier, s'il est seul.
            meme = {v for v, s in trouves.items() if s and (normaliser(studio) in s or s in normaliser(studio))}
            trouves = {v: trouves[v] for v in meme}
        video = next(iter(trouves)) if len(trouves) == 1 else ""
        if not video and not etat.get("exemple_recherche"):
            # Première réponse sans film reconnu : gardée telle quelle pour l'examiner.
            etat["exemple_recherche"] = titre
            try:
                with open(FICHIER_EXEMPLE_RECHERCHE, "w", encoding="utf-8") as f:
                    f.write(f"{titre}\n{url}\n\n{texte[:20000]}")
            except OSError:
                pass
        return video
    lecteur = lire or (lambda u: page_gevi(u, entetes=ENTETES_RECHERCHE))
    return lire_page(cache, f"gevi-recherche3:{voulu}", url, etat, analyser, lecteur)


def film_gevi(cache: Cache, url: str, etat: dict, lire=None) -> dict | None:
    """Film d'un épisode GEVI : {adresse, titre, numero} ; deux pages lues (épisode, puis film une fois par film)."""
    episode = (re.search(r"episode/(\d+)", url) or [None, None])[1]
    video = lire_page(cache, f"gevi-ep2:{url}", url, etat, film_d_episode, lire)
    if not video:
        return None
    fiche = fiche_gevi(cache, video, etat, lire)
    if not fiche:
        return None
    return {"adresse": f"{GEVI}video/{video}", "titre": fiche["titre"],
            "numero": fiche["scenes"].get(episode) if episode else None}


def noms(scene: dict) -> set[str]:
    return {normaliser(p.get("name")) for p in scene.get("performers") or [] if normaliser(p.get("name"))}


def lire_gevi(scenes: list[dict], cache: Cache, lire=None) -> tuple[dict, dict]:
    """Film GEVI de chaque scène liée à une page d'épisode : {id de scène: {titre, numero, video, indice}}."""
    etat = {"appels": 0, "erreurs": 0}
    correspondances: dict[str, dict] = {}
    episodes = [s for s in scenes if (adresse(s, MOTIF_GEVI) or "").split("/")[3:4] == ["episode"]]
    for i, s in enumerate(episodes):
        f = film_gevi(cache, adresse(s, MOTIF_GEVI).split("#")[0], etat, lire)
        if f:
            correspondances[str(s["id"])] = {"titre": f["titre"], "numero": f["numero"],
                                             "video": f["adresse"].rsplit("/", 1)[1], "indice": "gevi"}
        progression(0.8 + 0.1 * (i + 1) / max(1, len(episodes)))
        if i % 50 == 49:
            cache.enregistrer()
    return correspondances, {"episodes": len(episodes), "avec_film": len(correspondances), "etat": etat}


def chercher_films_entiers(scenes: list[dict], propositions: list[dict], correspondances: dict, cache: Cache,
                           etat: dict, lire=None) -> dict:
    """Films entiers qu'aucune proposition ne contient : recherche du titre sur GEVI, page du film, puis scènes de la
    bibliothèque retrouvées par l'adresse de leur épisode, sinon par les noms des acteurs (même studio)."""
    pris = {sc["id"] for p in propositions for sc in p["scenes"]} | set(correspondances)
    par_episode = {}
    for s in scenes:
        u = adresse(s, MOTIF_GEVI) or ""
        m = re.search(r"/episode/(\d+)", u)
        if m:
            par_episode[m.group(1)] = s
    seuls = [s for s in scenes if est_film_entier(s) and str(s["id"]) not in pris]
    res = {"films_entiers_seuls": len(seuls), "trouves_sur_gevi": 0, "par_adresse": 0, "par_nom": 0,
           "par_acteurs": 0, "exemples": []}
    for i, entier in enumerate(seuls):
        video = recherche_gevi(cache, entier.get("title") or "", etat, lire,
                               (entier.get("studio") or {}).get("name") or "")
        fiche = fiche_gevi(cache, video, etat, lire) if video else None
        progression(0.9 + 0.08 * (i + 1) / max(1, len(seuls)))
        if not fiche:
            continue
        res["trouves_sur_gevi"] += 1
        # Le film entier garde le numéro de sa fiche (lien GEVI de la proposition) ; calculer() ne le range pas
        # par GEVI (les films entiers sont mis à part), cette entrée ne sert qu'au lien.
        correspondances[str(entier["id"])] = {"titre": fiche["titre"], "numero": None, "video": video,
                                              "indice": "gevi"}
        studio = str((entier.get("studio") or {}).get("id") or "")
        trouvees = []
        numeros_vus = set()
        for episode, numero in fiche["scenes"].items():
            s = par_episode.get(episode)
            if s and str(s["id"]) not in pris and not est_film_entier(s):
                correspondances[str(s["id"])] = {"titre": fiche["titre"], "numero": numero, "video": video,
                                                 "indice": "gevi"}
                pris.add(str(s["id"]))
                numeros_vus.add(numero)
                trouvees.append(f"{numero}:{s.get('title')}")
                res["par_adresse"] += 1
        for numero_txt, acteurs in fiche.get("acteurs", {}).items():
            numero = int(numero_txt)
            # « Untel (sc) » sur GEVI = « Untel » dans Stash : la précision entre parenthèses est ignorée.
            voulus = {normaliser(re.sub(r"\([^)]*\)", " ", a)) for a in acteurs} - {""}
            if numero in numeros_vus or not voulus:
                continue
            # D'abord par le nom : scènes du même studio qui partagent au moins un acteur → page GEVI de l'épisode
            # (lue seulement dans ce cas), même nom et même date (quand les deux en ont une) : c'est la scène.
            proches = [s for s in scenes if str(s["id"]) not in pris and not est_film_entier(s)
                       and (not studio or str((s.get("studio") or {}).get("id") or "") == studio)
                       and noms(s) & voulus]
            episode = next((ep for ep, n in fiche["scenes"].items() if n == numero), None)
            if proches and episode:
                detail = episode_gevi(cache, episode, etat, lire)
                par_nom = [s for s in proches if detail and normaliser(s.get("title")) == normaliser(detail.get("nom"))
                           and not (detail.get("date") and s.get("date") and detail["date"] != s["date"])]
                if par_nom:
                    for s in par_nom:                     # deux fichiers du même nom : doublon possible ensuite
                        correspondances[str(s["id"])] = {"titre": fiche["titre"], "numero": numero, "video": video,
                                                         "indice": "gevi"}
                        pris.add(str(s["id"]))
                        trouvees.append(f"{numero}:{s.get('title')} (nom)")
                        res["par_nom"] += 1
                    continue
            besoin = min(2, len(voulus))
            candidats = [s for s in proches if len(noms(s) & voulus) >= besoin]
            if len(candidats) == 1:                       # plusieurs candidats : trop douteux, on n'en prend aucun
                s = candidats[0]
                correspondances[str(s["id"])] = {"titre": fiche["titre"], "numero": numero, "video": video,
                                                 "indice": "gevi_acteurs"}
                pris.add(str(s["id"]))
                trouvees.append(f"{numero}:{s.get('title')} (acteurs)")
                res["par_acteurs"] += 1
        if trouvees and len(res["exemples"]) < 15:
            res["exemples"].append({"film": fiche["titre"], "scenes": trouvees[:8]})
    return res


# ---------------------------------------------------------------------------------------------------------
# Tâche « calculer »


def groupes_incomplets(scenes: list[dict], groupes: list[dict], correspondances: dict, cache: Cache,
                       etat: dict, lire=None) -> list[dict]:
    """Groupes de Stash auxquels il manque des scènes.
    - Fiche GEVI du groupe (adresse « video/N » du groupe, sinon celle que citent ses scènes) : les scènes de la fiche
      dont le numéro n'est pas dans le groupe ; pour chacune, sa page d'épisode (nom, studio, date, acteurs ; photo
      chargée depuis GEVI par le navigateur). Une page d'épisode n'est lue que pour une scène manquante.
    - Sans fiche GEVI : trous dans les numéros « Part N » / « Scene N » des scènes du groupe (nom supposé)."""
    membres: dict[str, list[tuple[dict, int | None]]] = {}
    for s in scenes:
        for g in s.get("groups") or []:
            if g.get("group"):
                membres.setdefault(str(g["group"]["id"]), []).append((s, g.get("scene_index")))
    # Scène déjà dans Stash (hors du groupe) qui porte ce numéro de cette fiche GEVI : « Compléter » la rangera.
    dans_stash = {(str(c.get("video")), int(c["numero"])): sid for sid, c in correspondances.items()
                  if c.get("video") and c.get("numero") is not None}
    # Scènes de Stash par titre (sans les films entiers), pour retrouver une scène manquante par son nom GEVI.
    par_titre: dict[str, list[dict]] = {}
    for s in scenes:
        if not est_film_entier(s) and normaliser(s.get("title")):
            par_titre.setdefault(normaliser(s.get("title")), []).append(s)
    resultat = []
    for g in groupes:
        gid = str(g["id"])
        liste = [(s, i) for s, i in membres.get(gid, []) if not est_film_entier(s)]
        if not membres.get(gid):
            continue
        video = video_du_groupe(g, [s for s, _ in liste], correspondances)
        manquantes, total = [], None
        if video:
            fiche = fiche_gevi(cache, video, etat, lire)
            if not fiche:
                continue
            nums = {int(n) for n in fiche.get("acteurs") or {}} | set(fiche.get("scenes", {}).values())
            if not nums:
                continue
            presents = set()
            for s, i in liste:
                c = correspondances.get(str(s["id"])) or {}
                if c.get("numero") is not None and str(c.get("video")) == str(video):
                    presents.add(int(c["numero"]))
                elif i:
                    presents.add(int(i))
                elif numero_partie(s.get("title")) is not None:
                    presents.add(numero_partie(s.get("title")))
            episodes = {num: ep for ep, num in fiche.get("scenes", {}).items()}
            total = len(nums)
            ids_groupe = {str(s["id"]) for s, _ in membres.get(gid, [])}
            for n in sorted(nums - presents):
                ep = episodes.get(n)
                detail = episode_gevi(cache, ep, etat, lire) if ep else None
                trouvees = []
                if dans_stash.get((str(video), n)):
                    trouvees.append(dans_stash[(str(video), n)])
                elif detail and detail.get("nom"):
                    # Même nom que la page GEVI de l'épisode, même date quand les deux en ont une.
                    for s in par_titre.get(normaliser(detail["nom"]), []):
                        sid = str(s["id"])
                        if sid in ids_groupe or sid in correspondances:
                            continue
                        if detail.get("date") and s.get("date") and detail["date"] != s["date"]:
                            continue
                        trouvees.append(sid)
                        correspondances[sid] = {"titre": g["name"], "numero": n, "video": str(video),
                                                "indice": "gevi_nom",
                                                "groupe": {"id": gid, "name": g["name"],
                                                           "studio_id": str((g.get("studio") or {}).get("id") or ""),
                                                           "studio": (g.get("studio") or {}).get("name") or ""}}
                manquantes.append({
                    "numero": n, "source": "gevi",
                    "nom": (detail or {}).get("nom") or f"Scène {n}",
                    "studio": (detail or {}).get("studio") or "",
                    "date": (detail or {}).get("date") or "",
                    "acteurs": (detail or {}).get("acteurs")
                    or [" ".join(re.sub(r"\(sc\)", " ", x, flags=re.I).split())
                        for x in (fiche.get("acteurs") or {}).get(str(n)) or []],
                    "image": f"{GEVI}images/Episodes/episode{ep}.jpg" if ep else None,
                    "adresse": f"{GEVI}episode/{ep}" if ep else None,
                    "scene_stash": trouvees[0] if trouvees else None,
                    "scenes_stash": trouvees,
                })
        else:
            # Numéro d'une scène du groupe : sa position dans le groupe, sinon « Part N », sinon « Scene N » (vu le
            # 06/12/2026 : « Titre Scene 1 » + « Titre Part 2 » donnait la scène 1 manquante).
            def numero_de(s, i):
                if i:
                    return int(i)
                n = numero_partie(s.get("title"))
                if n is None:
                    b = base_scene(s.get("title"))
                    n = b[1] if b else None
                return n
            nums = sorted({n for s, i in liste for n in [numero_de(s, i)] if n is not None})
            if not nums or nums[-1] > 60:
                continue
            total = nums[-1]
            for n in sorted(set(range(1, nums[-1] + 1)) - set(nums)):
                manquantes.append({"numero": n, "source": "numeros", "nom": f"{g['name']} Part {n}", "studio": "",
                                   "date": "", "acteurs": [], "image": None, "adresse": None, "scene_stash": None,
                                   "scenes_stash": []})
        if manquantes:
            resultat.append({
                "groupe": {"id": gid, "name": g["name"], "studio": ((g.get("studio") or {}).get("name") or "")},
                "adresse_gevi": f"{GEVI}video/{video}" if video else None,
                "presentes": len(liste), "total": total, "manquantes": manquantes,
            })
    resultat.sort(key=lambda x: (x["groupe"]["studio"].lower(), x["groupe"]["name"].lower()))
    return resultat


# Champ posé par remplir_fiche → manque qu'il comble.
CHAMP_MANQUE = {"front_image": "avant", "back_image": "arriere", "director": "realisateur", "synopsis": "resume",
                "urls": "adresse_gevi"}


def manques_fiche(g: dict, adresse_gevi: str | None) -> list[str]:
    """Champs vides de la fiche d'un groupe que GEVI ou IAFD pourraient remplir."""
    m = []
    if "default=true" in str(g.get("front_image_path") or ""):
        m.append("avant")
    if not g.get("back_image_path"):
        m.append("arriere")
    if not (g.get("director") or "").strip():
        m.append("realisateur")
    if not (g.get("synopsis") or "").strip():
        m.append("resume")
    if adresse_gevi and adresse_gevi not in (g.get("urls") or []):
        m.append("adresse_gevi")
    return m


def deja_essaye(essais: dict | None, gid: str, signature: list) -> bool:
    e = (essais or {}).get(str(gid))
    return bool(e) and e.get("signature") == signature and time.time() - e.get("t", 0) <= CACHE_JOURS * 86400


def groupes_a_completer(scenes: list[dict], groupes: list[dict], correspondances: dict,
                        essais: dict | None = None) -> list[dict]:
    """Groupes de Stash dont la fiche peut gagner quelque chose : sans image avant (« default=true » dans
    front_image_path) ou arrière, sans réalisateur, sans résumé, sans l'adresse GEVI connue (avec une fiche GEVI ou
    IAFD), ou à qui manquent des tags de ses scènes. L'opération « fiches » les complète.
    `essais` (fiches.json) : champs restés vides au dernier passage ; un groupe dont la source et les champs vides
    n'ont pas changé depuis (moins de 30 jours) n'est repris que pour des tags à ajouter."""
    membres: dict[str, list[dict]] = {}
    for s in scenes:
        for g in s.get("groups") or []:
            if g.get("group"):
                membres.setdefault(str(g["group"]["id"]), []).append(s)
    res = []
    for g in groupes:
        ses_scenes = [s for s in membres.get(str(g["id"]), []) if not est_film_entier(s)]
        video = video_du_groupe(g, ses_scenes, correspondances)
        iafd = next((str(u) for u in g.get("urls") or [] if MOTIF_IAFD.match(str(u))), None) or \
            next((adresse(s, MOTIF_IAFD) for s in membres.get(str(g["id"]), []) if est_film_entier(s)
                  and adresse(s, MOTIF_IAFD)), None)
        deja = {str(x["id"]) for x in g.get("tags") or []}
        tags = list(dict.fromkeys(str(x["id"]) for s in membres.get(str(g["id"]), []) for x in s.get("tags") or []
                                  if str(x["id"]) not in deja))
        adresse_gevi = f"{GEVI}video/{video}" if video else None
        manques = manques_fiche(g, adresse_gevi) if (video or iafd) else []
        if manques and deja_essaye(essais, g["id"], [adresse_gevi or "", iafd or "", manques]):
            manques_a_essayer = False
        else:
            manques_a_essayer = bool(manques)
        if manques_a_essayer or tags:
            res.append({"id": str(g["id"]), "name": g["name"], "studio": (g.get("studio") or {}).get("name") or "",
                        "adresse_gevi": adresse_gevi, "adresse_iafd": iafd, "tags": tags, "manques": manques})
    return res


# ---------------------------------------------------------------------------------------------------------
# Collections de films (1.3.0, choix de Julien du 20/12/2026) : suite de films connue de Whisparr (TMDB), rangée
# dans Stash en groupe « parent » dont les sous-groupes sont les groupes des films. Le groupe d'une collection porte
# l'adresse TMDB de la collection : c'est ainsi que Bobine le reconnaît (jamais par son nom).

ADRESSE_COLLECTION = "https://www.themoviedb.org/collection/{}"
ADRESSE_FILM_TMDB = "https://www.themoviedb.org/movie/{}"
MOTIF_COLLECTION = re.compile(r"themoviedb\.org/collection/(\d+)")
SEUIL_COLLECTION = 2          # au moins 2 films présents dans Stash (choix de Julien)
FIN_DE_COLLECTION = re.compile(r"\b(collection|series|serie|saga|bundle|trilogy|trilogie)\s*$", re.I)


class _SansRedirection(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):      # la clé de Whisparr ne suit jamais une redirection
        return None


def lire_url(url: str, entetes: dict, delai: int = 180) -> bytes:
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("adresse de Whisparr : http:// ou https:// seulement")
    req = urllib.request.Request(url, headers=entetes)
    with urllib.request.build_opener(_SansRedirection).open(req, timeout=delai) as r:
        return r.read()


def film_whisparr(f: dict) -> dict:
    """Ce que Bobine garde d'un film de Whisparr v3 (forme vue sur la vraie réponse le 20/12/2026)."""
    col = f.get("collection") or {}
    return {"tmdb": str(f.get("tmdbId") or ""), "titre": f.get("title") or "", "annee": f.get("year") or None,
            "studio": f.get("studioTitle") or "", "chemin": ((f.get("movieFile") or {}).get("path") or ""),
            "collection": {"tmdb": str(col["tmdbId"]), "titre": col.get("title") or ""}
            if col.get("tmdbId") else None}


def lire_whisparr(url: str, cle: str, lire=None) -> list[dict]:
    """Films de Whisparr (`/api/v3/movie`, entrées « movie » seulement ; la clé passe par l'en-tête X-Api-Key)."""
    lire = lire or lire_url
    adresse_api = url.rstrip("/") + "/api/v3/movie"
    try:
        brut = lire(adresse_api, {"X-Api-Key": cle, "Accept": "application/json"})
        donnees = json.loads(brut)
    except Exception as e:                            # réseau, réponse coupée (IncompleteRead), JSON illisible
        raise Injoignable(str(e).replace(cle, "…")[:200] if cle else str(e)[:200]) from None
    if not isinstance(donnees, list):
        raise Injoignable("réponse de Whisparr illisible")
    films = []
    for f in donnees:
        if isinstance(f, dict) and f.get("itemType", "movie") == "movie":
            if not isinstance(f.get("collection"), (dict, type(None))):
                f = {**f, "collection": None}
            films.append(film_whisparr(f))
    return films


def collection_du_groupe(g: dict) -> str | None:
    for u in g.get("urls") or []:
        m = MOTIF_COLLECTION.search(str(u))
        if m:
            return m.group(1)
    return None


def groupes_de_films(groupes: list[dict]) -> list[dict]:
    """Les groupes qui ne sont pas des collections (C1 d'Ultron : une collection n'est jamais complétée en film)."""
    return [g for g in groupes if not collection_du_groupe(g)]


def nom_collection(titre: str) -> str:
    titre = (titre or "").strip()
    return titre if FIN_DE_COLLECTION.search(titre) else f"{titre} (collection)"


def _mots(titre: str) -> list[str]:
    t = unicodedata.normalize("NFKD", titre or "").encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", t)


def numeros_collection(titres: list[str]) -> list[int | None]:
    """Numéro de chaque film dans sa collection : premier nombre (3 chiffres au plus) après le début commun des
    titres. Un film sans numéro dans une collection numérotée est le n° 1 (« Saga », « Saga 2 »…)."""
    mots = [_mots(t) for t in titres]
    commun = 0
    if len(mots) > 1:
        while all(len(m) > commun for m in mots) and len({m[commun] for m in mots}) == 1:
            commun += 1
    res = [next((int(x) for x in m[commun:commun + 3] if x.isdigit() and len(x) <= 3), None) for m in mots]
    if len(mots) > 1 and any(n is not None for n in res):
        res = [1 if n is None else n for n in res]
    return res


def groupe_du_film(s: dict, par_id: dict) -> str | None:
    """Le groupe (pas une collection) qui représente une scène « film entier » : position 0 ou sans position d'abord.
    Même choix au calcul et juste avant d'écrire (9 d'Ultron)."""
    liens = [x for x in s.get("groups") or [] if x.get("group") and str(x["group"]["id"]) in par_id
             and not collection_du_groupe(par_id[str(x["group"]["id"])])]
    liens.sort(key=lambda x: (x.get("scene_index") not in (0, None),))
    return str(liens[0]["group"]["id"]) if liens else None


def _resume_scene_collection(s: dict) -> dict:
    return {"id": str(s["id"]), "title": s.get("title") or "", "date": s.get("date") or "",
            "studio": (s.get("studio") or {}).get("name") or "", "studio_id": str((s.get("studio") or {}).get("id") or "")}


def calculer_collections(films: list[dict], scenes: list[dict], groupes: list[dict],
                         seuil: int = SEUIL_COLLECTION) -> tuple[list[dict], list[dict]]:
    """Propositions de collections et collections déjà dans Stash à qui il manque des films.

    Un film est présent quand le fichier que Whisparr lui connaît est celui d'une scène de Stash (chemin exact,
    sûr) ; il entre par le groupe de cette scène, ou par un groupe à créer (« film seul »). Sans fichier, un groupe
    de Stash du même nom (unique) le représente (« parties », à vérifier : I3 d'Ultron). Sinon il manque."""
    par_chemin = {f.get("path"): s for s in scenes for f in s.get("files") or [] if f.get("path")}
    scenes_par_id = {str(s["id"]): s for s in scenes}
    par_id = {str(g["id"]): g for g in groupes}
    films_groupes = groupes_de_films(groupes)
    par_nom: dict[str, list[dict]] = {}
    for g in films_groupes:
        par_nom.setdefault(normaliser(g.get("name")), []).append(g)
    existantes: dict[str, dict] = {}
    for g in groupes:
        t = collection_du_groupe(g)
        if t and t in existantes:
            journal("w", f"Bobine : deux groupes portent la même collection TMDB {t} "
                         f"(« {existantes[t]['name']} » et « {g['name']} ») : le premier est gardé")
        elif t:
            existantes[t] = g

    par_collection: dict[str, list[dict]] = {}
    noms: dict[str, str] = {}
    for f in films:
        if f.get("collection"):
            par_collection.setdefault(f["collection"]["tmdb"], []).append(f)
            # Whisparr ne donne pas toujours le titre (vu le 20/12/2026) : le premier titre non vide est gardé.
            if f["collection"]["titre"] and not noms.get(f["collection"]["tmdb"]):
                noms[f["collection"]["tmdb"]] = f["collection"]["titre"]

    propositions, incomplets = [], []
    for tmdb, liste in par_collection.items():
        nums = numeros_collection([f["titre"] for f in liste])
        rangs = sorted(zip(liste, nums), key=lambda x: (x[1] if x[1] is not None else 10 ** 6, x[0]["annee"] or 9999,
                                                       x[0]["titre"].lower()))
        membres, manquants, vus = [], [], {}
        for f, numero in rangs:
            base = {"tmdb": f["tmdb"], "titre": f["titre"], "annee": f["annee"], "numero": numero}
            s = par_chemin.get(f["chemin"]) if f["chemin"] else None
            if s:
                gid = groupe_du_film(s, par_id)
                m = {**base, "scene": _resume_scene_collection(s), "sur": not f.get("par_titre")}
                if f.get("par_titre"):
                    m["par_titre"] = True
                if gid:
                    g = par_id[gid]
                    m.update({"mode": "groupe", "groupe": {"id": str(g["id"]), "name": g.get("name") or ""}})
                else:
                    m.update({"mode": "film_seul", "groupe": None})
                membres.append(m)
                continue
            candidats = par_nom.get(normaliser(f["titre"])) or []
            if len(candidats) == 1:
                g = candidats[0]
                membres.append({**base, "mode": "parties", "scene": None, "sur": False,
                                "groupe": {"id": str(g["id"]), "name": g.get("name") or ""}})
            else:
                manquants.append({**base, "sans_fichier": not f["chemin"]})
        # Un même groupe ne représente qu'un film de la collection (5 d'Ultron) : le second est noté sur le premier.
        uniques = []
        for m in membres:
            gid = (m.get("groupe") or {}).get("id")
            if gid and gid in vus:
                vus[gid].setdefault("aussi", []).append(m["titre"])
                continue
            if gid:
                vus[gid] = m
            uniques.append(m)
        membres = uniques
        studios = {}
        for m in membres:
            st = (par_id.get((m.get("groupe") or {}).get("id") or "") or {}).get("studio") or {}
            if not st.get("id") and m.get("scene"):
                st = (scenes_par_id.get(m["scene"]["id"]) or {}).get("studio") or {}
            if st.get("id"):
                studios[str(st["id"])] = {"id": str(st["id"]), "name": st.get("name") or ""}
        commun = next(iter(studios.values())) if len(studios) == 1 else None
        existant = existantes.get(tmdb)
        nom = noms.get(tmdb) or f"Collection TMDB {tmdb}"
        p = {"cle": f"collection|{tmdb}", "tmdb": tmdb, "titre": nom_collection(nom), "nom_source": nom, "adresse": ADRESSE_COLLECTION.format(tmdb), "studio": commun,
             "studios": sorted(st["name"] for st in studios.values()), "membres": membres,
             "manquants": manquants, "sure": all(m["sur"] for m in membres)}
        if existant:
            deja = [str((sg.get("group") or {}).get("id")) for sg in existant.get("sub_groups") or []]
            for m in membres:
                m["deja"] = bool(m.get("groupe")) and m["groupe"]["id"] in deja
            if manquants:
                incomplets.append({"cle": p["cle"], "groupe": {"id": str(existant["id"]), "name": existant["name"]},
                                   "adresse": p["adresse"], "presents": len(membres), "manquants": manquants})
            if any(not m["deja"] for m in membres):
                p.update({"mode": "completer", "groupe_existant": {"id": str(existant["id"]),
                                                                    "name": existant["name"]}})
                propositions.append(p)
        elif len(membres) >= seuil:
            p["mode"] = "nouveau"
            propositions.append(p)
    propositions.sort(key=lambda p: ((p["studio"] or {}).get("name", "~").lower(), p["titre"].lower()))
    incomplets.sort(key=lambda x: x["groupe"]["name"].lower())
    return propositions, incomplets


def ajouter_sortes_et_collections(stash: "Connexion", a_completer: list[dict], scenes: list[dict],
                                  groupes: list[dict], tous_groupes: list[dict], essais: dict) -> list[dict]:
    """Ajoute au bouton « Compléter les fiches » : la sorte Film / Scènes des groupes qui n'en ont pas (jamais
    reposée si Julien l'a retirée), et la fiche des groupes Collection (tag, affiche et résumé TMDB, M7)."""
    reglages = lire_reglages(stash)
    try:
        ids = Marques(stash, reglages).existants()
    except Injoignable:
        return a_completer
    sortes = sortes_a_poser(scenes, groupes, ids, essais.get(CLE_SORTES) or {})
    par_id = {g["id"]: g for g in a_completer}
    for gid, sorte in sortes.items():
        if gid in par_id:
            par_id[gid]["sorte"] = sorte
        else:
            g = next(x for x in groupes if str(x["id"]) == gid)
            entree = {"id": gid, "name": g["name"], "studio": (g.get("studio") or {}).get("name") or "",
                      "adresse_gevi": None, "adresse_iafd": None, "tags": [], "manques": [], "sorte": sorte}
            a_completer.append(entree)
            par_id[gid] = entree
    avec_tmdb = bool(str(reglages.get("tmdb_cle") or "").strip())
    for g in tous_groupes:
        tmdb = collection_du_groupe(g)
        if not tmdb:
            continue
        manques = []
        if ids.get("collection") not in {str(t["id"]) for t in g.get("tags") or []} and \
                str(g["id"]) not in (essais.get(CLE_COLLECTIONS) or {}):
            manques.append("tag")
        if avec_tmdb and "default=true" in str(g.get("front_image_path") or ""):
            manques.append("avant")
        if avec_tmdb and not (g.get("synopsis") or "").strip():
            manques.append("resume")
        if manques and not deja_essaye(essais, str(g["id"]), ["collection", tmdb, [m for m in manques if m != "tag"]]):
            a_completer.append({"id": str(g["id"]), "name": g["name"], "collection": tmdb, "manques": manques,
                                "studio": (g.get("studio") or {}).get("name") or "", "tags": []})
    return a_completer


def etape_collections(stash: "Connexion", scenes: list[dict], groupes: list[dict], injoignables: list[str]):
    """Étape « collections » du calcul : rien si Whisparr n'est pas réglé, rien d'autre en panne."""
    reglages = lire_reglages(stash)
    url, cle = str(reglages.get("whisparr_url") or "").strip(), str(reglages.get("whisparr_cle") or "").strip()
    stats = {"source": "non réglé", "films_whisparr": 0, "films_en_collection": 0, "propositions": 0,
             "incompletes": 0}
    if not (url and cle):
        return [], [], stats
    try:
        films = lire_whisparr(url, cle)
        cle_tmdb = str(reglages.get("tmdb_cle") or "").strip()
        if cle_tmdb:
            cache = Cache()
            try:
                films = collections_par_titre(films, scenes, cle_tmdb, cache, stats)
            finally:
                cache.enregistrer()
        props, incomplets = calculer_collections(films, scenes, groupes)
    except Exception as e:                            # les films sont calculés quoi qu'il arrive aux collections
        texte = str(e).replace(cle, "…")
        if str(reglages.get("tmdb_cle") or "").strip():
            texte = texte.replace(str(reglages.get("tmdb_cle")).strip(), "…")
        texte = texte[:200]
        injoignables.append(f"Whisparr ({texte})")
        journal("w", f"Bobine : collections impossibles ({texte}) — rien d'autre n'est touché")
        stats["source"] = "injoignable"
        return [], [], stats
    stats.update({"source": "Whisparr", "films_whisparr": len(films),
                  "films_en_collection": sum(1 for f in films if f.get("collection")),
                  "propositions": len(props), "incompletes": len(incomplets)})
    journal("i", f"Bobine : collections — {len(props)} proposées, {len(incomplets)} incomplètes "
                 f"({stats['films_en_collection']} films de Whisparr en collection)")
    return props, incomplets, stats


# ---------------------------------------------------------------------------------------------------------
# Film / Scènes et collection (1.4.0, choix de Julien du 20/12/2026) : un tag sur le groupe dit à stash-plex quelle
# sorte de collection Plex en faire. Film : le groupe a le film entier ou une fiche de film (GEVI, IAFD) ; sinon
# Scènes. Modifiable sur la page ; un tag posé ou retiré par Julien n'est jamais remis par Bobine.

TAGS_DEFAUT = {"film": "Bobine : Film", "scenes": "Bobine : Scènes", "collection": "Bobine : Collection"}
DESCRIPTION_TAG = "Posé par Bobine : sorte du groupe pour les collections Plex (stash-plex). Ne pas renommer."
REQ_TAG_NOM = ("query T($n: String!) { findTags(tag_filter: {name: {value: $n, modifier: EQUALS}})"
               " { tags { id name } } }")
MUT_TAG = "mutation T($i: TagCreateInput!) { tagCreate(input: $i) { id name } }"
MOTIF_FICHE_FILM = re.compile(r"gayeroticvideoindex\.com/video/\d+|iafd\.com/title\.rme", re.I)
CLE_SORTES = "_sortes"          # dans fiches.json : groupes dont Bobine a déjà posé la sorte (jamais reposée)
CLE_COLLECTIONS = "_tag_collection"   # groupes Collection déjà tagués une fois (tag retiré par Julien : jamais remis)


def noms_marques(reglages: dict) -> dict:
    return {k: (str(reglages.get(f"nom_tag_{k}") or "").strip() or v) for k, v in TAGS_DEFAUT.items()}


class Marques:
    """Identifiants des trois tags de Bobine (lus par leur nom, créés seulement au moment d'écrire)."""

    def __init__(self, stash: "Connexion", reglages: dict):
        self.stash, self.noms, self.ids = stash, noms_marques(reglages), {}

    def id(self, sorte: str, creer: bool = False) -> str | None:
        if self.ids.get(sorte):
            return self.ids[sorte]
        nom = self.noms[sorte]
        tags = self.stash.requete(REQ_TAG_NOM, {"n": nom}).get("findTags", {}).get("tags") or []
        t = next((x for x in tags if normaliser(x["name"]) == normaliser(nom)), None)
        if not t and creer:
            t = self.stash.ecrire(MUT_TAG, {"i": {"name": nom, "description": DESCRIPTION_TAG}}).get("tagCreate")
        if t and t.get("id"):
            self.ids[sorte] = str(t["id"])
        return self.ids.get(sorte)

    def existants(self) -> dict:
        return {sorte: i for sorte in TAGS_DEFAUT if (i := self.id(sorte))}


def sorte_de_proposition(p: dict) -> str:
    return "film" if p.get("film_entier") or p.get("adresse_gevi") or p.get("adresse_iafd") else "scenes"


def sorte_du_groupe(g: dict, scenes_du_groupe: list[dict]) -> str:
    if MOTIF_FICHE_FILM.search(" ".join(str(u) for u in g.get("urls") or [])):
        return "film"
    return "film" if any(est_film_entier(s) for s in scenes_du_groupe) else "scenes"


def sortes_a_poser(scenes: list[dict], groupes_films: list[dict], ids: dict, memo: dict) -> dict:
    """Groupes de films sans tag Bobine dont la sorte n'a jamais été posée : gid → sorte proposée."""
    marques = {i for k, i in ids.items() if k in ("film", "scenes")}
    par_groupe: dict[str, list[dict]] = {}
    for sc in scenes:
        for x in sc.get("groups") or []:
            if x.get("group"):
                par_groupe.setdefault(str(x["group"]["id"]), []).append(sc)
    res = {}
    for g in groupes_films:
        gid = str(g["id"])
        if gid in memo or {str(t["id"]) for t in g.get("tags") or []} & marques:
            continue
        res[gid] = sorte_du_groupe(g, par_groupe.get(gid) or [])
    return res


def poser_sorte(stash: "Connexion", marques: Marques, gid: str, sorte: str, memo: dict, forcer: bool = False) -> bool:
    """Pose le tag Film ou Scènes (et retire l'autre) ; sans `forcer`, rien si le groupe en porte déjà un."""
    actuel = stash.requete(REQ_GROUPE_FICHE, {"id": gid}).get("findGroup")
    if not actuel:
        return False
    tags = [str(t["id"]) for t in actuel.get("tags") or []]
    a_nous = {i for i in (marques.id("film"), marques.id("scenes")) if i}
    if a_nous & set(tags) and not forcer:
        memo[str(gid)] = sorte                     # déjà une sorte : rien à poser, plus jamais reproposé
        return False
    nouveau = marques.id(sorte, creer=True)
    voulus = [t for t in tags if t not in a_nous] + [nouveau]
    if voulus != tags:
        stash.ecrire(MUT_FICHE, {"i": {"id": str(gid), "tag_ids": voulus}})
    memo[str(gid)] = sorte                         # noté après l'écriture réussie (I6 d'Ultron)
    return voulus != tags


def enregistrer_memoire(essais: dict) -> None:
    """Écrit fiches.json en reprenant les sorties posées entre-temps par une autre opération (M3 d'Ultron)."""
    sur_disque = lire_json(FICHIER_FICHES, {})
    for cle in (CLE_SORTES, CLE_COLLECTIONS):
        essais[cle] = {**(sur_disque.get(cle) or {}), **(essais.get(cle) or {})}
    ecrire_json(FICHIER_FICHES, essais)


def tache_basculer_sorte(stash: "Connexion", reglages: dict, args: dict) -> dict:
    """Bouton Film ⇄ Scènes de la page : réversible en rappuyant."""
    stash.ecritures_autorisees = bool(reglages.get("ecritures"))
    if not stash.ecritures_autorisees:
        raise Refus("« Autoriser les écritures » n'est pas coché dans les réglages de Bobine")
    gid = str(args.get("groupe_id") or "")
    actuel = stash.requete(REQ_GROUPE_FICHE, {"id": gid}).get("findGroup") if gid else None
    if not actuel:
        raise Refus(f"le groupe {gid} n'existe plus")
    marques = Marques(stash, reglages)
    tags = {str(t["id"]) for t in actuel.get("tags") or []}
    sorte = "scenes" if marques.id("film") in tags else "film"
    sauvegarder_si_besoin(stash, lire_json(FICHIER_PROPOSITIONS, None) or {})
    essais = lire_json(FICHIER_FICHES, {})
    memo = essais.setdefault(CLE_SORTES, {})
    poser_sorte(stash, marques, gid, sorte, memo, forcer=True)
    enregistrer_memoire(essais)
    libelle = {"film": "Film", "scenes": "Scènes"}[sorte]
    message = f"« {actuel['name']} » : {libelle} (collection Plex « {libelle}: … »)"
    journal("i", f"Bobine : {message}")
    return {"message": message, "sorte": sorte}


# --- TMDB (affiche et résumé des collections ; recherche d'un film par son titre) -----------------------------
API_TMDB = "https://api.themoviedb.org/3"
IMAGE_TMDB = "https://image.tmdb.org/t/p/w780"
TMDB_PAR_CALCUL = 100        # recherches par titre nouvelles au plus à chaque calcul (le reste au suivant)


def tmdb_get(chemin: str, params: dict, cle: str, lire=None) -> dict:
    """Jeton v4 (« eyJ… ») dans l'en-tête ; clé v3 en paramètre, jamais montrée dans un message."""
    lire = lire or lire_url
    entetes = {"Accept": "application/json"}
    params = dict(params)
    if cle.startswith("eyJ"):
        entetes["Authorization"] = f"Bearer {cle}"
    else:
        params["api_key"] = cle
    url = f"{API_TMDB}{chemin}?{urllib.parse.urlencode(params)}"
    try:
        return json.loads(lire(url, entetes))
    except Exception as e:
        raise Injoignable(("TMDB : " + str(e)).replace(cle, "…")[:200]) from None


def fiche_collection_tmdb(cache: Cache, tmdb: str, cle: str, lire=None) -> dict | None:
    k = f"tmdb-collection:{tmdb}"
    v = cache.lire(k, absence_jours=CACHE_JOURS)
    if v is not None:
        return v["valeur"] or None
    if lire is None:
        time.sleep(PAUSE_EXTERNE)
    try:
        d = tmdb_get(f"/collection/{int(tmdb)}", {"language": "fr-FR"}, cle, lire)
        resume = (d.get("overview") or "").strip()
        if not resume:
            resume = (tmdb_get(f"/collection/{int(tmdb)}", {"language": "en-US"}, cle, lire).get("overview")
                      or "").strip()
    except Injoignable as e:
        journal("w", f"Bobine : {e}")
        return None
    valeur = {"nom": d.get("name") or "", "resume": resume,
              "affiche": IMAGE_TMDB + d["poster_path"] if d.get("poster_path") else None}
    cache.ecrire(k, valeur if (valeur["resume"] or valeur["affiche"]) else None)
    return valeur


def champs_collection(actuel: dict, fiche: dict | None) -> dict:
    """Affiche et résumé de la collection : seulement s'ils sont vides (Stash télécharge l'affiche par l'adresse)."""
    champs = {}
    if fiche:
        if fiche.get("resume") and not (actuel.get("synopsis") or "").strip():
            champs["synopsis"] = fiche["resume"]
        if fiche.get("affiche") and (not actuel or "default=true" in str(actuel.get("front_image_path") or "")):
            champs["front_image"] = fiche["affiche"]
    return champs


def collections_par_titre(films: list[dict], scenes: list[dict], cle: str, cache: Cache, stats: dict,
                          lire=None) -> list[dict]:
    """Films entiers de Stash que Whisparr ne connaît pas : collection cherchée sur TMDB par titre et année
    (toujours « à vérifier » : I2 d'Ultron). Absence gardée 30 jours ; 100 recherches nouvelles par calcul."""
    chemins = {f["chemin"] for f in films if f.get("chemin")}
    par_tmdb = {f["tmdb"]: f for f in films if f.get("tmdb")}
    ajouts, nouvelles = [], 0
    for sc in scenes:
        if not est_film_entier(sc) or any((f.get("path") or "") in chemins for f in sc.get("files") or []):
            continue
        titre = (sc.get("title") or "").strip()
        if not titre:
            continue
        annee = (sc.get("date") or "")[:4]
        k = f"tmdb-titre:{normaliser(titre)}|{annee}"
        v = cache.lire(k, absence_jours=CACHE_JOURS)
        if v is None:
            if nouvelles >= TMDB_PAR_CALCUL:
                stats["tmdb_reportees"] = stats.get("tmdb_reportees", 0) + 1
                continue
            nouvelles += 1
            if lire is None:
                time.sleep(PAUSE_EXTERNE)
            trouve = None
            try:
                params = {"query": titre, "include_adult": "true"}
                if annee.isdigit():
                    params["year"] = annee
                res = tmdb_get("/search/movie", params, cle, lire).get("results") or []
                bon = next((r for r in res if normaliser(r.get("title")) == normaliser(titre)
                            and (not annee.isdigit() or not r.get("release_date")
                                 or abs(int(r["release_date"][:4]) - int(annee)) <= 1)), None)
                if bon:
                    d = tmdb_get(f"/movie/{int(bon['id'])}", {}, cle, lire)
                    col = d.get("belongs_to_collection") or {}
                    trouve = {"tmdb": str(bon["id"]), "collection": {"tmdb": str(col["id"]), "titre": col.get("name")
                                                                     or ""}} if col.get("id") else None
            except Injoignable as e:
                journal("w", f"Bobine : {e} — recherche par titre arrêtée pour ce calcul")
                break
            stats["tmdb_appels"] = stats.get("tmdb_appels", 0) + 1
            cache.ecrire(k, trouve)
            v = {"valeur": trouve}
        trouve = v["valeur"]
        if not trouve:
            continue
        chemin = next((f.get("path") for f in sc.get("files") or [] if f.get("path")), "")
        connu = par_tmdb.get(trouve["tmdb"])
        if connu and connu.get("chemin"):
            continue
        film = {"tmdb": trouve["tmdb"], "titre": titre, "annee": int(annee) if annee.isdigit() else None,
                "studio": (sc.get("studio") or {}).get("name") or "", "chemin": chemin,
                "collection": (connu or {}).get("collection") or trouve["collection"], "par_titre": True}
        if connu:
            connu.update({"chemin": chemin, "par_titre": True})
        else:
            ajouts.append(film)
            par_tmdb[film["tmdb"]] = film
    return films + ajouts


def tache_calculer(stash: Connexion, cache: Cache | None = None) -> dict:
    debut = time.time()
    cache = cache or Cache()
    injoignables: list[str] = []
    try:
        version_stash = (stash.requete(REQ_VERSION).get("version") or {}).get("version") or "?"
    except Injoignable as e:
        journal("e", f"Bobine : Stash injoignable ({e})")
        raise
    journal("i", f"Bobine {VERSION} : calcul à blanc (Stash {version_stash}), rien n'est écrit dans Stash")
    scenes = lire_scenes(stash)
    tous_groupes = stash.requete(REQ_GROUPES).get("findGroups", {}).get("groups") or []
    groupes = groupes_de_films(tous_groupes)       # les groupes Collection ne sont jamais traités en film (C1)
    journal("i", f"Bobine : {len(scenes)} scènes, {len(tous_groupes)} groupes lus")

    # IAFD : seulement les scènes sans « Part N » qui ont une adresse de fiche de titre.
    a_lire = [s for s in scenes if not est_film_entier(s) and s.get("studio")
              and not titre_de_base(s.get("title")) and adresse(s, MOTIF_IAFD)]
    etat_iafd = {"appels": 0, "erreurs": 0}
    titres_iafd: dict[str, str] = {}
    for i, s in enumerate(a_lire):
        t = titre_iafd(stash, cache, adresse(s, MOTIF_IAFD), etat_iafd)
        if t:
            titres_iafd[str(s["id"])] = t
        progression(0.4 + 0.4 * (i + 1) / max(1, len(a_lire)))
        if i % 50 == 49:
            cache.enregistrer()
    if etat_iafd["erreurs"]:
        injoignables.append(f"IAFD ({etat_iafd['erreurs']} erreurs)")

    correspondances, gevi = lire_gevi(scenes, cache)
    propositions = calculer(scenes, groupes, titres_iafd, correspondances)
    gevi["recherche"] = chercher_films_entiers(scenes, propositions, correspondances, cache, gevi["etat"])
    # Groupes incomplets avant le calcul final : les scènes manquantes retrouvées par leur nom deviennent des
    # propositions « Compléter ».
    incomplets = groupes_incomplets(scenes, groupes, correspondances, cache, gevi["etat"])
    propositions = calculer(scenes, groupes, titres_iafd, correspondances)
    etat_gevi = gevi.pop("etat")
    gevi.update({"pages_lues": etat_gevi["appels"], "erreurs": etat_gevi["erreurs"],
                 "derniere_erreur": etat_gevi.get("derniere_erreur"),
                 "exemple_page_sans_film": etat_gevi.get("exemple_garde"),
                 "recherches_json": etat_gevi.get("recherches_json", 0),
                 "recherches_avec_resultats": etat_gevi.get("recherches_resultats", 0),
                 "recherches_non_json": etat_gevi.get("recherches_autres", 0),
                 "exemple_recherche": etat_gevi.get("exemple_recherche"),
                 "scenes_titre_sans_rapport": sum(1 for p in propositions for sc in p["scenes"]
                                                  if sc["indice"] in ("gevi", "gevi_acteurs", "gevi_nom"))})
    gevi["pages_lues"] = etat_gevi["appels"]
    gevi["erreurs"] = etat_gevi["erreurs"]
    if gevi["erreurs"]:
        injoignables.append(f"GEVI ({gevi['erreurs']} erreurs, {gevi.get('derniere_erreur') or etat_gevi.get('derniere_erreur')})")
    cache.enregistrer()
    progression(0.98)

    films = len(propositions)
    resume = {
        "version_plugin": VERSION,
        "version_stash": version_stash,
        "date": datetime.now(timezone.utc).isoformat(timespec="microseconds"),
        "duree_secondes": round(time.time() - debut, 1),
        "scenes_lues": len(scenes),
        "groupes_existants": len(groupes),
        "films_entiers": sum(1 for s in scenes if est_film_entier(s)),
        "propositions": films,
        "nouveaux_groupes": sum(1 for p in propositions if p["mode"] == "nouveau"),
        "groupes_a_completer": sum(1 for p in propositions if p["mode"] == "completer"),
        "propositions_sures": sum(1 for p in propositions if p["sure"]),
        "par_indice": {
            "part": sum(1 for p in propositions if "part" in p["indices"]),
            "scene": sum(1 for p in propositions if "scene" in p["indices"]),
            "iafd": sum(1 for p in propositions if "iafd" in p["indices"]),
            "gevi": sum(1 for p in propositions if "gevi" in p["indices"]),
            "gevi_acteurs": sum(1 for p in propositions if "gevi_acteurs" in p["indices"]),
            "gevi_nom": sum(1 for p in propositions if "gevi_nom" in p["indices"]),
            "film_entier": sum(1 for p in propositions if "film_entier" in p["indices"]),
            "studios_reunis": sum(1 for p in propositions if "studios_reunis" in p["indices"]),
            "meme_reseau": sum(1 for p in propositions if "meme_reseau" in p["indices"]),
            "iafd_scenes_lues": len(a_lire),
            "iafd_appels": etat_iafd["appels"],
        },
        "gevi": gevi,
        "sources_injoignables": injoignables,
        "seuil_abandon": SEUIL_ABANDON,
        "sous_le_seuil": films < SEUIL_ABANDON,
        "sauvegarde_faite": False,
    }
    collections, incompletes, stats_collections = etape_collections(stash, scenes, tous_groupes, injoignables)
    resume["collections"] = stats_collections
    for p in propositions:
        p["sorte"] = sorte_de_proposition(p)
    essais = lire_json(FICHIER_FICHES, {})
    a_completer = groupes_a_completer(scenes, groupes, correspondances, essais)
    a_completer = ajouter_sortes_et_collections(stash, a_completer, scenes, groupes, tous_groupes, essais)
    resume["groupes_a_completer"] = len(a_completer)
    resume["groupes_incomplets"] = len(incomplets)
    resume["scenes_manquantes"] = sum(len(x["manquantes"]) for x in incomplets)
    ecrire_json(FICHIER_PROPOSITIONS, {"resume": resume, "propositions": propositions, "incomplets": incomplets,
                                       "a_completer": a_completer, "collections": collections,
                                       "collections_incompletes": incompletes}, indent=1)
    ecrire_resume(resume, propositions)
    progression(1.0)
    return resume


def ecrire_resume(resume: dict, propositions: list[dict]) -> None:
    pi = resume["par_indice"]
    journal("i", f"Bobine : {resume['propositions']} films proposés en {resume['duree_secondes']} s "
                 f"({resume['nouveaux_groupes']} nouveaux groupes, {resume['groupes_a_completer']} à compléter, "
                 f"{resume['propositions_sures']} sûrs)")
    journal("i", f"Bobine : par indice — Part N {pi['part']}, Scene N {pi['scene']}, GEVI {pi['gevi']} "
                 f"(acteurs {pi['gevi_acteurs']}), IAFD {pi['iafd']} "
                 f"({pi['iafd_scenes_lues']} fiches, {pi['iafd_appels']} appels), film entier {pi['film_entier']}, "
                 f"studios réunis {pi['studios_reunis']} (même réseau {pi.get('meme_reseau', 0)})")
    g = resume["gevi"]
    r = g["recherche"]
    journal("i", f"Bobine : GEVI — {g['episodes']} épisodes, {g['avec_film']} avec leur film ({g['pages_lues']} pages "
                 f"lues, {g['erreurs']} erreurs) ; {g['scenes_titre_sans_rapport']} scènes rangées par GEVI ; "
                 f"films entiers sans scène : {r['films_entiers_seuls']}, trouvés sur GEVI {r['trouves_sur_gevi']}, "
                 f"scènes retrouvées par adresse {r['par_adresse']}, par nom {r.get('par_nom', 0)}, par acteurs {r['par_acteurs']}")
    journal("i", f"Bobine : recherche GEVI — réponses JSON {g['recherches_json']} (dont {g['recherches_avec_resultats']} "
                 f"avec au moins un film), autres réponses {g['recherches_non_json']}")
    if g.get("exemple_recherche"):
        journal("w", f"Bobine : recherche GEVI — première réponse sans film reconnu (« {g['exemple_recherche']} ») "
                     f"gardée dans {FICHIER_EXEMPLE_RECHERCHE}")
    for e in r["exemples"][:5]:
        journal("i", f"Bobine : exemple recherche GEVI — « {e['film']} » : {', '.join(e['scenes'])}")
    if g.get("exemple_page_sans_film"):
        journal("w", f"Bobine : GEVI — page sans film reconnu gardée dans {FICHIER_EXEMPLE_GEVI} "
                     f"({g['exemple_page_sans_film']})")
    if resume["sources_injoignables"]:
        journal("w", "Bobine : sources injoignables : " + ", ".join(resume["sources_injoignables"]))
    for p in propositions[:NB_EXEMPLES]:
        scenes = ", ".join(f"{sc['position']}:{sc['titre']}" + (" [doublon ?]" if sc["doublon"] else "")
                           for sc in p["scenes"])
        journal("i", f"Bobine : exemple — « {p['titre']} » ({p['studio']['name']}, {p['mode']}, "
                     f"{'+'.join(p['indices'])}) : {scenes}")
    if resume["sous_le_seuil"]:
        journal("w", f"Bobine : moins de {resume['seuil_abandon']} films : critère d'abandon atteint (pas de page)")
    journal("i", f"Bobine : détail dans {FICHIER_PROPOSITIONS}")


# ---------------------------------------------------------------------------------------------------------
# Écritures (étapes 2 et 3)


def duree_en_secondes(texte: str | None) -> int | None:
    """« 108:00 » (minutes:secondes) ou « 1:48:00 » → secondes."""
    if not texte:
        return None
    try:
        morceaux = [int(x) for x in str(texte).strip().split(":")]
    except ValueError:
        return None
    total = 0
    for m in morceaux:
        total = total * 60 + m
    return total if len(morceaux) > 1 else total * 60


def maintenant() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def lire_calcul() -> dict:
    donnees = lire_json(FICHIER_PROPOSITIONS, None)
    if not donnees or "propositions" not in donnees:
        raise Refus("aucun calcul : lancer d'abord « Bobine : calculer (à blanc) » (ou « Recalculer » sur la page)")
    return donnees


def lire_refus() -> dict:
    """Refus mémorisés : clé de proposition → {titre, studio, date}."""
    refus = lire_json(FICHIER_REFUS, {})
    return refus if isinstance(refus, dict) else {}


def lire_creations() -> list[dict]:
    """Journal des créations, chaque entrée numérotée (1, 2, …) dans l'ordre où elle a été faite."""
    creations = lire_json(FICHIER_CREATIONS, [])
    if not isinstance(creations, list):
        return []
    for i, c in enumerate(creations):
        c.setdefault("numero", i + 1)
    return creations


def cles_creees(creations: list[dict], depuis: str = "") -> set[str]:
    """Propositions créées ou complétées par Bobine (et pas annulées) DEPUIS le dernier calcul (`depuis` = sa date) :
    elles sont encore dans propositions.json mais déjà faites. Après un recalcul, une proposition de même clé est
    nouvelle (scène ajoutée depuis : « Compléter ») et se montre de nouveau."""
    faites = set()
    for c in creations:
        # « calcul » = date du calcul sur lequel la création a été faite (depuis 0.7.1) ; avant : date de création.
        meme_calcul = c["calcul"] == depuis if "calcul" in c else str(c.get("date") or "") >= depuis
        if c.get("cle") and not c.get("annulee") and meme_calcul:
            faites.add(c["cle"])
            faites.update(c.get("cles_reunies") or [])
    return faites


def choisir_proposition(propositions: list[dict], titre: str) -> dict:
    """La proposition dont le titre (ou la clé) correspond au réglage « Film à créer (essai) »."""
    voulu = normaliser(titre)
    if not voulu:
        raise Refus("le réglage « Film à créer (essai) » est vide : y mettre le titre d'un film proposé")
    trouves = [p for p in propositions if normaliser(p["titre"]) == voulu or p["cle"] == titre.strip()]
    if not trouves:
        raise Refus(f"aucun film proposé ne s'appelle « {titre} » dans le dernier calcul")
    if len(trouves) > 1:
        raise Refus(f"« {titre} » correspond à {len(trouves)} propositions (studios "
                    f"{', '.join(p['studio']['name'] for p in trouves)}) : mettre la clé, ex. « {trouves[0]['cle']} »")
    return trouves[0]


def proposition_par_cle(propositions: list[dict], cle: str) -> dict:
    p = next((p for p in propositions if p["cle"] == cle), None)
    if not p:
        raise Refus("cette proposition n'est plus dans le dernier calcul : recharger la page (ou recalculer)")
    return p


def reunir(propositions: list[dict], p: dict, avec) -> dict:
    """Réunion à la main (page) : la proposition `p` et celles des clés `avec` (même titre, autres studios) forment un
    seul film, au studio qui a le plus de scènes. Les scènes gardent leur position ; doublons rendus possibles."""
    if isinstance(avec, str):
        try:
            avec = json.loads(avec) if avec.strip().startswith("[") else [avec]
        except ValueError:
            raise Refus("réunion illisible") from None
    avec = [str(c) for c in avec or [] if str(c) != p["cle"]]
    if not avec:
        return p
    autres = [proposition_par_cle(propositions, c) for c in avec]
    titre = p["cle"].split("|", 1)[-1]
    if any(a["cle"].split("|", 1)[-1] != titre for a in autres):
        raise Refus("on ne réunit que des propositions du même titre")
    toutes = sorted([p] + autres, key=lambda x: -len(x["scenes"]))
    garde = toutes[0]
    scenes, vues = [], set()
    for x in toutes:
        for sc in x["scenes"]:
            if sc["id"] not in vues:
                scenes.append(dict(sc))
                vues.add(sc["id"])
    scenes.sort(key=lambda sc: (sc["position"], sc["id"]))
    return {**garde, "scenes": scenes, "cles_reunies": [x["cle"] for x in toutes if x is not garde],
            "indices": sorted(set().union(*[set(x["indices"]) for x in toutes]) | {"studios_reunis"}),
            "film_entier": next((x["film_entier"] for x in toutes if x.get("film_entier")), None),
            "adresse_iafd": next((x["adresse_iafd"] for x in toutes if x.get("adresse_iafd")), None),
            "adresse_gevi": next((x.get("adresse_gevi") for x in toutes if x.get("adresse_gevi")), None)}


def choisir_scenes(p: dict, choix=None) -> list[dict]:
    """Scènes à mettre dans le groupe. Sans choix : toutes sauf les doublons possibles, à leur position calculée.
    Avec un choix (liste, ou texte JSON, de {id, position}) : seulement ces scènes, qui doivent appartenir à la
    proposition, à la position donnée (0 à 999)."""
    if choix is None or choix == "":
        return [sc for sc in p["scenes"] if not sc.get("doublon")]
    if isinstance(choix, str):
        try:
            choix = json.loads(choix)
        except ValueError:
            raise Refus("choix de scènes illisible") from None
    if not isinstance(choix, list):
        raise Refus("choix de scènes illisible")
    par_id = {str(sc["id"]): sc for sc in p["scenes"]}
    retenues, vues = [], set()
    for c in choix:
        sid = str((c or {}).get("id") or "")
        if sid not in par_id:
            raise Refus(f"la scène {sid or '?'} n'est pas dans la proposition « {p['titre']} »")
        if sid in vues:
            continue
        try:
            position = int(c.get("position"))
        except (TypeError, ValueError):
            raise Refus(f"position illisible pour la scène {sid}") from None
        if not 0 <= position <= 999:
            raise Refus(f"position hors limites (0 à 999) pour la scène {sid}")
        retenues.append({**par_id[sid], "position": position})
        vues.add(sid)
    if not retenues:
        raise Refus("aucune scène choisie")
    return retenues


def ajouter_scenes(stash: Connexion, groupe_id: str, scenes: list[dict]) -> list[str]:
    """Ajoute les scènes au groupe avec leur position, en GARDANT les groupes déjà posés sur chaque scène
    (sceneUpdate remplace toute la liste)."""
    ajoutees = []
    for sc in scenes:
        actuelle = stash.requete(REQ_GROUPES_SCENE, {"id": sc["id"]}).get("findScene") or {}
        liste = [{"group_id": str(g["group"]["id"]), "scene_index": g.get("scene_index")}
                 for g in actuelle.get("groups") or [] if g.get("group")]
        if any(g["group_id"] == str(groupe_id) for g in liste):
            continue
        liste.append({"group_id": str(groupe_id), "scene_index": sc["position"]})
        stash.ecrire(MUT_SCENE, {"i": {"id": sc["id"], "groups": liste}})
        ajoutees.append(sc["id"])
    return ajoutees


def sauvegarder_si_besoin(stash: Connexion, donnees: dict) -> None:
    """Sauvegarde de la base de Stash avant la première écriture de ce calcul."""
    if donnees["resume"].get("sauvegarde_faite"):
        return
    chemin = stash.ecrire(MUT_SAUVEGARDE).get("backupDatabase")
    journal("i", f"Bobine : sauvegarde de Stash faite ({chemin or 'dossier des sauvegardes'})")
    donnees["resume"]["sauvegarde_faite"] = True
    ecrire_json(FICHIER_PROPOSITIONS, donnees, indent=1)


def remplir_fiche(actuel: dict, adresse_gevi: str | None, fiche_iafd: dict | None, tags: list[str],
                  cache: Cache | None = None, lire=None, lire_octets=None) -> dict:
    """Champs à poser sur un groupe (création : `actuel` vide ; groupe existant : sa fiche). Seulement les champs
    vides (choix du 06/12/2026) : réalisateur et résumé de la fiche GEVI, sinon IAFD ; adresses GEVI et IAFD
    ajoutées aux siennes ; tags des scènes ajoutés aux siens ; pochettes avant et arrière (GEVI, sinon IAFD)."""
    fiche_iafd = fiche_iafd or {}
    details: dict = {}
    m = re.search(r"/video/(\d+)", adresse_gevi or "")
    if m:
        cache_ = cache or Cache()
        details = details_gevi(cache_, m.group(1), {"appels": 0, "erreurs": 0}, lire) or {}
        if cache is None:
            cache_.enregistrer()
    champs: dict = {}
    if not (actuel.get("director") or "").strip():
        r = ", ".join(details.get("realisateurs") or []) or (fiche_iafd.get("director") or "").strip()
        if r:
            champs["director"] = r
    if not (actuel.get("synopsis") or "").strip():
        r = details.get("resume") or (fiche_iafd.get("synopsis") or "").strip()
        if r:
            champs["synopsis"] = r
    urls = list(actuel.get("urls") or [])
    for u in list(fiche_iafd.get("urls") or []) + ([adresse_gevi] if adresse_gevi else []):
        if u and u not in urls:
            urls.append(u)
    if urls != list(actuel.get("urls") or []):
        champs["urls"] = urls
    deja = [str(x["id"]) for x in actuel.get("tags") or []]
    tous = deja + [x for x in dict.fromkeys(str(x) for x in tags) if x not in deja]
    if tous != deja:
        champs["tag_ids"] = tous
    sans_avant = not actuel or "default=true" in str(actuel.get("front_image_path") or "")
    if sans_avant and not actuel.get("_avant_pose"):
        img = image_externe(details["avant"], lire_octets) if details.get("avant") else None
        img = img or fiche_iafd.get("front_image")
        if img:
            champs["front_image"] = img
    if not actuel.get("back_image_path"):
        img = image_externe(details["arriere"], lire_octets) if details.get("arriere") else None
        img = img or fiche_iafd.get("back_image")
        if img:
            champs["back_image"] = img
    return champs


def completer_fiche(stash: Connexion, gid: str, adresse_gevi: str | None, adresse_iafd: str | None,
                    tags: list[str], cache: Cache | None = None) -> list[str]:
    """Remplit les champs vides d'un groupe existant (relu juste avant) ; rend les noms des champs posés."""
    actuel = stash.requete(REQ_GROUPE_FICHE, {"id": gid}).get("findGroup")
    if not actuel:
        return []
    fiche_iafd = {}
    if adresse_iafd:
        try:
            fiche_iafd = stash.requete(REQ_GROUPE_URL_COMPLET, {"u": adresse_iafd}).get("scrapeGroupURL") or {}
        except Injoignable:
            fiche_iafd = {}
    champs = remplir_fiche(actuel, adresse_gevi, fiche_iafd, tags, cache)
    if champs:
        stash.ecrire(MUT_FICHE, {"i": {"id": gid, **champs}})
    return sorted(champs)


def creer_proposition(stash: Connexion, p: dict, scenes: list[dict], origine: str) -> dict:
    """Crée le groupe de la proposition (ou complète le groupe du même nom) avec ces scènes ; note la création."""
    # Anti-doublon : juste avant de créer, un groupe du même nom (même studio ou sans studio) existe-t-il ?
    existants = stash.requete(REQ_GROUPES_NOM, {"n": p["titre"]}).get("findGroups", {}).get("groups") or []
    meme = [g for g in existants if normaliser(g["name"]) == normaliser(p["titre"])
            and str((g.get("studio") or {}).get("id") or "") in ("", str(p["studio"]["id"]))]
    if p["mode"] == "completer" and p.get("groupe_existant"):
        # Le groupe trouvé au calcul passe en premier (il peut être d'un autre studio : réunion à la main).
        meme = [{"id": p["groupe_existant"]["id"], "name": p["groupe_existant"]["name"]}] + \
               [g for g in meme if str(g["id"]) != str(p["groupe_existant"]["id"])]

    if meme:
        groupe = meme[0]
        ajoutees = ajouter_scenes(stash, groupe["id"], scenes)
        completer_fiche(stash, str(groupe["id"]), p.get("adresse_gevi"), p.get("adresse_iafd"),
                        [x for sc in scenes for x in sc.get("tags") or []])
        entree = {"groupe_id": str(groupe["id"]), "nom": groupe["name"], "cree": False, "scenes_ajoutees": ajoutees}
        message = f"groupe « {groupe['name']} » ({groupe['id']}) complété : {len(ajoutees)} scènes ajoutées"
    else:
        entree_groupe = {"name": p["titre"], "studio_id": p["studio"]["id"] or None}
        entier = next((sc for sc in scenes if sc.get("film_entier")), None)
        date = (entier or {}).get("date") or next((sc["date"] for sc in scenes if sc.get("date")), "")
        if date:
            entree_groupe["date"] = date
        avant_pose = False
        if entier:
            image = stash.image(f"/scene/{entier['id']}/screenshot")
            if image:
                entree_groupe["front_image"] = image
                avant_pose = True
        f = {}
        if p.get("adresse_iafd"):
            # Scraper de groupe : seulement les champs vides ; jamais son nom ni son studio.
            try:
                f = stash.requete(REQ_GROUPE_URL_COMPLET, {"u": p["adresse_iafd"]}).get("scrapeGroupURL") or {}
            except Injoignable:
                f = {}
            if duree_en_secondes(f.get("duration")):
                entree_groupe["duration"] = duree_en_secondes(f.get("duration"))
            if f.get("date") and not entree_groupe.get("date"):
                entree_groupe["date"] = f["date"]
        # Fiche : réalisateur, résumé, adresses, tags des scènes, pochettes (avant = film entier, sinon GEVI, sinon
        # IAFD ; arrière = GEVI, sinon IAFD).
        champs = remplir_fiche({"_avant_pose": avant_pose} if avant_pose else {}, p.get("adresse_gevi"), f,
                               [x for sc in scenes for x in sc.get("tags") or []])
        if avant_pose:
            champs.pop("front_image", None)
        for cle_c, valeur in champs.items():
            entree_groupe.setdefault(cle_c, valeur)
        groupe = stash.ecrire(MUT_GROUPE, {"i": entree_groupe}).get("groupCreate") or {}
        if not groupe.get("id"):
            raise Injoignable("Stash n'a pas rendu le groupe créé")
        ajoutees = ajouter_scenes(stash, groupe["id"], scenes)
        entree = {"groupe_id": str(groupe["id"]), "nom": groupe.get("name") or p["titre"], "cree": True,
                  "scenes_ajoutees": ajoutees}
        message = f"groupe « {entree['nom']} » ({groupe['id']}) créé : {len(ajoutees)} scènes"

    try:
        essais = lire_json(FICHIER_FICHES, {})
        sorte = p.get("sorte") or sorte_de_proposition(p)
        memo = essais.setdefault(CLE_SORTES, {})
        # Groupe complété dont la sorte a déjà été posée une fois : jamais reposée (Julien a pu la retirer, I9).
        choisie = bool(p.get("sorte_choisie"))      # pastille changée sur la page : appliquée (M5 d'Ultron)
        if (entree["cree"] or choisie or entree["groupe_id"] not in memo) and \
                poser_sorte(stash, Marques(stash, lire_reglages(stash)), entree["groupe_id"], sorte, memo,
                            forcer=choisie):
            entree["sorte"] = sorte
        enregistrer_memoire(essais)
    except Injoignable as e:
        journal("w", f"Bobine : sorte Film / Scènes non posée sur « {entree['nom']} » ({e})")
    creations = lire_creations()
    if p.get("cles_reunies"):
        entree["cles_reunies"] = p["cles_reunies"]
    calcul = ((lire_json(FICHIER_PROPOSITIONS, None) or {}).get("resume") or {}).get("date") or ""
    entree.update({"cle": p["cle"], "studio": p["studio"].get("name") or "", "origine": origine, "calcul": calcul,
                   "date": maintenant(), "numero": max([c["numero"] for c in creations] + [0]) + 1})
    creations.append(entree)
    ecrire_json(FICHIER_CREATIONS, creations, indent=1)
    journal("i", f"Bobine : {message}")
    return {"message": message, **entree}


def tache_creer(stash: Connexion, reglages: dict, args: dict | None = None) -> dict:
    """Un film : celui de la clé `cle` (page) ou celui du réglage « Film à créer (essai) » (tâche)."""
    args = args or {}
    stash.ecritures_autorisees = bool(reglages.get("ecritures"))
    donnees = lire_calcul()
    if args.get("cle"):
        p = proposition_par_cle(donnees["propositions"], str(args["cle"]))
    else:
        p = choisir_proposition(donnees["propositions"], str(reglages.get("essai") or ""))
    if args.get("avec"):
        p = reunir(donnees["propositions"], p, args["avec"])
    if str(args.get("sorte") or "") in ("film", "scenes"):
        p = {**p, "sorte": str(args["sorte"]), "sorte_choisie": True}
    scenes = choisir_scenes(p, args.get("scenes"))
    if not stash.ecritures_autorisees:
        raise Refus("« Autoriser les écritures » n'est pas coché dans les réglages de Bobine")
    sauvegarder_si_besoin(stash, donnees)
    return creer_proposition(stash, p, scenes, "page" if args.get("cle") else "essai")


def tache_creer_lot(stash: Connexion, reglages: dict, args: dict) -> dict:
    """Toutes les propositions sûres d'un studio, sauf les refusées et celles déjà créées."""
    stash.ecritures_autorisees = bool(reglages.get("ecritures"))
    studio = str(args.get("studio") or "")
    if not studio:
        raise Refus("studio manquant")
    donnees = lire_calcul()
    refus, faites = lire_refus(), cles_creees(lire_creations(), (donnees.get("resume") or {}).get("date") or "")
    sauf = args.get("sauf") or []
    if isinstance(sauf, str):
        try:
            sauf = json.loads(sauf)
        except ValueError:
            sauf = []
    sauf = {str(c) for c in sauf}                     # propositions réunies à la main sur la page, pas encore créées
    lot = [p for p in donnees["propositions"] if str(p["studio"]["id"]) == studio and p["sure"]
           and p["cle"] not in refus and p["cle"] not in faites and p["cle"] not in sauf]
    if not lot:
        raise Refus("aucune proposition sûre à créer pour ce studio")
    if not stash.ecritures_autorisees:
        raise Refus("« Autoriser les écritures » n'est pas coché dans les réglages de Bobine")
    nom = lot[0]["studio"].get("name") or studio
    journal("i", f"Bobine : lot « {nom} » — {len(lot)} propositions sûres")
    sauvegarder_si_besoin(stash, donnees)
    faits, echecs, pannes = [], [], 0
    for i, p in enumerate(lot):
        try:
            r = creer_proposition(stash, p, choisir_scenes(p), "lot")
            faits.append({"titre": p["titre"], "groupe_id": r["groupe_id"], "cree": r["cree"],
                          "scenes": len(r["scenes_ajoutees"])})
            pannes = 0
        except Refus as e:
            echecs.append({"titre": p["titre"], "raison": str(e)})
        except Injoignable as e:
            echecs.append({"titre": p["titre"], "raison": f"Stash injoignable : {e}"})
            pannes += 1
            if pannes >= 3:
                journal("e", "Bobine : lot arrêté après 3 erreurs de Stash de suite")
                break
        progression((i + 1) / len(lot))
    message = (f"lot « {nom} » : {len(faits)} films créés ou complétés"
               + (f", {len(echecs)} en échec" if echecs else ""))
    for e in echecs:
        journal("w", f"Bobine : lot — « {e['titre']} » : {e['raison']}")
    journal("i", f"Bobine : {message}")
    return {"message": message, "faits": faits, "echecs": echecs}


def completer_collection(stash: "Connexion", marques: "Marques", g: dict, cle_tmdb: str, cache: Cache,
                         memo: dict | None = None) -> list[str]:
    """Fiche d'un groupe Collection : tag « Collection », affiche et résumé TMDB (seulement s'ils sont vides)."""
    actuel = stash.requete(REQ_GROUPE_FICHE, {"id": g["id"]}).get("findGroup")
    if not actuel:
        return []
    champs = champs_collection(actuel, fiche_collection_tmdb(cache, g["collection"], cle_tmdb) if cle_tmdb else None)
    tags = [str(t["id"]) for t in actuel.get("tags") or []]
    if "tag" in (g.get("manques") or ["tag"]):
        tag = marques.id("collection", creer=True)
        if tag and tag not in tags:
            champs["tag_ids"] = tags + [tag]
    if champs:
        stash.ecrire(MUT_FICHE, {"i": {"id": str(g["id"]), **champs}})
    if memo is not None:
        memo[str(g["id"])] = True
    return sorted(champs)


def tache_fiches(stash: Connexion, reglages: dict) -> dict:
    """Complète la fiche des groupes du dernier calcul (relus juste avant ; seulement les champs vides, tags et
    adresses ajoutés ; jamais une pochette, un réalisateur ou un résumé remplacés)."""
    stash.ecritures_autorisees = bool(reglages.get("ecritures"))
    donnees = lire_calcul()
    liste = donnees.get("a_completer") or []
    if not liste:
        raise Refus("aucune fiche de groupe à compléter au dernier calcul")
    if not stash.ecritures_autorisees:
        raise Refus("« Autoriser les écritures » n'est pas coché dans les réglages de Bobine")
    sauvegarder_si_besoin(stash, donnees)
    cache = Cache()
    essais = lire_json(FICHIER_FICHES, {})
    memo = essais.setdefault(CLE_SORTES, {})
    marques = Marques(stash, reglages)
    cle_tmdb = str(reglages.get("tmdb_cle") or "").strip()
    faits, rien, pannes = [], [], 0
    for i, g in enumerate(liste):
        progression((i + 1) / len(liste))
        try:
            if g.get("collection"):
                champs = completer_collection(stash, marques, g, cle_tmdb, cache,
                                              essais.setdefault(CLE_COLLECTIONS, {}))
                manques_restants = [m for m in g.get("manques") or [] if m != "tag" and
                                    {"avant": "front_image", "resume": "synopsis"}[m] not in champs]
                if manques_restants:
                    essais[str(g["id"])] = {"signature": ["collection", g["collection"], manques_restants],
                                            "t": time.time()}
                (faits if champs else rien).append(g["name"])
                pannes = 0
                continue
            champs = completer_fiche(stash, g["id"], g.get("adresse_gevi"), g.get("adresse_iafd"), g.get("tags") or [],
                                     cache) if (g.get("manques") or g.get("tags") or not g.get("sorte")) else []
            if g.get("sorte") and poser_sorte(stash, marques, str(g["id"]), g["sorte"], memo):
                champs = sorted(set(champs) | {"sorte"})
            pannes = 0
        except Injoignable as e:
            journal("w", f"Bobine : fiche « {g['name']} » — Stash injoignable ({e})")
            rien.append(g["name"])
            pannes += 1
            if pannes >= 3:
                journal("e", "Bobine : fiches arrêtées après 3 erreurs de Stash de suite")
                break
            continue
        (faits if champs else rien).append(g["name"])
        if "manques" in g:   # calcul 1.2.3 ou plus : on retient ce qui reste vide faute de source
            poses = {CHAMP_MANQUE[c] for c in champs if c in CHAMP_MANQUE}
            restants = [m for m in g["manques"] if m not in poses]
            if restants:
                essais[str(g["id"])] = {"signature": [g.get("adresse_gevi") or "", g.get("adresse_iafd") or "",
                                                      restants], "t": time.time()}
            else:
                essais.pop(str(g["id"]), None)
        if champs:
            journal("i", f"Bobine : fiche « {g['name']} » complétée ({', '.join(champs)})")
        if i % 20 == 19:
            cache.enregistrer()
    cache.enregistrer()
    enregistrer_memoire(essais)
    traites = {str(g["id"]) for g in liste[:i + 1]} if liste else set()
    donnees["a_completer"] = [g for g in liste if str(g["id"]) not in traites]   # par identifiant (M2 d'Ultron)
    donnees["resume"]["groupes_a_completer"] = len(donnees["a_completer"])
    ecrire_json(FICHIER_PROPOSITIONS, donnees, indent=1)
    message = f"fiches complétées : {len(faits)} groupes" + (f", rien à ajouter pour {len(rien)}" if rien else "")
    journal("i", f"Bobine : {message}")
    return {"message": message, "faits": faits, "rien": rien}


def tache_lier(stash: Connexion, reglages: dict, args: dict) -> dict:
    """Lien fait à la main sur la page : scène manquante n° `numero` du groupe `groupe_id` = scène `scene_id` de Stash.
    La scène entre dans le groupe à ce numéro (ses autres groupes gardés), l'adresse GEVI de l'épisode s'ajoute à ses
    adresses, sa date est remplie si elle est vide. Annulable comme une création (retrait du groupe seulement)."""
    stash.ecritures_autorisees = bool(reglages.get("ecritures"))
    gid, sid = str(args.get("groupe_id") or ""), str(args.get("scene_id") or "")
    try:
        numero = int(args.get("numero"))
    except (TypeError, ValueError):
        raise Refus("numéro de scène illisible") from None
    if not gid or not sid or not 0 <= numero <= 999:
        raise Refus("lien incomplet (groupe, numéro, scène)")
    donnees = lire_calcul()
    inc = next((g for g in donnees.get("incomplets") or [] if str(g["groupe"]["id"]) == gid), None)
    manquante = next((m for m in (inc or {}).get("manquantes") or [] if int(m["numero"]) == numero), None)
    if not manquante:
        raise Refus("cette scène manquante n'est plus dans le dernier calcul : recharger la page")
    if not stash.ecritures_autorisees:
        raise Refus("« Autoriser les écritures » n'est pas coché dans les réglages de Bobine")
    s = stash.requete(REQ_SCENE_LIEN, {"id": sid}).get("findScene")
    if not s:
        raise Refus(f"la scène {sid} n'existe pas dans Stash")
    groupes_s = [{"group_id": str(g["group"]["id"]), "scene_index": g.get("scene_index")}
                 for g in s.get("groups") or [] if g.get("group")]
    if any(g["group_id"] == gid for g in groupes_s):
        raise Refus(f"« {s.get('title') or sid} » est déjà dans ce groupe")
    sauvegarder_si_besoin(stash, donnees)
    entree = {"id": sid, "groups": groupes_s + [{"group_id": gid, "scene_index": numero}]}
    ajouts = ["groupe"]
    adresse_ep = manquante.get("adresse")
    if adresse_ep and adresse_ep not in (s.get("urls") or []):
        entree["urls"] = list(s.get("urls") or []) + [adresse_ep]
        ajouts.append("adresse GEVI")
    if not s.get("date") and manquante.get("date"):
        entree["date"] = manquante["date"]
        ajouts.append("date")
    stash.ecrire(MUT_SCENE, {"i": entree})
    creations = lire_creations()
    nom_groupe = inc["groupe"]["name"]
    creations.append({"groupe_id": gid, "nom": nom_groupe, "cree": False, "scenes_ajoutees": [sid],
                      "cle": f"lien|{gid}|{numero}", "studio": inc["groupe"].get("studio") or "", "origine": "lien",
                      "date": maintenant(), "calcul": (donnees.get("resume") or {}).get("date") or "",
                      "numero": max([c["numero"] for c in creations] + [0]) + 1})
    ecrire_json(FICHIER_CREATIONS, creations, indent=1)
    inc["manquantes"] = [m for m in inc["manquantes"] if int(m["numero"]) != numero]
    inc["presentes"] = int(inc.get("presentes") or 0) + 1
    donnees["incomplets"] = [g for g in donnees["incomplets"] if g["manquantes"]]
    ecrire_json(FICHIER_PROPOSITIONS, donnees, indent=1)
    message = (f"« {s.get('title') or sid} » liée à la scène {numero} de « {nom_groupe} » ({', '.join(ajouts)})")
    journal("i", f"Bobine : {message}")
    return {"message": message}


def tache_refuser(args: dict) -> dict:
    """Mémorise un refus (dans le dossier du plugin, rien n'est écrit dans Stash)."""
    cle = str(args.get("cle") or "")
    if not cle:
        raise Refus("proposition manquante")
    donnees = lire_json(FICHIER_PROPOSITIONS, None) or {}
    p = next((p for p in (donnees.get("propositions") or []) + (donnees.get("collections") or [])
              if p["cle"] == cle), None)
    refus = lire_refus()
    refus[cle] = {"titre": (p or {}).get("titre") or str(args.get("titre") or cle.split("|", 1)[-1]),
                  "studio": ((p or {}).get("studio") or {}).get("name") or "", "date": maintenant()}
    if cle.startswith("collection|"):
        refus[cle]["type"] = "collection"
    ecrire_json(FICHIER_REFUS, refus, indent=1)
    journal("i", f"Bobine : « {refus[cle]['titre']} » refusé (ne sera plus proposé)")
    return {"message": f"« {refus[cle]['titre']} » refusé"}


def tache_ne_plus_refuser(args: dict) -> dict:
    cle = str(args.get("cle") or "")
    refus = lire_refus()
    if cle not in refus:
        raise Refus("ce film n'est pas dans les refus")
    titre = refus.pop(cle)["titre"]
    ecrire_json(FICHIER_REFUS, refus, indent=1)
    journal("i", f"Bobine : « {titre} » de nouveau proposé")
    return {"message": f"« {titre} » de nouveau proposé"}


def _liste_args(valeur) -> list[str]:
    if isinstance(valeur, str):
        try:
            valeur = json.loads(valeur)
        except ValueError:
            valeur = []
    return [str(x) for x in valeur or []]


def tache_creer_collection(stash: Connexion, reglages: dict, args: dict) -> dict:
    """Crée le groupe d'une collection (ou complète celui qui existe) : ses sous-groupes sont les groupes des films,
    dans l'ordre choisi ; un film présent sans groupe reçoit le sien (« film seul »). Tout est noté pour l'annulation
    (C3 d'Ultron) ; le groupe est reconnu par l'adresse TMDB de la collection, jamais par son nom."""
    stash.ecritures_autorisees = bool(reglages.get("ecritures"))
    donnees = lire_calcul()
    cle = str(args.get("cle") or "")
    p = next((c for c in donnees.get("collections") or [] if c["cle"] == cle), None)
    if not p:
        raise Refus("cette collection n'est pas dans le dernier calcul : « Recalculer »")
    par_tmdb = {m["tmdb"]: m for m in p["membres"]}
    voulus = _liste_args(args.get("membres")) if args.get("membres") not in (None, "") else \
        [m["tmdb"] for m in p["membres"] if not m.get("deja")]
    nouveaux = [par_tmdb[t] for t in voulus if t in par_tmdb and not par_tmdb[t].get("deja")]
    deja = [m for m in p["membres"] if m.get("deja")]
    if p["mode"] == "nouveau" and len(nouveaux) < SEUIL_COLLECTION:
        raise Refus(f"il faut au moins {SEUIL_COLLECTION} films pour créer une collection")
    if not nouveaux:
        raise Refus("aucun film à ajouter à cette collection")
    if not stash.ecritures_autorisees:
        raise Refus("« Autoriser les écritures » n'est pas coché dans les réglages de Bobine")

    # Relu juste avant d'écrire : la collection existe-t-elle déjà (adresse TMDB) ?
    groupes = stash.requete(REQ_GROUPES).get("findGroups", {}).get("groups") or []
    par_id = {str(g["id"]): g for g in groupes}
    existante = next((g for g in groupes if collection_du_groupe(g) == p["tmdb"]), None)
    if p["mode"] == "nouveau" and existante:
        raise Refus(f"la collection existe déjà dans Stash (« {existante['name']} ») : « Recalculer »")
    if p["mode"] == "completer" and not existante:
        raise Refus("le groupe de cette collection n'existe plus : « Recalculer »")

    # Tout est vérifié AVANT la première écriture (1 et 13 d'Ultron) : groupes encore là, seuil, rien en double.
    # Nouvelle collection : l'ordre choisi sur la page ; collection existante : les nouveaux films à la suite.
    plan = []
    for m in nouveaux:
        gid = (m.get("groupe") or {}).get("id")
        if m["mode"] == "film_seul":
            actuelle = stash.requete(REQ_GROUPES_SCENE, {"id": m["scene"]["id"]}).get("findScene") or {}
            gid = groupe_du_film(actuelle, par_id)
            plan.append((m, gid))                         # gid vide : groupe à créer
        elif gid and stash.requete(REQ_GROUPE_COLLECTION, {"id": gid}).get("findGroup"):
            plan.append((m, gid))
        else:
            journal("w", f"Bobine : collection — le groupe de « {m['titre']} » n'existe plus, film laissé de côté")
    actuels = []
    if existante:
        actuelle = stash.requete(REQ_GROUPE_COLLECTION, {"id": existante["id"]}).get("findGroup") or {}
        actuels = [(str(x["group"]["id"]), x.get("description")) for x in actuelle.get("sub_groups") or []
                   if x.get("group")]
    deja_ids = {g for g, _ in actuels}
    vus, plan_unique = set(), []
    for m, gid in plan:
        if gid and (gid in vus or gid in deja_ids):
            continue
        if gid:
            vus.add(gid)
        plan_unique.append((m, gid))
    if not plan_unique:
        raise Refus("aucun film à ajouter : « Recalculer »")
    if not existante and len(plan_unique) < SEUIL_COLLECTION:
        raise Refus(f"moins de {SEUIL_COLLECTION} films encore présents : « Recalculer »")
    sauvegarder_si_besoin(stash, donnees)

    marques = Marques(stash, lire_reglages(stash))
    cle_tmdb = str(lire_reglages(stash).get("tmdb_cle") or "").strip()
    groupes_crees, ordre = [], []
    entree_c = {"groupe_id": str(existante["id"]) if existante else None,
                "nom": existante["name"] if existante else p["titre"], "cree": False}
    try:
        for m, gid in plan_unique:
            if not gid:
                sc = m["scene"]
                entree = {"name": m["titre"], "urls": [ADRESSE_FILM_TMDB.format(m["tmdb"])],
                          "tag_ids": [marques.id("film", creer=True)]}
                studio = sc.get("studio_id") or (p.get("studio") or {}).get("id")
                if studio:
                    entree["studio_id"] = studio
                if sc.get("date"):
                    entree["date"] = sc["date"]
                image = stash.image(f"/scene/{sc['id']}/screenshot")
                if image:
                    entree["front_image"] = image
                cree = stash.ecrire(MUT_GROUPE, {"i": entree}).get("groupCreate") or {}
                if not cree.get("id"):
                    raise Injoignable("Stash n'a pas rendu le groupe créé")
                gid = str(cree["id"])
                groupes_crees.append({"id": gid, "nom": m["titre"], "scene": sc["id"]})
                ajouter_scenes(stash, gid, [{"id": sc["id"], "position": 0}])
            ordre.append(gid)
        if existante:
            # À la suite, sans toucher à l'ordre ni aux descriptions déjà posés (4 d'Ultron).
            nouvelle = [{"group_id": g, "description": d} for g, d in actuels] + \
                       [{"group_id": g, "description": str(len(actuels) + i + 1)} for i, g in enumerate(ordre)]
            stash.ecrire(MUT_FICHE, {"i": {"id": str(existante["id"]), "sub_groups": nouvelle}})
            message = f"collection « {existante['name']} » complétée : {len(ordre)} films ajoutés"
        else:
            entree = {"name": p["titre"], "urls": [p["adresse"]],
                      "sub_groups": [{"group_id": g, "description": str(i + 1)} for i, g in enumerate(ordre)]}
            if (p.get("studio") or {}).get("id"):
                entree["studio_id"] = p["studio"]["id"]
            # Tags des films sans ceux de Bobine (C2 d'Ultron), plus le tag Collection ; affiche et résumé TMDB.
            a_nous = {i for i in (marques.id("film"), marques.id("scenes")) if i}
            tags = list(dict.fromkeys(str(t["id"]) for g in ordre for t in (par_id.get(g) or {}).get("tags") or []
                                      if str(t["id"]) not in a_nous))
            entree["tag_ids"] = tags + [marques.id("collection", creer=True)]
            if cle_tmdb:
                cache = Cache()
                entree.update(champs_collection({}, fiche_collection_tmdb(cache, p["tmdb"], cle_tmdb)))
                cache.enregistrer()
            cree = stash.ecrire(MUT_GROUPE, {"i": entree}).get("groupCreate") or {}
            if not cree.get("id"):
                raise Injoignable("Stash n'a pas rendu le groupe créé")
            entree_c.update({"groupe_id": str(cree["id"]), "nom": cree.get("name") or p["titre"], "cree": True})
            message = f"collection « {entree_c['nom']} » ({cree['id']}) créée : {len(ordre)} films"
    except (Injoignable, Refus):
        if groupes_crees:
            # Échec en route : ce qui a été écrit est noté, donc annulable (1 d'Ultron).
            noter_creation_collection(p, donnees, {**entree_c, "cree": False, "groupe_id": None,
                                                   "inachevee": True}, [], groupes_crees)
        raise
    ajoutes = list(ordre)
    entree_c = noter_creation_collection(p, donnees, entree_c, ajoutes, groupes_crees)
    if entree_c.get("cree"):                 # tag Collection posé à la création : jamais remis s'il est retiré (D5)
        essais = lire_json(FICHIER_FICHES, {})
        essais.setdefault(CLE_COLLECTIONS, {})[entree_c["groupe_id"]] = True
        enregistrer_memoire(essais)
    journal("i", f"Bobine : {message}")
    return {"message": message, **entree_c}


def noter_creation_collection(p: dict, donnees: dict, entree_c: dict, ajoutes: list[str],
                              groupes_crees: list[dict]) -> dict:
    creations = lire_creations()
    calcul = (donnees.get("resume") or {}).get("date") or ""
    entree_c = {**entree_c, "type": "collection", "cle": p["cle"], "sous_groupes_ajoutes": ajoutes,
                "groupes_crees": groupes_crees, "scenes_ajoutees": [],
                "studio": (p.get("studio") or {}).get("name") or "", "origine": "page", "calcul": calcul,
                "date": maintenant(), "numero": max([c["numero"] for c in creations] + [0]) + 1}
    creations.append(entree_c)
    ecrire_json(FICHIER_CREATIONS, creations, indent=1)
    return entree_c


REQ_GROUPE_FILM = ("query G($id: ID!) { findGroup(id: $id) { id name scenes { id }"
                   " sub_groups { group { id } } containing_groups { group { id } } } }")


def annuler_collection(stash: Connexion, c: dict) -> str:
    """Défait une création de collection seulement si personne n'a touché à ses sous-groupes ; puis les groupes
    « film seul » créés pour elle, seulement s'ils sont intacts : même nom, une seule scène (la leur), aucun
    sous-groupe, plus rattachés à aucune collection (2 d'Ultron). Une reprise après une panne repart où elle
    s'était arrêtée (3 d'Ultron)."""
    morceaux = []
    if c.get("groupe_id") and not c.get("collection_defaite"):
        g = stash.requete(REQ_GROUPE_COLLECTION, {"id": c["groupe_id"]}).get("findGroup")
        if not g and not c["cree"]:
            raise Refus(f"le groupe {c['groupe_id']} n'existe plus")
        if g:
            actuels = [(str(x["group"]["id"]), x.get("description")) for x in g.get("sub_groups") or []
                       if x.get("group")]
            if c["cree"]:
                if normaliser(g["name"]) != normaliser(c["nom"]) or \
                        {x[0] for x in actuels} != set(c["sous_groupes_ajoutes"]):
                    raise Refus(f"la collection « {g['name']} » a changé depuis sa création : à défaire à la main")
                stash.ecrire(MUT_DETRUIRE, {"i": {"id": c["groupe_id"]}})
                morceaux.append(f"collection « {c['nom']} » ({c['groupe_id']}) supprimée")
            else:
                reste = [{"group_id": i, "description": d} for i, d in actuels if i not in c["sous_groupes_ajoutes"]]
                stash.ecrire(MUT_FICHE, {"i": {"id": c["groupe_id"], "sub_groups": reste}})
                morceaux.append(f"{len(c['sous_groupes_ajoutes'])} films retirés de la collection « {c['nom']} »")
        c["collection_defaite"] = True
    gardes = []
    for x in c.get("groupes_crees") or []:
        f = stash.requete(REQ_GROUPE_FILM, {"id": x["id"]}).get("findGroup")
        if not f:
            continue
        intact = (normaliser(f.get("name")) == normaliser(x["nom"])
                  and [str(sc["id"]) for sc in f.get("scenes") or []] == [str(x["scene"])]
                  and not f.get("sub_groups") and not f.get("containing_groups"))
        if intact:
            stash.ecrire(MUT_DETRUIRE, {"i": {"id": x["id"]}})
        else:
            gardes.append(f.get("name") or x["nom"])
    if c.get("groupes_crees"):
        n = len(c["groupes_crees"]) - len(gardes)
        morceaux.append(f"{n} groupes de film supprimés")
    if gardes:
        morceaux.append(f"gardés car modifiés depuis : {', '.join(gardes)}")
    return " ; ".join(morceaux) or "rien à défaire"


def tache_annuler(stash: Connexion, reglages: dict, args: dict | None = None) -> dict:
    """Défait une création (`numero`, depuis la page) ou la dernière (tâche), si personne n'y a touché."""
    args = args or {}
    stash.ecritures_autorisees = bool(reglages.get("ecritures"))
    creations = lire_creations()
    restantes = [c for c in creations if not c.get("annulee")]
    if args.get("numero") not in (None, ""):
        try:
            numero = int(args["numero"])
        except (TypeError, ValueError):
            raise Refus("numéro de création illisible") from None
        restantes = [c for c in restantes if c["numero"] == numero]
        if not restantes:
            raise Refus("cette création n'existe pas ou est déjà annulée")
    if not restantes:
        raise Refus("rien à annuler")
    c = restantes[-1]
    if c.get("type") == "collection":
        if not stash.ecritures_autorisees:
            raise Refus("« Autoriser les écritures » n'est pas coché dans les réglages de Bobine")
        try:
            message = annuler_collection(stash, c)
        finally:
            ecrire_json(FICHIER_CREATIONS, creations, indent=1)      # « collection_defaite » gardé pour une reprise
        c["annulee"] = maintenant()
        ecrire_json(FICHIER_CREATIONS, creations, indent=1)
        journal("i", f"Bobine : annulation — {message}")
        return {"message": message}
    groupe = stash.requete(REQ_GROUPE, {"id": c["groupe_id"]}).get("findGroup")
    if not groupe:
        raise Refus(f"le groupe {c['groupe_id']} n'existe plus")
    if not stash.ecritures_autorisees:
        raise Refus("« Autoriser les écritures » n'est pas coché dans les réglages de Bobine")
    ids = {str(s["id"]) for s in groupe.get("scenes") or []}
    if c["cree"]:
        # Seulement si personne n'y a touché : même nom, mêmes scènes que celles que Bobine a mises.
        if normaliser(groupe["name"]) != normaliser(c["nom"]) or ids != set(c["scenes_ajoutees"]):
            raise Refus(f"le groupe « {groupe['name']} » a changé depuis sa création : à défaire à la main")
        stash.ecrire(MUT_DETRUIRE, {"i": {"id": c["groupe_id"]}})
        message = f"groupe « {c['nom']} » ({c['groupe_id']}) supprimé"
    else:
        for sid in c["scenes_ajoutees"]:
            if sid not in ids:
                continue
            actuelle = stash.requete(REQ_GROUPES_SCENE, {"id": sid}).get("findScene") or {}
            liste = [{"group_id": str(g["group"]["id"]), "scene_index": g.get("scene_index")}
                     for g in actuelle.get("groups") or [] if g.get("group") and str(g["group"]["id"]) != c["groupe_id"]]
            stash.ecrire(MUT_SCENE, {"i": {"id": sid, "groups": liste}})
        message = f"{len(c['scenes_ajoutees'])} scènes retirées du groupe « {c['nom']} » ({c['groupe_id']})"
    c["annulee"] = maintenant()
    ecrire_json(FICHIER_CREATIONS, creations, indent=1)
    journal("i", f"Bobine : annulation — {message}")
    return {"message": message}


def tache_lire(stash: Connexion) -> dict:
    """Ce qu'affiche la page : dernier calcul sans les refusées ni les déjà créées, refus, créations, réglage."""
    donnees = lire_json(FICHIER_PROPOSITIONS, None) or {}
    propositions = donnees.get("propositions") or []
    refus, creations = lire_refus(), lire_creations()
    faites = cles_creees(creations, (donnees.get("resume") or {}).get("date") or "")
    collections = donnees.get("collections") or []
    cles = {p["cle"] for p in propositions + collections}
    return {
        "version": VERSION,
        "ecritures": bool(lire_reglages(stash).get("ecritures")),
        "resume": donnees.get("resume"),
        "incomplets": donnees.get("incomplets") or [],
        "a_completer": len(donnees.get("a_completer") or []),
        "propositions": [{"sorte": sorte_de_proposition(p), **p} for p in propositions
                         if p["cle"] not in refus and p["cle"] not in faites],
        "collections": [p for p in collections if p["cle"] not in refus and p["cle"] not in faites],
        "collections_incompletes": donnees.get("collections_incompletes") or [],
        "refusees": sorted(({"cle": k, **v, "encore_proposee": k in cles} for k, v in refus.items()),
                           key=lambda r: (r.get("studio") or "", r.get("titre") or "")),
        "creations": list(reversed(creations))[:300],
    }


# ---------------------------------------------------------------------------------------------------------


def principal(entree: dict) -> dict:
    args = entree.get("args") or {}
    mode = args.get("mode") or "calculer"
    stash = Connexion(entree.get("server_connection") or {})
    try:
        if mode == "calculer":
            return {"output": tache_calculer(stash)}
        if mode == "lire":
            return {"output": tache_lire(stash)}
        if mode == "creer":
            return {"output": tache_creer(stash, lire_reglages(stash), args)}
        if mode == "basculer_sorte":
            return {"output": tache_basculer_sorte(stash, lire_reglages(stash), args)}
        if mode == "creer_collection":
            return {"output": tache_creer_collection(stash, lire_reglages(stash), args)}
        if mode == "creer_lot":
            return {"output": tache_creer_lot(stash, lire_reglages(stash), args)}
        if mode in ("fiches", "pochettes"):
            return {"output": tache_fiches(stash, lire_reglages(stash))}
        if mode == "lier":
            return {"output": tache_lier(stash, lire_reglages(stash), args)}
        if mode == "refuser":
            return {"output": tache_refuser(args)}
        if mode == "ne_plus_refuser":
            return {"output": tache_ne_plus_refuser(args)}
        if mode == "annuler":
            return {"output": tache_annuler(stash, lire_reglages(stash), args)}
    except Refus as e:
        journal("w", f"Bobine : refusé — {e}")
        return {"error": str(e)}
    except Injoignable as e:
        journal("e", f"Bobine : Stash injoignable ou en erreur — {e}")
        return {"error": f"Stash injoignable : {e}"}
    journal("w", f"Bobine {VERSION} : opération « {mode} » inconnue")
    return {"error": f"opération inconnue : {mode}"}


if __name__ == "__main__":
    print(json.dumps(principal(json.loads(sys.stdin.read() or "{}")), ensure_ascii=False))
