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


def _logo(couleur, taille=(400, 120)):
    im = Image.new("RGBA", taille, (0, 0, 0, 0))
    im.paste(Image.new("RGBA", (taille[0] - 40, taille[1] - 40), couleur), (20, 20))
    sortie = io.BytesIO()
    im.save(sortie, "PNG")
    return sortie.getvalue()


def test_logo_reseau_en_haut_site_en_bas():
    capture = _image((60, 60, 60))
    nu = Image.open(io.BytesIO(affiche(capture)))
    avec = Image.open(io.BytesIO(affiche(capture, _logo((250, 40, 40, 255)), _logo((40, 250, 40, 255)))))
    haut, bas = avec.getpixel((LARGEUR // 2, 230)), avec.getpixel((LARGEUR // 2, HAUTEUR - 230))
    assert haut[0] > 200 and haut[1] < 100           # rouge (réseau) dans la bande du haut
    assert bas[1] > 200 and bas[0] < 100             # vert (site) dans la bande du bas
    assert nu.size == avec.size


def test_logo_sombre_sur_pastille_claire():
    avec = Image.open(io.BytesIO(affiche(_image((60, 60, 60)), _logo((10, 10, 10, 255)), None)))
    # autour du logo noir : la pastille claire
    assert sum(avec.getpixel((LARGEUR // 2 - 270, 234))) > 500


def test_logo_illisible_ou_absent_sans_erreur():
    assert affiche(_image((60, 60, 60)), b"<svg/>", None)
    assert affiche(_image((60, 60, 60)), b"\x00\x01pas une image", None)
    assert affiche(_image((60, 60, 60)), None, None)


def test_logo_svg_dessine():
    """Les logos de studios de StashDB sont souvent en SVG (vu le 05/12/2026)."""
    svg = (b'<?xml version="1.0"?><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 80">'
           b'<rect x="10" y="10" width="280" height="60" fill="#e02020"/></svg>')
    a = Image.open(io.BytesIO(affiche(_image((60, 60, 60)), svg, None)))
    haut = a.getpixel((LARGEUR // 2, 234))
    assert haut[0] > 200 and haut[1] < 80


def test_couverture_en_hauteur_sans_logo():
    couverture = _image((20, 120, 200), (600, 900))
    a = Image.open(io.BytesIO(affiche(couverture, _logo((250, 40, 40, 255)), _logo((40, 250, 40, 255)))))
    assert a.getpixel((LARGEUR // 2, 230))[2] > 150   # toujours la couverture bleue, pas de logo par-dessus


def test_pochettes_site_et_reseau():
    from app.affiche import VERSION, pochette_reseau, pochette_site, version_affiche
    site = Image.open(io.BytesIO(pochette_site([_image((200, 50, 50)), _image((50, 50, 200))],
                                               _logo((250, 250, 250, 255)), "Site")))
    assert site.size == (LARGEUR, HAUTEUR)
    assert sum(site.getpixel((LARGEUR // 2, HAUTEUR // 2))) > 600          # logo clair bien visible au centre
    reseau = pochette_reseau([_logo((250, 40, 40, 255)), _logo((40, 250, 40, 255))], _logo((10, 10, 10, 255)), "Réseau")
    assert Image.open(io.BytesIO(reseau)).size == (LARGEUR, HAUTEUR)
    assert version_affiche(reseau) == VERSION
    assert pochette_site([], None, "Studio Sans Rien")                      # ni capture ni logo : le nom écrit


def test_pochettes_studio_posees_sur_les_collections():
    from tests.conftest import fabriquer
    from tests.faux import FauxPlex, FauxStash, scene
    plex = FauxPlex({"101": "1"})
    app, c = fabriquer(FauxStash([scene("1", "a.mp4")]), plex, films=False)
    app.state.plex.construire_index()
    c.get("/library/metadata/stash-1")
    for _ in range(4):
        app.state.travaux.traiter_dus(float("inf"))
    for titre in ("Site: Site Test", "Studio: Réseau Test"):
        cle = plex.collections[titre]
        assert [a["selected"] for a in plex.affiches[cle]] == [True], titre
