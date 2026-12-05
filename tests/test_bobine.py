"""Bobine 0.1.0 (calcul à blanc) : règles de titre, propositions, mesure, aucune mutation. Sans réseau.

Titres, studios et identifiants inventés (dépôt public)."""

import importlib.util
import json
import pathlib

import pytest

from app import fiche

CHEMIN = pathlib.Path(__file__).parent.parent / "plugin" / "Bobine" / "bobine.py"
spec = importlib.util.spec_from_file_location("bobine", CHEMIN)
bobine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bobine)

STUDIO_A = {"id": "1", "name": "Studio Alpha"}
STUDIO_B = {"id": "2", "name": "Studio Beta"}


def scene(id_, titre, studio=STUDIO_A, chemin=None, duree=1200, urls=(), groupes=(), date="2020-01-01", stash_ids=()):
    return {
        "id": str(id_), "title": titre, "date": date, "studio": studio, "urls": list(urls),
        "files": [{"path": chemin or f"/data/scenes/{id_}.mp4", "duration": duree}],
        "groups": [{"group": g, "scene_index": None} for g in groupes],
        "stash_ids": list(stash_ids),
    }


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


def test_normaliser_annee_accents():
    assert bobine.normaliser("Le Grand Départ (2015)") == bobine.normaliser("le grand depart")


# --- propositions -------------------------------------------------------------------------------------------

