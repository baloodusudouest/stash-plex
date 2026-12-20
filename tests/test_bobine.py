"""Bobine 0.4.2 : règles de titre, propositions, mesures, écritures et garde-fous. Sans réseau.

Titres, studios et identifiants inventés (dépôt public)."""

import importlib.util
import json
import pathlib
import re

import pytest

from app import fiche

CHEMIN = pathlib.Path(__file__).parent.parent / "plugin" / "Bobine" / "bobine.py"
spec = importlib.util.spec_from_file_location("bobine", CHEMIN)
bobine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bobine)

STUDIO_A = {"id": "1", "name": "Studio Alpha"}
STUDIO_B = {"id": "2", "name": "Studio Beta"}


def scene(id_, titre, studio=STUDIO_A, chemin=None, duree=1200, urls=(), groupes=(), date="2020-01-01", acteurs=()):
    return {
        "id": str(id_), "title": titre, "date": date, "studio": studio, "urls": list(urls),
        "performers": [{"name": a} for a in acteurs],
        "files": [{"path": chemin or f"/data/scenes/{id_}.mp4", "duration": duree}],
        "groups": [{"group": g, "scene_index": None} for g in groupes],
    }


def entier(id_, titre, studio=STUDIO_B):
    return scene(id_, titre, studio, chemin=f"/data/movies/{titre}.mp4", duree=6000)


# --- règles de titre ----------------------------------------------------------------------------------------

TITRES = ["Voyage Part 2", "Voyage - Pt. 1", "Voyage: Partie IV", "Voyage Chapter 3", "Voyage Episode 12",
          "Voyage (Part 3)", "Part 1", "Ab Part 1", "Voyage", "Voyage Part", "Le Grand Départ Part IX"]


@pytest.mark.parametrize("titre", TITRES)
def test_memes_regles_que_stash_plex(titre):
    assert bobine.titre_de_base(titre) == fiche.titre_de_base(titre)
    assert bobine.numero_partie(titre) == fiche.numero_partie(titre)


def test_base_vide_ou_trop_courte():
    assert bobine.titre_de_base("Part 1") is None
    assert bobine.titre_de_base("Ab Part 1") is None


def test_serie():
    assert bobine.est_serie("Voyage Episode 3")
    assert bobine.est_serie("Voyage Ep. 3")
    assert not bobine.est_serie("Voyage Part 3")


def test_normaliser():
    assert bobine.normaliser("Le Grand Départ (2015)") == bobine.normaliser("le grand depart")
    assert bobine.normaliser("Ana & Beto") == bobine.normaliser("Ana and Beto")


@pytest.mark.parametrize("titre,attendu", [
    ("Azur Scene 2", ("Azur", 2)), ("Voyage 1, Scene 5", ("Voyage 1", 5)),
    ("Numéro 5, Scene 2: Un titre", ("Numéro 5", 2)), ("Film: Scene 1: Untel et Untel", ("Film", 1)),
    ("Ana & Beto, Sc. 6-1: Untel", ("Ana & Beto", 6)), ("Scene 3", None), ("Voyage", None)])
def test_base_scene(titre, attendu):
    assert bobine.base_scene(titre) == attendu


def test_duree_en_secondes():
    assert bobine.duree_en_secondes("108:00") == 6480
    assert bobine.duree_en_secondes("1:48:00") == 6480
    assert bobine.duree_en_secondes("25") == 1500
    assert bobine.duree_en_secondes("") is None


# --- propositions -------------------------------------------------------------------------------------------

