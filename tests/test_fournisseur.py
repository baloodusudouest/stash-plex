from app.config import IDENTIFIANT
from tests.conftest import JETON, fabriquer


def test_declaration(client):
    _, c = client
    mp = c.get("/").json()["MediaProvider"]
    assert mp["identifier"] == IDENTIFIANT
    assert mp["identifier"].startswith("tv.plex.agents.custom.")
    assert mp["Types"] == [{"type": 1, "Scheme": [{"scheme": IDENTIFIANT}]}]


def test_correspondance_stricte(client):
    _, c = client
    r = c.post("/library/metadata/matches", json={"filename": "/media/x/film-b.mp4"}).json()
    meta = r["MediaContainer"]["Metadata"]
    assert len(meta) == 1 and meta[0]["ratingKey"] == "stash-2"   # pas « film-b.mp4.bak »
    assert meta[0]["guid"] == f"{IDENTIFIANT}://movie/stash-2"


def test_correspondance_chemin_windows(client):
    _, c = client
    r = c.post("/library/metadata/matches", json={"filename": "D:\\x\\film-a.mp4"}).json()
    assert r["MediaContainer"]["Metadata"][0]["ratingKey"] == "stash-1"


def test_ambiguite_et_absence_sans_correspondance(client):
    app, c = client
    for nom in ("double.mp4", "inconnu.mp4"):
        r = c.post("/library/metadata/matches", json={"filename": nom}).json()
        assert r["MediaContainer"]["Metadata"] == []
    assert len(app.state.etat.douteuses) == 2


def test_stash_en_panne_donne_503_jamais_vide(faux_stash, faux_plex):
    _, c = fabriquer(faux_stash, faux_plex)
    faux_stash.en_panne = True
    assert c.post("/library/metadata/matches", json={"filename": "film-a.mp4"}).status_code == 503
    assert c.get("/library/metadata/stash-1").status_code == 503


def test_fiche(client):
    app, c = client
    m = c.get("/library/metadata/stash-1").json()["MediaContainer"]["Metadata"][0]
    assert m["title"] == "Titre 1" and m["year"] == 2024 and m["rating"] == 8.0
    assert m["studio"] == "Site Test"
    assert [g["tag"] for g in m["Genre"]] == ["Tag Un", "Tag Deux"]
    roles = {r["tag"]: r.get("thumb") for r in m["Role"]}
    assert roles == {"Personne Sept": "https://cdn.test/a-7.jpg",   # StashDB d'abord, photo en hauteur
                     "Personne Huit": "https://cdn.test/b-8.jpg",   # sinon l'autre stash-box
                     "Personne Neuf": None}                         # aucun lien : pas de photo
    assert m["thumb"] == "http://agent.test/stash/scene/1/affiche?v=4"
    assert app.state.travaux.taille == 1                       # pose des collections programmée


def test_fiche_cle_etrangere_ou_absente(client):
    _, c = client
    assert c.get("/library/metadata/plex-12").status_code == 404
    assert c.get("/library/metadata/stash-404").status_code == 404


def test_exclusion_d_elements(client):
    _, c = client
    r = c.post("/library/metadata/matches", json={"filename": "film-a.mp4", "excludeElements": "Genre,Role"})
    m = r.json()["MediaContainer"]["Metadata"][0]
    assert "Genre" not in m and "Role" not in m


def test_images_identifiant_numerique(client):
    _, c = client
    assert c.get("/stash/scene/abc/affiche").status_code == 422
    r = c.get("/stash/scene/1/affiche")
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"


def test_aucune_mutation_vers_stash(client, faux_stash):
    _, c = client
    c.post("/library/metadata/matches", json={"filename": "film-a.mp4"})
    c.get("/library/metadata/stash-1")
    c.post("/stash/scene/1/actualiser", headers={"X-Stash-Plex-Jeton": JETON})
    client[0].state.travaux.traiter_dus(float("inf"))
    assert faux_stash.requetes
    assert not any("mutation" in q.lower() for q in faux_stash.requetes)


def test_garde_fou_mutation():
    import pytest
    from app.stash import Stash
    with pytest.raises(ValueError):
        Stash("http://stash.test").requete("mutation { sceneUpdate { id } }")


def test_sante_sans_nom(client):
    _, c = client
    corps = c.get("/health").json()
    assert corps["ok"] is True and set(corps) == {"ok", "version", "scenes_indexees", "noms_stash", "file", "file_nuit", "memoire_durable",
                                                 "a_relire", "noms_de_stash", "traductions_en_attente", "ia_joignable",
                                                 "fiches_servies", "erreurs"}


