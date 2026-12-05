"""Capture 16:9 de Stash → affiche 2:3 : l'image entière au centre, sur un fond flou et assombri tiré d'elle-même
(au lieu de bandes noires), pour les bibliothèques de type Films où Plex affiche toujours un cadre en hauteur."""

from __future__ import annotations

import io

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageStat

LARGEUR, HAUTEUR = 1000, 1500
VERSION = 4                       # dessin de l'affiche (1 = bandes noires, 2 = fond flou, 3 = + logos, 4 = + logos SVG)
MARQUE = b"stash-plex affiche v"  # commentaire JPEG : reconnaître nos propres affiches dans Plex
FLOU = 40           # rayon du flou gaussien du fond
ASSOMBRI = 0.55     # luminosité du fond (1 = inchangée) : l'image du milieu ressort


def _couvrir(source: Image.Image, largeur: int, hauteur: int) -> Image.Image:
    """Agrandit pour remplir tout le cadre, puis recadre au centre."""
    echelle = max(largeur / source.width, hauteur / source.height)
    taille = (max(1, round(source.width * echelle)), max(1, round(source.height * echelle)))
    grande = source.resize(taille, Image.LANCZOS)
    x, y = (taille[0] - largeur) // 2, (taille[1] - hauteur) // 2
    return grande.crop((x, y, x + largeur, y + hauteur))


LOGO_LARGEUR = 520    # place maximale d'un logo dans sa bande
LOGO_REMPLISSAGE = 0.32


def _svg_en_png(octets: bytes) -> bytes | None:
    """Beaucoup de logos de studios (StashDB) sont en SVG, que Pillow ne lit pas : rendu par resvg (sans dépendance
    système). Vu sur une vraie installation le 05/12/2026."""
    try:
        import resvg_py
        rendu = resvg_py.svg_to_bytes(svg_string=octets.decode("utf-8", "replace"), width=LOGO_LARGEUR * 2)
        return bytes(rendu)
    except Exception:
        return None


def _ouvrir_logo(octets: bytes | None) -> Image.Image | None:
    if not octets:
        return None
    debut = octets[:300].lstrip().lower()
    if debut.startswith(b"<?xml") or debut.startswith(b"<svg") or b"<svg" in debut:
        octets = _svg_en_png(octets)
        if not octets:
            return None
    try:
        with Image.open(io.BytesIO(octets)) as im:
            logo = im.convert("RGBA")
    except Exception:          # format illisible (SVG…) : pas de logo
        return None
    boite = logo.getbbox()     # retire les marges transparentes
    return logo.crop(boite) if boite else None


