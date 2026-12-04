"""Capture 16:9 de Stash → affiche 2:3 : l'image entière au centre, sur un fond flou et assombri tiré d'elle-même
(au lieu de bandes noires), pour les bibliothèques de type Films où Plex affiche toujours un cadre en hauteur."""

from __future__ import annotations

import io

from PIL import Image, ImageEnhance, ImageFilter

LARGEUR, HAUTEUR = 1000, 1500
FLOU = 40           # rayon du flou gaussien du fond
ASSOMBRI = 0.55     # luminosité du fond (1 = inchangée) : l'image du milieu ressort


def _couvrir(source: Image.Image, largeur: int, hauteur: int) -> Image.Image:
    """Agrandit pour remplir tout le cadre, puis recadre au centre."""
    echelle = max(largeur / source.width, hauteur / source.height)
    taille = (max(1, round(source.width * echelle)), max(1, round(source.height * echelle)))
    grande = source.resize(taille, Image.LANCZOS)
    x, y = (taille[0] - largeur) // 2, (taille[1] - hauteur) // 2
    return grande.crop((x, y, x + largeur, y + hauteur))


def affiche(image: bytes) -> bytes:
    with Image.open(io.BytesIO(image)) as ouverte:
        source = ouverte.convert("RGB")
    # Fond : réduit avant le flou (bien plus rapide sur le J4125), puis agrandi.
    petit = _couvrir(source, LARGEUR // 4, HAUTEUR // 4).filter(ImageFilter.GaussianBlur(FLOU / 4))
    fond = ImageEnhance.Brightness(petit.resize((LARGEUR, HAUTEUR), Image.BILINEAR)).enhance(ASSOMBRI)
    # Image entière au centre, sur toute la largeur.
    echelle = min(LARGEUR / source.width, HAUTEUR / source.height)
    taille = (max(1, int(source.width * echelle)), max(1, int(source.height * echelle)))
    devant = source.resize(taille, Image.LANCZOS)
    fond.paste(devant, ((LARGEUR - taille[0]) // 2, (HAUTEUR - taille[1]) // 2))
    sortie = io.BytesIO()
    fond.save(sortie, "JPEG", quality=88)
    return sortie.getvalue()
