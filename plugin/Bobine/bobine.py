"""Bobine : propose de ranger en Groupes de Stash les scènes d'un même film.

Version 0.1.0, étape 1 : CALCUL À BLANC. Le script lit Stash et quelques sources externes, écrit
`propositions.json` dans son dossier et un résumé dans le journal de Stash. Il n'envoie AUCUNE mutation
à Stash (garde-fou dans `Connexion.requete` et test).

Indices :
  - « Part N » + même studio (règle reprise de stash-plex, app/fiche.py) ........ peut créer (étape 2)
  - fiche IAFD : titre du film lu par le scraper IAFD de Stash (scrapeGroupURL) ... peut créer (étape 2)
  - film entier du dossier « movies/ », même titre, position 0 ................... complète une proposition
  - stash-box (StashDB, ThePornDB) et GEVI ...................................... mesure seulement

Bibliothèque standard seule (le script tourne dans le conteneur de Stash, comme PlexSync 2).
Stash lance le script avec, sur l'entrée standard, un JSON : {"server_connection": {...}, "args": {...}}.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timezone

VERSION = "0.1.0"
ID_PLUGIN = "Bobine"
DOSSIER = os.path.dirname(os.path.abspath(__file__))
FICHIER_PROPOSITIONS = os.path.join(DOSSIER, "propositions.json")
FICHIER_CACHE = os.path.join(DOSSIER, "cache.json")

SEUIL_ABANDON = 30            # moins de 30 films : pas de page (choix de Julien, porte 2)
NB_EXEMPLES = 30
ECHANTILLON_SONDES = 30       # scènes interrogées par source « mesure seulement »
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
# Règles de titre (copie de stash-plex app/fiche.py ; test commun dans tests/test_bobine.py)

MOTS_PARTIE = r"part|pt\.?|partie|chapter|chapitre|episode|ep\.?"
MOTIF_PARTIE = re.compile(
    r"^(?P<base>.+?)[\s:,\-–—(]*\b(?P<mot>" + MOTS_PARTIE + r")\s*(?P<num>\d+|[IVX]+)\b\)?\s*$", re.I)
MOTS_SERIE = {"episode", "ep", "ep."}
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


def normaliser(titre: str | None) -> str:
    """Pour comparer deux titres : sans année entre parenthèses, accents, ponctuation, casse ni espaces doubles."""
    t = MOTIF_ANNEE.sub(" ", titre or "")
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w]+", " ", t.lower()).split())


def adresse(scene: dict, motif: re.Pattern) -> str | None:
    return next((str(u) for u in scene.get("urls") or [] if motif.match(str(u))), None)


def est_film_entier(scene: dict) -> bool:
    return any(re.search(r"(^|[/\\])movies[/\\]", f.get("path") or "", re.I) for f in scene.get("files") or [])


def duree(scene: dict) -> float:
    return max((float(f.get("duration") or 0) for f in scene.get("files") or []), default=0.0)


# ---------------------------------------------------------------------------------------------------------
# Connexions


class Injoignable(Exception):
    pass


class Connexion:
    """Client GraphQL de Stash, en LECTURE SEULE dans cette version."""

    def __init__(self, server_connection: dict):
        schema = server_connection.get("Scheme", "http")
        hote = server_connection.get("Host") or "localhost"
        if hote == "0.0.0.0":
            hote = "localhost"
        self.url = f"{schema}://{hote}:{server_connection.get('Port', 9999)}/graphql"
        self.entetes = {"Content-Type": "application/json"}
        cookie = server_connection.get("SessionCookie") or {}
        if cookie.get("Name"):
            self.entetes["Cookie"] = f"{cookie['Name']}={cookie.get('Value', '')}"

    def requete(self, texte: str, variables: dict | None = None) -> dict:
        if texte.lstrip().lower().startswith("mutation"):
            raise ValueError("Bobine 0.1.0 (calcul à blanc) ne modifie jamais Stash")
        return graphql(self.url, self.entetes, texte, variables, delai=60)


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


# ---------------------------------------------------------------------------------------------------------
# Cache des sources externes (dossier du plugin) : réponse gardée 30 jours, absence 7 jours


class Cache:
    def __init__(self, chemin: str = FICHIER_CACHE):
        self.chemin = chemin
        try:
            with open(chemin, encoding="utf-8") as f:
                self.valeurs = json.load(f)
        except (OSError, ValueError):
            self.valeurs = {}

    def lire(self, cle: str):
        v = self.valeurs.get(cle)
        if not v:
            return None
        jours = CACHE_JOURS if v.get("valeur") else CACHE_ABSENCE_JOURS
        if time.time() - v.get("t", 0) > jours * 86400:
            return None
        return v

    def ecrire(self, cle: str, valeur) -> None:
        self.valeurs[cle] = {"t": time.time(), "valeur": valeur}

    def enregistrer(self) -> None:
        temporaire = self.chemin + ".tmp"
        with open(temporaire, "w", encoding="utf-8") as f:
            json.dump(self.valeurs, f, ensure_ascii=False)
        os.replace(temporaire, self.chemin)


# ---------------------------------------------------------------------------------------------------------
# Lecture de Stash

REQ_VERSION = "query { version { version } }"
REQ_STASH_BOX = "query { configuration { general { stashBoxes { endpoint api_key name } } } }"
REQ_SCENES = (
    "query Scenes($p: Int!, $n: Int!) { findScenes(filter: {page: $p, per_page: $n, sort: \"id\", direction: ASC})"
    " { count scenes { id title date studio { id name } urls files { path duration }"
    " groups { group { id name } scene_index } stash_ids { endpoint stash_id } } } }"
)
REQ_GROUPES = "query { findGroups(filter: {per_page: -1}) { groups { id name studio { id } } } }"
REQ_GROUPE_URL = "query GroupeURL($u: String!) { scrapeGroupURL(url: $u) { name } }"
REQ_SCENE_URL = "query SceneURL($u: String!) { scrapeSceneURL(url: $u) { title groups { name } } }"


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


def titre_iafd(stash: Connexion, cache: Cache, url: str, etat: dict) -> str | None:
    """Titre de la fiche IAFD (scraper IAFD de Stash, rien n'est enregistré). Vu le 05/12/2026 dans stash-plex :
    quand ce titre diffère de celui de la scène, c'est le film auquel elle appartient."""
    cle = f"iafd:{url}"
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


# ---------------------------------------------------------------------------------------------------------
# Sondes « mesure seulement » : elles comptent, elles ne proposent rien


def type_interne(t: dict | None) -> str | None:
    while t and t.get("ofType"):
        t = t["ofType"]
    return (t or {}).get("name")


def sonder_stash_box(boite: dict, scenes: list[dict], cache: Cache) -> dict:
    """La stash-box connaît-elle le film d'une scène ? Introspection du type Scene, puis échantillon."""
    nom = boite.get("name") or boite.get("endpoint")
    res = {"source": nom, "scenes_liees": 0, "echantillon": 0, "avec_film": 0, "champs_film": [], "etat": "ok"}
    entetes = {"Content-Type": "application/json", "ApiKey": boite.get("api_key") or ""}
    url = boite.get("endpoint") or ""
    ids = [s for s in scenes for i in s.get("stash_ids") or [] if i.get("endpoint") == url]
    res["scenes_liees"] = len(ids)
    try:
        champs = (graphql(url, entetes, "query { __type(name: \"Scene\") { fields { name type { name kind"
                          " ofType { name kind ofType { name kind ofType { name } } } } } } }")
                  .get("__type") or {}).get("fields") or []
    except Injoignable as e:
        res["etat"] = f"injoignable ({str(e)[:80]})"
        return res
    films = [c for c in champs if re.search(r"movie|group|film", c.get("name") or "", re.I)]
    res["champs_film"] = [c["name"] for c in films]
    if not films or not ids:
        res["etat"] = "aucun champ de film" if not films else "aucune scène liée"
        return res
    champ = films[0]
    try:
        sous = (graphql(url, entetes, "query T($n: String!) { __type(name: $n) { fields { name } } }",
                        {"n": type_interne(champ.get("type"))}).get("__type") or {}).get("fields") or []
    except Injoignable:
        sous = []
    noms_sous = {c.get("name") for c in sous}
    sous_champ = "title" if "title" in noms_sous else "name" if "name" in noms_sous else "id"
    texte = f"query S($id: ID!) {{ findScene(id: $id) {{ {champ['name']} {{ {sous_champ} }} }} }}"
    for s in ids[:ECHANTILLON_SONDES]:
        sid = next(i["stash_id"] for i in s["stash_ids"] if i.get("endpoint") == url)
        cle = f"box:{url}:{sid}"
        v = cache.lire(cle)
        if v is None:
            time.sleep(PAUSE_EXTERNE)
            try:
                valeur = (graphql(url, entetes, texte, {"id": sid}).get("findScene") or {}).get(champ["name"])
            except Injoignable:
                res["etat"] = "réponses en erreur"
                continue
            cache.ecrire(cle, bool(valeur))
            v = {"valeur": bool(valeur)}
        res["echantillon"] += 1
        res["avec_film"] += 1 if v["valeur"] else 0
    return res


def sonder_gevi(stash: Connexion, scenes: list[dict], cache: Cache) -> dict:
    """Le scraper GEVI de Stash renvoie-t-il le film d'une scène ? (essai du 05/12/2026 : non, à re-mesurer)."""
    avec = [s for s in scenes if adresse(s, MOTIF_GEVI)]
    res = {"source": "GEVI", "scenes_liees": len(avec), "echantillon": 0, "avec_film": 0, "etat": "ok"}
    for s in avec[:ECHANTILLON_SONDES]:
        url = adresse(s, MOTIF_GEVI)
        cle = f"gevi:{url}"
        v = cache.lire(cle)
        if v is None:
            time.sleep(PAUSE_EXTERNE)
            try:
                r = stash.requete(REQ_SCENE_URL, {"u": url}).get("scrapeSceneURL") or {}
            except Injoignable:
                res["etat"] = "réponses en erreur"
                continue
            noms = [g.get("name") for g in r.get("groups") or [] if g.get("name")]
            cache.ecrire(cle, noms[0] if noms else "")
            v = {"valeur": noms[0] if noms else ""}
        res["echantillon"] += 1
        res["avec_film"] += 1 if v["valeur"] else 0
    return res


# ---------------------------------------------------------------------------------------------------------
# Calcul des propositions


def resume_scene(s: dict, indice: str, numero: int | None = None) -> dict:
    return {
        "id": str(s["id"]), "titre": s.get("title") or "", "date": s.get("date") or "",
        "duree": round(duree(s)), "indice": indice, "numero": numero,
        "serie": est_serie(s.get("title")), "doublon": False,
        "groupes": [g["group"]["name"] for g in s.get("groups") or [] if g.get("group")],
    }


def calculer(scenes: list[dict], groupes: list[dict], titres_iafd: dict[str, str]) -> list[dict]:
    """Propositions à partir des scènes, des groupes existants et des titres IAFD déjà lus (id de scène → titre).

    Pure (aucun appel réseau) : c'est ce que testent les tests."""
    films_entiers: dict[str, dict] = {}
    for s in scenes:
        if est_film_entier(s) and normaliser(s.get("title")):
            films_entiers.setdefault(normaliser(s.get("title")), s)

    paquets: dict[tuple[str, str], dict] = {}

    def paquet(studio: dict, titre: str) -> dict:
        cle = (str(studio["id"]), normaliser(titre))
        return paquets.setdefault(cle, {"titre": titre.strip(), "studio": {"id": str(studio["id"]),
                                         "name": studio.get("name") or ""}, "scenes": {}, "indices": set()})

    for s in scenes:
        if est_film_entier(s) or not s.get("studio"):
            continue
        base = titre_de_base(s.get("title"))
        if base:
            p = paquet(s["studio"], base)
            p["scenes"][str(s["id"])] = resume_scene(s, "part", numero_partie(s.get("title")))
            p["indices"].add("part")
            continue
        film = titres_iafd.get(str(s["id"]))
        if film and normaliser(film) and normaliser(film) != normaliser(s.get("title")):
            p = paquet(s["studio"], film)
            p["scenes"].setdefault(str(s["id"]), resume_scene(s, "iafd"))
            p["indices"].add("iafd")

    index_groupes = {}
    for g in groupes:
        index_groupes.setdefault((str((g.get("studio") or {}).get("id") or ""), normaliser(g.get("name"))), g)

    propositions = []
    for (studio_id, cle_titre), p in sorted(paquets.items(), key=lambda kv: (kv[1]["studio"]["name"], kv[0][1])):
        entier = films_entiers.get(cle_titre)
        liste = sorted(p["scenes"].values(), key=lambda x: (x["numero"] is None, x["numero"] or 0, x["date"], x["id"]))
        # Doublons possibles : même numéro, durées à moins de 5 % ; seule la première reste cochée.
        vus: dict[int, dict] = {}
        for sc in liste:
            n = sc["numero"]
            if n is not None and n in vus:
                a, b = vus[n]["duree"], sc["duree"]
                if a and b and abs(a - b) / max(a, b) < 0.05:
                    sc["doublon"] = True
                    continue
            if n is not None:
                vus.setdefault(n, sc)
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
        utiles = [sc for sc in liste if not sc["doublon"]]
        if len(utiles) < 2:
            continue                                   # seuil : 2 scènes, ou 1 scène + le film entier
        # Groupe existant du même studio, ou sans studio (posé à la main) : on le complète au lieu d'en créer un autre.
        existant = index_groupes.get((studio_id, cle_titre)) or index_groupes.get(("", cle_titre))
        mode = "nouveau"
        if existant:
            liste = [sc for sc in liste if existant["name"] not in sc["groupes"]]
            if not liste:
                continue                               # déjà complet
            mode = "completer"
        propositions.append({
            "cle": f"{studio_id}|{cle_titre}",
            "titre": entier.get("title").strip() if entier else p["titre"],
            "studio": p["studio"],
            "mode": mode,
            "groupe_existant": {"id": str(existant["id"]), "name": existant["name"]} if existant else None,
            "indices": sorted(p["indices"]),
            "sure": not any(sc["doublon"] or sc["serie"] for sc in liste),
            "scenes": liste,
        })
    return propositions


# ---------------------------------------------------------------------------------------------------------
# Tâche « calculer »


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
    groupes = stash.requete(REQ_GROUPES).get("findGroups", {}).get("groups") or []
    journal("i", f"Bobine : {len(scenes)} scènes, {len(groupes)} groupes lus")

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

    propositions = calculer(scenes, groupes, titres_iafd)
    progression(0.85)

    sondes = []
    try:
        boites = stash.requete(REQ_STASH_BOX).get("configuration", {}).get("general", {}).get("stashBoxes") or []
    except Injoignable:
        boites = []
    for b in boites:
        sondes.append(sonder_stash_box(b, scenes, cache))
    sondes.append(sonder_gevi(stash, scenes, cache))
    for so in sondes:
        if so["etat"] not in ("ok", "aucun champ de film", "aucune scène liée"):
            injoignables.append(f"{so['source']} ({so['etat']})")
    cache.enregistrer()
    progression(0.98)

    films = len(propositions)
    resume = {
        "version_plugin": VERSION,
        "version_stash": version_stash,
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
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
            "iafd": sum(1 for p in propositions if "iafd" in p["indices"]),
            "film_entier": sum(1 for p in propositions if "film_entier" in p["indices"]),
            "iafd_scenes_lues": len(a_lire),
            "iafd_appels": etat_iafd["appels"],
        },
        "sondes": sondes,
        "sources_injoignables": injoignables,
        "seuil_abandon": SEUIL_ABANDON,
        "sous_le_seuil": films < SEUIL_ABANDON,
    }
    temporaire = FICHIER_PROPOSITIONS + ".tmp"
    with open(temporaire, "w", encoding="utf-8") as f:
        json.dump({"resume": resume, "propositions": propositions}, f, ensure_ascii=False, indent=1)
    os.replace(temporaire, FICHIER_PROPOSITIONS)

    ecrire_resume(resume, propositions)
    progression(1.0)
    return resume


