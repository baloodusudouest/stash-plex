from tests.conftest import JETON, fabriquer


def test_jeton_refuse_ou_vide(faux_stash, faux_plex):
    _, c = fabriquer(faux_stash, faux_plex)
    assert c.post("/stash/scene/1/actualiser").status_code == 403
    assert c.post("/stash/scene/1/actualiser", headers={"X-Stash-Plex-Jeton": "faux"}).status_code == 403
    assert c.get("/status").status_code == 403


def test_jeton_vide_porte_fermee():
    from fastapi.testclient import TestClient

    from app.config import Reglages
    from app.main import creer_app

    vide = TestClient(creer_app(Reglages(stash_url="http://s", jeton=""), fil_de_fond=False))
    assert vide.post("/stash/scene/1/actualiser", headers={"X-Stash-Plex-Jeton": ""}).status_code == 403
    assert vide.post("/stash/scene/1/actualiser", headers={"X-Stash-Plex-Jeton": "x"}).status_code == 403


def test_regroupement_une_seule_actualisation(client, faux_plex):
    app, c = client
    for _ in range(5):
        assert c.post("/stash/scene/1/actualiser", headers={"X-Stash-Plex-Jeton": JETON}).status_code == 202
    assert app.state.travaux.taille == 1
    app.state.travaux.traiter_dus(float("inf"))
    rafraichis = [a for a in faux_plex.appels if a[1].endswith("/refresh")]
    assert rafraichis == [("PUT", "/library/metadata/101/refresh", {})]


def test_index_reconstruit_sur_404(client, faux_plex):
    app, c = client
    plex = app.state.plex
    plex.construire_index()
    assert plex.index == {"1": ("101", "3"), "2": ("102", "3")}   # section musique et guid étranger ignorés
    faux_plex.refresh_404_une_fois.add("101")
    assert plex.actualiser("1") is True
    assert [a[1] for a in faux_plex.appels if a[1].endswith("/refresh")] == [
        "/library/metadata/101/refresh", "/library/metadata/101/refresh"]


def test_scene_absente_de_plex(client, faux_plex):
    app, c = client
    c.post("/stash/scene/2000/actualiser", headers={"X-Stash-Plex-Jeton": JETON})
    app.state.travaux.traiter_dus(float("inf"))
    assert not [a for a in faux_plex.appels if a[1].endswith("/refresh")]
    assert app.state.etat.douteuses


def test_pose_collections_et_affiche(client, faux_plex):
    app, c = client
    app.state.plex.construire_index()          # fait au démarrage dans la vraie appli
    c.get("/library/metadata/stash-1")
    app.state.travaux.traiter_dus(float("inf"))
    put = [a for a in faux_plex.ecritures() if a[0] == "PUT"][0]
    assert put[1] == "/library/sections/3/all"
    assert put[2]["id"] == "101" and put[2]["collection.locked"] == "1"
    noms = [v for k, v in sorted(put[2].items()) if k.startswith("collection[")]
    # Ordre voulu (06/12/2026) : performers, tags favoris, studios, sites (films ensuite).
    assert noms == ["Performer: Personne Sept", "Tag Deux", "Studio: Réseau Test", "Site: Site Test"]
    assert [a[1] for a in faux_plex.ecritures() if a[0] == "POST" and a[1].startswith("/library/metadata/101/")] \
        == ["/library/metadata/101/posters"]
    assert faux_plex.affiches["101"] == [{"ratingKey": "upload://posters/0", "selected": True}]
    # deuxième fiche servie : collections re-posées, affiche ni renvoyée ni re-choisie
    c.get("/library/metadata/stash-1")
    app.state.travaux.traiter_dus(float("inf"))
    assert len([a for a in faux_plex.ecritures() if a[1] == "/library/metadata/101/posters"]) == 1
    assert len([a for a in faux_plex.ecritures() if a[1] == "/library/metadata/101/poster"]) == 1


def test_affiche_non_choisie_reparee_sans_nouvel_envoi(client, faux_plex):
    """Cas vu le 04/12/2026 : Plex a l'affiche du fournisseur et celle envoyée, mais n'en choisit aucune."""
    app, c = client
    app.state.plex.construire_index()
    faux_plex.affiches["101"] = [{"ratingKey": "metadata://posters/abc", "selected": False},
                                 {"ratingKey": "upload://posters/def", "selected": False}]
    app.state.travaux._affiche("1", envoyer=True)
    assert [a["selected"] for a in faux_plex.affiches["101"]] == [False, True]   # celle envoyée par stash-plex d'abord
    assert not [a for a in faux_plex.ecritures() if a[0] == "POST"]


def test_affiche_choisie_a_la_main_respectee(client, faux_plex):
    app, c = client
    app.state.plex.construire_index()
    faux_plex.affiches["101"] = [{"ratingKey": "metadata://posters/abc", "selected": True},
                                 {"ratingKey": "upload://posters/def", "selected": False}]
    app.state.travaux._affiche("1", envoyer=True)
    assert faux_plex.ecritures() == []


