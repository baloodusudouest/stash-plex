"""Capture 16:9 de Stash → affiche 2:3 (image entière centrée sur fond noir)."""

from __future__ import annotations

import io

from PIL import Image

LARGEUR, HAUTEUR = 1000, 1500


def affiche(image: bytes) -> bytes:
    with Image.open(io.BytesIO(image)) as source:
        source = source.convert("RGB")
        echelle = min(LARGEUR / source.width, HAUTEUR / source.height)
        taille = (max(1, int(source.width * echelle)), max(1, int(source.height * echelle)))
        reduite = source.resize(taille, Image.LANCZOS)
    fond = Image.new("RGB", (LARGEUR, HAUTEUR), (0, 0, 0))
    fond.paste(reduite, ((LARGEUR - taille[0]) // 2, (HAUTEUR - taille[1]) // 2))
    sortie = io.BytesIO()
    fond.save(sortie, "JPEG", quality=88)
    return sortie.getvalue()