def test_deux_parties_meme_studio():
    p = bobine.calculer([scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")], [], {})
    assert len(p) == 1
    assert p[0]["mode"] == "nouveau" and p[0]["indices"] == ["part"] and p[0]["sure"]
    assert [(s["id"], s["position"]) for s in p[0]["scenes"]] == [("1", 1), ("2", 2)]


def test_deux_studios_aucune_proposition():
    assert bobine.calculer([scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2", STUDIO_B)], [], {}) == []


def test_une_partie_et_le_film_entier():
    sc = [scene(1, "Voyage Part 2"), scene(9, "Voyage (2015)", STUDIO_B, chemin="/data/movies/Voyage (2015).mp4")]
    p = bobine.calculer(sc, [], {})
    assert len(p) == 1
    assert p[0]["scenes"][0]["id"] == "9" and p[0]["scenes"][0]["position"] == 0
    assert "film_entier" in p[0]["indices"]
    assert p[0]["titre"] == "Voyage (2015)"


def test_une_partie_seule_pas_de_proposition():
    assert bobine.calculer([scene(1, "Voyage Part 1")], [], {}) == []


def test_indice_iafd():
    sc = [scene(1, "Scène à la plage", urls=["https://www.iafd.com/title.rme/id=x"]),
          scene(2, "Voyage Part 1")]
    p = bobine.calculer(sc, [], {"1": "Voyage"})
    assert len(p) == 1 and set(p[0]["indices"]) == {"part", "iafd"}
    assert [s["id"] for s in p[0]["scenes"]] == ["2", "1"]
    assert p[0]["scenes"][1]["position"] == 2


def test_iafd_titre_identique_ignore():
    sc = [scene(1, "Voyage"), scene(2, "Voyage Part 1")]
    assert bobine.calculer(sc, [], {"1": "Voyage"}) == []


def test_groupe_existant_completer():
    g = {"id": "50", "name": "Voyage", "studio": {"id": "1"}}
    sc = [scene(1, "Voyage Part 1", groupes=[g]), scene(2, "Voyage Part 2")]
    p = bobine.calculer(sc, [g], {})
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


def test_doublon_possible():
    sc = [scene(1, "Voyage Part 1", duree=1200), scene(2, "Voyage Part 1", duree=1210), scene(3, "Voyage Part 2")]
    p = bobine.calculer(sc, [], {})
    doublons = [s["id"] for s in p[0]["scenes"] if s["doublon"]]
    assert doublons == ["2"] and not p[0]["sure"]


def test_serie_pas_sure():
    p = bobine.calculer([scene(1, "Voyage Episode 1"), scene(2, "Voyage Episode 2")], [], {})
    assert len(p) == 1 and not p[0]["sure"]


def test_scene_sans_studio_ignoree():
    assert bobine.calculer([scene(1, "Voyage Part 1", None), scene(2, "Voyage Part 2", None)], [], {}) == []


# --- tâche complète avec un faux Stash ----------------------------------------------------------------------

class FauxStash(bobine.Connexion):
    """Faux Stash : répond d'après la forme des vraies réponses GraphQL de Stash 0.32."""

    def __init__(self, scenes, groupes=(), boites=(), iafd=None, gevi_en_panne=False):
        self.scenes, self.groupes, self.boites = scenes, list(groupes), list(boites)
        self.iafd = iafd or {}
        self.gevi_en_panne = gevi_en_panne
        self.textes = []

    def requete(self, texte, variables=None):
        self.textes.append(texte)
        assert not texte.lstrip().lower().startswith("mutation")
        v = variables or {}
        if "version" in texte and "findScenes" not in texte:
            return {"version": {"version": "v0.32.0"}}
        if "findScenes" in texte:
            debut = (v["p"] - 1) * v["n"]
            return {"findScenes": {"count": len(self.scenes), "scenes": self.scenes[debut:debut + v["n"]]}}
        if "findGroups" in texte:
            return {"findGroups": {"groups": self.groupes}}
        if "scrapeGroupURL" in texte:
            return {"scrapeGroupURL": {"name": self.iafd.get(v["u"], "")}}
        if "scrapeSceneURL" in texte:
            if self.gevi_en_panne:
                raise bobine.Injoignable("délai dépassé")
            return {"scrapeSceneURL": {"title": "x", "groups": []}}
        if "stashBoxes" in texte:
            return {"configuration": {"general": {"stashBoxes": self.boites}}}
        raise AssertionError(texte)


@pytest.fixture
def isole(tmp_path, monkeypatch):
    monkeypatch.setattr(bobine, "FICHIER_PROPOSITIONS", str(tmp_path / "propositions.json"))
    monkeypatch.setattr(bobine, "PAUSE_EXTERNE", 0)
    monkeypatch.setattr(bobine.time, "sleep", lambda s: None)
    return tmp_path


def test_tache_complete_resume(isole, capsys):
    sc = [scene(i, f"Film {i // 2} Part {i % 2 + 1}") for i in range(2, 70)]
    sc.append(scene(100, "Scène seule", urls=["https://www.iafd.com/title.rme/id=y"]))
    sc.append(scene(101, "Film 1 Part 3"))
    stash = FauxStash(sc, iafd={"https://www.iafd.com/title.rme/id=y": "Film 1"})
    resume = bobine.tache_calculer(stash, bobine.Cache(str(isole / "cache.json")))
    assert resume["propositions"] == 34 and not resume["sous_le_seuil"]
    assert resume["par_indice"]["iafd"] == 1 and resume["par_indice"]["iafd_appels"] == 1
    donnees = json.loads((isole / "propositions.json").read_text())
    assert len(donnees["propositions"]) == 34
    err = capsys.readouterr().err
    assert "34 films proposés" in err and err.count("exemple —") == 30


def test_cache_iafd_reutilise(isole):
    sc = [scene(100, "Seule", urls=["https://www.iafd.com/title.rme/id=y"])]
    cache = bobine.Cache(str(isole / "cache.json"))
    bobine.tache_calculer(FauxStash(sc, iafd={"https://www.iafd.com/title.rme/id=y": "Film"}), cache)
    stash = FauxStash(sc)
    bobine.tache_calculer(stash, bobine.Cache(str(isole / "cache.json")))
    assert not any("scrapeGroupURL" in t for t in stash.textes)


def test_sous_le_seuil(isole, capsys):
    resume = bobine.tache_calculer(FauxStash([scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")]),
                                   bobine.Cache(str(isole / "cache.json")))
    assert resume["sous_le_seuil"]
    assert "critère d'abandon" in capsys.readouterr().err


def test_source_en_panne_calcul_termine(isole):
    sc = [scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2"),
          scene(3, "Autre", urls=["https://www.gayeroticvideoindex.com/episode/1"])]
    resume = bobine.tache_calculer(FauxStash(sc, gevi_en_panne=True), bobine.Cache(str(isole / "cache.json")))
    assert resume["propositions"] == 1
    assert any("GEVI" in s for s in resume["sources_injoignables"])


def test_sonde_stash_box_sans_champ_film(isole, monkeypatch):
    def faux_graphql(url, entetes, texte, variables=None, delai=20):
        assert entetes["ApiKey"] == "cle-inventee"
        return {"__type": {"fields": [{"name": "title", "type": {"name": "String"}}]}}
    monkeypatch.setattr(bobine, "graphql", faux_graphql)
    boite = {"endpoint": "https://box.test/graphql", "api_key": "cle-inventee", "name": "Box"}
    sc = [scene(1, "X", stash_ids=[{"endpoint": "https://box.test/graphql", "stash_id": "abc"}])]
    r = bobine.sonder_stash_box(boite, sc, bobine.Cache(str(isole / "cache.json")))
    assert r["etat"] == "aucun champ de film" and r["scenes_liees"] == 1


def test_sonde_stash_box_avec_champ_film(isole, monkeypatch):
    def faux_graphql(url, entetes, texte, variables=None, delai=20):
        if "__type(name: \"Scene\")" in texte:
            return {"__type": {"fields": [{"name": "movies", "type": {"kind": "LIST", "ofType": {"name": "Movie"}}}]}}
        if "__type" in texte:
            return {"__type": {"fields": [{"name": "title"}]}}
        assert "movies { title }" in texte
        return {"findScene": {"movies": [{"title": "Voyage"}] if variables["id"] == "a" else []}}
    monkeypatch.setattr(bobine, "graphql", faux_graphql)
    boite = {"endpoint": "https://box.test/graphql", "api_key": "k", "name": "Box"}
    sc = [scene(i, "X", stash_ids=[{"endpoint": "https://box.test/graphql", "stash_id": s}])
          for i, s in ((1, "a"), (2, "b"))]
    r = bobine.sonder_stash_box(boite, sc, bobine.Cache(str(isole / "cache.json")))
    assert (r["echantillon"], r["avec_film"], r["champs_film"]) == (2, 1, ["movies"])


def test_cle_jamais_dans_les_sorties(isole, monkeypatch, capsys):
    monkeypatch.setattr(bobine, "graphql", lambda *a, **k: {"__type": {"fields": []}})
    boite = {"endpoint": "https://box.test/graphql", "api_key": "cle-secrete-inventee", "name": "Box"}
    bobine.tache_calculer(FauxStash([scene(1, "Voyage Part 1"), scene(2, "Voyage Part 2")], boites=[boite]),
                          bobine.Cache(str(isole / "cache.json")))
    assert "cle-secrete-inventee" not in capsys.readouterr().err
    assert "cle-secrete-inventee" not in (isole / "propositions.json").read_text()
    assert "cle-secrete-inventee" not in (isole / "cache.json").read_text()


def test_operation_inconnue():
    assert "error" in bobine.principal({"args": {"mode": "creer"}})


def test_aucune_mutation_dans_le_plugin():
    import re
    # Aucune chaîne de requête qui commence par « mutation » (le garde-fou lui-même compare au mot seul).
    assert not re.search(r"[\"']\s*mutation\s*[\w{(]", CHEMIN.read_text(), re.I)


def test_garde_fou_mutation():
    with pytest.raises(ValueError):
        bobine.Connexion({}).requete("mutation { groupCreate(input: {name: \"x\"}) { id } }")
