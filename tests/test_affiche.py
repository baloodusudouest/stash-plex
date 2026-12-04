import io

from PIL import Image

from app.affiche import HAUTEUR, LARGEUR, affiche


def _image(couleur, taille=(320, 180)):
    sortie = io.BytesIO()
    Image.new("RGB", taille, couleur).save(sortie, "JPEG")
    return sortie.getvalue()


def test_format_2_3_et_fond_flou_pas_noir():
    resultat = Image.open(io.BytesIO(affiche(_image((200, 120, 40)))))
    assert resultat.size == (LARGEUR, HAUTEUR)
    coin = resultat.getpixel((10, 10))
    centre = resultat.getpixel((LARGEUR // 2, HAUTEUR // 2))
    assert sum(coin) > 60                      # plus de bandes noires
    assert sum(coin) < sum(centre)             # fond assombri : l'image du milieu ressort


def test_image_en_hauteur_acceptee():
    resultat = Image.open(io.BytesIO(affiche(_image((10, 200, 10), (300, 600)))))
    assert resultat.size == (LARGEUR, HAUTEUR)


def _ancienne_v1():
    """Affiche de la 0.1 : 1000 × 1500, capture au milieu, bandes noires, sans marque."""
    fond = Image.new("RGB", (LARGEUR, HAUTEUR), (0, 0, 0))
    fond.paste(Image.new("RGB", (1000, 562), (180, 90, 60)), (0, 469))
    sortie = io.BytesIO()
    fond.save(sortie, "JPEG", quality=88)
    return sortie.getvalue()


def test_versions_reconnues():
    from app.affiche import VERSION, version_affiche
    assert version_affiche(affiche(_image((200, 120, 40)))) == VERSION
    assert version_affiche(_ancienne_v1()) == 1
    assert version_affiche(_image((10, 10, 10), (600, 900))) is None      # affiche posée à la main : pas de nous


def test_ancienne_affiche_des_notres_remplacee_main_respectee():
    from tests.conftest import fabriquer
    from tests.faux import FauxPlex, FauxStash, scene

    plex = FauxPlex({"101": "1", "102": "2"})
    plex.affiches["101"] = [{"ratingKey": "upload://posters/v1", "selected": True, "key": "/f/v1"}]
    plex.affiches["102"] = [{"ratingKey": "upload://posters/main", "selected": True, "key": "/f/main"}]
    plex.fichiers["/f/v1"] = _ancienne_v1()
    plex.fichiers["/f/main"] = _image((10, 10, 10), (600, 900))
    app, c = fabriquer(FauxStash([scene("1", "a.mp4"), scene("2", "b.mp4")]), plex)
    app.state.plex.construire_index()
    app.state.travaux._affiche("1", envoyer=True)
    app.state.travaux._affiche("2", envoyer=True)
    choisies = {k: [a["ratingKey"] for a in v if a["selected"]] for k, v in plex.affiches.items()}
    assert choisies["101"] != ["upload://posters/v1"] and choisies["101"][0].startswith("upload://")
    assert choisies["102"] == ["upload://posters/main"]
    # pas de nouvel envoi en boucle pour la même scène
    app.state.travaux._affiche("1", envoyer=True)
    assert len([a for a in plex.ecritures() if a[1] == "/library/metadata/101/posters"]) == 1
