"""Réglages lus dans les variables d'environnement (aucune valeur réelle dans le code)."""

from __future__ import annotations

import os
from dataclasses import dataclass

IDENTIFIANT = "tv.plex.agents.custom.baloodusudouest.stash"


def _vrai(valeur: str | None) -> bool:
    return (valeur or "").strip().lower() in {"1", "true", "oui", "yes", "on"}


def _nombre(valeur: str | None, defaut: float) -> float:
    """« 3 », « 3.5 » ou « 3,5 » ; vide, négatif ou illisible : la valeur par défaut, jamais un démarrage manqué."""
    try:
        n = float((valeur or "").strip().replace(",", "."))
        return n if n > 0 else defaut
    except ValueError:
        return defaut


@dataclass(frozen=True)
class Reglages:
    stash_url: str = ""            # ex. http://adresse-de-stash:9999
    stash_cle: str = ""            # clé API de Stash (facultative)
    plex_url: str = ""             # ex. http://adresse-de-plex:32400
    plex_jeton: str = ""           # X-Plex-Token (seul endroit où il vit)
    adresse: str = ""              # adresse de stash-plex vue par Plex, ex. http://nas:8108
    jeton: str = ""                # jeton de PlexSync et de /status ; vide = portes fermées
    lecture_seule: bool = False    # True : rien n'est écrit dans Plex
    photos_acteurs: bool = True    # photos des performers demandées aux stash-box (StashDB, ThePornDB)
    prefixe_studio: str = "Studio: "
    prefixe_site: str = "Site: "
    prefixe_performer: str = "Performer: "
    prefixe_tag: str = ""
    prefixe_film: str = "Film: "
    prefixe_collection: str = "Collection: "   # groupe Collection de Bobine (suite de films), 0.13.0
    prefixe_scenes: str = "Scènes: "           # groupe de scènes qui ne forment pas un film, 0.13.0
    tag_film: str = "Bobine : Film"            # tags posés par Bobine sur les groupes de Stash (mêmes noms des deux
    tag_scenes: str = "Bobine : Scènes"        # côtés : réglages « Nom du tag … » du plugin Bobine)
    tag_collection: str = "Bobine : Collection"
    films: bool = False            # regroupement des films (parties, IAFD, pochettes) : en pause, choix du 05/12/2026
    tmdb_cle: str = ""             # clé v3 de TMDB (jaquettes des films regroupés) ; vide : TMDB n'est pas interrogé
    delai_regroupement: float = 10.0   # secondes avant d'actualiser une scène modifiée
    cache_secondes: int = 300
    bobine_heure: str = "03:00"    # calcul de nuit du plugin Bobine (heure du conteneur) ; vide ou « non » : coupé
    donnees: str = ""              # dossier de la mémoire (file, relevé des noms) ; vide : en mémoire seulement
    nuit: str = "01:00-07:00"      # plage d'envoi des gros lots à Plex ; vide ou « non » : tout part tout de suite
    nuit_ecart: float = 3.0        # secondes entre deux scènes, la nuit
    ollama_url: str = ""           # IA du PC (Ollama), relayée pour les plugins de Stash ; vide : pas de traduction
    ollama_secours: str = ""       # la même IA par une autre adresse (câble), si la première ne répond pas
    lot_seuil: int = 50            # au-delà, en 5 minutes, les scènes suivantes attendent la nuit

    @property
    def plex_actif(self) -> bool:
        return bool(self.plex_url and self.plex_jeton)

    @staticmethod
    def depuis_environnement() -> "Reglages":
        e = os.environ.get
        return Reglages(
            stash_url=(e("STASH_PLEX_STASH_URL") or "").rstrip("/"),
            stash_cle=e("STASH_PLEX_STASH_CLE") or "",
            plex_url=(e("STASH_PLEX_PLEX_URL") or "").rstrip("/"),
            plex_jeton=e("STASH_PLEX_PLEX_JETON") or "",
            adresse=(e("STASH_PLEX_ADRESSE") or "").rstrip("/"),
            jeton=e("STASH_PLEX_JETON") or "",
            lecture_seule=_vrai(e("STASH_PLEX_LECTURE_SEULE")),
            photos_acteurs=_vrai(e("STASH_PLEX_PHOTOS_ACTEURS", "1")),
            prefixe_studio=e("STASH_PLEX_PREFIXE_STUDIO", "Studio: "),
            prefixe_site=e("STASH_PLEX_PREFIXE_SITE", "Site: "),
            prefixe_performer=e("STASH_PLEX_PREFIXE_PERFORMER", "Performer: "),
            prefixe_tag=e("STASH_PLEX_PREFIXE_TAG", ""),
            prefixe_film=e("STASH_PLEX_PREFIXE_FILM", "Film: "),
            prefixe_collection=e("STASH_PLEX_PREFIXE_COLLECTION", "Collection: "),
            prefixe_scenes=e("STASH_PLEX_PREFIXE_SCENES", "Scènes: "),
            tag_film=e("STASH_PLEX_TAG_FILM") or "Bobine : Film",
            tag_scenes=e("STASH_PLEX_TAG_SCENES") or "Bobine : Scènes",
            tag_collection=e("STASH_PLEX_TAG_COLLECTION") or "Bobine : Collection",
            films=_vrai(e("STASH_PLEX_FILMS", "0")),
            tmdb_cle=e("STASH_PLEX_TMDB_CLE") or "",
            delai_regroupement=float(e("STASH_PLEX_DELAI", "10") or 10),
            cache_secondes=int(e("STASH_PLEX_CACHE", "300") or 300),
            bobine_heure=e("STASH_PLEX_BOBINE_HEURE", "03:00") or "",
            donnees=e("STASH_PLEX_DONNEES") or "",
            ollama_url=(e("STASH_PLEX_OLLAMA_URL") or "").rstrip("/"),
            ollama_secours=(e("STASH_PLEX_OLLAMA_URL_SECOURS") or "").rstrip("/"),
            nuit=e("STASH_PLEX_NUIT", "01:00-07:00") or "",
            nuit_ecart=_nombre(e("STASH_PLEX_NUIT_ECART"), 3.0),
            lot_seuil=int(_nombre(e("STASH_PLEX_LOT_SEUIL"), 50)),
        )
