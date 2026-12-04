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
