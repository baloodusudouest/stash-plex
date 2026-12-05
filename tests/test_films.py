"""Films reconstitués à partir de leurs parties : collection « Film: … » et jaquette."""

import httpx

from app.fiche import titre_de_base
from app.jaquettes import Jaquettes
from tests.conftest import fabriquer
from tests.faux import FauxPlex, FauxStash, scene


def test_titre_de_base():
    assert titre_de_base("Forever Test Part 2") == "Forever Test"
    assert titre_de_base("Forever Test - Pt. 1") == "Forever Test"
    assert titre_de_base("Forever Test: Partie II") == "Forever Test"
    assert titre_de_base("Forever Test (Part 1)") == "Forever Test"
    assert titre_de_base("Grand Voyage Episode 12") == "Grand Voyage"
    assert titre_de_base("Part 1") is None              # pas de titre de film
    assert titre_de_base("Un titre simple") is None


def _stash_avec_parties(film_entier=True):
    scenes = [scene("21", "ft1.mp4", title="Forever Test Part 1"),
              scene("22", "ft2.mp4", title="Forever Test Part 2"),
              scene("23", "seule.mp4", title="Unique Part 1"),
              scene("24", "autre-studio.mp4", title="Forever Test Part 3",
                    studio={"id": "99", "name": "Autre", "parent_studio": None})]
    if film_entier:
        scenes.append(scene("30", "forever-test.mp4", title="Forever Test",
                            files=[{"path": "/donnees/movies/Forever Test/forever-test.mp4", "basename": "forever-test.mp4"}]))
    return FauxStash(scenes)


def _poser(app, c, sid):
    app.state.plex.construire_index()
    c.get(f"/library/metadata/stash-{sid}")
    for _ in range(4):
        app.state.travaux.traiter_dus(float("inf"))


def test_collection_film_et_jaquette_du_film_entier():
    stash, plex = _stash_avec_parties(), FauxPlex({"201": "21", "202": "22"})
    app, c = fabriquer(stash, plex)
    _poser(app, c, "21")
    put = next(a for a in plex.ecritures() if a[1] == "/library/sections/3/all")
    assert "Film: Forever Test" in put[2].values()
    cle = plex.collections["Film: Forever Test"]
    assert any(a[0] == "POST" and a[1] == f"/library/metadata/{cle}/posters" for a in plex.ecritures())
    assert app.state.travaux.jaquettes.trouvees == {"forever test": "movies"}
    # deuxième partie : même collection, aucune nouvelle jaquette
    avant = len([a for a in plex.ecritures() if a[1] == f"/library/metadata/{cle}/posters"])
    _poser(app, c, "22")
    assert len([a for a in plex.ecritures() if a[1] == f"/library/metadata/{cle}/posters"]) == avant


def test_une_seule_partie_pas_de_collection_film():
    stash, plex = _stash_avec_parties(), FauxPlex({"203": "23"})
    app, c = fabriquer(stash, plex)
    _poser(app, c, "23")
    put = next(a for a in plex.ecritures() if a[1] == "/library/sections/3/all")
    assert not any(v.startswith("Film: ") for v in put[2].values())


def test_tmdb_si_pas_de_film_entier_et_titre_exact_seulement():
    appels = []

    def tmdb(requete: httpx.Request) -> httpx.Response:
        appels.append(requete.url.host)
        if requete.url.host == "api.themoviedb.org":
            assert requete.url.params["include_adult"] == "true"
            return httpx.Response(200, json={"results": [
                {"title": "Forever Test 2", "poster_path": "/mauvais.jpg"},     # titre proche : refusé
                {"title": "Forever Test", "poster_path": "/bon.jpg"}]})
        assert str(requete.url) == "https://image.tmdb.org/t/p/w780/bon.jpg"
        from tests.faux import image_test
        return httpx.Response(200, content=image_test())

    stash = _stash_avec_parties(film_entier=False)
    from app.stash import Stash
    s = Stash("http://stash.test", client=httpx.Client(transport=httpx.MockTransport(stash)))
    j = Jaquettes(s, "cle-tmdb", client=httpx.Client(transport=httpx.MockTransport(tmdb)))
    octets, source = j.image("Forever Test")
    assert source == "tmdb" and octets


def test_sans_cle_tmdb_ni_film_entier_rien():
    stash = _stash_avec_parties(film_entier=False)
    from app.stash import Stash
    s = Stash("http://stash.test", client=httpx.Client(transport=httpx.MockTransport(stash)))
    assert Jaquettes(s, "").image("Forever Test") is None