def test_deux_parties_meme_studio():
    p = bobine.calculer([scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")], [], {})
    assert len(p) == 1
    assert p[0]["mode"] == "nouveau" and p[0]["indices"] == ["part"] and p[0]["sure"]
    assert [(s["id"], s["position"]) for s in p[0]["scenes"]] == [("1", 1), ("2", 2)]


def test_deux_studios_sans_film_entier():
    assert bobine.calculer([scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2", STUDIO_B)], [], {}) == []


def test_une_partie_et_le_film_entier():
    p = bobine.calculer([scene(1, "Voyage Part 2"), entier(9, "Voyage (2015)")], [], {})
    assert len(p) == 1
    assert p[0]["scenes"][0]["id"] == "9" and p[0]["scenes"][0]["position"] == 0
    assert "film_entier" in p[0]["indices"] and p[0]["film_entier"]["id"] == "9"
    assert p[0]["titre"] == "Voyage (2015)"


def test_film_entier_partage_reunit_les_studios():
    sc = [scene(1, "Voyage Part 1", STUDIO_A), scene(2, "Voyage Part 3", STUDIO_A),
          scene(3, "Voyage, Episode 2", STUDIO_B), entier(9, "Voyage", STUDIO_B)]
    p = bobine.calculer(sc, [], {})
    assert len(p) == 1
    assert p[0]["studio"]["id"] == "2" and p[0]["cle"] == "2|voyage"
    assert "studios_reunis" in p[0]["indices"]
    assert [s["id"] for s in p[0]["scenes"]] == ["9", "1", "3", "2"]


def test_film_entier_partage_sans_studio_du_film():
    sc = [scene(1, "Voyage Part 1", STUDIO_A), scene(2, "Voyage Part 2", STUDIO_A),
          scene(3, "Voyage Part 3", STUDIO_B), entier(9, "Voyage", None)]
    p = bobine.calculer(sc, [], {})
    assert len(p) == 1 and p[0]["studio"]["id"] == "1" and len(p[0]["scenes"]) == 4


def test_episode_sur_si_film_entier():
    sans = bobine.calculer([scene(1, "Voyage Episode 1"), scene(2, "Voyage Episode 2")], [], {})
    assert not sans[0]["sure"]
    avec = bobine.calculer([scene(1, "Voyage Episode 1"), scene(2, "Voyage Episode 2"),
                            entier(9, "Voyage", STUDIO_A)], [], {})
    assert avec[0]["sure"]


def test_une_partie_seule_pas_de_proposition():
    assert bobine.calculer([scene(1, "Voyage Part 1")], [], {}) == []


def test_indice_iafd():
    sc = [scene(1, "Scène à la plage", urls=["https://www.iafd.com/title.rme/id=x"]), scene(2, "Voyage Part 1")]
    p = bobine.calculer(sc, [], {"1": "Voyage"})
    assert len(p) == 1 and set(p[0]["indices"]) == {"part", "iafd"}
    assert [s["id"] for s in p[0]["scenes"]] == ["2", "1"]
    assert p[0]["scenes"][1]["position"] == 2
    assert p[0]["adresse_iafd"] == "https://www.iafd.com/title.rme/id=x"


def test_iafd_titre_identique_ignore():
    assert bobine.calculer([scene(1, "Voyage"), scene(2, "Voyage Part 1")], [], {"1": "Voyage"}) == []


def test_groupe_existant_completer():
    g = {"id": "50", "name": "Voyage", "studio": {"id": "1"}}
    p = bobine.calculer([scene(1, "Voyage Part 1", groupes=[g]), scene(2, "Voyage Part 2")], [g], {})
    assert len(p) == 1 and p[0]["mode"] == "completer" and p[0]["groupe_existant"]["id"] == "50"
    assert [s["id"] for s in p[0]["scenes"]] == ["2"]


def test_groupe_existant_sans_studio():
    g = {"id": "51", "name": "Voyage", "studio": None}
    p = bobine.calculer([scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")], [g], {})
    assert p[0]["mode"] == "completer" and p[0]["groupe_existant"]["id"] == "51"


def test_groupe_deja_complet():
    g = {"id": "50", "name": "Voyage", "studio": {"id": "1"}}
    sc = [scene(1, "Voyage Part 1", groupes=[g]), scene(2, "Voyage Part 2", groupes=[g])]
    assert bobine.calculer(sc, [g], {}) == []


def test_doublon_meme_numero():
    sc = [scene(1, "Voyage Part 1", duree=1200), scene(2, "Voyage Part 1", duree=1210), scene(3, "Voyage Part 2")]
    p = bobine.calculer(sc, [], {})
    assert [s["id"] for s in p[0]["scenes"] if s["doublon"]] == ["2"] and not p[0]["sure"]


def test_doublon_meme_titre_sans_numero():
    sc = [scene(1, "A Ride", urls=["https://www.iafd.com/title.rme/id=1"], duree=1500),
          scene(2, "A Ride", urls=["https://www.iafd.com/title.rme/id=1"], duree=1490),
          scene(3, "Gravy Part 1")]
    p = bobine.calculer(sc, [], {"1": "Gravy", "2": "Gravy"})
    assert [s["id"] for s in p[0]["scenes"] if s["doublon"]] == ["2"]


def test_scene_sans_studio_ignoree():
    assert bobine.calculer([scene(1, "Voyage Part 1", None), scene(2, "Voyage Part 2", None)], [], {}) == []


def test_scene_n_cree():
    sc = [scene(1, "Azur, Scene 1"), scene(2, "Azur, Scene 2")]
    p = bobine.calculer(sc, [], {})
    assert len(p) == 1 and p[0]["indices"] == ["scene"] and [s["position"] for s in p[0]["scenes"]] == [1, 2]


def test_scene_n_volume_garde():
    sc = [scene(1, "Numéro 5, Scene 2: A"), scene(2, "Numéro 23, Scene 6: B"), scene(3, "Numéro 5, Scene 3: C")]
    p = bobine.calculer(sc, [], {})
    assert [(x["titre"], len(x["scenes"])) for x in p] == [("Numéro 5", 2)]


def test_film_eclate_entre_trois_studios():
    """Cas réel (titres inventés) : épisodes chez A, « Scene N » chez B et C, film entier chez B."""
    C = {"id": "3", "name": "Studio Gamma"}
    sc = [scene(1, "Ordre: Episode 1", STUDIO_A, duree=1595), scene(3, "Ordre: Episode 3", STUDIO_A, duree=2699),
          scene(4, "Ordre: Episode 4", STUDIO_A, duree=1159), scene(12, "Ordre, Scene 2", STUDIO_B, duree=2000),
          scene(21, "Ordre: Scene 1: Untel et Untel", C, duree=1600),
          scene(23, "Ordre, Scene 3", C, duree=2718, urls=["https://www.iafd.com/title.rme/id=o"]),
          entier(9, "Ordre", STUDIO_B)]
    p = bobine.calculer(sc, [], {"23": "Ordre"})
    assert len(p) == 1 and p[0]["studio"]["id"] == "2" and p[0]["sure"]
    assert {(s["id"], s["position"]) for s in p[0]["scenes"]} == {
        ("9", 0), ("1", 1), ("21", 1), ("12", 2), ("3", 3), ("23", 3), ("4", 4)}
    assert not any(s["doublon"] for s in p[0]["scenes"])          # versions de deux studios : les deux entrent


# --- GEVI -----------------------------------------------------------------------------------------------------

# Structure des vraies pages GEVI (vues le 05/12/2026), titres et noms inventés.
PAGE_EPISODE = """<title>Film Inventé: Episode 1: Gay Erotic Video Index</title>
<a href='company/1'>Studio</a><a href='performer/9'><span>Untel</span></a>
<div class="text-yellow-300">Found in this movie:</div>
<div class="whitespace-nowrap"><a href='/video/1234'>Film Inventé</a></div>"""

PAGE_FILM = """<title>Film Inventé: Gay Erotic Video Index</title><h1>Film Inventé</h1>
<div><span class="text-yellow-200"> Scene 1:</span> 8/23/2024</div><a href='performer/9' class='pr-1'><span class='whitespace-nowrap'>Untel</span></a>At, <a href='performer/8' class='pr-1'><span class='whitespace-nowrap'>Autre Nom</span></a>Ab
<a href='episode/1'><img src='images/Episodes/episode1.jpg'/></a>
<div><span class="text-yellow-200"> Scene 2:</span> 8/30/2024</div><a href='episode/2'><img/></a>
<div><span class="text-yellow-200"> Scene 3:</span> 9/13/2024</div><a href='episode/4'><img/></a>"""


def test_film_d_episode_et_fiche_film():
    assert bobine.film_d_episode(PAGE_EPISODE) == "1234"
    assert bobine.film_d_episode("<p>Aucun film</p>") == ""
    assert bobine.fiche_film(PAGE_FILM) == {"titre": "Film Inventé", "scenes": {"1": 1, "2": 2, "4": 3},
                                            "acteurs": {"1": ["Untel", "Autre Nom"], "2": [], "3": []}}


def faux_gevi(pages):
    def lire(url):
        cle = url.replace("https://gayeroticvideoindex.com/", "").replace("https://www.gayeroticvideoindex.com/", "")
        if cle not in pages:
            raise OSError("délai dépassé")
        return pages[cle]
    return lire


def test_film_gevi(tmp_path, monkeypatch):
    monkeypatch.setattr(bobine.time, "sleep", lambda s: None)
    monkeypatch.setattr(bobine, "FICHIER_EXEMPLE_GEVI", str(tmp_path / "ex.html"))
    cache = bobine.Cache(str(tmp_path / "c.json"))
    etat = {"appels": 0, "erreurs": 0}
    lire = faux_gevi({"episode/2": PAGE_EPISODE, "episode/4": PAGE_EPISODE, "video/1234": PAGE_FILM})
    f = bobine.film_gevi(cache, "https://www.gayeroticvideoindex.com/episode/2", etat, lire)
    assert f == {"adresse": "https://gayeroticvideoindex.com/video/1234", "titre": "Film Inventé", "numero": 2}
    f4 = bobine.film_gevi(cache, "https://www.gayeroticvideoindex.com/episode/4", etat, lire)
    assert f4["numero"] == 3
    assert etat["appels"] == 3                                     # la page du film n'est lue qu'une fois
    assert bobine.film_gevi(cache, "https://www.gayeroticvideoindex.com/episode/2", etat, lambda u: 1 / 0) == f


def test_page_sans_film_gardee(tmp_path, monkeypatch):
    monkeypatch.setattr(bobine.time, "sleep", lambda s: None)
    monkeypatch.setattr(bobine, "FICHIER_EXEMPLE_GEVI", str(tmp_path / "ex.html"))
    etat = {"appels": 0, "erreurs": 0}
    assert bobine.film_gevi(bobine.Cache(str(tmp_path / "c.json")), "https://gayeroticvideoindex.com/episode/7",
                            etat, faux_gevi({"episode/7": "<p>rien</p>"})) is None
    assert "episode/7" in (tmp_path / "ex.html").read_text()


def test_lire_gevi(tmp_path, monkeypatch):
    monkeypatch.setattr(bobine.time, "sleep", lambda s: None)
    monkeypatch.setattr(bobine, "FICHIER_EXEMPLE_GEVI", str(tmp_path / "ex.html"))
    e = "https://www.gayeroticvideoindex.com/episode/"
    sc = [scene(1, "A", urls=[e + "1"]), scene(2, "B", urls=[e + "2"]), scene(3, "C", urls=[e + "3"]),
          scene(6, "D", urls=["https://www.gayeroticvideoindex.com/video/77"])]
    lire = faux_gevi({"episode/1": PAGE_EPISODE, "episode/2": PAGE_EPISODE, "video/1234": PAGE_FILM})
    corr, stats = bobine.lire_gevi(sc, bobine.Cache(str(tmp_path / "c.json")), lire)
    assert corr == {"1": {"titre": "Film Inventé", "numero": 1, "video": "1234", "indice": "gevi"},
                    "2": {"titre": "Film Inventé", "numero": 2, "video": "1234", "indice": "gevi"}}
    assert stats["episodes"] == 3 and stats["etat"]["erreurs"] == 1


def test_gevi_titres_sans_rapport_avec_film_entier():
    sc = [scene(1, "Untel Prend Autre"), scene(2, "Deux Garçons au Bord de l'Eau"), entier(9, "Démolis-moi !", STUDIO_A)]
    g = {"1": {"titre": "Démolis-moi!", "numero": 2, "indice": "gevi"},
         "2": {"titre": "Démolis-moi!", "numero": 1, "indice": "gevi"}}
    p = bobine.calculer(sc, [], {}, g)
    assert len(p) == 1 and p[0]["sure"] and p[0]["film_entier"]["id"] == "9"
    assert [(s["id"], s["position"]) for s in p[0]["scenes"]] == [("9", 0), ("2", 1), ("1", 2)]


def test_gevi_sans_film_entier_pas_sur():
    g = {"1": {"titre": "Film", "numero": 1, "indice": "gevi"}, "2": {"titre": "Film", "numero": 2, "indice": "gevi"}}
    p = bobine.calculer([scene(1, "A"), scene(2, "B")], [], {}, g)
    assert len(p) == 1 and not p[0]["sure"]


def test_gevi_acteurs_jamais_sur():
    g = {"1": {"titre": "Film", "numero": 1, "indice": "gevi"},
         "2": {"titre": "Film", "numero": 2, "indice": "gevi_acteurs"}}
    p = bobine.calculer([scene(1, "A"), scene(2, "B"), entier(9, "Film", STUDIO_A)], [], {}, g)
    assert not p[0]["sure"]


# Réponse de « shtt » (forme vue le 05/12/2026), titres inventés.
PAGE_RECHERCHE = json.dumps({"draw": 1, "recordsTotal": 72980, "recordsFiltered": 2, "data": [
    [0, "<a href='/video/400'>Démolis-moi! 2</a>", "2020", "<a href='company/1'>Studio Alpha</a>", None, "", "", "x"],
    [1, "<a href='/video/501'>Démolis-moi!</a>", "2021", "<a href='company/1'>Studio Alpha</a>", None, "", "", "x"]]})

PAGE_FILM_2 = """<title>Démolis-moi!: Gay Erotic Video Index</title>
<span> Scene 1:</span><a href='performer/1'><span>Ana Uno</span></a>Ab, <a href='performer/2'><span>Beto Dos</span></a>At
<a href='episode/70'><img/></a>
<span> Scene 2:</span><a href='performer/3'><span>Ciro Tres (sc)</span></a>Ab, <a href='performer/4'><span>Dani Cuatro</span></a>At
<span> Scene 3:</span><a href='performer/5'><span>Eli Cinco</span></a>, <a href='performer/6'><span>Fabio Seis</span></a>"""


def test_recherche_ambigue_et_studio(tmp_path, monkeypatch):
    monkeypatch.setattr(bobine.time, "sleep", lambda s: None)
    monkeypatch.setattr(bobine, "FICHIER_EXEMPLE_GEVI", str(tmp_path / "ex.html"))
    monkeypatch.setattr(bobine, "FICHIER_EXEMPLE_RECHERCHE", str(tmp_path / "rech.txt"))
    page = json.dumps({"data": [[0, "<a href='/video/1'>Film</a>", "", "<a href='company/1'>Studio Un</a>"],
                                [1, "<a href='/video/2'>Film (2010)</a>", "", "<a href='company/2'>Studio Deux</a>"]]})
    etat = {"appels": 0, "erreurs": 0}
    assert bobine.recherche_gevi(bobine.Cache(str(tmp_path / "a.json")), "Film", etat, lambda u: page) is None
    assert bobine.recherche_gevi(bobine.Cache(str(tmp_path / "b.json")), "Film", etat, lambda u: page,
                                 "Studio Deux") == "2"


def test_recherche_reponse_inattendue_gardee(tmp_path, monkeypatch):
    monkeypatch.setattr(bobine.time, "sleep", lambda s: None)
    monkeypatch.setattr(bobine, "FICHIER_EXEMPLE_RECHERCHE", str(tmp_path / "rech.txt"))
    monkeypatch.setattr(bobine, "FICHIER_EXEMPLE_GEVI", str(tmp_path / "ex.html"))
    etat = {"appels": 0, "erreurs": 0}
    assert bobine.recherche_gevi(bobine.Cache(str(tmp_path / "c.json")), "Film Inconnu", etat,
                                 lambda u: "<html>Just a moment...</html>") is None
    assert etat["recherches_autres"] == 1 and "Just a moment" in (tmp_path / "rech.txt").read_text()


def test_entetes_de_la_recherche(monkeypatch, tmp_path):
    vus = {}

    class Rep:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def read(self, n): return b'{"data": []}'

    def ouvrir(req, timeout=0):
        vus.update(dict(req.header_items()))
        return Rep()
    monkeypatch.setattr(bobine.urllib.request, "urlopen", ouvrir)
    bobine.page_gevi("https://gayeroticvideoindex.com/shtt?x=1", entetes=bobine.ENTETES_RECHERCHE)
    assert vus.get("X-requested-with") == "XMLHttpRequest" and "search" in vus.get("Referer", "")


def test_chercher_films_entiers(tmp_path, monkeypatch):
    monkeypatch.setattr(bobine.time, "sleep", lambda s: None)
    monkeypatch.setattr(bobine, "FICHIER_EXEMPLE_GEVI", str(tmp_path / "ex.html"))
    monkeypatch.setattr(bobine, "FICHIER_EXEMPLE_RECHERCHE", str(tmp_path / "rech.txt"))
    e = "https://www.gayeroticvideoindex.com/episode/"
    sc = [entier(9, "Démolis-moi!", STUDIO_A),
          scene(1, "Ana et Beto", urls=[e + "70"]),                                     # par adresse
          scene(2, "Titre sans rapport", acteurs=["Ciro Tres", "Dani Cuatro", "X"]),    # par acteurs
          scene(3, "Autre studio", STUDIO_B, acteurs=["Ciro Tres", "Dani Cuatro"]),     # autre studio : ignorée
          scene(4, "Ambigu 1", acteurs=["Eli Cinco", "Fabio Seis"]),                   # deux candidats : aucun
          scene(5, "Ambigu 2", acteurs=["Eli Cinco", "Fabio Seis"])]
    pages = {"shtt": PAGE_RECHERCHE, "video/501": PAGE_FILM_2}

    def lire(url):
        cle = url.replace("https://gayeroticvideoindex.com/", "")
        if cle.startswith("shtt"):
            assert "starting+with" in cle and "D%C3%A9molis+moi" in cle
            return pages["shtt"]
        return pages[cle]
    corr = {}
    r = bobine.chercher_films_entiers(sc, [], corr, bobine.Cache(str(tmp_path / "c.json")),
                                      {"appels": 0, "erreurs": 0}, lire)
    assert (r["films_entiers_seuls"], r["trouves_sur_gevi"], r["par_adresse"], r["par_acteurs"]) == (1, 1, 1, 1)
    assert corr == {"1": {"titre": "Démolis-moi!", "numero": 1, "video": "501", "indice": "gevi"},
                    "2": {"titre": "Démolis-moi!", "numero": 2, "video": "501", "indice": "gevi_acteurs"},
                    "9": {"titre": "Démolis-moi!", "numero": None, "video": "501", "indice": "gevi"}}
    p = bobine.calculer(sc, [], {}, corr)
    assert len(p) == 1 and [s["id"] for s in p[0]["scenes"]] == ["9", "1", "2"] and not p[0]["sure"]
    assert p[0]["adresse_gevi"] == "https://gayeroticvideoindex.com/video/501"


# --- faux Stash ---------------------------------------------------------------------------------------------

class FauxStash(bobine.Connexion):
    """Faux Stash : répond d'après la forme des vraies réponses GraphQL de Stash 0.32 ; garde les écritures."""

    def __init__(self, scenes, groupes=(), iafd=None, gevi=None, gevi_en_panne=False, reglages=None):
        self.base = "http://faux"
        self.scenes = {s["id"]: s for s in scenes}
        self.groupes = {g["id"]: dict(g) for g in groupes}
        self.iafd, self.gevi = iafd or {}, gevi or {}
        self.gevi_en_panne = gevi_en_panne
        self.reglages = reglages or {}
        self.textes, self.ecritures = [], []
        self.ecritures_autorisees = False
        self.prochain = 100
        self.tags = {}            # nom → id des tags créés (tags de Bobine)

    def requete(self, texte, variables=None):
        self.textes.append(texte)
        assert not texte.lstrip().lower().startswith("mutation")
        v = variables or {}
        if "version {" in texte:
            return {"version": {"version": "v0.32.0"}}
        if "plugins(" in texte:
            return {"configuration": {"plugins": {"Bobine": self.reglages}}}
        if "findTags" in texte:
            n = v["n"]
            return {"findTags": {"tags": [{"id": self.tags[n], "name": n}] if n in self.tags else []}}
        if "findScenes" in texte:
            tout = list(self.scenes.values())
            debut = (v["p"] - 1) * v["n"]
            return {"findScenes": {"count": len(tout), "scenes": tout[debut:debut + v["n"]]}}
        if "findScene(" in texte:
            s = self.scenes.get(v["id"])
            if s is None:
                return {"findScene": None}
            return {"findScene": {"id": s["id"], "title": s.get("title"), "date": s.get("date"), "urls": s.get("urls") or [],
                                  "groups": [{"group": {"id": g["group"]["id"]}, "scene_index": g.get("scene_index")}
                                             for g in s["groups"]]}}
        if "findGroups" in texte and "group_filter" in texte:
            return {"findGroups": {"groups": [g for g in self.groupes.values()
                                              if g["name"].lower() == v["n"].lower()]}}
        if "findGroups" in texte:
            return {"findGroups": {"groups": list(self.groupes.values())}}
        if "findGroup(" in texte:
            g = self.groupes.get(v["id"])
            if not g:
                return {"findGroup": None}
            ids = [s["id"] for s in self.scenes.values() if any(x["group"]["id"] == g["id"] for x in s["groups"])]
            parents = [{"group": {"id": x["id"]}} for x in self.groupes.values()
                       if any(sg["group"]["id"] == g["id"] for sg in x.get("sub_groups") or [])]
            return {"findGroup": {**g, "scene_count": len(ids), "scenes": [{"id": i} for i in ids],
                                  "containing_groups": parents}}
        if "scrapeGroupURL" in texte:
            if "gayeroticvideoindex" in v["u"]:
                if self.gevi_en_panne:
                    raise bobine.Injoignable("délai dépassé")
                return {"scrapeGroupURL": {"name": self.gevi.get(v["u"], "")}}
            nom = self.iafd.get(v["u"], "")
            return {"scrapeGroupURL": {"name": nom, "synopsis": "Résumé inventé", "director": "Untel",
                                       "duration": "108:00", "urls": [v["u"]], "back_image": None, "date": None}}
        raise AssertionError(texte)

    def ecrire(self, texte, variables=None):
        if not self.ecritures_autorisees:
            raise bobine.Refus("écritures non autorisées")
        self.ecritures.append((texte, variables))
        i = (variables or {}).get("i") or {}
        if "backupDatabase" in texte:
            return {"backupDatabase": "/sauvegardes/stash.sqlite"}
        if "tagCreate" in texte:
            self.prochain += 1
            self.tags[i["name"]] = str(self.prochain)
            return {"tagCreate": {"id": str(self.prochain), "name": i["name"]}}
        if "groupCreate" in texte:
            self.prochain += 1
            gid = str(self.prochain)
            self.groupes[gid] = {"id": gid, "name": i["name"], "studio": {"id": i.get("studio_id")},
                                 "urls": list(i.get("urls") or []), "tags": [{"id": x} for x in i.get("tag_ids") or []],
                                 "sub_groups": [{"group": {"id": x["group_id"]}, "description": x.get("description")}
                                                for x in i.get("sub_groups") or []]}
            return {"groupCreate": {"id": gid, "name": i["name"]}}
        if "sceneUpdate" in texte:
            self.scenes[i["id"]]["groups"] = [{"group": {"id": g["group_id"], "name": self.groupes[g["group_id"]]["name"]},
                                               "scene_index": g["scene_index"]} for g in i["groups"]]
            for cle in ("urls", "date"):
                if cle in i:
                    self.scenes[i["id"]][cle] = i[cle]
            return {"sceneUpdate": {"id": i["id"]}}
        if "groupDestroy" in texte:
            del self.groupes[i["id"]]
            for s in self.scenes.values():
                s["groups"] = [g for g in s["groups"] if g["group"]["id"] != i["id"]]
            return {"groupDestroy": True}
        if "groupUpdate" in texte:
            g = self.groupes[i["id"]]
            if i.get("front_image"):
                g["front_image_path"] = "x?t=3"
            if i.get("back_image"):
                g["back_image_path"] = "y"
            for cle in ("director", "synopsis", "urls"):
                if cle in i:
                    g[cle] = i[cle]
            if "tag_ids" in i:
                g["tags"] = [{"id": x} for x in i["tag_ids"]]
            if "sub_groups" in i:
                g["sub_groups"] = [{"group": {"id": x["group_id"]}, "description": x.get("description")}
                                   for x in i["sub_groups"]]
            return {"groupUpdate": {"id": i["id"]}}
        raise AssertionError(texte)

    def image(self, chemin):
        return "data:image/jpeg;base64,AAAA"


@pytest.fixture
def isole(tmp_path, monkeypatch):
    for nom in ("FICHIER_PROPOSITIONS", "FICHIER_CACHE", "FICHIER_CREATIONS", "FICHIER_REFUS", "FICHIER_FICHES"):
        monkeypatch.setattr(bobine, nom, str(tmp_path / (nom.split("_")[1].lower() + ".json")))
    monkeypatch.setattr(bobine, "PAUSE_EXTERNE", 0)
    monkeypatch.setattr(bobine.time, "sleep", lambda s: None)

    def pas_de_reseau(url, delai=20):
        raise OSError("réseau coupé dans les tests")
    monkeypatch.setattr(bobine, "page_gevi", pas_de_reseau)
    monkeypatch.setattr(bobine.urllib.request, "urlopen", lambda *a, **k: pas_de_reseau(""))
    monkeypatch.setattr(bobine, "FICHIER_EXEMPLE_GEVI", str(tmp_path / "ex.html"))
    monkeypatch.setattr(bobine, "FICHIER_EXEMPLE_RECHERCHE", str(tmp_path / "rech.txt"))
    return tmp_path


# --- calcul ---------------------------------------------------------------------------------------------------

def test_tache_complete_resume(isole, capsys):
    sc = [scene(i, f"Film {i // 2} Part {i % 2 + 1}") for i in range(2, 70)]
    sc.append(scene(100, "Scène seule", urls=["https://www.iafd.com/title.rme/id=y"]))
    sc.append(scene(101, "Film 1 Part 3"))
    stash = FauxStash(sc, iafd={"https://www.iafd.com/title.rme/id=y": "Film 1"})
    resume = bobine.tache_calculer(stash, bobine.Cache())
    assert resume["propositions"] == 34 and not resume["sous_le_seuil"]
    assert resume["par_indice"]["iafd"] == 1 and resume["par_indice"]["iafd_appels"] == 1
    assert len(json.loads((isole / "propositions.json").read_text())["propositions"]) == 34
    err = capsys.readouterr().err
    assert "34 films proposés" in err and err.count("exemple —") == 30
    assert stash.ecritures == []


def test_cache_iafd_reutilise(isole):
    sc = [scene(100, "Seule", urls=["https://www.iafd.com/title.rme/id=y"])]
    bobine.tache_calculer(FauxStash(sc, iafd={"https://www.iafd.com/title.rme/id=y": "Film"}), bobine.Cache())
    stash = FauxStash(sc)
    bobine.tache_calculer(stash, bobine.Cache())
    assert not any("scrapeGroupURL" in t for t in stash.textes)


def test_sous_le_seuil(isole, capsys):
    resume = bobine.tache_calculer(FauxStash([scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")]), bobine.Cache())
    assert resume["sous_le_seuil"] and "critère d'abandon" in capsys.readouterr().err


def test_gevi_en_panne_calcul_termine(isole, monkeypatch):
    def panne(url, delai=20):
        raise OSError("délai dépassé")
    monkeypatch.setattr(bobine, "page_gevi", panne)
    sc = [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2"),
          scene(3, "Autre", urls=["https://www.gayeroticvideoindex.com/episode/1"])]
    resume = bobine.tache_calculer(FauxStash(sc), bobine.Cache())
    assert resume["propositions"] == 1 and any("GEVI" in s for s in resume["sources_injoignables"])


# --- écritures ------------------------------------------------------------------------------------------------

def preparer(isole, scenes, groupes=(), reglages=None, **k):
    stash = FauxStash(scenes, groupes, reglages=reglages, **k)
    bobine.tache_calculer(stash, bobine.Cache())
    return stash


def test_creer_refuse_sans_ecritures(isole):
    stash = preparer(isole, [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")])
    with pytest.raises(bobine.Refus, match="Autoriser les écritures"):
        bobine.tache_creer(stash, {"essai": "Voyage"})
    assert stash.ecritures == []


def test_creer_refuse_sans_calcul(isole):
    with pytest.raises(bobine.Refus, match="aucun calcul"):
        bobine.tache_creer(FauxStash([]), {"ecritures": True, "essai": "Voyage"})


def test_creer_titre_inconnu_ou_ambigu(isole):
    sc = [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2"),
          scene(3, "Voyage Part 1", STUDIO_B), scene(4, "Voyage Part 2", STUDIO_B)]
    stash = preparer(isole, sc)
    with pytest.raises(bobine.Refus, match="aucun film"):
        bobine.tache_creer(stash, {"ecritures": True, "essai": "Inconnu"})
    with pytest.raises(bobine.Refus, match="2 propositions"):
        bobine.tache_creer(stash, {"ecritures": True, "essai": "Voyage"})
    r = bobine.tache_creer(stash, {"ecritures": True, "essai": "2|voyage"})
    assert r["cree"] and stash.groupes[r["groupe_id"]]["studio"]["id"] == "2"


def test_creer_groupe_complet(isole):
    autre = {"id": "7", "name": "Collection"}
    sc = [scene(1, "Voyage Part 1", groupes=[autre]), scene(2, "Voyage Part 2"), entier(9, "Voyage (2015)")]
    stash = preparer(isole, sc, [{"id": "7", "name": "Collection", "studio": None}])
    r = bobine.tache_creer(stash, {"ecritures": True, "essai": "Voyage"})
    assert r["cree"] and sorted(r["scenes_ajoutees"]) == ["1", "2", "9"]
    assert "backupDatabase" in stash.ecritures[0][0]                          # sauvegarde d'abord
    creation = next(v["i"] for t, v in stash.ecritures if "groupCreate" in t)
    assert creation["name"] == "Voyage (2015)" and creation["studio_id"] == "1"
    assert creation["front_image"].startswith("data:image/")
    gid = r["groupe_id"]
    # Groupes déjà posés gardés, positions : film entier 0, parties 1 et 2.
    s1 = stash.scenes["1"]["groups"]
    assert {g["group"]["id"] for g in s1} == {"7", gid}
    assert {(sid, g["scene_index"]) for sid in ("1", "2", "9") for g in stash.scenes[sid]["groups"]
            if g["group"]["id"] == gid} == {("1", 1), ("2", 2), ("9", 0)}
    assert json.loads((isole / "creations.json").read_text())[0]["groupe_id"] == gid


def test_sauvegarde_une_seule_fois_par_calcul(isole):
    sc = [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2"), scene(3, "Autre Part 1"), scene(4, "Autre Part 2")]
    stash = preparer(isole, sc)
    bobine.tache_creer(stash, {"ecritures": True, "essai": "Voyage"})
    bobine.tache_creer(stash, {"ecritures": True, "essai": "Autre"})
    assert sum("backupDatabase" in t for t, _ in stash.ecritures) == 1


def test_anti_doublon_bascule_en_completer(isole):
    sc = [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")]
    stash = preparer(isole, sc)
    # Un groupe du même nom apparaît entre le calcul et la création (créé à la main, ou deux clics).
    stash.groupes["55"] = {"id": "55", "name": "Voyage", "studio": {"id": "1"}}
    r = bobine.tache_creer(stash, {"ecritures": True, "essai": "Voyage"})
    assert not r["cree"] and r["groupe_id"] == "55"
    assert not any("groupCreate" in t for t, _ in stash.ecritures)
    # Deuxième fois : rien à ajouter.
    r2 = bobine.tache_creer(stash, {"ecritures": True, "essai": "Voyage"})
    assert r2["scenes_ajoutees"] == []


def test_doublon_pas_ajoute(isole):
    sc = [scene(1, "Voyage Part 1", duree=1200), scene(2, "Voyage Part 1", duree=1205), scene(3, "Voyage Part 2")]
    stash = preparer(isole, sc)
    r = bobine.tache_creer(stash, {"ecritures": True, "essai": "Voyage"})
    assert sorted(r["scenes_ajoutees"]) == ["1", "3"]


def test_scraper_iafd_remplit_sans_nom_ni_studio(isole):
    u = "https://www.iafd.com/title.rme/id=z"
    sc = [scene(1, "Plage", urls=[u]), scene(2, "Voyage Part 1")]
    stash = preparer(isole, sc, iafd={u: "Voyage"})
    bobine.tache_creer(stash, {"ecritures": True, "essai": "Voyage"})
    c = next(v["i"] for t, v in stash.ecritures if "groupCreate" in t)
    assert c["name"] == "Voyage" and c["studio_id"] == "1"
    assert c["synopsis"] == "Résumé inventé" and c["director"] == "Untel" and c["duration"] == 6480


def test_annuler_creation_intacte(isole):
    autre = {"id": "7", "name": "Collection"}
    sc = [scene(1, "Voyage Part 1", groupes=[autre]), scene(2, "Voyage Part 2")]
    stash = preparer(isole, sc, [{"id": "7", "name": "Collection", "studio": None}])
    r = bobine.tache_creer(stash, {"ecritures": True, "essai": "Voyage"})
    bobine.tache_annuler(stash, {"ecritures": True})
    assert r["groupe_id"] not in stash.groupes
    assert [g["group"]["id"] for g in stash.scenes["1"]["groups"]] == ["7"]
    with pytest.raises(bobine.Refus, match="rien à annuler"):
        bobine.tache_annuler(stash, {"ecritures": True})


def test_annuler_refuse_si_modifie(isole):
    sc = [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2"), scene(3, "Autre")]
    stash = preparer(isole, sc)
    r = bobine.tache_creer(stash, {"ecritures": True, "essai": "Voyage"})
    stash.scenes["3"]["groups"].append({"group": {"id": r["groupe_id"], "name": "Voyage"}, "scene_index": 3})
    with pytest.raises(bobine.Refus, match="a changé"):
        bobine.tache_annuler(stash, {"ecritures": True})
    assert r["groupe_id"] in stash.groupes


def test_annuler_completer_retire_seulement_les_ajouts(isole):
    g = {"id": "50", "name": "Voyage", "studio": {"id": "1"}}
    sc = [scene(1, "Voyage Part 1", groupes=[g]), scene(2, "Voyage Part 2")]
    stash = preparer(isole, sc, [g])
    bobine.tache_creer(stash, {"ecritures": True, "essai": "Voyage"})
    bobine.tache_annuler(stash, {"ecritures": True})
    assert "50" in stash.groupes
    assert [x["group"]["id"] for x in stash.scenes["1"]["groups"]] == ["50"]
    assert stash.scenes["2"]["groups"] == []


def test_annuler_refuse_sans_ecritures(isole):
    stash = preparer(isole, [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")])
    bobine.tache_creer(stash, {"ecritures": True, "essai": "Voyage"})
    with pytest.raises(bobine.Refus):
        bobine.tache_annuler(stash, {})


# --- garde-fous -----------------------------------------------------------------------------------------------

def test_connexion_ecrire_refuse_par_defaut():
    c = bobine.Connexion({})
    with pytest.raises(bobine.Refus):
        c.ecrire("mutation { backupDatabase(input: {download: false}) }")
    with pytest.raises(ValueError):
        c.requete("mutation { groupCreate(input: {name: \"x\"}) { id } }")


def test_principal_operation_inconnue_et_refus(isole):
    assert "error" in bobine.principal({"args": {"mode": "inconnue"}})


def test_mutations_seulement_dans_les_constantes_mut():
    """Toute chaîne de mutation du plugin est une constante MUT_… (et passe donc par Connexion.ecrire)."""
    texte = CHEMIN.read_text()
    for m in re.finditer(r"^(\w+)\s*=\s*[\"']\s*mutation", texte, re.M | re.I):
        assert m.group(1).startswith("MUT_")
    assert len(re.findall(r"[\"']\s*mutation\s*[\w{(]", texte, re.I)) == 6


# --- page « Regroupements » (0.5.0) ---------------------------------------------------------------------------

def deux_films(isole, reglages=None):
    sc = [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2"), scene(3, "Voyage Part 3"),
          scene(4, "Autre Part 1"), scene(5, "Autre Part 2"),
          scene(6, "Plage Episode 1"), scene(7, "Plage Episode 2"),
          scene(8, "Loin Part 1", STUDIO_B), scene(9, "Loin Part 2", STUDIO_B)]
    return preparer(isole, sc, reglages=reglages or {"ecritures": True})


def test_lire_sans_calcul(isole):
    r = bobine.tache_lire(FauxStash([]))
    assert r["propositions"] == [] and r["resume"] is None and r["version"] == bobine.VERSION


def test_lire_rend_l_etat_des_ecritures(isole):
    assert bobine.tache_lire(deux_films(isole))["ecritures"] is True
    assert bobine.tache_lire(deux_films(isole, {"ecritures": False}))["ecritures"] is False


def test_creer_par_cle_avec_scenes_et_positions_choisies(isole):
    stash = deux_films(isole)
    r = bobine.tache_creer(stash, {"ecritures": True}, {"cle": "1|voyage",
                                                          "scenes": '[{"id": "3", "position": 1}, {"id": "1", "position": 5}]'})
    assert sorted(r["scenes_ajoutees"]) == ["1", "3"] and r["origine"] == "page"
    gid = r["groupe_id"]
    assert [g["scene_index"] for g in stash.scenes["3"]["groups"] if g["group"]["id"] == gid] == [1]
    assert [g["scene_index"] for g in stash.scenes["1"]["groups"] if g["group"]["id"] == gid] == [5]
    assert stash.scenes["2"]["groups"] == []


def test_creer_choix_invalide_refuse_sans_ecrire(isole):
    stash = deux_films(isole)
    for choix, motif in (('[{"id": "4", "position": 1}]', "pas dans la proposition"),
                         ('[{"id": "1", "position": -1}]', "hors limites"),
                         ('[{"id": "1", "position": "x"}]', "illisible"),
                         ("[]", "aucune scène"), ("pas du json", "illisible")):
        with pytest.raises(bobine.Refus, match=motif):
            bobine.tache_creer(stash, {"ecritures": True}, {"cle": "1|voyage", "scenes": choix})
    with pytest.raises(bobine.Refus, match="plus dans le dernier calcul"):
        bobine.tache_creer(stash, {"ecritures": True}, {"cle": "1|inconnu"})
    assert stash.ecritures == []


def test_creee_disparait_de_la_page_puis_revient_si_annulee(isole):
    stash = deux_films(isole)
    r = bobine.tache_creer(stash, {"ecritures": True}, {"cle": "1|voyage"})
    page = bobine.tache_lire(stash)
    assert "1|voyage" not in {p["cle"] for p in page["propositions"]}
    assert page["creations"][0]["numero"] == 1 and page["creations"][0]["groupe_id"] == r["groupe_id"]
    bobine.tache_annuler(stash, {"ecritures": True}, {"numero": 1})
    assert "1|voyage" in {p["cle"] for p in bobine.tache_lire(stash)["propositions"]}


def test_annuler_par_numero(isole):
    stash = deux_films(isole)
    a = bobine.tache_creer(stash, {"ecritures": True}, {"cle": "1|voyage"})
    b = bobine.tache_creer(stash, {"ecritures": True}, {"cle": "1|autre"})
    bobine.tache_annuler(stash, {"ecritures": True}, {"numero": "1"})          # la plus ancienne, pas la dernière
    assert a["groupe_id"] not in stash.groupes and b["groupe_id"] in stash.groupes
    with pytest.raises(bobine.Refus, match="déjà annulée"):
        bobine.tache_annuler(stash, {"ecritures": True}, {"numero": 1})


def test_refuser_et_ne_plus_refuser(isole):
    stash = deux_films(isole)
    bobine.tache_refuser({"cle": "1|voyage"})
    page = bobine.tache_lire(stash)
    assert "1|voyage" not in {p["cle"] for p in page["propositions"]}
    assert page["refusees"] == [{"cle": "1|voyage", "titre": "Voyage", "studio": "Studio Alpha",
                                 "date": page["refusees"][0]["date"], "encore_proposee": True}]
    assert stash.ecritures == []                                              # un refus n'écrit pas dans Stash
    bobine.tache_ne_plus_refuser({"cle": "1|voyage"})
    assert "1|voyage" in {p["cle"] for p in bobine.tache_lire(stash)["propositions"]}
    with pytest.raises(bobine.Refus):
        bobine.tache_ne_plus_refuser({"cle": "1|voyage"})


def test_refus_garde_apres_recalcul(isole):
    stash = deux_films(isole)
    bobine.tache_refuser({"cle": "1|voyage"})
    bobine.tache_calculer(stash, bobine.Cache())
    assert "1|voyage" not in {p["cle"] for p in bobine.tache_lire(stash)["propositions"]}


def test_lot_seulement_les_sures_du_studio(isole):
    stash = deux_films(isole)
    bobine.tache_refuser({"cle": "1|autre"})
    r = bobine.tache_creer_lot(stash, {"ecritures": True}, {"studio": "1"})
    # Voyage seul : Autre refusé, Plage « Episode » sans film entier (pas sûr), Loin d'un autre studio.
    assert [f["titre"] for f in r["faits"]] == ["Voyage"] and r["echecs"] == []
    assert {g["name"] for g in stash.groupes.values()} == {"Voyage"}
    assert sum("backupDatabase" in t for t, _ in stash.ecritures) == 1
    with pytest.raises(bobine.Refus, match="aucune proposition sûre"):
        bobine.tache_creer_lot(stash, {"ecritures": True}, {"studio": "1"})   # déjà faite


def test_lot_refuse_sans_ecritures(isole):
    stash = deux_films(isole, {"ecritures": False})
    with pytest.raises(bobine.Refus, match="Autoriser les écritures"):
        bobine.tache_creer_lot(stash, {}, {"studio": "1"})
    assert stash.ecritures == []


def test_lot_continue_apres_un_echec(isole, monkeypatch):
    sc = [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2"), scene(3, "Autre Part 1"), scene(4, "Autre Part 2")]
    stash = preparer(isole, sc)
    vraie = bobine.creer_proposition

    def parfois(stash_, p, scenes, origine):
        if p["titre"] == "Autre":
            raise bobine.Injoignable("délai dépassé")
        return vraie(stash_, p, scenes, origine)
    monkeypatch.setattr(bobine, "creer_proposition", parfois)
    r = bobine.tache_creer_lot(stash, {"ecritures": True}, {"studio": "1"})
    assert [f["titre"] for f in r["faits"]] == ["Voyage"] and r["echecs"][0]["titre"] == "Autre"


def test_principal_modes_de_la_page(isole):
    deux_films(isole)
    assert "propositions" in bobine.principal({"args": {"mode": "lire"}})["output"]
    assert "refusé" in bobine.principal({"args": {"mode": "refuser", "cle": "1|voyage"}})["output"]["message"]
    assert "error" in bobine.principal({"args": {"mode": "ne_plus_refuser", "cle": "1|absent"}})


def test_interface_declaree_dans_le_yml():
    yml = (CHEMIN.parent / "Bobine.yml").read_text()
    assert "bobine.js" in yml and "bobine.css" in yml
    assert (CHEMIN.parent / "bobine.js").exists() and (CHEMIN.parent / "bobine.css").exists()
    assert f"version: {bobine.VERSION}" in yml


# --- studios du même réseau (0.6.0) ------------------------------------------------------------------------------

RESEAU = {"id": "9", "name": "Réseau"}
SITE_1 = {"id": "11", "name": "Site Un", "parent_studio": RESEAU}
SITE_2 = {"id": "12", "name": "Site Deux", "parent_studio": RESEAU}
SITE_3 = {"id": "13", "name": "Site Trois"}


def test_meme_reseau_numeros_complementaires_reunis():
    sc = [scene(i, f"Secret Part {i}", SITE_1) for i in (1, 2, 3, 5, 6, 7)] + \
         [scene(i, f"Secret Part {i}", SITE_2) for i in (4, 8)]
    props = bobine.calculer(sc, [], {})
    assert len(props) == 1
    p = props[0]
    assert p["studio"]["id"] == "11" and p["sure"]
    assert {"studios_reunis", "meme_reseau"} <= set(p["indices"])
    assert [s["position"] for s in p["scenes"]] == [1, 2, 3, 4, 5, 6, 7, 8]


def test_meme_reseau_numeros_en_double_pas_reunis():
    sc = [scene(1, "Secret Part 1", SITE_1), scene(2, "Secret Part 2", SITE_1),
          scene(3, "Secret Part 2", SITE_2), scene(4, "Secret Part 3", SITE_2)]
    assert len(bobine.calculer(sc, [], {})) == 2


def test_autre_reseau_pas_reunis():
    sc = [scene(1, "Secret Part 1", SITE_1), scene(2, "Secret Part 2", SITE_1),
          scene(3, "Secret Part 3", SITE_3), scene(4, "Secret Part 4", SITE_3)]
    assert len(bobine.calculer(sc, [], {})) == 2


def test_reunion_a_la_main(isole):
    sc = [scene(1, "Secret Part 1", SITE_1), scene(2, "Secret Part 2", SITE_1), scene(3, "Secret Part 5", SITE_1),
          scene(4, "Secret Part 3", SITE_3), scene(5, "Secret Part 4", SITE_3)]
    stash = preparer(isole, sc, reglages={"ecritures": True})
    r = bobine.tache_creer(stash, {"ecritures": True}, {"cle": "13|secret", "avec": '["11|secret"]'})
    assert sorted(r["scenes_ajoutees"]) == ["1", "2", "3", "4", "5"]
    assert stash.groupes[r["groupe_id"]]["studio"]["id"] == "11"         # le studio qui a le plus de scènes
    assert r["cles_reunies"] == ["13|secret"]
    assert bobine.tache_lire(stash)["propositions"] == []              # les deux disparaissent de la page
    with pytest.raises(bobine.Refus, match="même titre"):
        bobine.reunir(bobine.lire_calcul()["propositions"], {"cle": "1|x", "scenes": []}, ["11|secret"])


def test_lot_sauf_les_reunions_de_la_page(isole):
    stash = deux_films(isole)
    with pytest.raises(bobine.Refus, match="aucune proposition sûre"):
        bobine.tache_creer_lot(stash, {"ecritures": True}, {"studio": "1", "sauf": '["1|voyage", "1|autre"]'})


# --- liens GEVI (0.7.0) -------------------------------------------------------------------------------------------

def test_lien_gevi_par_les_episodes_et_ajoute_au_groupe(isole):
    sc = [scene(1, "Voyage Part 1", urls=["https://gayeroticvideoindex.com/episode/11"]),
          scene(2, "Voyage Part 2", urls=["https://gayeroticvideoindex.com/episode/12"])]
    corr = {"1": {"titre": "Voyage", "numero": 1, "video": "77", "indice": "gevi"},
            "2": {"titre": "Voyage", "numero": 2, "video": "77", "indice": "gevi"}}
    p = bobine.calculer(sc, [], {}, corr)[0]
    assert p["adresse_gevi"] == "https://gayeroticvideoindex.com/video/77"
    assert p["scenes"][0]["gevi"] == "https://gayeroticvideoindex.com/episode/11"
    # Création : l'adresse GEVI du film est ajoutée aux adresses du groupe.
    stash = preparer(isole, sc, reglages={"ecritures": True})
    donnees = bobine.lire_calcul()
    donnees["propositions"][0]["adresse_gevi"] = p["adresse_gevi"]
    bobine.ecrire_json(bobine.FICHIER_PROPOSITIONS, donnees)
    bobine.tache_creer(stash, {"ecritures": True}, {"cle": "1|voyage"})
    c = next(v["i"] for t, v in stash.ecritures if "groupCreate" in t)
    assert c["urls"] == ["https://gayeroticvideoindex.com/video/77"]


def test_lien_gevi_par_adresse_video_de_la_scene():
    sc = [scene(1, "Voyage Part 1", urls=["https://www.gayeroticvideoindex.com/video/88"]), scene(2, "Voyage Part 2")]
    assert bobine.calculer(sc, [], {})[0]["adresse_gevi"] == "https://gayeroticvideoindex.com/video/88"


def test_sans_gevi_pas_de_lien():
    assert bobine.calculer([scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")], [], {})[0]["adresse_gevi"] is None


# --- après un recalcul (0.7.1) ------------------------------------------------------------------------------------

def test_film_cree_revient_en_completer_si_scene_ajoutee(isole):
    sc = [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")]
    stash = preparer(isole, sc, reglages={"ecritures": True})
    r = bobine.tache_creer(stash, {"ecritures": True}, {"cle": "1|voyage"})
    assert bobine.tache_lire(stash)["propositions"] == []
    bobine.tache_calculer(stash, bobine.Cache())                    # rien de neuf : toujours rien à proposer
    assert bobine.tache_lire(stash)["propositions"] == []
    stash.scenes["3"] = scene(3, "Voyage Part 3")                     # une scène arrive
    bobine.tache_calculer(stash, bobine.Cache())
    props = bobine.tache_lire(stash)["propositions"]
    assert len(props) == 1 and props[0]["mode"] == "completer"
    assert props[0]["groupe_existant"]["id"] == r["groupe_id"] and [s["id"] for s in props[0]["scenes"]] == ["3"]
    r2 = bobine.tache_creer(stash, {"ecritures": True}, {"cle": "1|voyage"})
    assert r2["cree"] is False and r2["scenes_ajoutees"] == ["3"]


def test_reunion_a_la_main_pas_reproposee_apres_recalcul(isole):
    sc = [scene(1, "Secret Part 1", SITE_1), scene(2, "Secret Part 2", SITE_1), scene(3, "Secret Part 5", SITE_1),
          scene(4, "Secret Part 3", SITE_3), scene(5, "Secret Part 4", SITE_3)]
    stash = preparer(isole, sc, reglages={"ecritures": True})
    r = bobine.tache_creer(stash, {"ecritures": True}, {"cle": "13|secret", "avec": '["11|secret"]'})
    bobine.tache_calculer(stash, bobine.Cache())
    assert bobine.tache_lire(stash)["propositions"] == []
    stash.scenes["6"] = scene(6, "Secret Part 6", SITE_3)            # nouvelle scène chez l'autre studio
    bobine.tache_calculer(stash, bobine.Cache())
    props = bobine.tache_lire(stash)["propositions"]
    assert [(p["mode"], p["groupe_existant"]["id"]) for p in props] == [("completer", r["groupe_id"])]
    r2 = bobine.tache_creer(stash, {"ecritures": True}, {"cle": props[0]["cle"]})
    assert r2["groupe_id"] == r["groupe_id"] and r2["scenes_ajoutees"] == ["6"]
    assert sum("groupCreate" in t for t, _ in stash.ecritures) == 1


# --- groupes incomplets (0.8.0) -----------------------------------------------------------------------------------

PAGE_EPISODE_INC = """<html><head><title>Film Inventé: Episode 3: Gay Erotic Video Index</title></head><body>
<h1 class="text-center text-3xl">Online Episode</h1>
<h1 class="w-full font-titil text-xl">La Rencontre au Port        </h1>
<div class="w-full text-lg font-bold"> <a href='company/1'>Studio Imaginaire</a> </div>
<div><span class="text-yellow-300">Date:</span> 2021-03-04 </div>
<table><tr><td><a href='performer/1'><span class='whitespace-nowrap'>Acteur Un</span></a></td></tr>
<tr><td><a href='performer/2'><span class='whitespace-nowrap'>Acteur Deux (sc)</span></a></td></tr></table>
<div>Found in this movie:</div><a href='/video/700'>Film Inventé</a></body></html>"""

PAGE_FILM_INC = """<html><head><title>Film Inventé: Gay Erotic Video Index</title></head><body>
<span> Scene 1:</span> <a href='performer/1'><span>Acteur Un</span></a> <a href='episode/901'><img></a>
<span> Scene 2:</span> <a href='performer/3'><span>Acteur Trois</span></a> <a href='episode/902'><img></a>
<span> Scene 3:</span> <a href='performer/2'><span>Acteur Deux (sc)</span></a> <a href='episode/903'><img></a>
</body></html>"""


def test_fiche_episode():
    f = bobine.fiche_episode(PAGE_EPISODE_INC)
    assert f == {"nom": "La Rencontre au Port", "studio": "Studio Imaginaire", "date": "2021-03-04",
                 "acteurs": ["Acteur Un", "Acteur Deux"]}


def groupe_scene(s, gid, nom, index):
    s["groups"] = [{"group": {"id": gid, "name": nom}, "scene_index": index}]
    return s


def test_incomplet_par_gevi():
    sc = [groupe_scene(scene(1, "Premier Morceau", urls=["https://gayeroticvideoindex.com/episode/901"]), "50", "Film Inventé", 1),
          groupe_scene(scene(2, "Deuxième Morceau"), "50", "Film Inventé", 2),
          scene(3, "Morceau Isolé", urls=["https://gayeroticvideoindex.com/episode/903"])]
    groupes = [{"id": "50", "name": "Film Inventé", "urls": ["https://gayeroticvideoindex.com/video/700"],
                "studio": {"id": "1", "name": "Studio Alpha"}}]
    corr = {"3": {"titre": "Film Inventé", "numero": 3, "video": "700", "indice": "gevi"}}
    lus = []

    def lire(url):
        lus.append(url)
        return PAGE_FILM_INC if "/video/" in url else PAGE_EPISODE_INC
    r = bobine.groupes_incomplets(sc, groupes, corr, bobine.Cache(), {"appels": 0, "erreurs": 0}, lire)
    assert len(r) == 1 and r[0]["total"] == 3 and r[0]["presentes"] == 2
    m = r[0]["manquantes"]
    assert [x["numero"] for x in m] == [3]
    assert m[0]["nom"] == "La Rencontre au Port" and m[0]["acteurs"] == ["Acteur Un", "Acteur Deux"]
    assert m[0]["image"] == "https://gayeroticvideoindex.com/images/Episodes/episode903.jpg"
    assert m[0]["adresse"] == "https://gayeroticvideoindex.com/episode/903" and m[0]["scene_stash"] == "3"
    assert lus == ["https://gayeroticvideoindex.com/video/700", "https://gayeroticvideoindex.com/episode/903"]


def test_incomplet_par_trous_de_numeros():
    sc = [groupe_scene(scene(i, f"Voyage Part {i}"), "60", "Voyage", i) for i in (1, 2, 4)]
    r = bobine.groupes_incomplets(sc, [{"id": "60", "name": "Voyage", "studio": None}], {}, bobine.Cache(),
                                  {"appels": 0, "erreurs": 0}, lambda u: pytest.fail("pas de GEVI"))
    assert [(x["numero"], x["nom"], x["source"]) for x in r[0]["manquantes"]] == [(3, "Voyage Part 3", "numeros")]


def test_groupe_complet_absent():
    sc = [groupe_scene(scene(i, f"Voyage Part {i}"), "60", "Voyage", i) for i in (1, 2, 3)]
    assert bobine.groupes_incomplets(sc, [{"id": "60", "name": "Voyage"}], {}, bobine.Cache(),
                                     {"appels": 0, "erreurs": 0}) == []


def test_calcul_rend_les_incomplets(isole):
    sc = [groupe_scene(scene(i, f"Voyage Part {i}"), "60", "Voyage", i) for i in (1, 3)]
    stash = preparer(isole, sc)
    stash.groupes["60"] = {"id": "60", "name": "Voyage", "studio": {"id": "1", "name": "Studio Alpha"}, "urls": []}
    bobine.tache_calculer(stash, bobine.Cache())
    page = bobine.tache_lire(stash)
    assert page["resume"]["groupes_incomplets"] == 1
    assert page["incomplets"][0]["manquantes"][0]["nom"] == "Voyage Part 2"


# --- scène manquante retrouvée par son nom (0.8.1) ----------------------------------------------------------------

def test_scene_manquante_retrouvee_par_son_nom_et_proposee(isole, monkeypatch):
    membres = [groupe_scene(scene(1, "Premier Morceau", urls=["https://gayeroticvideoindex.com/episode/901"]), "50", "Film Inventé", 1),
               groupe_scene(scene(2, "Deuxième Morceau", urls=["https://gayeroticvideoindex.com/episode/902"]), "50", "Film Inventé", 2)]
    isolee = scene(3, "La Rencontre au Port", STUDIO_B)
    isolee["date"] = "2021-03-04"
    autre_date = scene(4, "La Rencontre au Port")
    autre_date["date"] = "2015-01-01"
    stash = preparer(isole, membres + [isolee, autre_date], reglages={"ecritures": True})
    stash.groupes["50"] = {"id": "50", "name": "Film Inventé", "urls": ["https://gayeroticvideoindex.com/video/700"],
                           "studio": {"id": "1", "name": "Studio Alpha"}}
    monkeypatch.setattr(bobine, "page_gevi",
                        lambda url, *a, **k: PAGE_FILM_INC if "/video/" in url else
                        PAGE_EPISODE_INC if "903" in url else
                        "<a href='/video/700'>x</a>")
    bobine.tache_calculer(stash, bobine.Cache())
    page = bobine.tache_lire(stash)
    m = page["incomplets"][0]["manquantes"]
    assert [(x["numero"], x["scenes_stash"]) for x in m] == [(3, ["3"])]       # la scène d'une autre date est écartée
    props = page["propositions"]
    assert len(props) == 1 and props[0]["mode"] == "completer" and props[0]["groupe_existant"]["id"] == "50"
    assert [(s["id"], s["position"], s["indice"]) for s in props[0]["scenes"]] == [("3", 3, "gevi_nom")]
    assert not props[0]["sure"]
    r = bobine.tache_creer(stash, {"ecritures": True}, {"cle": props[0]["cle"]})
    assert r["groupe_id"] == "50" and r["scenes_ajoutees"] == ["3"]


# --- film entier : scène confirmée par son nom (0.8.2) ------------------------------------------------------------

def test_film_entier_scene_confirmee_par_son_nom(tmp_path, monkeypatch):
    monkeypatch.setattr(bobine.time, "sleep", lambda s: None)
    monkeypatch.setattr(bobine, "FICHIER_EXEMPLE_GEVI", str(tmp_path / "ex.html"))
    monkeypatch.setattr(bobine, "FICHIER_EXEMPLE_RECHERCHE", str(tmp_path / "rech.txt"))
    film = PAGE_FILM_2.replace("At\n<span> Scene 3:", "At <a href='episode/71'><img/></a>\n<span> Scene 3:")
    episode = PAGE_EPISODE_INC.replace("La Rencontre au Port", "Ciro Rencontre Dani")
    sc = [entier(9, "Démolis-moi!", STUDIO_A),
          scene(2, "Ciro Rencontre Dani", acteurs=["Ciro Tres"]),          # un seul acteur en commun, même nom
          scene(6, "Ciro Rencontre Dani", acteurs=["Ciro Tres"]),          # second fichier du même nom
          scene(7, "Autre chose", acteurs=["Dani Cuatro", "Ciro Tres"])]   # acteurs seuls : plus pris
    for s in sc[1:3]:
        s["date"] = "2021-03-04"

    def lire(url):
        cle = url.replace("https://gayeroticvideoindex.com/", "")
        return {"video/501": film, "episode/71": episode}.get(cle) or PAGE_RECHERCHE
    corr = {}
    r = bobine.chercher_films_entiers(sc, [], corr, bobine.Cache(str(tmp_path / "c.json")),
                                      {"appels": 0, "erreurs": 0}, lire)
    assert r["par_nom"] == 2 and r["par_acteurs"] == 0
    assert corr["2"]["indice"] == "gevi" and corr["2"]["numero"] == 2 and "7" not in corr
    p = bobine.calculer(sc, [], {}, corr)
    assert len(p) == 1 and p[0]["sure"] is False                        # doublon possible : à vérifier
    assert [(s["id"], s["position"], s["doublon"]) for s in p[0]["scenes"]] == [("9", 0, False), ("2", 2, False), ("6", 2, True)]
    assert "gevi_acteurs" not in p[0]["indices"]
    # Un seul fichier : retrouvée par la scène, avec le film entier → sûre.
    seule = bobine.calculer([s for s in sc if s["id"] != "6"], [], {}, {k: v for k, v in corr.items() if k != "6"})
    assert seule[0]["sure"] is True


# --- pochettes (0.9.0) --------------------------------------------------------------------------------------------

PAGE_FILM_POCHETTES = """<title>Film Inventé: Gay Erotic Video Index</title>
<img src='images/Covers/Icons/3/video700.jpg' alt class='pictureIcon' image='images/Covers/3/video700.jpg'subtitle="x" />
<img src='images/Covers/Icons/3/video700b.jpg' alt class='pictureIcon' image='images/Covers/3/video700b.jpg'subtitle="" />"""


PAGE_FILM_DETAILS = PAGE_FILM_POCHETTES + """
<!-- production credits --><div class="text-yellow-300">Production Credits</div>
<div class="text-yellow-200 pr-2">Director:</div><div class="flex flex-col"><a href='director/12'>Réal Inventé</a></div>
</div></div></section>
<p><span class="text-yellow-100 pr-1">Description source:</span> promotional material</p>
<div class="text-justify wideCols-1"><p class='mb-2'><span style="">Premier paragraphe &amp; suite.</span>
<p class='mb-2'>Second paragraphe.</p></div>
<!-- scenes --><span> Scene 1:</span>"""


def test_details_film():
    d = bobine.details_film(PAGE_FILM_DETAILS)
    assert d == {"avant": "https://gayeroticvideoindex.com/images/Covers/3/video700.jpg",
                 "arriere": "https://gayeroticvideoindex.com/images/Covers/3/video700b.jpg",
                 "realisateurs": ["Réal Inventé"], "resume": "Premier paragraphe & suite.\n\nSecond paragraphe."}
    assert bobine.details_film("<html>rien</html>") == ""


def test_remplir_fiche_gevi_puis_iafd_seulement_les_vides(isole):
    octets = lambda url: (b"AV" if url.endswith("700.jpg") else b"AR", "image/jpeg")
    lire = lambda url: PAGE_FILM_DETAILS
    iafd = {"front_image": "data:iafd", "back_image": "data:iafdb", "director": "Réal IAFD", "synopsis": "Résumé IAFD",
            "urls": ["https://www.iafd.com/title.rme/x"]}
    gevi = "https://gayeroticvideoindex.com/video/700"
    c = bobine.remplir_fiche({}, gevi, iafd, ["5", "6", "5"], bobine.Cache(), lire, octets)
    assert c == {"director": "Réal Inventé", "synopsis": "Premier paragraphe & suite.\n\nSecond paragraphe.",
                 "urls": ["https://www.iafd.com/title.rme/x", gevi], "tag_ids": ["5", "6"],
                 "front_image": "data:image/jpeg;base64,QVY=", "back_image": "data:image/jpeg;base64,QVI="}
    # Groupe existant déjà rempli : seuls l'adresse GEVI et le tag manquant s'ajoutent, rien n'est remplacé.
    actuel = {"director": "À moi", "synopsis": "Mon résumé", "urls": ["https://autre"], "tags": [{"id": "5"}],
              "front_image_path": "x?t=1", "back_image_path": "y"}
    c = bobine.remplir_fiche(actuel, gevi, iafd, ["5", "7"], bobine.Cache(), lire, octets)
    assert c == {"urls": ["https://autre", "https://www.iafd.com/title.rme/x", gevi], "tag_ids": ["5", "7"]}
    # Sans GEVI : IAFD.
    c = bobine.remplir_fiche({"front_image_path": "x?default=true"}, None, iafd, [])
    assert c["director"] == "Réal IAFD" and c["front_image"] == "data:iafd" and c["back_image"] == "data:iafdb"


def test_image_externe_refuse_ce_qui_n_est_pas_une_image():
    assert bobine.image_externe("x", lambda u: (b"<html>", "text/html")) is None
    assert bobine.image_externe("x", lambda u: (_ for _ in ()).throw(OSError("non"))) is None


def test_creation_sans_film_entier_prend_la_pochette_gevi(isole, monkeypatch):
    sc = [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")]
    stash = preparer(isole, sc, reglages={"ecritures": True})
    donnees = bobine.lire_calcul()
    donnees["propositions"][0]["adresse_gevi"] = "https://gayeroticvideoindex.com/video/700"
    bobine.ecrire_json(bobine.FICHIER_PROPOSITIONS, donnees)
    monkeypatch.setattr(bobine, "page_gevi", lambda url, *a, **k: PAGE_FILM_POCHETTES)
    monkeypatch.setattr(bobine, "image_externe", lambda url, lire_octets=None: "data:image/jpeg;base64," + url[-9:])
    bobine.tache_creer(stash, {"ecritures": True}, {"cle": "1|voyage"})
    c = next(v["i"] for t, v in stash.ecritures if "groupCreate" in t)
    assert c["front_image"].endswith("video700.jpg"[-9:]) and c["back_image"].endswith("ideo700b.jpg"[-9:])


def test_groupes_a_completer():
    s1 = groupe_scene(scene(1, "A", urls=["https://gayeroticvideoindex.com/episode/901"]), "50", "Film Inventé", 1)
    s1["tags"] = [{"id": "5"}, {"id": "6"}]
    s2 = groupe_scene(scene(2, "B"), "51", "Complet", 1)
    s2["tags"] = [{"id": "5"}]
    complet = {"front_image_path": "x?t=1", "back_image_path": "y", "director": "R", "synopsis": "S",
               "urls": ["https://gayeroticvideoindex.com/video/9"], "tags": [{"id": "5"}]}
    groupes = [{"id": "50", "name": "Film Inventé", "front_image_path": "x?default=true", "tags": [{"id": "6"}]},
               {"id": "51", "name": "Complet", **complet},
               {"id": "52", "name": "Sans source ni scène", "front_image_path": "x?default=true"}]
    corr = {"1": {"video": "700", "numero": 1}}
    assert bobine.groupes_a_completer([s1, s2], groupes, corr) == [
        {"id": "50", "name": "Film Inventé", "studio": "", "adresse_gevi": "https://gayeroticvideoindex.com/video/700",
         "adresse_iafd": None, "tags": ["5"], "manques": ["avant", "arriere", "realisateur", "resume", "adresse_gevi"]}]


def test_tache_fiches(isole, monkeypatch):
    stash = preparer(isole, [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")], reglages={"ecritures": True})
    stash.groupes["50"] = {"id": "50", "name": "Film Inventé", "front_image_path": "x?default=true",
                           "back_image_path": None, "director": "", "synopsis": "", "urls": [], "tags": []}
    stash.groupes["51"] = {"id": "51", "name": "Déjà fait", "front_image_path": "x?t=2", "back_image_path": "y",
                           "director": "R", "synopsis": "S", "urls": ["https://gayeroticvideoindex.com/video/701"],
                           "tags": []}
    donnees = bobine.lire_calcul()
    donnees["a_completer"] = [
        {"id": "50", "name": "Film Inventé", "adresse_gevi": "https://gayeroticvideoindex.com/video/700",
         "adresse_iafd": None, "tags": ["5"]},
        {"id": "51", "name": "Déjà fait", "adresse_gevi": "https://gayeroticvideoindex.com/video/701",
         "adresse_iafd": None, "tags": []}]
    bobine.ecrire_json(bobine.FICHIER_PROPOSITIONS, donnees)
    monkeypatch.setattr(bobine, "page_gevi", lambda url, *a, **k: PAGE_FILM_DETAILS)
    monkeypatch.setattr(bobine, "image_externe", lambda url, lire_octets=None: "data:x")
    with pytest.raises(bobine.Refus, match="Autoriser"):
        bobine.tache_fiches(stash, {})
    r = bobine.tache_fiches(stash, {"ecritures": True})
    assert r["faits"] == ["Film Inventé"] and r["rien"] == ["Déjà fait"]   # rien à ajouter : intouché
    maj = [v["i"] for t, v in stash.ecritures if "groupUpdate" in t]
    assert maj == [{"id": "50", "director": "Réal Inventé", "synopsis": "Premier paragraphe & suite.\n\nSecond paragraphe.",
                    "urls": ["https://gayeroticvideoindex.com/video/700"], "tag_ids": ["5"],
                    "front_image": "data:x", "back_image": "data:x"}]
    assert bobine.tache_lire(stash)["a_completer"] == 0
    assert bobine.principal({"args": {"mode": "pochettes"}})["error"].startswith("aucune fiche")   # ancien nom


def test_fiche_sans_rien_a_ajouter_ne_revient_pas_au_calcul_suivant(isole, monkeypatch):
    """Vu par Julien (20/12/2026) : « Compléter les fiches des groupes (110) » revenait à chaque calcul, même nombre.
    Un groupe dont un champ reste vide faute de source (ni GEVI ni IAFD ne l'ont) n'est plus reproposé tant que rien
    n'a changé (même adresse GEVI ou IAFD, mêmes champs vides) ; il revient s'il gagne une source ou au bout de 30 jours."""
    stash = preparer(isole, [scene(1, "Voyage Part 1")], reglages={"ecritures": True})
    groupe = {"id": "60", "name": "Film Sans Réalisateur", "front_image_path": "x?t=3", "back_image_path": "y",
              "director": "", "synopsis": "", "urls": ["https://gayeroticvideoindex.com/video/702"], "tags": []}
    stash.groupes["60"] = dict(groupe)
    s1 = groupe_scene(scene(1, "A"), "60", "Film Sans Réalisateur", 1)
    corr = {"1": {"video": "702", "numero": 1}}
    a_completer = bobine.groupes_a_completer([s1], [groupe], corr, bobine.lire_json(bobine.FICHIER_FICHES, {}))
    assert [g["id"] for g in a_completer] == ["60"] and a_completer[0]["manques"] == ["realisateur", "resume"]
    donnees = bobine.lire_calcul()
    donnees["a_completer"] = a_completer
    bobine.ecrire_json(bobine.FICHIER_PROPOSITIONS, donnees)
    monkeypatch.setattr(bobine, "page_gevi", lambda url, *a, **k: "<html>page sans fiche</html>")
    r = bobine.tache_fiches(stash, {"ecritures": True})
    assert r["rien"] == ["Film Sans Réalisateur"]
    essais = bobine.lire_json(bobine.FICHIER_FICHES, {})
    # Calcul suivant : rien n'a changé, le groupe n'est plus compté.
    assert bobine.groupes_a_completer([s1], [groupe], corr, essais) == []
    # Une nouvelle source (fiche IAFD) ou un tag de scène à ajouter le fait revenir.
    avec_iafd = {**groupe, "urls": groupe["urls"] + ["https://www.iafd.com/title.rme/id=00000000-0000-0000-0000-000000000000"]}
    assert [g["id"] for g in bobine.groupes_a_completer([s1], [avec_iafd], corr, essais)] == ["60"]
    s1_tag = {**s1, "tags": [{"id": "9"}]}
    assert [g["tags"] for g in bobine.groupes_a_completer([s1_tag], [groupe], corr, essais)] == [["9"]]
    # Au bout de 30 jours, nouvel essai.
    essais["60"]["t"] -= 31 * 86400
    assert [g["id"] for g in bobine.groupes_a_completer([s1], [groupe], corr, essais)] == ["60"]


def test_fiche_completee_en_partie_retient_seulement_ce_qui_manque_encore(isole, monkeypatch):
    stash = preparer(isole, [scene(1, "Voyage Part 1")], reglages={"ecritures": True})
    groupe = {"id": "61", "name": "Film Sans Adresse", "front_image_path": "x?t=3", "back_image_path": "y",
              "director": "", "synopsis": "S", "urls": [], "tags": []}
    stash.groupes["61"] = dict(groupe)
    s1 = groupe_scene(scene(1, "A"), "61", "Film Sans Adresse", 1)
    corr = {"1": {"video": "703", "numero": 1}}
    donnees = bobine.lire_calcul()
    donnees["a_completer"] = bobine.groupes_a_completer([s1], [groupe], corr, {})
    bobine.ecrire_json(bobine.FICHIER_PROPOSITIONS, donnees)
    monkeypatch.setattr(bobine, "page_gevi", lambda url, *a, **k: "<html>page sans fiche</html>")
    r = bobine.tache_fiches(stash, {"ecritures": True})
    assert r["faits"] == ["Film Sans Adresse"]   # l'adresse GEVI est posée, le réalisateur reste introuvable
    essais = bobine.lire_json(bobine.FICHIER_FICHES, {})
    assert essais["61"]["signature"] == ["https://gayeroticvideoindex.com/video/703", "", ["realisateur"]]
    apres = {**groupe, "urls": ["https://gayeroticvideoindex.com/video/703"]}
    assert bobine.groupes_a_completer([s1], [apres], corr, essais) == []


def test_completer_un_groupe_remplit_sa_fiche(isole, monkeypatch):
    sc = [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2"), scene(3, "Voyage Part 3")]
    sc[2]["tags"] = [{"id": "8"}]
    stash = preparer(isole, sc, reglages={"ecritures": True})
    r = bobine.tache_creer(stash, {"ecritures": True}, {"cle": "1|voyage"})
    g = stash.groupes[r["groupe_id"]]
    assert next(v["i"] for t, v in stash.ecritures if "groupCreate" in t)["tag_ids"] == ["8"]
    g.update({"front_image_path": "x?t=1", "back_image_path": "y", "director": "R", "synopsis": "S", "urls": [],
              "tags": [{"id": "8"}]})
    stash.scenes["4"] = scene(4, "Voyage Part 4")
    stash.scenes["4"]["tags"] = [{"id": "9"}]
    bobine.tache_calculer(stash, bobine.Cache())
    p = bobine.tache_lire(stash)["propositions"][0]
    avant = len(stash.ecritures)
    bobine.tache_creer(stash, {"ecritures": True}, {"cle": p["cle"]})
    maj = [v["i"] for t, v in stash.ecritures[avant:] if "groupUpdate" in t]
    # la sorte avait été posée à la création (Scènes) puis retirée : jamais reposée (1.4.0)
    assert maj == [{"id": r["groupe_id"], "tag_ids": ["8", "9"]}]



# --- lier une scène manquante (1.1.0) -----------------------------------------------------------------------------

def preparer_lien(isole):
    membres = [groupe_scene(scene(i, f"Morceau {i}"), "50", "Film Inventé", i) for i in (1, 2)]
    isolee = scene(3, "Titre sans rapport")
    isolee["date"] = ""
    stash = preparer(isole, membres + [isolee], reglages={"ecritures": True})
    stash.groupes["50"] = {"id": "50", "name": "Film Inventé", "studio": {"id": "1", "name": "Studio Alpha"}}
    donnees = bobine.lire_calcul()
    donnees["incomplets"] = [{"groupe": {"id": "50", "name": "Film Inventé", "studio": "Studio Alpha"},
                              "adresse_gevi": "https://gayeroticvideoindex.com/video/700", "presentes": 2, "total": 3,
                              "manquantes": [{"numero": 3, "source": "gevi", "nom": "La Rencontre au Port",
                                              "date": "2021-03-04", "adresse": "https://gayeroticvideoindex.com/episode/903",
                                              "acteurs": [], "studio": "", "image": None}]}]
    bobine.ecrire_json(bobine.FICHIER_PROPOSITIONS, donnees)
    return stash


def test_lier_une_scene_manquante(isole):
    stash = preparer_lien(isole)
    r = bobine.tache_lier(stash, {"ecritures": True}, {"groupe_id": "50", "numero": "3", "scene_id": "3"})
    assert "adresse GEVI" in r["message"] and "date" in r["message"]
    s = stash.scenes["3"]
    assert [(g["group"]["id"], g["scene_index"]) for g in s["groups"]] == [("50", 3)]
    assert s["urls"] == ["https://gayeroticvideoindex.com/episode/903"] and s["date"] == "2021-03-04"
    page = bobine.tache_lire(stash)
    assert page["incomplets"] == [] and page["creations"][0]["origine"] == "lien"
    assert sum("backupDatabase" in t for t, _ in stash.ecritures) == 1
    # Annulable : la scène sort du groupe (l'adresse et la date restent).
    bobine.tache_annuler(stash, {"ecritures": True}, {"numero": page["creations"][0]["numero"]})
    assert stash.scenes["3"]["groups"] == []


def test_lier_refuse(isole):
    stash = preparer_lien(isole)
    with pytest.raises(bobine.Refus, match="Autoriser"):
        bobine.tache_lier(stash, {}, {"groupe_id": "50", "numero": 3, "scene_id": "3"})
    with pytest.raises(bobine.Refus, match="plus dans le dernier calcul"):
        bobine.tache_lier(stash, {"ecritures": True}, {"groupe_id": "50", "numero": 4, "scene_id": "3"})
    with pytest.raises(bobine.Refus, match="déjà dans ce groupe"):
        bobine.tache_lier(stash, {"ecritures": True}, {"groupe_id": "50", "numero": 3, "scene_id": "1"})
    with pytest.raises(bobine.Refus, match="n'existe pas"):
        bobine.tache_lier(stash, {"ecritures": True}, {"groupe_id": "50", "numero": 3, "scene_id": "99"})
    assert not [t for t, _ in stash.ecritures if "sceneUpdate" in t]



def test_trous_de_numeros_lit_scene_n_et_la_position():
    """Vu le 06/12/2026 : « Titre Scene 1 » + « Titre Part 2 » dans le groupe, la scène 1 était dite manquante."""
    sc = [groupe_scene(scene(1, "Cadeau Scene 1"), "60", "Cadeau", 1),
          groupe_scene(scene(2, "Cadeau Part 2"), "60", "Cadeau", 2)]
    assert bobine.groupes_incomplets(sc, [{"id": "60", "name": "Cadeau"}], {}, bobine.Cache(),
                                     {"appels": 0, "erreurs": 0}) == []
    sans_position = [groupe_scene(scene(1, "Cadeau Scene 1"), "60", "Cadeau", None),
                     groupe_scene(scene(3, "Cadeau Part 3"), "60", "Cadeau", None)]
    r = bobine.groupes_incomplets(sans_position, [{"id": "60", "name": "Cadeau"}], {}, bobine.Cache(),
                                  {"appels": 0, "erreurs": 0})
    assert [m["numero"] for m in r[0]["manquantes"]] == [2]


# --- collections de films (1.3.0) ---------------------------------------------------------------------------
# Forme des films de Whisparr v3 (`/api/v3/movie`, entrées itemType « movie »), titres et chemins inventés.

def film_w(tmdb, titre, annee, collection=(900, "Saga Inventée"), chemin=None, studio="Studio Alpha"):
    return {"itemType": "movie", "tmdbId": tmdb, "title": titre, "year": annee, "studioTitle": studio,
            "hasFile": bool(chemin), "movieFile": {"path": chemin} if chemin else None,
            "collection": {"tmdbId": collection[0], "title": collection[1]} if collection else None}


def chemin_film(titre):
    return f"/data/movies/{titre}.mp4"


def test_numeros_de_collection():
    assert bobine.numeros_collection(["Saga 2: Le Retour", "Saga", "Saga 10"]) == [2, 1, 10]
    assert bobine.numeros_collection(["Dossiers Vol. 7: Un", "Dossiers Vol. 19: Deux"]) == [7, 19]
    assert bobine.numeros_collection(["Premier Pas", "Mission Lointaine"]) == [None, None]
    assert bobine.numeros_collection(["Saga 1999"]) == [None]            # une année n'est pas un numéro


def test_nom_du_groupe_collection():
    assert bobine.nom_collection("Saga Inventée") == "Saga Inventée (collection)"
    assert bobine.nom_collection("Saga Inventée Collection") == "Saga Inventée Collection"
    assert bobine.nom_collection("Les Inventés Series") == "Les Inventés Series"


def test_lire_whisparr_garde_les_films():
    vus = []

    def lire(url, entetes):
        vus.append((url, entetes))
        return json.dumps([film_w(1, "Saga", 2001, chemin="/x.mp4"), {"itemType": "scene", "title": "Une scène"}])
    films = bobine.lire_whisparr("http://whisparr:1", "cle-inventee", lire)
    assert [f["titre"] for f in films] == ["Saga"] and films[0]["chemin"] == "/x.mp4"
    assert films[0]["collection"] == {"tmdb": "900", "titre": "Saga Inventée"}
    assert vus[0][0] == "http://whisparr:1/api/v3/movie" and vus[0][1]["X-Api-Key"] == "cle-inventee"
    assert "cle-inventee" not in vus[0][0]                               # jamais la clé dans l'adresse


def test_collection_proposee_par_chemin_et_dans_l_ordre():
    sc = [entier(1, "Saga 2"), entier(2, "Saga"), groupe_scene(entier(3, "Saga 3"), "70", "Saga 3", 0)]
    groupes = [{"id": "70", "name": "Saga 3", "studio": STUDIO_B, "tags": [{"id": "5"}]}]
    films = [bobine.film_whisparr(film_w(11, "Saga 2", 2002, chemin=chemin_film("Saga 2"))),
             bobine.film_whisparr(film_w(10, "Saga", 2001, chemin=chemin_film("Saga"))),
             bobine.film_whisparr(film_w(12, "Saga 3", 2003, chemin=chemin_film("Saga 3"))),
             bobine.film_whisparr(film_w(13, "Saga 4", 2004))]
    props, incomplets = bobine.calculer_collections(films, sc, groupes)
    assert len(props) == 1 and incomplets == []
    p = props[0]
    assert p["cle"] == "collection|900" and p["titre"] == "Saga Inventée (collection)" and p["mode"] == "nouveau"
    assert [m["titre"] for m in p["membres"]] == ["Saga", "Saga 2", "Saga 3"]
    assert [m["mode"] for m in p["membres"]] == ["film_seul", "film_seul", "groupe"]
    assert p["membres"][2]["groupe"]["id"] == "70" and p["sure"]
    assert [x["titre"] for x in p["manquants"]] == ["Saga 4"]
    assert p["studio"] == STUDIO_B


def test_collection_sous_le_seuil_et_film_en_parties():
    sc = [entier(1, "Saga"), groupe_scene(scene(2, "Saga 2 Part 1"), "71", "Saga 2", 1)]
    groupes = [{"id": "71", "name": "Saga 2", "studio": STUDIO_A}]
    films = [bobine.film_whisparr(film_w(10, "Saga", 2001, chemin=chemin_film("Saga"))),
             bobine.film_whisparr(film_w(11, "Saga 2", 2002))]
    p = bobine.calculer_collections(films, sc, groupes)[0][0]
    assert [m["mode"] for m in p["membres"]] == ["film_seul", "parties"]
    assert not p["sure"]                                                 # rapproché par le nom : à vérifier
    assert bobine.calculer_collections(films[:1], sc, groupes)[0] == []  # un seul film : pas de proposition


def test_collection_existante_completee_et_exclue_des_films():
    coll = {"id": "80", "name": "Saga Inventée (collection)", "urls": ["https://www.themoviedb.org/collection/900"],
            "sub_groups": [{"group": {"id": "70"}, "description": "1"}]}
    sc = [groupe_scene(entier(1, "Saga"), "70", "Saga", 0), entier(2, "Saga 2")]
    groupes = [coll, {"id": "70", "name": "Saga", "studio": STUDIO_B}]
    films = [bobine.film_whisparr(film_w(10, "Saga", 2001, chemin=chemin_film("Saga"))),
             bobine.film_whisparr(film_w(11, "Saga 2", 2002, chemin=chemin_film("Saga 2"))),
             bobine.film_whisparr(film_w(12, "Saga 3", 2003))]
    props, incomplets = bobine.calculer_collections(films, sc, groupes)
    assert props[0]["mode"] == "completer" and props[0]["groupe_existant"]["id"] == "80"
    assert [m.get("deja", False) for m in props[0]["membres"]] == [True, False]
    assert incomplets[0]["groupe"]["id"] == "80" and [x["titre"] for x in incomplets[0]["manquants"]] == ["Saga 3"]
    assert bobine.groupes_de_films(groupes) == [groupes[1]]              # C1 : la collection n'est pas un film


def sans_gevi(*a, **k):
    raise OSError("réseau coupé dans les tests")


def test_calcul_avec_whisparr(isole, monkeypatch):
    monkeypatch.setattr(bobine, "page_gevi", sans_gevi)
    monkeypatch.setattr(bobine, "lire_whisparr", lambda url, cle, lire=None: [
        bobine.film_whisparr(film_w(10, "Saga", 2001, chemin=chemin_film("Saga"))),
        bobine.film_whisparr(film_w(11, "Saga 2", 2002, chemin=chemin_film("Saga 2")))])
    stash = preparer(isole, [entier(1, "Saga"), entier(2, "Saga 2")],
                     reglages={"whisparr_url": "http://whisparr:1", "whisparr_cle": "cle-secrete-inventee"})
    d = bobine.lire_calcul()
    assert d["resume"]["collections"]["propositions"] == 1 and len(d["collections"]) == 1
    lu = bobine.tache_lire(stash)
    assert len(lu["collections"]) == 1 and "cle-secrete-inventee" not in json.dumps(lu)     # la clé n'est jamais renvoyée


def test_calcul_sans_whisparr_ou_en_panne(isole, monkeypatch):
    monkeypatch.setattr(bobine, "page_gevi", sans_gevi)
    preparer(isole, [entier(1, "Saga")])
    assert bobine.lire_calcul()["resume"]["collections"]["source"] == "non réglé"

    def panne(url, cle, lire=None):
        raise bobine.Injoignable("délai dépassé")
    monkeypatch.setattr(bobine, "lire_whisparr", panne)
    preparer(isole, [entier(1, "Saga")], reglages={"whisparr_url": "http://w:1", "whisparr_cle": "x"})
    r = bobine.lire_calcul()["resume"]
    assert any("Whisparr" in x for x in r["sources_injoignables"]) and r["collections"]["propositions"] == 0


def preparer_collection(isole, monkeypatch, scenes, groupes=(), films=None):
    monkeypatch.setattr(bobine, "page_gevi", sans_gevi)
    films = films or [film_w(10, "Saga", 2001, chemin=chemin_film("Saga")),
                      film_w(11, "Saga 2", 2002, chemin=chemin_film("Saga 2"))]
    monkeypatch.setattr(bobine, "lire_whisparr", lambda url, cle, lire=None: [bobine.film_whisparr(f) for f in films])
    return preparer(isole, scenes, groupes, reglages={"whisparr_url": "http://w:1", "whisparr_cle": "x",
                                                      "ecritures": True})


def test_creer_une_collection_et_l_annuler(isole, monkeypatch):
    sc = [entier(1, "Saga"), groupe_scene(entier(2, "Saga 2"), "70", "Saga 2", 0)]
    stash = preparer_collection(isole, monkeypatch, sc, [{"id": "70", "name": "Saga 2", "studio": STUDIO_B,
                                                          "tags": [{"id": "5"}]}])
    with pytest.raises(bobine.Refus, match="Autoriser"):
        bobine.tache_creer_collection(stash, {}, {"cle": "collection|900"})
    r = bobine.tache_creer_collection(stash, {"ecritures": True}, {"cle": "collection|900"})
    assert r["cree"] and len(r["groupes_crees"]) == 1
    seul = stash.groupes[r["groupes_crees"][0]["id"]]
    assert seul["name"] == "Saga" and seul["urls"] == ["https://www.themoviedb.org/movie/10"]
    assert [x["group"]["id"] for x in stash.scenes["1"]["groups"]] == [seul["id"]]
    coll = stash.groupes[r["groupe_id"]]
    assert coll["name"] == "Saga Inventée (collection)" and coll["urls"] == ["https://www.themoviedb.org/collection/900"]
    assert [(x["group"]["id"], x["description"]) for x in coll["sub_groups"]] == [(seul["id"], "1"), ("70", "2")]
    assert coll["studio"]["id"] == "2" and coll["tags"] == [{"id": "5"}, {"id": stash.tags["Bobine : Collection"]}]
    assert seul["tags"] == [{"id": stash.tags["Bobine : Film"]}]
    assert "backupDatabase" in stash.ecritures[0][0]
    # déjà créée : plus proposée ; anti-doublon si on insiste
    assert bobine.tache_lire(stash)["collections"] == []
    with pytest.raises(bobine.Refus, match="existe déjà"):
        bobine.tache_creer_collection(stash, {"ecritures": True}, {"cle": "collection|900"})
    # annulation : la collection puis le groupe « film seul », la scène retrouve sa liberté
    a = bobine.tache_annuler(stash, {"ecritures": True}, {"numero": r["numero"]})
    assert r["groupe_id"] not in stash.groupes and seul["id"] not in stash.groupes and "70" in stash.groupes
    assert stash.scenes["1"]["groups"] == [] and "collection" in a["message"]


def test_annuler_refuse_si_la_collection_a_change(isole, monkeypatch):
    sc = [entier(1, "Saga"), entier(2, "Saga 2")]
    stash = preparer_collection(isole, monkeypatch, sc)
    r = bobine.tache_creer_collection(stash, {"ecritures": True}, {"cle": "collection|900"})
    stash.groupes[r["groupe_id"]]["sub_groups"].append({"group": {"id": "99"}, "description": None})  # ajout à la main
    with pytest.raises(bobine.Refus, match="a changé"):
        bobine.tache_annuler(stash, {"ecritures": True}, {"numero": r["numero"]})
    assert r["groupe_id"] in stash.groupes


def test_completer_une_collection_garde_les_sous_groupes(isole, monkeypatch):
    coll = {"id": "80", "name": "Saga Inventée (collection)", "urls": ["https://www.themoviedb.org/collection/900"],
            "sub_groups": [{"group": {"id": "77"}, "description": "à la main"},
                           {"group": {"id": "70"}, "description": "1"}]}
    sc = [groupe_scene(entier(1, "Saga"), "70", "Saga", 0), entier(2, "Saga 2")]
    stash = preparer_collection(isole, monkeypatch, sc, [coll, {"id": "70", "name": "Saga", "studio": STUDIO_B},
                                                         {"id": "77", "name": "Bonus", "studio": STUDIO_B}])
    r = bobine.tache_creer_collection(stash, {"ecritures": True}, {"cle": "collection|900"})
    assert not r["cree"]
    sg = [(x["group"]["id"], x["description"]) for x in stash.groupes["80"]["sub_groups"]]
    # à la suite, sans toucher à l'ordre ni aux descriptions de Julien
    assert sg == [("77", "à la main"), ("70", "1"), (r["groupes_crees"][0]["id"], "3")]
    bobine.tache_annuler(stash, {"ecritures": True}, {"numero": r["numero"]})
    assert [(x["group"]["id"], x["description"]) for x in stash.groupes["80"]["sub_groups"]] == \
        [("77", "à la main"), ("70", "1")]
    assert r["groupes_crees"][0]["id"] not in stash.groupes


def test_refuser_une_collection(isole, monkeypatch):
    stash = preparer_collection(isole, monkeypatch, [entier(1, "Saga"), entier(2, "Saga 2")])
    r = bobine.tache_refuser({"cle": "collection|900"})
    assert "Saga Inventée" in r["message"]
    lu = bobine.tache_lire(stash)
    assert lu["collections"] == [] and lu["refusees"][0]["cle"] == "collection|900"


def test_choix_des_films_et_de_l_ordre(isole, monkeypatch):
    films = [film_w(10, "Saga", 2001, chemin=chemin_film("Saga")), film_w(11, "Saga 2", 2002, chemin=chemin_film("Saga 2")),
             film_w(12, "Saga 3", 2003, chemin=chemin_film("Saga 3"))]
    stash = preparer_collection(isole, monkeypatch, [entier(1, "Saga"), entier(2, "Saga 2"), entier(3, "Saga 3")],
                                films=films)
    with pytest.raises(bobine.Refus, match="au moins 2"):
        bobine.tache_creer_collection(stash, {"ecritures": True}, {"cle": "collection|900", "membres": ["11"]})
    r = bobine.tache_creer_collection(stash, {"ecritures": True},
                                      {"cle": "collection|900", "membres": json.dumps(["12", "10"])})
    noms = [stash.groupes[x["group"]["id"]]["name"] for x in stash.groupes[r["groupe_id"]]["sub_groups"]]
    assert noms == ["Saga 3", "Saga"]


def test_annulation_garde_un_groupe_film_seul_modifie(isole, monkeypatch):
    stash = preparer_collection(isole, monkeypatch, [entier(1, "Saga"), entier(2, "Saga 2")])
    r = bobine.tache_creer_collection(stash, {"ecritures": True}, {"cle": "collection|900"})
    seuls = [x["id"] for x in r["groupes_crees"]]
    stash.groupes[seuls[0]]["name"] = "Saga, renommé à la main"
    a = bobine.tache_annuler(stash, {"ecritures": True}, {"numero": r["numero"]})
    assert seuls[0] in stash.groupes and seuls[1] not in stash.groupes and "gardés" in a["message"]


def test_panne_en_route_reste_annulable(isole, monkeypatch):
    stash = preparer_collection(isole, monkeypatch, [entier(1, "Saga"), entier(2, "Saga 2")])
    ecrire = stash.ecrire

    def en_panne(texte, variables=None):
        if "groupCreate" in texte and (variables or {}).get("i", {}).get("sub_groups"):
            raise bobine.Injoignable("délai dépassé")
        return ecrire(texte, variables)
    stash.ecrire = en_panne
    with pytest.raises(bobine.Injoignable):
        bobine.tache_creer_collection(stash, {"ecritures": True}, {"cle": "collection|900"})
    c = bobine.lire_creations()[-1]
    assert c["type"] == "collection" and c.get("inachevee") and len(c["groupes_crees"]) == 2
    stash.ecrire = ecrire
    bobine.tache_annuler(stash, {"ecritures": True}, {"numero": c["numero"]})
    assert all(x["id"] not in stash.groupes for x in c["groupes_crees"])


def test_un_meme_groupe_ne_compte_qu_une_fois():
    sc = [groupe_scene(entier(1, "Saga"), "70", "Saga", 0)]
    sc.append(scene(2, "Saga 2", chemin=chemin_film("Saga 2"), groupes=[{"id": "70", "name": "Saga"}]))
    films = [bobine.film_whisparr(film_w(10, "Saga", 2001, chemin=chemin_film("Saga"))),
             bobine.film_whisparr(film_w(11, "Saga 2", 2002, chemin=chemin_film("Saga 2"))),
             bobine.film_whisparr(film_w(12, "Saga 3", 2003, chemin=chemin_film("Saga 3")))]
    sc.append(entier(3, "Saga 3"))
    p = bobine.calculer_collections(films, sc, [{"id": "70", "name": "Saga", "studio": STUDIO_B}])[0][0]
    assert [m["titre"] for m in p["membres"]] == ["Saga", "Saga 3"] and p["membres"][0]["aussi"] == ["Saga 2"]


def test_reponse_whisparr_coupee_ne_casse_pas_le_calcul(isole, monkeypatch):
    import http.client
    monkeypatch.setattr(bobine, "page_gevi", sans_gevi)

    def coupee(url, entetes):
        raise http.client.IncompleteRead(b"[")
    monkeypatch.setattr(bobine, "lire_url", coupee)
    preparer(isole, [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")],
             reglages={"whisparr_url": "http://w:1", "whisparr_cle": "cle-secrete-inventee"})
    d = bobine.lire_calcul()
    assert len(d["propositions"]) == 1 and d["resume"]["collections"]["source"] == "injoignable"
    assert "cle-secrete-inventee" not in json.dumps(d)


def test_nom_de_collection_absent_sur_un_film():
    """Vu par Julien (20/12/2026) : carte « (collection) » sans nom ; Whisparr ne donne pas toujours le titre."""
    sc = [entier(1, "Saga"), entier(2, "Saga 2")]
    sans_nom = film_w(11, "Saga 2", 2002, chemin=chemin_film("Saga 2"))
    sans_nom["collection"] = {"tmdbId": 900}
    films = [bobine.film_whisparr(film_w(10, "Saga", 2001, chemin=chemin_film("Saga"))), bobine.film_whisparr(sans_nom)]
    assert bobine.calculer_collections(films, sc, [])[0][0]["titre"] == "Saga Inventée (collection)"
    assert bobine.calculer_collections(films[::-1], sc, [])[0][0]["titre"] == "Saga Inventée (collection)"
    films[0]["collection"]["titre"] = ""
    assert bobine.calculer_collections(films, sc, [])[0][0]["titre"] == "Collection TMDB 900 (collection)"


# --- Film / Scènes, tag Collection, TMDB (1.4.0) --------------------------------------------------------------

def test_sorte_proposee():
    assert bobine.sorte_de_proposition({"film_entier": {"id": "1"}}) == "film"
    assert bobine.sorte_de_proposition({"adresse_gevi": "https://gayeroticvideoindex.com/video/1"}) == "film"
    assert bobine.sorte_de_proposition({"film_entier": None}) == "scenes"
    assert bobine.sorte_du_groupe({"urls": ["https://www.iafd.com/title.rme/id=x"]}, []) == "film"
    assert bobine.sorte_du_groupe({"urls": []}, [entier(1, "Saga")]) == "film"
    assert bobine.sorte_du_groupe({"urls": []}, [scene(1, "Saga Part 1")]) == "scenes"


def test_sorte_posee_par_les_fiches_puis_jamais_remise(isole, monkeypatch):
    monkeypatch.setattr(bobine, "page_gevi", sans_gevi)
    sc = [groupe_scene(entier(1, "Saga"), "70", "Saga", 0), groupe_scene(scene(2, "Bouts Part 1"), "71", "Bouts", 1)]
    groupes = [{"id": "70", "name": "Saga", "studio": STUDIO_B, "front_image_path": "x?t=1", "back_image_path": "y",
                "director": "R", "synopsis": "S", "urls": [], "tags": []},
               {"id": "71", "name": "Bouts", "studio": STUDIO_B, "front_image_path": "x?t=1", "back_image_path": "y",
                "director": "R", "synopsis": "S", "urls": [], "tags": []}]
    stash = preparer(isole, sc, groupes, reglages={"ecritures": True})
    a_completer = {g["id"]: g.get("sorte") for g in bobine.lire_calcul()["a_completer"]}
    assert a_completer == {"70": "film", "71": "scenes"}
    bobine.tache_fiches(stash, {"ecritures": True})
    assert stash.groupes["70"]["tags"] == [{"id": stash.tags["Bobine : Film"]}]
    assert stash.groupes["71"]["tags"] == [{"id": stash.tags["Bobine : Scènes"]}]
    stash.groupes["71"]["tags"] = []                        # Julien retire le tag
    bobine.tache_calculer(stash, bobine.Cache())
    assert bobine.lire_calcul()["a_completer"] == []        # jamais reproposé


def test_basculer_film_et_scenes(isole):
    stash = preparer(isole, [scene(1, "Voyage Part 1")], [{"id": "70", "name": "Voyage", "tags": [{"id": "5"}]}],
                     reglages={"ecritures": True})
    with pytest.raises(bobine.Refus, match="Autoriser"):
        bobine.tache_basculer_sorte(stash, {}, {"groupe_id": "70"})
    r = bobine.tache_basculer_sorte(stash, {"ecritures": True}, {"groupe_id": "70"})
    assert r["sorte"] == "film" and stash.groupes["70"]["tags"] == [{"id": "5"}, {"id": stash.tags["Bobine : Film"]}]
    r = bobine.tache_basculer_sorte(stash, {"ecritures": True}, {"groupe_id": "70"})
    assert r["sorte"] == "scenes" and stash.groupes["70"]["tags"] == [{"id": "5"},
                                                                      {"id": stash.tags["Bobine : Scènes"]}]
    assert bobine.principal({"args": {"mode": "basculer_sorte", "groupe_id": "999"}}).get("error")


def faux_tmdb(url, entetes):
    assert "cle-tmdb-inventee" not in url and entetes["Authorization"] == "Bearer eyJinvente"
    if "/collection/900" in url:
        resume = "Une saga inventée." if "fr-FR" in url else "An invented saga."
        return json.dumps({"id": 900, "name": "Saga Inventée", "overview": resume, "poster_path": "/affiche.jpg"})
    if "/search/movie" in url:
        return json.dumps({"results": [{"id": 31, "title": "Ailleurs 2", "release_date": "2011-03-01"}]})
    if "/movie/31" in url:
        return json.dumps({"id": 31, "belongs_to_collection": {"id": 900, "name": "Saga Inventée"}})
    raise OSError("inconnu")


def test_tmdb_cle_v3_jamais_dans_un_message():
    def panne(url, entetes):
        raise OSError(f"refusé : {url}")
    with pytest.raises(bobine.Injoignable) as e:
        bobine.tmdb_get("/collection/1", {}, "cle-tmdb-inventee", panne)
    assert "cle-tmdb-inventee" not in str(e.value)


def test_fiche_de_collection_tmdb_et_tag(isole, monkeypatch):
    coll = {"id": "80", "name": "Saga Inventée (collection)", "urls": ["https://www.themoviedb.org/collection/900"],
            "front_image_path": "x?default=true", "synopsis": "", "tags": [], "sub_groups": []}
    monkeypatch.setattr(bobine, "page_gevi", sans_gevi)
    monkeypatch.setattr(bobine, "lire_url", faux_tmdb)
    monkeypatch.setattr(bobine, "PAUSE_EXTERNE", 0)
    stash = preparer(isole, [scene(1, "Voyage Part 1")], [coll],
                     reglages={"ecritures": True, "tmdb_cle": "eyJinvente"})
    g = next(x for x in bobine.lire_calcul()["a_completer"] if x.get("collection"))
    assert g["manques"] == ["tag", "avant", "resume"]
    bobine.tache_fiches(stash, {"ecritures": True, "tmdb_cle": "eyJinvente"})
    maj = next(v["i"] for t, v in stash.ecritures if "groupUpdate" in t and v["i"]["id"] == "80")
    assert maj["synopsis"] == "Une saga inventée." and maj["front_image"] == "https://image.tmdb.org/t/p/w780/affiche.jpg"
    assert maj["tag_ids"] == [stash.tags["Bobine : Collection"]]


def test_collection_trouvee_par_titre_reste_a_verifier(monkeypatch):
    monkeypatch.setattr(bobine, "PAUSE_EXTERNE", 0)
    films = [bobine.film_whisparr(film_w(10, "Saga", 2001, chemin=chemin_film("Saga")))]
    sc = [entier(1, "Saga"), entier(2, "Ailleurs 2")]
    sc[1]["date"] = "2011-05-05"
    stats, cache = {}, bobine.Cache("/dev/null")
    cache.valeurs = {}
    films = bobine.collections_par_titre(films, sc, "eyJinvente", cache, stats, faux_tmdb)
    assert stats["tmdb_appels"] == 1 and films[-1]["par_titre"] and films[-1]["collection"]["tmdb"] == "900"
    p = bobine.calculer_collections(films, sc, [])[0][0]
    assert [m["titre"] for m in p["membres"]] == ["Saga", "Ailleurs 2"] and not p["sure"]
    # deuxième calcul : le cache répond, aucun appel
    bobine.collections_par_titre(films[:1], sc, "eyJinvente", cache, stats, faux_tmdb)
    assert stats["tmdb_appels"] == 1


def test_proposition_porte_sa_sorte_et_le_choix_de_la_page(isole):
    stash = preparer(isole, [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")], reglages={"ecritures": True})
    p = bobine.tache_lire(stash)["propositions"][0]
    assert p["sorte"] == "scenes"
    r = bobine.tache_creer(stash, {"ecritures": True}, {"cle": p["cle"], "sorte": "film"})
    assert {"id": stash.tags["Bobine : Film"]} in stash.groupes[r["groupe_id"]]["tags"]


def test_sorte_non_notee_si_stash_tombe(isole):
    stash = preparer(isole, [scene(1, "Voyage Part 1")], [{"id": "70", "name": "Voyage", "tags": []}],
                     reglages={"ecritures": True})
    stash.ecritures_autorisees = True
    marques, memo = bobine.Marques(stash, {}), {}
    ecrire = stash.ecrire

    def panne(texte, variables=None):
        if "groupUpdate" in texte:
            raise bobine.Injoignable("délai dépassé")
        return ecrire(texte, variables)
    stash.ecrire = panne
    with pytest.raises(bobine.Injoignable):
        bobine.poser_sorte(stash, marques, "70", "film", memo)
    assert memo == {}                                       # I6 : rien de noté, reproposé au calcul suivant


def test_tag_collection_retire_jamais_remis(isole, monkeypatch):
    coll = {"id": "80", "name": "Saga Inventée (collection)", "urls": ["https://www.themoviedb.org/collection/900"],
            "front_image_path": "x?t=1", "synopsis": "S", "tags": [], "sub_groups": []}
    monkeypatch.setattr(bobine, "page_gevi", sans_gevi)
    stash = preparer(isole, [scene(1, "Voyage Part 1")], [coll], reglages={"ecritures": True})
    assert any(g.get("collection") for g in bobine.lire_calcul()["a_completer"])
    bobine.tache_fiches(stash, {"ecritures": True})
    assert stash.groupes["80"]["tags"] == [{"id": stash.tags["Bobine : Collection"]}]
    stash.groupes["80"]["tags"] = []                         # Julien retire le tag
    bobine.tache_calculer(stash, bobine.Cache())
    assert not any(g.get("collection") for g in bobine.lire_calcul()["a_completer"])


def test_choix_de_la_page_applique_sur_un_groupe_deja_tague(isole):
    sc = [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")]
    stash = preparer(isole, sc, reglages={"ecritures": True})
    r = bobine.tache_creer(stash, {"ecritures": True}, {"cle": "1|voyage"})
    g = stash.groupes[r["groupe_id"]]
    assert {"id": stash.tags["Bobine : Scènes"]} in g["tags"]
    stash.scenes["3"] = scene(3, "Voyage Part 3")
    bobine.tache_calculer(stash, bobine.Cache())
    p = bobine.tache_lire(stash)["propositions"][0]
    bobine.tache_creer(stash, {"ecritures": True}, {"cle": p["cle"], "sorte": "film"})
    assert {"id": stash.tags["Bobine : Film"]} in g["tags"] and {"id": stash.tags["Bobine : Scènes"]} not in g["tags"]
