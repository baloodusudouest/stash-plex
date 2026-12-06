"""Calcul de nuit de Bobine : chaque jour à l'heure de STASH_PLEX_BOBINE_HEURE (heure du conteneur, TZ),
stash-plex demande à Stash de lancer la tâche « Bobine : calculer (à blanc) ». Rien n'est écrit dans Stash :
les propositions et les groupes incomplets sont remis à jour, Julien valide ensuite sur la page « Regroupements ».
Choix du 06/12/2026 : déclenché par stash-plex (il connaît déjà l'adresse et la clé de Stash), 3 h par défaut."""

from __future__ import annotations

import logging
import re
import threading
from datetime import datetime, timedelta

from .stash import Stash, StashInjoignable

journal = logging.getLogger("stash-plex")


def lire_heure(texte: str | None) -> tuple[int, int] | None:
    """« 03:00 », « 3h », « 3 » → (3, 0) ; vide, « non », « 0ff » ou illisible → None (calcul de nuit coupé)."""
    t = (texte or "").strip().lower()
    m = re.fullmatch(r"(\d{1,2})(?:\s*[:h]\s*(\d{2})?)?", t)
    if not m:
        return None
    h, mn = int(m.group(1)), int(m.group(2) or 0)
    return (h, mn) if h < 24 and mn < 60 else None


def prochaine(maintenant: datetime, heure: tuple[int, int]) -> datetime:
    """Prochain passage à cette heure, strictement après maintenant."""
    cible = maintenant.replace(hour=heure[0], minute=heure[1], second=0, microsecond=0)
    return cible if cible > maintenant else cible + timedelta(days=1)


class Nuit:
    def __init__(self, stash: Stash, heure: tuple[int, int] | None, horloge=datetime.now):
        self.stash = stash
        self.heure = heure
        self.horloge = horloge
        self.suivante: datetime | None = prochaine(horloge(), heure) if heure else None
        self.derniere: dict | None = None            # {"date", "ok", "travail" ou "erreur"}
        self._arret = threading.Event()
        self._fil: threading.Thread | None = None

    def lancer(self) -> dict:
        """Un passage : demande le calcul à Stash et note le résultat."""
        date = self.horloge().isoformat(timespec="seconds")
        try:
            travail = self.stash.lancer_calcul_bobine()
            self.derniere = {"date": date, "ok": True, "travail": travail}
            journal.info("Bobine : calcul de nuit lancé dans Stash (travail %s)", travail or "?")
        except (StashInjoignable, ValueError) as e:
            self.derniere = {"date": date, "ok": False, "erreur": str(e)[:200]}
            journal.warning("Bobine : calcul de nuit impossible — %s", e)
        return self.derniere

    def tour(self) -> bool:
        """Lance le calcul si l'heure est passée ; rend True s'il a été lancé."""
        if not self.suivante or self.horloge() < self.suivante:
            return False
        self.lancer()
        self.suivante = prochaine(self.horloge(), self.heure)
        return True

    def demarrer(self) -> None:
        if not self.heure or self._fil:
            return
        journal.info("Bobine : calcul de nuit chaque jour à %02d:%02d (prochain : %s)", *self.heure,
                     self.suivante.isoformat(timespec="minutes"))

        def boucle() -> None:
            while not self._arret.wait(30):
                try:
                    self.tour()
                except Exception as e:                  # le fil ne doit jamais mourir
                    journal.warning("Bobine : calcul de nuit — erreur inattendue %s", e)
        self._fil = threading.Thread(target=boucle, name="bobine-nuit", daemon=True)
        self._fil.start()

    def arreter(self) -> None:
        self._arret.set()

    def etat(self) -> dict:
        return {"heure": f"{self.heure[0]:02d}:{self.heure[1]:02d}" if self.heure else None,
                "prochain": self.suivante.isoformat(timespec="minutes") if self.suivante else None,
                "dernier": self.derniere}
