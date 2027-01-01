"""Mémoire sur disque de stash-plex (SQLite, dossier STASH_PLEX_DONNEES) : ce qui doit survivre à un redémarrage.

- file : scènes à actualiser ou à poser dans Plex, et scènes gardées pour la nuit ;
- reperes : dernier relevé des noms de Stash (tags, studios, performers), pour voir ce qui a changé ;
- retraits : collections devenues fausses, notées scène par scène, effacées une fois retirées.

Sans dossier, ou si le dossier n'est pas accessible en écriture, tout reste en mémoire : stash-plex marche comme
avant, mais un redémarrage perd la file (`durable` = False, visible dans /health)."""

from __future__ import annotations

import logging
import os
import sqlite3
import threading
import time

journal = logging.getLogger("stash-plex.memoire")

SCHEMA = """
CREATE TABLE IF NOT EXISTS file (
  nature TEXT NOT NULL, scene TEXT NOT NULL, rang REAL NOT NULL, essais INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (nature, scene));
CREATE TABLE IF NOT EXISTS reperes (
  genre TEXT NOT NULL, id TEXT NOT NULL, nom TEXT NOT NULL, parent_id TEXT NOT NULL DEFAULT '',
  parent_nom TEXT NOT NULL DEFAULT '', favori INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (genre, id));
CREATE TABLE IF NOT EXISTS marques (nom TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS retraits (scene TEXT NOT NULL, titre TEXT NOT NULL, PRIMARY KEY (scene, titre));
"""


def cle_titre(titre: str) -> str:
    """Titre de collection comparable : sans casse ni espaces multiples (la ponctuation compte)."""
    return " ".join((titre or "").casefold().split())