def ecrire_resume(resume: dict, propositions: list[dict]) -> None:
    pi = resume["par_indice"]
    journal("i", f"Bobine : {resume['propositions']} films proposés en {resume['duree_secondes']} s "
                 f"({resume['nouveaux_groupes']} nouveaux groupes, {resume['groupes_a_completer']} à compléter, "
                 f"{resume['propositions_sures']} sûrs)")
    journal("i", f"Bobine : par indice — Part N {pi['part']}, IAFD {pi['iafd']} "
                 f"({pi['iafd_scenes_lues']} fiches, {pi['iafd_appels']} appels), film entier {pi['film_entier']}")
    for so in resume["sondes"]:
        journal("i", f"Bobine : mesure {so['source']} — {so['scenes_liees']} scènes liées, "
                     f"{so['avec_film']}/{so['echantillon']} avec un film dans l'échantillon ({so['etat']})")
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


def principal(entree: dict) -> dict:
    mode = (entree.get("args") or {}).get("mode") or "calculer"
    if mode != "calculer":
        journal("w", f"Bobine {VERSION} : opération « {mode} » pas encore disponible (étape 1 : calcul à blanc)")
        return {"error": f"opération inconnue : {mode}"}
    stash = Connexion(entree.get("server_connection") or {})
    try:
        resume = tache_calculer(stash)
    except Injoignable as e:
        return {"error": f"Stash injoignable : {e}"}
    return {"output": resume}


if __name__ == "__main__":
    print(json.dumps(principal(json.loads(sys.stdin.read() or "{}")), ensure_ascii=False))
