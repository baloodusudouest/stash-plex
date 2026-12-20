"""Collections Plex tirées des groupes de Stash (stash-plex 0.13.0, Bobine 1.4.0) : Collection, Film, Scènes."""

from app.config import Reglages
from app.fiche import collections_rangees, groupes_de_scene
from tests.conftest import JETON, fabriquer
from tests.faux import FauxPlex, FauxStash, scene

R = Reglages()
TAG_FILM, TAG_SCENES, TAG_COLL = [{"name": "Bobine : Film"}], [{"name": "Bobine : Scènes"}], [{"name": "Bobine : Collection"}]
SAGA = {"id": "80", "name": "Saga Inventée (collection)", "urls": ["https://www.themoviedb.org/collection/900"],
        "front_image_path": "http://stash.test/group/80/frontimage", "tags": TAG_COLL}


def groupe(gid, nom, tags, n=3, parents=(), image="http://stash.test/group/x/frontimage?default=true"):
    return {"id": gid, "name": nom, "scene_count": n, "front_image_path": image, "tags": tags,
            "containing_groups": [{"description": d, "group": p} for p, d in parents]}


def lien(g, index):
    return {"scene_index": index, "group": g}


def test_film_scenes_et_collection():
    film = groupe("70", "Saga 2", TAG_FILM, parents=[(SAGA, "2")])
    entier = scene("1", "saga-2.mp4", files=[{"path": "/d/movies/Saga 2.mp4", "basename": "Saga 2.mp4"}],
                   groups=[lien(film, 0)])
    partie = scene("2", "saga-2-p1.mp4", groups=[lien(film, 1)])
    bouts = scene("3", "bouts.mp4", groups=[lien(groupe("71", "Bouts", TAG_SCENES), 2)])
    sans_tag = scene("4", "x.mp4", groups=[lien(groupe("72", "Sans Tag", []), 1)])
    seul = scene("5", "y.mp4", groups=[lien(groupe("73", "Seul", TAG_FILM, n=1), 0)])
    assert [c["nom"] for c in groupes_de_scene(entier, R)] == ["Film: Saga 2", "Collection: Saga Inventée (collection)"]
    assert [c["nom"] for c in groupes_de_scene(partie, R)] == ["Film: Saga 2"]       # Collection : le film entier seul
    assert [c["nom"] for c in groupes_de_scene(bouts, R)] == ["Scènes: Bouts"]
    assert [c["nom"] for c in groupes_de_scene(sans_tag, R)] == ["Scènes: Sans Tag"]  # sans tag Bobine : Scènes
    assert groupes_de_scene(seul, R) == []                                            # une seule scène : rien
    assert groupes_de_scene(scene("6", "z.mp4", groups=[lien(SAGA, None)]), R) == []  # jamais la collection en film
    rangs = [r for _, r in collections_rangees(entier, R, set(), set())]
    assert rangs == sorted(rangs) and rangs[-2:] == [5, 6]     # … sites, collections, films (ordre de Julien)


def test_pose_retire_l_ancien_film_ordonne_et_illustre():
    film = groupe("70", "Saga 2", TAG_SCENES, image="http://stash.test/group/70/frontimage")
    s1 = scene("1", "a.mp4", title="Saga 2 Part 1", groups=[lien(film, 2)])
    s2 = scene("2", "b.mp4", title="Saga 2 Part 2", groups=[lien(film, 1)])
    stash, plex = FauxStash([s1, s2]), FauxPlex({"101": "1", "102": "2"})
    app, c = fabriquer(stash, plex, films=False)
    plex.collections["Film: Saga 2"] = "4999"                  # posée par une ancienne version
    plex.membres["4999"] = ["101"]
    app.state.plex.construire_index()
    for sid in ("1", "2"):
        c.get(f"/library/metadata/stash-{sid}")
    for _ in range(4):
        app.state.travaux.traiter_dus(float("inf"))
    cle = plex.collections["Scènes: Saga 2"]
    assert plex.membres[cle] == ["102", "101"]                 # position dans le groupe (1 puis 2)
    assert plex.membres["4999"] == []                          # ancien « Film: » retiré
    assert any(a[0] == "POST" and a[1] == f"/library/metadata/{cle}/posters" for a in plex.ecritures())