def _poser_logo(fond: Image.Image, octets: bytes | None, haut: int, bas: int) -> None:
    """Centre le logo dans la bande [haut, bas]. Un logo sombre reçoit une pastille claire pour rester lisible."""
    logo = _ouvrir_logo(octets)
    if logo is None or bas - haut < 60:
        return
    echelle = min(LOGO_LARGEUR / logo.width, (bas - haut) * LOGO_REMPLISSAGE / logo.height)
    logo = logo.resize((max(1, int(logo.width * echelle)), max(1, int(logo.height * echelle))), Image.LANCZOS)
    x, y = (LARGEUR - logo.width) // 2, haut + (bas - haut - logo.height) // 2
    masque = logo.getchannel("A").point(lambda a: 255 if a > 128 else 0)
    stats = ImageStat.Stat(logo.convert("L"), mask=masque) if masque.getbbox() else None
    if stats and stats.mean[0] < 90:
        marge = max(16, logo.height // 6)
        pastille = Image.new("RGBA", (logo.width + 2 * marge, logo.height + 2 * marge), (0, 0, 0, 0))
        ImageDraw.Draw(pastille).rounded_rectangle((0, 0, pastille.width - 1, pastille.height - 1),
                                                    radius=marge, fill=(255, 255, 255, 215))
        fond.paste(pastille, (x - marge, y - marge), pastille)
    fond.paste(logo, (x, y), logo)


def affiche(image: bytes, logo_haut: bytes | None = None, logo_bas: bytes | None = None) -> bytes:
    """Logo du réseau dans la bande du haut, logo du site dans celle du bas (choix de Julien, 05/12/2026).
    Une image déjà en hauteur (couverture d'un film entier) remplit le cadre : pas de bande, pas de logo."""
    with Image.open(io.BytesIO(image)) as ouverte:
        source = ouverte.convert("RGB")
    # Fond : réduit avant le flou (bien plus rapide sur le J4125), puis agrandi.
    petit = _couvrir(source, LARGEUR // 4, HAUTEUR // 4).filter(ImageFilter.GaussianBlur(FLOU / 4))
    fond = ImageEnhance.Brightness(petit.resize((LARGEUR, HAUTEUR), Image.BILINEAR)).enhance(ASSOMBRI)
    # Image entière au centre, sur toute la largeur.
    echelle = min(LARGEUR / source.width, HAUTEUR / source.height)
    taille = (max(1, int(source.width * echelle)), max(1, int(source.height * echelle)))
    devant = source.resize(taille, Image.LANCZOS)
    y_image = (HAUTEUR - taille[1]) // 2
    fond.paste(devant, ((LARGEUR - taille[0]) // 2, y_image))
    _poser_logo(fond, logo_haut, 0, y_image)
    _poser_logo(fond, logo_bas, y_image + taille[1], HAUTEUR)
    sortie = io.BytesIO()
    fond.save(sortie, "JPEG", quality=88, comment=MARQUE + str(VERSION).encode())
    return sortie.getvalue()


def version_affiche(image: bytes) -> int | None:
    """Version d'une affiche faite par stash-plex, ou None si elle n'est pas de nous (posée à la main, autre agent).

    Les affiches de la 0.1 n'ont pas de marque : on les reconnaît à leur taille exacte (1000 × 1500) et à leurs
    quatre coins noirs (bandes au-dessus et au-dessous de la capture)."""
    try:
        with Image.open(io.BytesIO(image)) as im:
            commentaire = im.info.get("comment") or b""
            if isinstance(commentaire, str):
                commentaire = commentaire.encode()
            if commentaire.startswith(MARQUE):
                try:
                    return int(commentaire[len(MARQUE):].decode() or 0)
                except ValueError:
                    return None
            if im.size != (LARGEUR, HAUTEUR):
                return None
            rgb = im.convert("RGB")
            coins = [rgb.getpixel(p) for p in ((3, 3), (LARGEUR - 4, 3), (3, HAUTEUR - 4), (LARGEUR - 4, HAUTEUR - 4))]
            milieu = rgb.getpixel((LARGEUR // 2, HAUTEUR // 2))
            if all(sum(c) <= 24 for c in coins) and sum(milieu) > 24:
                return 1
    except Exception:
        return None
    return None



# -- pochettes des collections Site et Studio (réseau), choix de Julien du 05/12/2026 ------------------------------

def _texte(fond: Image.Image, nom: str, centre_y: int) -> None:
    """Nom écrit en grand quand le studio n'a pas de logo lisible."""
    try:
        police = ImageFont.load_default(size=110)
    except Exception:
        police = ImageFont.load_default()
    dessin = ImageDraw.Draw(fond)
    boite = dessin.textbbox((0, 0), nom, font=police)
    largeur = boite[2] - boite[0]
    if largeur > LARGEUR - 80:                      # nom trop long : plus petit
        try:
            police = ImageFont.load_default(size=max(40, int(110 * (LARGEUR - 80) / largeur)))
        except Exception:
            pass
        boite = dessin.textbbox((0, 0), nom, font=police)
    x = (LARGEUR - (boite[2] - boite[0])) // 2
    y = centre_y - (boite[3] - boite[1]) // 2
    dessin.text((x + 4, y + 4), nom, font=police, fill=(0, 0, 0))
    dessin.text((x, y), nom, font=police, fill=(255, 255, 255))


def _logo_vedette(fond: Image.Image, octets: bytes | None, nom: str) -> None:
    """Le logo du site ou du réseau, bien visible au centre, sur une bande sombre ; le nom à défaut de logo."""
    bande = Image.new("RGBA", (LARGEUR, 560), (0, 0, 0, 150))
    fond.paste(bande, (0, (HAUTEUR - 560) // 2), bande)
    logo = _ouvrir_logo(octets)
    if logo is None:
        _texte(fond, nom, HAUTEUR // 2)
        return
    echelle = min(840 / logo.width, 420 / logo.height)
    logo = logo.resize((max(1, int(logo.width * echelle)), max(1, int(logo.height * echelle))), Image.LANCZOS)
    x, y = (LARGEUR - logo.width) // 2, (HAUTEUR - logo.height) // 2
    masque = logo.getchannel("A").point(lambda a: 255 if a > 128 else 0)
    stats = ImageStat.Stat(logo.convert("L"), mask=masque) if masque.getbbox() else None
    if stats and stats.mean[0] < 90:
        marge = max(20, logo.height // 6)
        pastille = Image.new("RGBA", (logo.width + 2 * marge, logo.height + 2 * marge), (0, 0, 0, 0))
        ImageDraw.Draw(pastille).rounded_rectangle((0, 0, pastille.width - 1, pastille.height - 1),
                                                    radius=marge, fill=(255, 255, 255, 225))
        fond.paste(pastille, (x - marge, y - marge), pastille)
    fond.paste(logo, (x, y), logo)


def _jpeg(fond: Image.Image) -> bytes:
    sortie = io.BytesIO()
    fond.convert("RGB").save(sortie, "JPEG", quality=88, comment=MARQUE + str(VERSION).encode())
    return sortie.getvalue()


def pochette_site(captures: list[bytes], logo: bytes | None, nom: str) -> bytes:
    """Collection d'un site : une mosaïque de ses scènes (2 × 3) assombrie en fond, son logo bien visible."""
    images = []
    for octets in captures:
        try:
            with Image.open(io.BytesIO(octets)) as im:
                images.append(im.convert("RGB"))
        except Exception:
            continue
    fond = Image.new("RGB", (LARGEUR, HAUTEUR), (20, 20, 24))
    if images:
        cellule = (LARGEUR // 2, HAUTEUR // 3)
        for n in range(6):
            x, y = (n % 2) * cellule[0], (n // 2) * cellule[1]
            fond.paste(_couvrir(images[n % len(images)], *cellule), (x, y))
        fond = ImageEnhance.Brightness(fond).enhance(0.5)
    _logo_vedette(fond, logo, nom)
    return _jpeg(fond)


def pochette_reseau(logos_sites: list[bytes], logo: bytes | None, nom: str) -> bytes:
    """Collection d'un réseau : les logos de ses sites en fond (atténués), le logo du réseau bien visible."""
    fond = Image.new("RGB", (LARGEUR, HAUTEUR), (22, 24, 30))
    petits = [l for l in (_ouvrir_logo(o) for o in logos_sites) if l is not None]
    if petits:
        colonnes, lignes = 3, 6
        cw, ch = LARGEUR // colonnes, HAUTEUR // lignes
        calque = Image.new("RGBA", (LARGEUR, HAUTEUR), (0, 0, 0, 0))
        for n in range(colonnes * lignes):
            l = petits[n % len(petits)]
            e = min(cw * 0.8 / l.width, ch * 0.6 / l.height)
            l = l.resize((max(1, int(l.width * e)), max(1, int(l.height * e))), Image.LANCZOS)
            x = (n % colonnes) * cw + (cw - l.width) // 2
            y = (n // colonnes) * ch + (ch - l.height) // 2
            calque.paste(l, (x, y), l)
        alpha = calque.getchannel("A").point(lambda a: int(a * 0.45))
        calque.putalpha(alpha)
        fond.paste(calque, (0, 0), calque)
    _logo_vedette(fond, logo, nom)
    return _jpeg(fond)