def test_images_fermees_sans_adresse(faux_stash, faux_plex):
    from tests.conftest import fabriquer as f
    import dataclasses
    app, c = f(faux_stash, faux_plex)
    # même appli sans STASH_PLEX_ADRESSE
    from app.main import creer_app
    from fastapi.testclient import TestClient
    r = app.state.travaux.reglages
    sans = TestClient(creer_app(dataclasses.replace(r, adresse=""), app.state.travaux.stash, app.state.plex,
                                fil_de_fond=False))
    assert sans.get("/stash/scene/1/affiche").status_code == 404
    m = sans.get("/library/metadata/stash-1").json()["MediaContainer"]["Metadata"][0]
    assert "thumb" not in m


def test_index_des_noms(faux_stash, faux_plex):
    app, c = fabriquer(faux_stash, faux_plex)
    stash = app.state.travaux.stash
    assert stash.construire_noms() == 4                     # film-a, film-b, film-b.mp4.bak, double
    avant = len(faux_stash.requetes)
    r = c.post("/library/metadata/matches", json={"filename": "/x/film-a.mp4"}).json()
    assert r["MediaContainer"]["Metadata"][0]["ratingKey"] == "stash-1"
    assert not any("MATCHES_REGEX" in q or "ScenesParChemin" in q for q in faux_stash.requetes[avant:])


def test_nom_absent_de_l_index_puis_regex(faux_stash, faux_plex):
    from tests.faux import scene
    app, c = fabriquer(faux_stash, faux_plex)
    stash = app.state.travaux.stash
    stash.construire_noms()
    faux_stash.scenes.append(scene("9", "nouveau (1).mp4"))  # ajouté après l'index, avec caractères spéciaux
    r = c.post("/library/metadata/matches", json={"filename": "nouveau (1).mp4"}).json()
    assert r["MediaContainer"]["Metadata"][0]["ratingKey"] == "stash-9"
    assert stash.noms["nouveau (1).mp4"] == ["9"]


def test_echappement_compatible_go():
    from app.stash import echapper
    assert echapper("a b (1).mp4") == "a b \\(1\\)\\.mp4"     # l'espace n'est pas échappé



def test_photos_une_requete_par_boite_et_cache(faux_stash, faux_plex):
    from tests.faux import FausseStashBox
    boite = FausseStashBox()
    app, c = fabriquer(faux_stash, faux_plex, boite=boite)
    c.get("/library/metadata/stash-1")
    hotes = sorted(h for h, _, _ in boite.requetes)
    assert hotes == ["boite-b.test", "stashdb.org"]                  # une requête par stash-box, pas une par performer
    assert dict((h, k) for h, k, _ in boite.requetes) == {"stashdb.org": "cle-a", "boite-b.test": "cle-b"}
    c.get("/library/metadata/stash-2")
    assert len(boite.requetes) == 2                                  # mêmes performers : tout vient du cache


def test_stash_box_en_panne_fiche_sans_photo(faux_stash, faux_plex):
    from tests.faux import FausseStashBox
    boite = FausseStashBox()
    boite.en_panne = True
    app, c = fabriquer(faux_stash, faux_plex, boite=boite)
    r = c.get("/library/metadata/stash-1")
    assert r.status_code == 200
    assert all("thumb" not in x for x in r.json()["MediaContainer"]["Metadata"][0]["Role"])
    boite.en_panne = False                                           # échec non mis en cache : nouvel essai
    r = c.get("/library/metadata/stash-1")
    assert any("thumb" in x for x in r.json()["MediaContainer"]["Metadata"][0]["Role"])


def test_cles_jamais_dans_status(faux_stash, faux_plex):
    app, c = fabriquer(faux_stash, faux_plex)
    c.get("/library/metadata/stash-1")
    texte = c.get("/status", headers={"X-Stash-Plex-Jeton": JETON}).text
    assert "cle-a" not in texte and "cle-b" not in texte and '"trouvees":2' in texte.replace(" ", "")


def test_photos_desactivees(faux_stash, faux_plex):
    app, c = fabriquer(faux_stash, faux_plex, photos_acteurs=False)
    app.state  # noqa
    from app.photos import Photos
    assert Photos(None, actif=False).pour_scene({"performers": [{"id": "1", "stash_ids": [{"endpoint": "x"}]}]}) == {}


def test_identifiant_stash_box_refuse_s_il_est_bizarre():
    from app.photos import MOTIF_ID
    assert MOTIF_ID.match("8f1c2a3b-0000-4000-8000-000000000000")
    assert not MOTIF_ID.match('x") { id } mutation { y')