def test_collection_deja_illustree_a_la_main_respectee():
    stash, plex = _stash_avec_parties(), FauxPlex({"201": "21", "202": "22"})
    plex.collections["Film: Forever Test"] = "5000"
    plex.affiches["5000"] = [{"ratingKey": "upload://posters/main", "selected": True}]
    app, c = fabriquer(stash, plex)
    _poser(app, c, "21")
    assert not [a for a in plex.ecritures() if a[1] == "/library/metadata/5000/posters"]


def test_aucune_cle_dans_le_journal(caplog):
    import logging

    import app.main  # noqa: F401  (règle les niveaux des journaux)
    assert logging.getLogger("httpx").getEffectiveLevel() >= logging.WARNING


def test_film_entier_et_parties_dans_la_meme_collection_film_en_tete():
    """Choix de Julien (05/12/2026) : film entier en position 0, puis les parties par numéro."""
    stash = _stash_avec_parties()
    stash.scenes.append(scene("25", "ft10.mp4", title="Forever Test Part 10"))
    plex = FauxPlex({"201": "21", "202": "22", "205": "25", "300": "30"})
    plex.details = {"201": {"title": "Forever Test Part 1", "file": "/x/scenes/ft1.mp4"},
                    "202": {"title": "Forever Test Part 2", "file": "/x/scenes/ft2.mp4"},
                    "205": {"title": "Forever Test Part 10", "file": "/x/scenes/ft10.mp4"},
                    "300": {"title": "Forever Test", "file": "/x/movies/Forever Test/forever-test.mp4"}}
    app, c = fabriquer(stash, plex)
    app.state.plex.construire_index()
    for sid in ("25", "22", "21", "30"):          # arrivées dans le désordre
        c.get(f"/library/metadata/stash-{sid}")
    for _ in range(8):
        app.state.travaux.traiter_dus(float("inf"))
    cle = plex.collections["Film: Forever Test"]
    assert plex.membres[cle] == ["300", "201", "202", "205"]
    assert plex.tri[cle] == "2"                    # tri personnalisé
    assert app.state.travaux.jaquettes.trouvees == {"forever test": "movies"}


def test_film_entier_sans_parties_pas_de_collection():
    stash = FauxStash([scene("30", "seul.mp4", title="Film Seul",
                             files=[{"path": "/d/movies/Film Seul/seul.mp4", "basename": "seul.mp4"}])])
    plex = FauxPlex({"300": "30"})
    app, c = fabriquer(stash, plex)
    app.state.plex.construire_index()
    c.get("/library/metadata/stash-30")
    app.state.travaux.traiter_dus(float("inf"))
    put = next(a for a in plex.ecritures() if a[1] == "/library/sections/3/all")
    assert not any(v.startswith("Film: ") for v in put[2].values())


def test_numero_partie():
    from app.fiche import numero_partie
    assert [numero_partie(t) for t in ("A Part 2", "A Partie IV", "A Pt. 10", "A Chapter IX", "A")] == [2, 4, 10, 9, None]


def test_pochette_du_performer_favori():
    """Choix de Julien (05/12/2026) : la collection d'un performer favori prend sa photo."""
    sc = scene("1", "a.mp4")
    sc["performers"][0]["image_path"] = "http://stash.test/performer/7/image?t=1"          # favori (faux Stash)
    sc["performers"][1]["image_path"] = "http://stash.test/performer/8/image?default=true"  # pas favori
    stash, plex = FauxStash([sc]), FauxPlex({"101": "1"})
    app, c = fabriquer(stash, plex)
    app.state.plex.construire_index()
    c.get("/library/metadata/stash-1")
    for _ in range(4):
        app.state.travaux.traiter_dus(float("inf"))
    cle = plex.collections["Performer: Personne Sept"]
    assert any(a[0] == "POST" and a[1] == f"/library/metadata/{cle}/posters" for a in plex.ecritures())
    assert [a["selected"] for a in plex.affiches[cle]] == [True]
    # une seule fois, même si la scène est relue
    c.get("/library/metadata/stash-1")
    for _ in range(4):
        app.state.travaux.traiter_dus(float("inf"))
    assert len([a for a in plex.ecritures() if a[1] == f"/library/metadata/{cle}/posters"]) == 1