def test_verification_programmee_apres_la_pose(client, faux_plex):
    app, c = client
    app.state.plex.construire_index()
    c.get("/library/metadata/stash-1")
    app.state.travaux.traiter_dus(float("inf"))
    assert ("affiche", "1") in app.state.travaux.en_attente


def test_lecture_seule_n_ecrit_rien(faux_stash, faux_plex):
    app, c = fabriquer(faux_stash, faux_plex, lecture_seule=True)
    c.get("/library/metadata/stash-1")
    c.post("/stash/scene/1/actualiser", headers={"X-Stash-Plex-Jeton": JETON})
    app.state.travaux.traiter_dus(float("inf"))
    assert faux_plex.ecritures() == []
    assert any("lecture seule" in e for e in app.state.plex.ecritures)


def test_nouvel_element_reessaye_plus_tard(faux_stash):
    from tests.faux import FauxPlex
    plex_vide = FauxPlex({})
    app, c = fabriquer(faux_stash, plex_vide)
    c.get("/library/metadata/stash-1")
    app.state.travaux.traiter_dus(float("inf"))
    assert plex_vide.ecritures() == []
    assert app.state.travaux.taille == 1      # nouvel essai programmé
    for _ in range(10):                       # tous les essais épuisés : correspondance douteuse notée, plus rien en file
        app.state.travaux.traiter_dus(float("inf"))
    assert app.state.travaux.taille == 0
    assert any("introuvable" in d for d in app.state.etat.douteuses)


def test_status(client):
    _, c = client
    corps = c.get("/status", headers={"X-Stash-Plex-Jeton": JETON}).json()
    assert {"correspondances_douteuses", "derniere_erreur", "file", "ecritures"} <= set(corps)


def test_revoir_toutes_les_affiches(client, faux_plex):
    app, c = client
    app.state.plex.construire_index()
    assert c.post("/stash/affiches/revoir").status_code == 403
    r = c.post("/stash/affiches/revoir", headers={"X-Stash-Plex-Jeton": JETON})
    assert r.status_code == 202 and r.json()["scenes"] == 2
    app.state.travaux.traiter_dus(float("inf"))
    assert all(any(a["selected"] for a in faux_plex.affiches[k]) for k in ("101", "102"))



def test_capture_en_paysage_choisie_par_plex_remplacee(client, faux_plex):
    """Vu le 05/12/2026 : Plex choisissait la capture 960 × 540 (fond proposé) comme affiche, tronquée."""
    import io

    from PIL import Image
    app, c = client
    app.state.plex.construire_index()
    paysage = io.BytesIO()
    Image.new("RGB", (960, 540), (250, 250, 250)).save(paysage, "JPEG")
    faux_plex.fichiers["/f/capture"] = paysage.getvalue()
    faux_plex.affiches["101"] = [{"ratingKey": "metadata://posters/capture", "selected": True, "key": "/f/capture"}]
    app.state.travaux._affiche("1", envoyer=True)
    choisie = [a["ratingKey"] for a in faux_plex.affiches["101"] if a["selected"]]
    assert choisie and choisie[0].startswith("upload://")


def test_plus_d_art_dans_la_fiche(client):
    _, c = client
    m = c.get("/library/metadata/stash-1").json()["MediaContainer"]["Metadata"][0]
    assert "art" not in m and m["thumb"].endswith("/affiche?v=4")



def test_titres_de_tri_des_collections(client, faux_plex):
    """Onglet Collections : performers, tags favoris, studios, sites, films (titre de tri caché, verrouillé)."""
    app, c = client
    app.state.plex.construire_index()
    c.get("/library/metadata/stash-1")
    app.state.travaux.traiter_dus(float("inf"))
    app.state.travaux.traiter_dus(float("inf"))          # titres de tri posés une fois les collections créées
    tris = {a[2]["titleSort.value"]: a[2] for a in faux_plex.ecritures() if "titleSort.value" in a[2]}
    assert set(tris) == {"1 Performer: Personne Sept", "2 Tag Deux", "3 Studio: Réseau Test", "4 Site: Site Test"}
    assert all(v["type"] == "18" and v["titleSort.locked"] == "1" for v in tris.values())
    # Pas reposés ensuite.
    c.get("/library/metadata/stash-1")
    app.state.travaux.traiter_dus(float("inf"))
    app.state.travaux.traiter_dus(float("inf"))
    assert len([a for a in faux_plex.ecritures() if "titleSort.value" in a[2]]) == 4


def test_titres_de_tri_des_collections_existantes(client, faux_plex):
    app, c = client
    app.state.plex.construire_index()
    faux_plex.collections.update({"Film: Un Film": "6001", "Performer: Untel": "6002", "Ma collection à moi": "6003",
                                  "Tag Deux": "6004"})
    faux_plex.titres_tri["6002"] = "1 Performer: Untel"           # déjà bon : pas réécrit
    assert app.state.travaux.trier_existantes() == 2
    tris = sorted(a[2]["titleSort.value"] for a in faux_plex.ecritures() if "titleSort.value" in a[2])
    assert tris == ["2 Tag Deux", "5 Film: Un Film"]               # « Ma collection à moi » : intouchée
