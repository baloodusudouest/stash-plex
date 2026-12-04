"""File des écritures vers Plex : une à la fois, regroupées par scène, avec nouveaux essais."""

from __future__ import annotations

import logging
import threading
import time
from collections import deque

from .affiche import affiche
from .config import Reglages
from .fiche import collections
from .plex import Plex
from .stash import Stash

journal = logging.getLogger("stash-plex.travaux")
ESSAIS_POSE = 6          # 30 s, 1, 2, 4, 8 min : le temps que Plex crée l'élément (bascule d'une grosse bibliothèque)
DELAI_VERIFICATION = 120.0   # après une fiche, Plex finit sa propre actualisation : on revérifie l'affiche choisie


class Etat:
    def __init__(self) -> None:
        self.fiches_servies = 0
        self.erreurs = 0
        self.derniere_erreur = ""
        self.douteuses: deque[str] = deque(maxlen=50)

    def erreur(self, texte: str) -> None:
        self.erreurs += 1
        self.derniere_erreur = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {texte}"[:500]
        journal.warning(texte)

    def douteuse(self, texte: str) -> None:
        self.douteuses.append(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {texte}")
        journal.info("correspondance douteuse : %s", texte)


class Travaux:
    def __init__(self, reglages: Reglages, stash: Stash, plex: Plex | None, etat: Etat):
        self.reglages = reglages
        self.stash = stash
        self.plex = plex
        self.etat = etat
        self.en_attente: dict[tuple[str, str], tuple[float, int]] = {}   # (nature, scène) → (échéance, essai)
        self.affiches_envoyees: dict[str, str] = {}                      # scène → capture déjà envoyée
        self._verrou = threading.Lock()
        self._arret = threading.Event()
        self._fil: threading.Thread | None = None

    # -- demandes -----------------------------------------------------------------------
    def actualiser(self, scene_id: str) -> None:
        """Regroupe : plusieurs demandes pour une même scène = une seule actualisation."""
        with self._verrou:
            self.en_attente[("actualiser", scene_id)] = (time.monotonic() + self.reglages.delai_regroupement, 0)

    def poser(self, scene_id: str, delai: float = 5.0, essai: int = 0) -> None:
        with self._verrou:
            if ("poser", scene_id) not in self.en_attente or essai:
                self.en_attente[("poser", scene_id)] = (time.monotonic() + delai, essai)

    def verifier_affiche(self, scene_id: str, delai: float = DELAI_VERIFICATION) -> None:
        with self._verrou:
            self.en_attente[("affiche", scene_id)] = (time.monotonic() + delai, 0)

    @property
    def taille(self) -> int:
        return len(self.en_attente)

    # -- exécution ------------------------------------------------------------------------
    def traiter_dus(self, maintenant: float | None = None) -> int:
        maintenant = time.monotonic() if maintenant is None else maintenant
        with self._verrou:
            dus = sorted((ech, cle, essai) for cle, (ech, essai) in self.en_attente.items() if ech <= maintenant)
            for _, cle, _ in dus:
                self.en_attente.pop(cle, None)
        for _, (nature, sid), essai in dus:
            try:
                if nature == "actualiser":
                    self._actualiser(sid)
                elif nature == "affiche":
                    self._affiche(sid, envoyer=False)
                else:
                    self._poser(sid, essai)
            except Exception as e:   # une scène en échec ne bloque pas les autres
                self.etat.erreur(f"{nature} scène {sid} : {e}")
        return len(dus)

    def _actualiser(self, sid: str) -> None:
        self.stash.oublier(sid)
        self.affiches_envoyees.pop(sid, None)
        if self.plex and not self.plex.actualiser(sid):
            self.etat.douteuse(f"scène {sid} modifiée dans Stash mais absente de Plex")

    def _poser(self, sid: str, essai: int) -> None:
        if not self.plex:
            return
        if self.plex.element(sid, reconstruire=essai > 0) is None:
            if essai + 1 < ESSAIS_POSE:   # élément pas encore créé par Plex : on réessaie plus tard
                self.poser(sid, delai=30.0 * (2 ** essai), essai=essai + 1)
            else:
                self.etat.douteuse(f"scène {sid} : élément introuvable dans Plex, collections non posées")
            return
        scene = self.stash.scene(sid)
        if not scene:
            return
        perf, tags = self.stash.favoris()
        self.plex.poser_collections(sid, collections(scene, self.reglages, perf, tags))
        self._affiche(sid, envoyer=True, scene=scene)
        self.verifier_affiche(sid)

    def _affiche(self, sid: str, envoyer: bool, scene: dict | None = None) -> None:
        """Garantit qu'une affiche est CHOISIE dans Plex.

        Une affiche déjà choisie (par Plex ou à la main) est respectée. Sinon : celle envoyée par stash-plex
        celle que Plex a téléchargée chez le fournisseur, puis celle envoyée par stash-plex (upload://) ; en dernier recours,
        envoi de la capture recadrée (une seule fois par scène, pour ne pas empiler les affiches)."""
        affiches = self.plex.affiches(sid)
        if affiches is None:
            return
        if any(str(a.get("selected")) in ("1", "True", "true") for a in affiches):
            return
        adresses = [str(a.get("ratingKey") or "") for a in affiches]
        # D'abord l'affiche que Plex a téléchargée chez le fournisseur (même dessin, aucun envoi), puis l'envoyée.
        choix = next((u for u in adresses if u.startswith("metadata://")), None) \
            or next((u for u in adresses if u.startswith("upload://")), None)
        if choix is None and envoyer:
            scene = scene or self.stash.scene(sid)
            capture = ((scene or {}).get("paths") or {}).get("screenshot")
            if capture and self.affiches_envoyees.get(sid) != capture:
                image, _ = self.stash.image(capture)
                self.plex.envoyer_affiche(sid, affiche(image))
                self.affiches_envoyees[sid] = capture
                affiches = self.plex.affiches(sid) or []
                choix = next((str(a.get("ratingKey")) for a in affiches
                              if str(a.get("ratingKey") or "").startswith("upload://")), None)
        if choix:
            self.plex.choisir_affiche(sid, choix)

    # -- fil de fond ----------------------------------------------------------------------
    def demarrer(self) -> None:
        if self._fil:
            return
        self._fil = threading.Thread(target=self._boucle, name="travaux", daemon=True)
        self._fil.start()

    def arreter(self) -> None:
        self._arret.set()

    def _boucle(self) -> None:
        derniere_nuit = time.time()
        while not self._arret.wait(0.5):
            self.traiter_dus()
            if time.time() - self.stash.noms_construits_a > 1800:   # noms de Stash : toutes les 30 min
                try:
                    self.stash.construire_noms()
                except Exception as e:
                    self.stash.noms_construits_a = time.time()       # pas de nouvel essai en boucle
                    self.etat.erreur(f"index des noms de Stash : {e}")
            if self.plex and time.time() - derniere_nuit > 86400:
                derniere_nuit = time.time()
                try:
                    self.plex.construire_index()
                except Exception as e:
                    self.etat.erreur(f"index Plex : {e}")
