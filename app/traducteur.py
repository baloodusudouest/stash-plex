"""Relais vers l'IA du PC (Ollama) pour les plugins de Stash : le pare-feu du PC n'accepte que la machine de stash-plex.

Les demandes sont gardées sur disque et traitées une par une, en fond : PC éteint, elles attendent. Le plugin dépose ses
textes, puis vient chercher les résultats ; rien ne passe par la file de tâches de Stash. Aucun texte dans le journal."""

from __future__ import annotations

import json
import logging
import re
import sqlite3
import threading
import time

import httpx

from .memoire import Memoire

journal = logging.getLogger("stash-plex.traducteur")
SCHEMA = """
CREATE TABLE IF NOT EXISTS traductions (
  cle TEXT PRIMARY KEY, modele TEXT NOT NULL, consigne TEXT NOT NULL, texte TEXT NOT NULL, json INTEGER NOT NULL,
  etat TEXT NOT NULL DEFAULT 'attente', resultat TEXT NOT NULL DEFAULT '', secondes REAL NOT NULL DEFAULT 0,
  essais INTEGER NOT NULL DEFAULT 0, rang REAL NOT NULL);
CREATE INDEX IF NOT EXISTS traductions_file ON traductions (etat, modele, rang);
"""
MOTIF_CLE = re.compile(r"^[0-9a-f]{16,64}$")
MOTIF_MODELE = re.compile(r"^[\w.:/-]{1,80}$")
MAX_DEMANDES, MAX_TEXTE, MAX_ATTENTE = 200, 12000, 20000
FENETRE_COURTE = 6000     # caractères de la consigne et du texte
ESSAIS = 3
ATTENTE_PC = 60.0          # secondes avant de rappeler un PC éteint
GARDE_JOURS = 60


class DemandeRefusee(ValueError):
    pass