def test_pochette_performer_posee_a_la_main_respectee():
    sc = scene("1", "a.mp4")
    sc["performers"][0]["image_path"] = "http://stash.test/performer/7/image"
    stash, plex = FauxStash([sc]), FauxPlex({"101": "1"})
    plex.collections["Performer: Personne Sept"] = "5000"
    plex.affiches["5000"] = [{"ratingKey": "upload://posters/main", "selected": True}]
    app, c = fabriquer(stash, plex)
    app.state.plex.construire_index()
    c.get("/library/metadata/stash-1")
    for _ in range(4):
        app.state.travaux.traiter_dus(float("inf"))
    assert not [a for a in plex.ecritures() if a[1] == "/library/metadata/5000/posters"]


def test_film_trouve_par_iafd():
    """Vu le 05/12/2026 : l'adresse IAFD d'une scène mène à la fiche de son film quand les titres diffèrent."""
    url_film = "https://www.iafd.com/title.rme/id=film-1"
    url_seule = "https://www.iafd.com/title.rme/id=scene-2"
    stash = FauxStash([scene("41", "s41.mp4", title="Nino et Kris", urls=[url_film]),
                       scene("42", "s42.mp4", title="Scene Web", urls=[url_seule])])
    stash.iafd = {url_film: "Grand Film Test", url_seule: "Scene Web"}
    plex = FauxPlex({"401": "41", "402": "42"})
    app, c = fabriquer(stash, plex)
    _poser(app, c, "41")
    _poser(app, c, "42")
    poses = [v for a in plex.ecritures() if a[1] == "/library/sections/3/all" for v in a[2].values()]
    assert "Film: Grand Film Test" in poses
    assert not any(v == "Film: Scene Web" for v in poses)      # même titre que la scène : pas de film
    # le scraper n'est appelé qu'une fois par adresse
    c.get("/library/metadata/stash-41")
    app.state.travaux.traiter_dus(float("inf"))
    assert sum("scrapeGroupURL" in q for q in stash.requetes) == 2


def test_tpdb_apres_tmdb_titre_exact():
    def tpdb(requete: httpx.Request) -> httpx.Response:
        if requete.url.host == "api.theporndb.net":
            assert requete.headers["Authorization"] == "Bearer cle-tpdb"
            assert requete.url.params["parse"] == "Forever Test"
            return httpx.Response(200, json={"data": [
                {"title": "Forever Test 2", "posters": {"large": "https://cdn.tpdb.test/mauvais.jpg"}},
                {"title": "Forever Test", "posters": {"large": "https://cdn.tpdb.test/bon.jpg"}}]})
        assert str(requete.url) == "https://cdn.tpdb.test/bon.jpg"
        from tests.faux import image_test
        return httpx.Response(200, content=image_test())

    from app.stash import Stash
    s = Stash("http://stash.test", client=httpx.Client(transport=httpx.MockTransport(_stash_avec_parties(False))))
    j = Jaquettes(s, "", client=httpx.Client(transport=httpx.MockTransport(tpdb)), tpdb_cle=lambda: "cle-tpdb")
    octets, source = j.image("Forever Test")
    assert source == "tpdb" and octets


def test_film_entier_rejoint_la_collection_depuis_une_partie():
    stash = _stash_avec_parties()
    plex = FauxPlex({"201": "21", "300": "30"})
    app, c = fabriquer(stash, plex)
    _poser(app, c, "21")
    ajouts = [a for a in plex.ecritures() if a[1] == "/library/sections/3/all" and a[2].get("id") == "300"]
    assert ajouts and "Film: Forever Test" in ajouts[0][2].values()


def test_regroupement_des_films_en_pause_par_defaut():
    """Choix de Julien (05/12/2026) : pas de collections « Film: » tant que STASH_PLEX_FILMS n'est pas à 1."""
    from app.config import Reglages
    assert Reglages().films is False
    stash, plex = _stash_avec_parties(), FauxPlex({"201": "21", "202": "22", "300": "30"})
    app, c = fabriquer(stash, plex, films=False)
    _poser(app, c, "21")
    poses = [v for a in plex.ecritures() if a[1] == "/library/sections/3/all" for v in a[2].values()]
    assert "Site: Site Test" in poses and not any(str(v).startswith("Film: ") for v in poses)
    assert not any("parties" in q or "Compte(" in q for q in stash.requetes)   # aucune recherche de film