class Memoire:
    def __init__(self, dossier: str = ""):
        self._verrou = threading.RLock()
        self.durable = False
        self.raison = "aucun dossier de données (STASH_PLEX_DONNEES)"
        self.base: sqlite3.Connection | None = None
        if dossier:
            try:
                os.makedirs(dossier, exist_ok=True)
                self.base = self._ouvrir(os.path.join(dossier, "stash-plex.sqlite"))
                # Dans un conteneur, un dossier qui n'est pas un volume disparaît à chaque mise à jour de l'image.
                self.durable = os.path.ismount(dossier) or not os.path.exists("/.dockerenv")
                self.raison = "" if self.durable else f"{dossier} n'est pas monté en volume : perdu à chaque mise à jour"
                if not self.durable:
                    journal.warning(self.raison)
            except (OSError, sqlite3.Error) as e:
                self.raison = f"dossier de données inutilisable : {e}"
                journal.warning("%s ; la file reste en mémoire", self.raison)
        if self.base is None:
            self.base = self._ouvrir(":memory:")

    @staticmethod
    def _ouvrir(chemin: str) -> sqlite3.Connection:
        base = sqlite3.connect(chemin, check_same_thread=False, timeout=10)
        try:
            base.executescript(SCHEMA)
            base.execute("DELETE FROM file WHERE 0")      # échoue tout de suite si la base est en lecture seule
            base.commit()
        except sqlite3.Error:
            base.close()
            raise
        return base

    def fermer(self) -> None:
        with self._verrou:
            self.base.close()

    def _ecrire(self, texte: str, lignes: list[tuple]) -> bool:
        """Écriture de la file : un disque plein ou en panne ne doit jamais empêcher de servir une fiche à Plex."""
        try:
            with self._verrou, self.base:
                self.base.executemany(texte, lignes)
            return True
        except sqlite3.Error as e:
            if self.raison != (raison := f"écriture impossible : {e}"):
                journal.warning("mémoire : %s", raison)
            self.durable, self.raison = False, raison
            return False

    # -- file -------------------------------------------------------------------------------
    def file_mettre(self, nature: str, scenes: list[str]) -> bool:
        """Ajoute des scènes sans changer le rang de celles qui attendent déjà ; False si rien n'a pu être écrit."""
        rang = time.time()
        return self._ecrire("INSERT OR IGNORE INTO file (nature, scene, rang) VALUES (?, ?, ?)",
                            [(nature, str(s), rang + n * 1e-4) for n, s in enumerate(scenes)])

    def file_oter(self, nature: str, scene: str) -> bool:
        return self._ecrire("DELETE FROM file WHERE nature = ? AND scene = ?", [(nature, str(scene))])

    def file_lire(self, nature: str) -> list[str]:
        with self._verrou:
            return [r[0] for r in self.base.execute("SELECT scene FROM file WHERE nature = ? ORDER BY rang", (nature,))]

    def file_taille(self, nature: str) -> int:
        with self._verrou:
            return self.base.execute("SELECT COUNT(*) FROM file WHERE nature = ?", (nature,)).fetchone()[0]

    def file_premiere(self, nature: str) -> str | None:
        with self._verrou:
            r = self.base.execute("SELECT scene FROM file WHERE nature = ? ORDER BY rang LIMIT 1", (nature,)).fetchone()
        return r[0] if r else None

    def file_repousser(self, nature: str, scene: str, compter: bool) -> int:
        """Renvoie la scène en fin de file ; rend le nombre d'essais manqués."""
        self._ecrire("UPDATE file SET rang = ?, essais = essais + ? WHERE nature = ? AND scene = ?",
                     [(time.time(), 1 if compter else 0, nature, str(scene))])
        with self._verrou:
            r = self.base.execute("SELECT essais FROM file WHERE nature = ? AND scene = ?",
                                  (nature, str(scene))).fetchone()
        return r[0] if r else 0

    # -- relevé des noms ----------------------------------------------------------------------
    def reperes(self) -> dict[tuple[str, str], dict]:
        with self._verrou:
            lignes = self.base.execute("SELECT genre, id, nom, parent_id, parent_nom, favori FROM reperes").fetchall()
        return {(g, i): {"nom": n, "parent_id": pi, "parent_nom": pn, "favori": bool(f)} for g, i, n, pi, pn, f in lignes}

    def valider(self, releve: dict[tuple[str, str], dict], retraits: list[tuple[str, str]], nature: str,
                scenes: list[str], marque: str = "") -> None:
        """Enregistre d'un seul coup le nouveau relevé, les collections à retirer (scène, titre) et les scènes à
        actualiser : une coupure au milieu ne peut pas faire oublier un changement. Lève une erreur si le disque
        refuse : la comparaison sera refaite."""
        rang = time.time()
        with self._verrou, self.base:
            self.base.execute("DELETE FROM reperes")
            self.base.executemany("INSERT INTO reperes VALUES (?, ?, ?, ?, ?, ?)",
                                  [(g, i, v["nom"], v["parent_id"], v["parent_nom"], int(v["favori"]))
                                   for (g, i), v in releve.items()])
            self.base.executemany("INSERT OR IGNORE INTO retraits VALUES (?, ?)",
                                  [(s, cle_titre(t)) for s, t in retraits])
            self.base.executemany("INSERT OR IGNORE INTO file (nature, scene, rang) VALUES (?, ?, ?)",
                                  [(nature, s, rang + n * 1e-4) for n, s in enumerate(scenes)])
            if marque:
                self.base.execute("INSERT OR IGNORE INTO marques VALUES (?)", (marque,))

    def marque(self, nom: str) -> bool:
        """Vrai si ce travail unique a déjà été fait (enregistré avec son résultat par `valider`)."""
        with self._verrou:
            return self.base.execute("SELECT 1 FROM marques WHERE nom = ?", (nom,)).fetchone() is not None

    # -- collections à retirer ------------------------------------------------------------------
    def retraits(self, scene: str) -> set[str]:
        """Titres (comparables) à retirer de cette scène."""
        with self._verrou:
            return {r[0] for r in self.base.execute("SELECT titre FROM retraits WHERE scene = ?", (str(scene),))}

    def retraits_faits(self, scene: str) -> None:
        self._ecrire("DELETE FROM retraits WHERE scene = ?", [(str(scene),)])

    def retraits_nombre(self) -> int:
        with self._verrou:
            return self.base.execute("SELECT COUNT(*) FROM retraits").fetchone()[0]