class Traducteur:
    def __init__(self, memoire: Memoire, urls: list[str], client: httpx.Client | None = None):
        self.memoire = memoire
        self.urls = [u.rstrip("/") for u in urls if u]       # Wi-Fi d'abord, câble ensuite
        self.client = client or httpx.Client(timeout=httpx.Timeout(240.0, connect=4.0))
        self.joignable: bool | None = None
        self.coupee = False
        self.suivant = 0.0
        self.modele_charge = ""
        self._arret = threading.Event()
        self._fil: threading.Thread | None = None
        try:
            with memoire._verrou:
                memoire.base.executescript(SCHEMA)
                memoire.base.commit()
        except sqlite3.Error as e:                           # disque plein : Plex garde ses fiches, sans traduction
            journal.warning("traduction coupée, mémoire inutilisable : %s", e)
            self.urls = []
            self.coupee = True

    # -- base ------------------------------------------------------------------------------------
    def _lire(self, texte: str, valeurs: tuple = ()) -> list[tuple]:
        if self.coupee:
            return []
        with self.memoire._verrou:
            return self.memoire.base.execute(texte, valeurs).fetchall()

    def deposer(self, demandes: list[dict]) -> dict:
        if self.coupee:
            raise DemandeRefusee("mémoire de stash-plex inutilisable")
        if not isinstance(demandes, list) or not 0 < len(demandes) <= MAX_DEMANDES:
            raise DemandeRefusee(f"1 à {MAX_DEMANDES} demandes par appel")
        lignes, rang = [], time.time()
        for n, d in enumerate(demandes):
            d = d if isinstance(d, dict) else {}
            cle, modele = str(d.get("cle") or ""), str(d.get("modele") or "")
            consigne, texte = str(d.get("consigne") or ""), str(d.get("texte") or "")
            if not MOTIF_CLE.match(cle) or not MOTIF_MODELE.match(modele):
                raise DemandeRefusee("clé ou modèle illisible")
            if not texte.strip() or len(texte) > MAX_TEXTE or len(consigne) > MAX_TEXTE:
                raise DemandeRefusee(f"texte vide ou de plus de {MAX_TEXTE} caractères")
            lignes.append((cle, modele, consigne, texte, 1 if d.get("json") else 0, rang + n * 1e-4))
        if self.en_attente() + len(lignes) > MAX_ATTENTE:
            raise DemandeRefusee("file de traduction pleine")
        if not self.memoire._ecrire(
                "INSERT INTO traductions (cle, modele, consigne, texte, json, rang) VALUES (?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(cle) DO UPDATE SET etat = 'attente', essais = 0, consigne = excluded.consigne,"
                " texte = excluded.texte WHERE traductions.etat = 'echec'", lignes):
            raise DemandeRefusee(f"mémoire de stash-plex : {self.memoire.raison}")
        return {"deposees": len(lignes), "en_attente": self.en_attente()}

    def resultats(self, cles: list[str]) -> dict:
        res = {}
        for cle in list(cles or [])[:2000]:
            for etat, resultat, secondes in self._lire(
                    "SELECT etat, resultat, secondes FROM traductions WHERE cle = ?", (str(cle),)):
                res[str(cle)] = {"etat": etat, "texte": resultat, "secondes": round(secondes, 1)}
        return res

    def en_attente(self) -> int:
        r = self._lire("SELECT COUNT(*) FROM traductions WHERE etat = 'attente'")
        return r[0][0] if r else 0

    # -- IA ----------------------------------------------------------------------------------------
    def _appeler(self, methode: str, chemin: str, **kw) -> httpx.Response:
        """Première adresse qui répond ; lève TransportError si aucune."""
        derniere: Exception = httpx.ConnectError("aucune adresse de l'IA (STASH_PLEX_OLLAMA_URL)")
        for url in self.urls:
            try:
                r = self.client.request(methode, url + chemin, **kw)
                self.joignable = True
                return r
            except (httpx.ConnectError, httpx.ConnectTimeout) as e:
                derniere = e
        self.joignable = False
        raise derniere

    def modeles(self) -> list[str]:
        try:
            r = self._appeler("GET", "/api/tags", timeout=8.0)
            r.raise_for_status()
            return sorted(str(m.get("name")) for m in r.json().get("models") or [] if m.get("name"))
        except (httpx.HTTPError, ValueError):
            return []

    def tour(self, maintenant: float | None = None) -> bool:
        """Traite une demande ; le modèle déjà chargé passe d'abord (en changer prend du temps au PC)."""
        maintenant = time.monotonic() if maintenant is None else maintenant
        if not self.urls or maintenant < self.suivant:
            return False
        lignes = self._lire("SELECT cle, modele, consigne, texte, json, essais FROM traductions WHERE etat = 'attente'"
                            " ORDER BY modele <> ?, modele, rang LIMIT 1", (self.modele_charge,))
        if not lignes:
            return False
        cle, modele, consigne, texte, en_json, essais = lignes[0]
        # Fenêtre courte pour un texte court : un modèle de 8 Go tient alors dans la carte graphique du PC (10 Go).
        fenetre = 4096 if len(consigne) + len(texte) <= FENETRE_COURTE else 8192
        messages = ([{"role": "system", "content": consigne}] if consigne.strip() else []) + [{"role": "user", "content": texte}]
        corps = {"model": modele, "stream": False, "options": {"temperature": 0.2, "num_ctx": fenetre}, "messages": messages}
        if en_json:
            corps["format"] = "json"
        debut = time.monotonic()
        try:
            r = self._appeler("POST", "/api/chat", json=corps)
            if r.status_code == 404:
                return self._finir(cle, "echec", f"modèle absent du PC : {modele}", 0)
            r.raise_for_status()
            sortie = str(((r.json() or {}).get("message") or {}).get("content") or "").strip()
            if not sortie:
                raise ValueError("réponse vide")
        except (httpx.ConnectError, httpx.ConnectTimeout):
            self.suivant = maintenant + ATTENTE_PC               # PC éteint : rien n'est compté comme un échec
            return False
        except (httpx.HTTPError, ValueError) as e:
            if essais + 1 >= ESSAIS:
                return self._finir(cle, "echec", f"{type(e).__name__} après {ESSAIS} essais", 0)
            self.memoire._ecrire("UPDATE traductions SET essais = essais + 1, rang = ? WHERE cle = ?", [(time.time(), cle)])
            self.suivant = maintenant + 5.0
            return True
        self.modele_charge = modele
        return self._finir(cle, "fait", sortie, time.monotonic() - debut)

    def _finir(self, cle: str, etat: str, resultat: str, secondes: float) -> bool:
        """Le texte d'origine n'est plus gardé une fois traduit."""
        if self.memoire._ecrire("UPDATE traductions SET etat = ?, resultat = ?, secondes = ?, texte = '', consigne = '',"
                                " rang = ? WHERE cle = ?", [(etat, resultat, secondes, time.time(), cle)]):
            return True
        self.suivant = time.monotonic() + 60.0               # disque en erreur : sinon le même texte repartirait sans fin
        return False

    def purger(self) -> None:
        self.memoire._ecrire("DELETE FROM traductions WHERE etat <> 'attente' AND rang < ?",
                             [(time.time() - GARDE_JOURS * 86400,)])

    # -- fil de fond ---------------------------------------------------------------------------------
    def demarrer(self) -> None:
        if self._fil or not self.urls:
            return
        self.purger()

        def boucle() -> None:
            while not self._arret.wait(1.0):
                try:
                    while not self._arret.is_set() and self.tour():
                        pass
                except (sqlite3.Error, json.JSONDecodeError, RuntimeError) as e:
                    journal.warning("traduction : %s", type(e).__name__)
                    self.suivant = time.monotonic() + 30.0
                except Exception as e:                       # le fil ne doit jamais mourir
                    journal.warning("traduction, erreur inattendue : %s", type(e).__name__)
                    self.suivant = time.monotonic() + 30.0
        self._fil = threading.Thread(target=boucle, name="traducteur", daemon=True)
        self._fil.start()

    def arreter(self) -> None:
        self._arret.set()