def test_ordre_d_une_collection_par_position_dans_bobine():
    films = [groupe(str(70 + i), f"Saga {i}", TAG_FILM, n=1, parents=[(SAGA, str(p))]) for i, p in ((1, 2), (2, 1))]
    scenes = [scene(str(i), f"s{i}.mp4", files=[{"path": f"/d/movies/s{i}.mp4", "basename": f"s{i}.mp4"}],
                    groups=[lien(films[i - 1], 0)]) for i in (1, 2)]
    stash, plex = FauxStash(scenes), FauxPlex({"101": "1", "102": "2"})
    app, c = fabriquer(stash, plex, films=False)
    app.state.plex.construire_index()
    for sid in ("1", "2"):
        c.get(f"/library/metadata/stash-{sid}")
    for _ in range(4):
        app.state.travaux.traiter_dus(float("inf"))
    assert plex.membres[plex.collections["Collection: Saga Inventée (collection)"]] == ["102", "101"]
    assert not any(t.startswith("Film: ") for t in plex.collections)         # films seuls : pas de « Film: »


def test_groupe_modifie_actualise_ses_scenes_et_sous_groupes():
    film = groupe("70", "Saga 2", TAG_FILM, parents=[(SAGA, "1")])
    stash = FauxStash([scene("1", "a.mp4", groups=[lien(film, 0)]), scene("2", "b.mp4", groups=[lien(film, 1)])])
    app, c = fabriquer(stash, FauxPlex({"101": "1", "102": "2"}))
    assert c.post("/stash/groupe/70/actualiser").status_code == 403
    r = c.post("/stash/groupe/80/actualiser", headers={"X-Stash-Plex-Jeton": JETON})
    assert r.status_code == 202 and r.json()["scenes"] == 2
    # collections reposées directement, sans relecture complète par Plex (I3 d'Ultron)
    assert {cle for cle in app.state.travaux.en_attente} == {("poser", "1"), ("poser", "2")}


def test_collection_faite_a_la_main_jamais_retiree_et_nom_avec_virgule():
    g = groupe("70", "Boys, Girls", TAG_FILM, image="")
    s1 = scene("1", "a.mp4", title="Boys, Girls Part 1", groups=[lien(g, 1)])
    s2 = scene("2", "b.mp4", title="Boys, Girls Part 2", groups=[lien(g, 2)])
    stash, plex = FauxStash([s1, s2]), FauxPlex({"101": "1", "102": "2"})
    app, c = fabriquer(stash, plex, films=False)
    for titre, cle in (("Scènes: Boys, Girls", "4998"), ("Film: Ma sélection à moi", "4997")):
        plex.collections[titre] = cle
        plex.membres[cle] = ["101"]
    app.state.plex.construire_index()
    c.get("/library/metadata/stash-1")
    for _ in range(3):
        app.state.travaux.traiter_dus(float("inf"))
    assert plex.membres["4998"] == []                  # nom d'un groupe de Stash : retiré malgré la virgule
    assert plex.membres["4997"] == ["101"]             # faite à la main sous un autre nom : intouchée
    assert "101" in plex.membres[plex.collections["Film: Boys, Girls"]]


def test_film_en_parties_entre_dans_la_collection_par_sa_premiere_partie():
    film = groupe("70", "Saga 2", TAG_FILM, n=2, parents=[(SAGA, "1")])
    p1 = scene("1", "p1.mp4", title="Saga 2 Part 1", groups=[lien(film, 1)])
    p2 = scene("2", "p2.mp4", title="Saga 2 Part 2", groups=[lien(film, 2)])
    stash = FauxStash([p1, p2])
    app, _ = fabriquer(stash, FauxPlex())
    t = app.state.travaux
    assert [x["nom"] for x in groupes_de_scene(p1, R, t._representant)] == \
        ["Film: Saga 2", "Collection: Saga Inventée (collection)"]
    assert [x["nom"] for x in groupes_de_scene(p2, R, t._representant)] == ["Film: Saga 2"]


def test_groupe_supprime_nettoie_ses_anciennes_scenes():
    g = groupe("70", "Bouts", TAG_SCENES)
    s1, s2 = scene("1", "a.mp4", groups=[lien(g, 1)]), scene("2", "b.mp4", groups=[lien(g, 2)])
    stash, plex = FauxStash([s1, s2]), FauxPlex({"101": "1", "102": "2"})
    app, c = fabriquer(stash, plex, films=False)
    app.state.plex.construire_index()
    for sid in ("1", "2"):
        c.get(f"/library/metadata/stash-{sid}")
    for _ in range(3):
        app.state.travaux.traiter_dus(float("inf"))
    cle = plex.collections["Scènes: Bouts"]
    assert sorted(plex.membres[cle]) == ["101", "102"]
    for s in (s1, s2):                                 # Bobine annule : le groupe disparaît de Stash
        s["groups"] = []
    r = c.post("/stash/groupe/70/actualiser", headers={"X-Stash-Plex-Jeton": JETON})
    assert r.json()["scenes"] == 2
    for _ in range(3):
        app.state.travaux.traiter_dus(float("inf"))
    assert plex.membres[cle] == []
