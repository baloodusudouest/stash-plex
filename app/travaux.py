"""File des écritures vers Plex : une à la fois, regroupées par scène, avec nouveaux essais."""

from __future__ import annotations

import io
import logging
import threading
import time
from collections import deque
from datetime import datetime

import httpx
from PIL import Image

from .affiche import VERSION as VERSION_AFFICHE
from .affiche import affiche, pochette_reseau, pochette_site, version_affiche
from .config import Reglages
from .fiche import (adresse_iafd, collections_rangees, groupes_de_scene, normaliser, numero_partie,
                    prefixes_de_groupes, rang_par_prefixe, titre_de_base, titre_de_tri)
from .jaquettes import Jaquettes
from .memoire import Memoire, cle_titre
from .nuit import dans_plage, lire_plage
from .plex import Plex
from .reperes import Reperes
from .stash import Stash, StashInjoignable

journal = logging.getLogger("stash-plex.travaux")
ESSAIS_POSE = 6          # 30 s, 1, 2, 4, 8 min : le temps que Plex crée l'élément (bascule d'une grosse bibliothèque)
PERSISTANTES = ("actualiser", "poser")   # natures gardées sur disque jusqu'à ce qu'elles soient faites
FENETRE_LOT = 300.0      # secondes : au-delà de lot_seuil scènes différentes dans ce temps, c'est un lot
DELAI_REPERES = 30.0     # secondes après le dernier signal avant de comparer les noms (une série = une comparaison)
ATTENTE_REPERES = 600.0  # une série sans fin n'empêche pas la comparaison plus longtemps
PERIODE_REPERES = 3600.0  # comparaison d'office (fusion de performers : Stash ne prévient pas)
ESSAIS_NUIT = 5
ESSAIS_PANNE = 20        # nouvel essai après 1, 2, 4… puis 60 minutes : environ 16 heures de panne
DELAI_RELANCE = 1800.0   # Plex a accepté l'actualisation mais n'a pas relu la fiche : on redemande
ESSAIS_RELANCE = 5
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


def est_panne(e: Exception) -> bool:
    """Service arrêté ou jeton refusé (rien à reprocher à la scène), par opposition à une scène qui échoue seule."""
    return isinstance(e, (httpx.TransportError, StashInjoignable)) or \
        (isinstance(e, httpx.HTTPStatusError) and (e.response.status_code >= 500 or e.response.status_code in (401, 403)))


class Travaux:
    def __init__(self, reglages: Reglages, stash: Stash, plex: Plex | None, etat: Etat,
                 jaquettes: Jaquettes | None = None, photos=None,
                 memoire: Memoire | None = None, horloge=datetime.now):
        self.reglages = reglages
        self.stash = stash
        self.plex = plex
        self.etat = etat
        self.photos = photos                                 # stash-box : photo d'un performer sans photo dans Stash
        self.jaquettes = jaquettes or Jaquettes(stash, reglages.tmdb_cle, tpdb_cle=self._cle_tpdb)
        self.films: dict[str, tuple[str, str, str]] = {}    # clé → (section, titre de la collection, base) à illustrer
        self.films_faits: set[str] = set()                   # collections déjà traitées (illustrées ou sans source)
        self.ordres: dict[str, tuple[str, str]] = {}         # clé → (section, titre) des collections à ordonner
        self.ordres_groupes: dict[str, tuple[str, str]] = {}  # clé → (« groupe » | « collection », id Stash)
        self.pochettes_groupes: dict[str, tuple[str, str, str]] = {}   # clé → (section, titre, adresse de l'image)
        self.pochettes_groupes_faites: set[str] = set()
        self.scenes_des_groupes: dict[str, set[str]] = {}   # groupe → scènes vues (pour nettoyer après un retrait)
        self.noms_des_groupes: dict[str, str] = {}          # groupe → nom vu
        self.noms_retires: set[str] = set()                 # noms (normalisés) des groupes supprimés depuis le démarrage
        self.portraits: dict[str, tuple[str, str, dict]] = {}  # clé → (section, titre, performer) à illustrer
        self.portraits_faits: set[str] = set()
        self.studios: dict[str, tuple[str, str, str, dict]] = {}   # clé → (section, titre, « site » | « reseau », studio)
        self.studios_faits: set[str] = set()
        self.tris: dict[str, tuple[str, str, str]] = {}      # clé → (section, titre, titre de tri) à poser
        self.tris_faits: set[str] = set()
        self.en_attente: dict[tuple[str, str], tuple[float, int]] = {}   # (nature, scène) → (échéance, essai)
        self.affiches_envoyees: dict[str, str] = {}                      # scène → capture déjà envoyée
        self.memoire = memoire or Memoire()
        self.horloge = horloge
        self.plage = lire_plage(reglages.nuit)
        self.envoyees: set[str] = set()                      # actualisation acceptée par Plex, fiche pas encore relue
        self.recentes: dict[str, float] = {}                 # scène → dernière demande (pour reconnaître un lot)
        self.nuit_suivante = 0.0                             # pas de scène de nuit avant cet instant
        self.reperes = Reperes(reglages, stash, plex, self.memoire) if plex else None
        self.reperes_le: float | None = None                 # prochaine comparaison des noms
        self.reperes_demande: float | None = None            # premier signal de la série en cours
        self._verrou = threading.Lock()
        self._arret = threading.Event()
        self._fil: threading.Thread | None = None

    # -- demandes -----------------------------------------------------------------------
    def actualiser(self, scene_id: str) -> None:
        """Regroupe : plusieurs demandes pour une même scène = une seule actualisation. Une modification isolée part
        tout de suite ; au-delà de `lot_seuil` scènes en 5 minutes, les suivantes attendent la nuit."""
        maintenant = time.monotonic()
        with self._verrou:
            self.recentes = {s: t for s, t in self.recentes.items() if maintenant - t < FENETRE_LOT}
            self.recentes[scene_id] = maintenant
            lot = bool(self.plage) and len(self.recentes) > self.reglages.lot_seuil \
                and ("actualiser", scene_id) not in self.en_attente
        if lot and self.memoire.file_mettre("nuit", [scene_id]):
            self.stash.oublier(scene_id)
        else:
            self._actualiser_bientot([scene_id])

    def _actualiser_bientot(self, scenes: list[str]) -> None:
        with self._verrou:
            self.memoire.file_mettre("actualiser", scenes)
            for sid in scenes:
                self.envoyees.discard(sid)                  # une fiche relue avant ce nouvel envoi ne compte pas
                self.en_attente[("actualiser", sid)] = (time.monotonic() + self.reglages.delai_regroupement, 0)
        for sid in scenes:                                  # la fiche sera relue maintenant : plus rien à faire la nuit
            self.memoire.file_oter("nuit", sid)

    def poser(self, scene_id: str, delai: float = 5.0, essai: int = 0) -> None:
        with self._verrou:
            self.memoire.file_mettre("poser", [scene_id])
            if ("poser", scene_id) not in self.en_attente or essai:
                self.en_attente[("poser", scene_id)] = (time.monotonic() + delai, essai)

    def fiche_servie(self, scene_id: str) -> None:
        """Plex vient de relire la fiche : la demande est enfin faite, il reste à poser les collections."""
        self.poser(scene_id)
        with self._verrou:
            if scene_id in self.envoyees:
                self.envoyees.discard(scene_id)
                self.en_attente.pop(("relance", scene_id), None)
                self.memoire.file_oter("actualiser", scene_id)

    def verifier_affiche(self, scene_id: str, delai: float = DELAI_VERIFICATION) -> None:
        with self._verrou:
            self.en_attente[("affiche", scene_id)] = (time.monotonic() + delai, 0)

    def revoir_affiches(self, ecart: float = 1.0) -> int:
        """Revoit l'affiche de toutes les scènes connues de Plex, sans attendre une actualisation de Plex
        (sa file peut être bloquée longtemps par une autre bibliothèque) : nos anciennes affiches sont remplacées."""
        if not self.plex:
            return 0
        scenes = list(self.plex.index)
        depart = time.monotonic()
        with self._verrou:
            for n, sid in enumerate(scenes):
                self.en_attente.setdefault(("revoir", sid), (depart + n * ecart, 0))
        return len(scenes)

    @property
    def taille(self) -> int:
        return sum(1 for nature, _ in list(self.en_attente) if nature != "relance")

    # -- exécution ------------------------------------------------------------------------
    def traiter_dus(self, maintenant: float | None = None) -> int:
        maintenant = time.monotonic() if maintenant is None else maintenant
        with self._verrou:
            dus = sorted((ech, cle, essai) for cle, (ech, essai) in self.en_attente.items() if ech <= maintenant)
            for _, cle, _ in dus:
                self.en_attente.pop(cle, None)
        for _, (nature, sid), essai in dus:
            try:
                if nature in ("actualiser", "relance"):
                    self._actualiser(sid, essai + 1 if nature == "relance" else 0)
                elif nature == "affiche":
                    self._affiche(sid, envoyer=False)
                elif nature == "revoir":
                    self._affiche(sid, envoyer=True)
                elif nature == "jaquette":
                    self._jaquette(sid, essai)
                elif nature == "ordre":
                    self._ordonner(sid, essai)
                elif nature == "portrait":
                    self._portrait(sid, essai)
                elif nature == "studio":
                    self._pochette_studio(sid, essai)
                elif nature == "pochette_groupe":
                    self._pochette_groupe(sid, essai)
                elif nature == "tri":
                    self._trier(sid, essai)
                else:
                    self._poser(sid, essai)
            except Exception as e:   # une scène en échec ne bloque pas les autres
                self.etat.erreur(f"{nature} scène {sid} : {e}")
                if nature in (*PERSISTANTES, "relance"):
                    self._reessayer("poser" if nature == "poser" else "actualiser", sid, essai)
                continue
            if nature == "poser":
                with self._verrou:
                    if (nature, sid) not in self.en_attente:
                        self.memoire.file_oter(nature, sid)
        return len(dus)

    def _reessayer(self, nature: str, sid: str, essai: int) -> None:
        """Échec (Plex ou Stash arrêté…) : la scène reste sur disque et sera refaite, de plus en plus tard."""
        with self._verrou:
            if (nature, sid) in self.en_attente:             # redemandée entre-temps
                return
            if essai + 1 < ESSAIS_PANNE:
                self.en_attente[(nature, sid)] = (time.monotonic() + min(60.0 * 2 ** min(essai, 10), 3600.0), essai + 1)
                return
            self.memoire.file_oter(nature, sid)
        self.etat.douteuse(f"scène {sid} : {nature} abandonné après {ESSAIS_PANNE} essais")

    def reprendre(self) -> int:
        """Au démarrage : ce qui était en cours à l'arrêt précédent est repris, étalé (Plex démarre parfois aussi)."""
        n = 0
        depart = time.monotonic() + 60.0
        for nature in PERSISTANTES:
            for sid in self.memoire.file_lire(nature):
                with self._verrou:
                    self.en_attente.setdefault((nature, sid), (depart + n * 1.0, 0))
                n += 1
        if n:
            journal.info("%d travail(s) repris après le redémarrage", n)
        return n

    def traiter_nuit(self, maintenant: float | None = None) -> bool:
        """Une scène de la file de nuit, pendant la plage (une toutes les `nuit_ecart` secondes). Rend True si une
        scène a été traitée. Plex absent : on attend dix minutes, rien n'est perdu."""
        maintenant = time.monotonic() if maintenant is None else maintenant
        if not self.plex or maintenant < self.nuit_suivante:
            return False
        if self.plage and not dans_plage(self.horloge(), self.plage):
            return False
        sid = self.memoire.file_premiere("nuit")
        if sid is None:
            return False
        self.nuit_suivante = maintenant + self.reglages.nuit_ecart
        try:
            self.stash.oublier(sid)
            self.stash.scene(sid)                            # Stash arrêté : Plex ne recevrait qu'une erreur 503
            self.memoire.file_mettre("actualiser", [sid])    # gardée jusqu'à ce que Plex ait relu la fiche
            self._actualiser(sid)
        except Exception as e:
            panne = est_panne(e)
            self.memoire.file_oter("actualiser", sid)
            essais = self.memoire.file_repousser("nuit", sid, compter=not panne)
            if panne:
                self.nuit_suivante = maintenant + 600.0
            self.etat.erreur(f"nuit, scène {sid} : {e}")
            if essais >= ESSAIS_NUIT:
                self.memoire.file_oter("nuit", sid)
                self.etat.douteuse(f"scène {sid} : abandonnée après {ESSAIS_NUIT} nuits ou essais")
            return True
        self.memoire.file_oter("nuit", sid)
        return True

    # -- noms changés dans Stash --------------------------------------------------------------
    def demander_reperes(self) -> None:
        """Signal de PlexSync (tag, studio ou performer modifié) : une série de signaux = une comparaison."""
        maintenant = time.monotonic()
        with self._verrou:
            if self.reperes_demande is None:
                self.reperes_demande = maintenant
            self.reperes_le = min(maintenant + DELAI_REPERES, self.reperes_demande + ATTENTE_REPERES)

    def verifier_reperes(self) -> int:
        """Compare les noms de Stash au dernier relevé ; rend le nombre de scènes envoyées tout de suite."""
        with self._verrou:
            self.reperes_demande = None
            self.reperes_le = time.monotonic() + PERIODE_REPERES
        if not self.reperes:
            return 0
        if not self.plex.index:                              # index Plex pas encore prêt : on ne conclut rien
            with self._verrou:
                self.reperes_le = time.monotonic() + 120.0
            return 0
        try:
            scenes = self.reperes.verifier(lambda n: bool(self.plage) and n > self.reglages.lot_seuil)
        except Exception as e:
            with self._verrou:                               # rien n'a été enregistré : nouvel essai dans 10 min
                self.reperes_le = time.monotonic() + 600.0
            self.etat.erreur(f"comparaison des noms de Stash : {e}")
            return 0
        if self.reperes.dernier.get("scenes"):
            self.stash.cache.valeurs.clear()                 # fiches gardées avec les anciens noms
        if scenes:
            self._actualiser_bientot(scenes)
        return len(scenes)

    def _actualiser(self, sid: str, essai: int = 0) -> None:
        """Demande à Plex de relire la fiche. « Accepté » n'est pas « relu » (503 si Stash ou stash-plex redémarre) :
        la scène quitte le disque quand la fiche est servie (`fiche_servie`), sinon elle est redemandée."""
        self.stash.oublier(sid)
        self.affiches_envoyees.pop(sid, None)
        motif = ""
        if essai > ESSAIS_RELANCE:
            motif = f"scène {sid} : Plex n'a pas relu la fiche après {ESSAIS_RELANCE} relances"
        else:
            with self._verrou:
                self.envoyees.add(sid)                       # avant l'envoi : Plex peut répondre tout de suite
            try:
                trouvee = bool(self.plex) and self.plex.actualiser(sid)
            except Exception:
                with self._verrou:
                    self.envoyees.discard(sid)
                raise
            if trouvee and not self.reglages.lecture_seule:
                with self._verrou:
                    if sid in self.envoyees:
                        self.en_attente[("relance", sid)] = (time.monotonic() + DELAI_RELANCE * 2 ** min(essai, 3), essai)
                return
            if self.plex and not trouvee:
                motif = f"scène {sid} modifiée dans Stash mais absente de Plex"
        with self._verrou:
            self.envoyees.discard(sid)
            if ("actualiser", sid) not in self.en_attente:
                self.memoire.file_oter("actualiser", sid)
        if motif:
            self.etat.douteuse(motif)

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
        film = self._film(scene) if self.reglages.films else None   # regroupement des films : en pause par défaut
        rangees = collections_rangees(scene, self.reglages, perf, tags, film, self._representant)
        voulues = [n for n, _ in rangees]
        self.plex.poser_collections(sid, voulues)
        anciennes = self._a_retirer(scene, voulues)
        if anciennes:
            self.plex.retirer_collections(sid, anciennes)
        if not self.reglages.lecture_seule:
            self.memoire.retraits_faits(sid)
        section_scene = self.plex.element(sid, reconstruire=False)[1]
        groupes = groupes_de_scene(scene, self.reglages, self._representant)
        for g in groupes:                                   # mémoire groupe → scènes (D4 du 20/12/2026)
            gid, nom = g["groupe"]
            self.scenes_des_groupes.setdefault(gid, set()).add(sid)
            self.noms_des_groupes[gid] = nom
        for g in groupes:   # ordre dans la collection, pochette du groupe
            cle_g = normaliser(g["nom"])
            self.ordres[cle_g] = (section_scene, g["nom"])
            self.ordres_groupes[cle_g] = g["ordre"]
            with self._verrou:
                self.en_attente[("ordre", cle_g)] = (time.monotonic() + 60.0, 0)
            image = g.get("image") or ""
            if image and "default=true" not in image and cle_g not in self.pochettes_groupes_faites:
                self.pochettes_groupes[cle_g] = (section_scene, g["nom"], image)
                with self._verrou:
                    self.en_attente[("pochette_groupe", cle_g)] = (time.monotonic() + 30.0, 0)
        for nom, rang in rangees:                  # ordre de l'onglet Collections : titre de tri caché
            cle_t = normaliser(nom)
            if cle_t not in self.tris_faits and cle_t not in self.tris:
                self.tris[cle_t] = (section_scene, nom, titre_de_tri(nom, rang))
                with self._verrou:
                    self.en_attente[("tri", cle_t)] = (time.monotonic() + 30.0, 0)
        studio = scene.get("studio") or {}
        if studio.get("id") and studio.get("name"):     # pochettes des collections Site et Studio (réseau)
            parent = studio.get("parent_studio") or {}
            reseau = parent if parent.get("id") else studio
            for genre, titre_s, st in (("site", self.reglages.prefixe_site + studio["name"], studio),
                                       ("reseau", self.reglages.prefixe_studio + (reseau.get("name") or ""), reseau)):
                cle_s = normaliser(titre_s)
                if cle_s not in self.studios_faits and cle_s not in self.studios:
                    self.studios[cle_s] = (section_scene, titre_s, genre, st)
                    with self._verrou:
                        self.en_attente[("studio", cle_s)] = (time.monotonic() + 30.0, 0)
        for p in scene.get("performers") or []:   # collections des performers favoris : leur photo en pochette
            if str(p.get("id")) in perf and p.get("name"):
                titre_p = self.reglages.prefixe_performer + p["name"]
                cle_p = normaliser(titre_p)
                if cle_p not in self.portraits_faits and cle_p not in self.portraits:
                    self.portraits[cle_p] = (section_scene, titre_p, p)
                    with self._verrou:
                        self.en_attente[("portrait", cle_p)] = (time.monotonic() + 30.0, 0)
        if film:
            titre = self.reglages.prefixe_film + film
            cle = normaliser(titre)
            section = self.plex.element(sid, reconstruire=False)[1]
            if not self.est_film_entier(scene):
                self._ajouter_film_entier(film, titre)
            self.ordres[cle] = (section, titre)
            with self._verrou:                       # regroupé : l'ordre est posé une fois les éléments arrivés
                self.en_attente[("ordre", cle)] = (time.monotonic() + 60.0, 0)
            if cle not in self.films_faits and cle not in self.films:
                self.films[cle] = (section, titre, film)
                with self._verrou:
                    self.en_attente[("jaquette", cle)] = (time.monotonic() + 30.0, 0)
        self._affiche(sid, envoyer=True, scene=scene)
        self.verifier_affiche(sid)

    def _cle_tpdb(self) -> str:
        """Clé ThePornDB : celle de la stash-box ThePornDB configurée dans Stash (même compte, même jeton)."""
        if not self.photos:
            return ""
        try:
            return next((cle for ep, cle in self.photos.boites() if "theporndb.net" in ep), "")
        except Exception:
            return ""

    @staticmethod
    def est_film_entier(scene: dict) -> bool:
        return any("/movies/" in "/" + str(f.get("path") or "").lstrip("/") for f in scene.get("files") or [])

    def _film(self, scene: dict) -> str | None:
        """Titre du film : partie (« … Part N ») d'au moins deux parties du même studio, ou film entier du dossier
        « movies » dont les parties existent (au moins deux, tous studios : le studio du film peut différer)."""
        if self.est_film_entier(scene):
            titre = (scene.get("title") or "").strip()
            if len(titre) >= 3 and titre_de_base(titre) is None and self.stash.parties(None, titre) >= 2:
                return titre
            return None
        base = titre_de_base(scene.get("title"))
        studio = (scene.get("studio") or {}).get("id")
        if base and studio and self.stash.parties(str(studio), base) >= 2:
            return base
        # Sinon, IAFD : l'adresse IAFD de la scène mène à la fiche de son titre ; un titre différent = son film.
        url = adresse_iafd(scene)
        if url:
            titre_iafd = self.stash.titre_iafd(url)
            if titre_iafd and len(titre_iafd) >= 3 and normaliser(titre_iafd) != normaliser(scene.get("title") or ""):
                return titre_iafd
        return None

    def _ajouter_film_entier(self, film: str, titre: str) -> None:
        """Le film entier du dossier « movies » (titre identique) rejoint la collection de ses scènes."""
        try:
            entier = self.stash.scene_film_entier(film)
        except Exception:
            return
        if not entier or not self.plex:
            return
        fid = str(entier["id"])
        if self.plex.element(fid, reconstruire=False) is None:
            return                                   # pas (encore) dans Plex : il s'ajoutera lui-même à sa relecture
        self.plex.poser_collections(fid, [titre])

    def _a_illustrer(self, cle_plex: str) -> bool:
        """Vrai si la collection n'a pas d'affiche envoyée, ou seulement une des nôtres d'un dessin plus ancien."""
        affiches = self.plex.affiches_cle(cle_plex)
        choisie = next((a for a in affiches if str(a.get("selected")) in ("1", "True", "true")), None)
        if choisie is None or not str(choisie.get("ratingKey") or "").startswith("upload://"):
            return True
        return self._ancienne_des_notres(choisie)

    def _pochette_studio(self, cle: str, essai: int) -> None:
        """Site : mosaïque de ses scènes + son logo. Réseau : logos de ses sites + son logo (choix du 05/12/2026)."""
        infos = self.studios.get(cle)
        if not infos or not self.plex:
            return
        section, titre, genre, studio = infos
        collection = self.plex.collection(section, titre)
        if collection is None:
            if essai < 3:
                with self._verrou:
                    self.en_attente[("studio", cle)] = (time.monotonic() + 60.0 * (essai + 1), essai + 1)
            return
        self.studios.pop(cle, None)
        self.studios_faits.add(cle)
        cle_plex = str(collection["ratingKey"])
        if not self._a_illustrer(cle_plex):
            return                                   # affiche posée à la main, ou déjà la nôtre au dessin actuel
        nom = titre.split(": ", 1)[-1]
        logo = self.stash.logo_studio(studio)
        sites = self.stash.logos_des_sites(str(studio["id"])) if genre == "reseau" else []
        if genre == "reseau" and sites:
            image = pochette_reseau(sites, logo, nom)
        else:                                        # site, ou « réseau » sans sites (studio sans parent)
            image = pochette_site(self.stash.captures_studio(str(studio["id"])), logo, nom)
        self.plex.illustrer_collection(cle_plex, image, titre)

    def _trier(self, cle: str, essai: int) -> None:
        """Titre de tri d'une collection (posé une fois que Plex l'a créée)."""
        infos = self.tris.get(cle)
        if not infos or not self.plex:
            return
        section, titre, titre_tri = infos
        collection = self.plex.collection(section, titre)
        if collection is None:
            if essai < 3:
                with self._verrou:
                    self.en_attente[("tri", cle)] = (time.monotonic() + 60.0 * (essai + 1), essai + 1)
            return
        self.tris.pop(cle, None)
        self.tris_faits.add(cle)
        if collection.get("titleSort") != titre_tri:
            self.plex.trier_collection(section, str(collection["ratingKey"]), titre_tri, titre)

    def trier_existantes(self) -> int:
        """Pose le titre de tri des collections déjà créées (au démarrage, puis chaque nuit) ; rend le nombre posé."""
        if not self.plex:
            return 0
        try:
            tags = self.stash.tags_favoris_noms()
        except Exception:
            tags = set()
        poses = 0
        for section in sorted({sec for _, sec in self.plex.index.values()}):
            for c in self.plex.collections_section(section):
                titre = c.get("title") or ""
                rang = rang_par_prefixe(titre, self.reglages, tags)
                if rang is None:
                    continue
                voulu = titre_de_tri(titre, rang)
                self.tris_faits.add(normaliser(titre))
                if c.get("titleSort") != voulu:
                    self.plex.trier_collection(section, str(c["ratingKey"]), voulu, titre)
                    poses += 1
        return poses

    def _portrait(self, cle: str, essai: int) -> None:
        """Pochette de la collection d'un performer favori : sa photo dans Stash, sinon celle de sa stash-box."""
        infos = self.portraits.get(cle)
        if not infos or not self.plex:
            return
        section, titre, performer = infos
        collection = self.plex.collection(section, titre)
        if collection is None:
            if essai < 3:
                with self._verrou:
                    self.en_attente[("portrait", cle)] = (time.monotonic() + 60.0 * (essai + 1), essai + 1)
            return
        self.portraits.pop(cle, None)
        self.portraits_faits.add(cle)
        if self.plex.collection_illustree(str(collection["ratingKey"])):
            return                                   # déjà illustrée (par nous ou à la main) : on n'y touche pas
        image = self.stash.portrait(performer)
        if image is None and self.photos:
            url = self.photos.pour_scene({"performers": [performer]}).get(str(performer.get("id")))
            if url:
                try:
                    r = self.photos.client.get(url)
                    r.raise_for_status()
                    image = r.content
                except Exception:
                    image = None
        if image is None:
            self.etat.douteuse(f"collection « {titre} » : aucune photo du performer")
            return
        self.plex.illustrer_collection(str(collection["ratingKey"]), affiche(image), titre)

    def _ordonner(self, cle: str, essai: int) -> None:
        """Film entier en tête (position 0), puis les parties dans l'ordre de leur numéro (choix de Julien, 05/12/2026)."""
        infos = self.ordres.get(cle)
        if not infos or not self.plex:
            return
        section, titre = infos
        collection = self.plex.collection(section, titre)
        if collection is None:
            if essai < 3:
                with self._verrou:
                    self.en_attente[("ordre", cle)] = (time.monotonic() + 60.0 * (essai + 1), essai + 1)
            return
        enfants = self.plex.enfants(str(collection["ratingKey"]))
        if cle in self.ordres_groupes:
            voulu = self._ordre_par_stash(enfants, *self.ordres_groupes[cle])
            actuel = [str(e["ratingKey"]) for e in enfants]
            if voulu != actuel or str(collection.get("collectionSort")) != "2":
                self.plex.ordonner_collection(str(collection["ratingKey"]), voulu, titre)
            return

        def rang(e: dict) -> tuple:
            fichiers = [p.get("file") or "" for m in e.get("Media") or [] for p in m.get("Part") or []]
            entier = any("/movies/" in f for f in fichiers)
            numero = numero_partie(e.get("title"))
            return (0 if entier else 1, numero if numero is not None else 10**6, str(e.get("title") or ""))

        actuel = [str(e["ratingKey"]) for e in enfants]
        voulu = [str(e["ratingKey"]) for e in sorted(enfants, key=rang)]
        if voulu != actuel or str(collection.get("collectionSort")) != "2":
            self.plex.ordonner_collection(str(collection["ratingKey"]), voulu, titre)

    def _representant(self, gid: str) -> str | None:
        try:
            return self.stash.representant(gid)
        except Exception:
            return None

    def _a_retirer(self, scene: dict, voulues: list[str]) -> list[str]:
        """Collections à nos préfixes posées sur la vidéo et plus voulues, seulement celles que stash-plex peut
        expliquer (D1 du 20/12/2026) : nom d'un groupe de Stash (ou supprimé depuis le démarrage), ou ancien
        « Film: » tiré du titre de la scène (versions 0.4 à 0.8). Une collection faite à la main sous un autre nom
        n'est jamais touchée ; la comparaison ignore la casse et les espaces (I1 d'Ultron)."""
        prefixes = prefixes_de_groupes(self.reglages)
        voulues_n, voulues_t = {normaliser(v) for v in voulues}, {cle_titre(v) for v in voulues}
        # Tag, studio ou performer renommé, fusionné ou changé de réseau (01/01/2027) : seulement les titres notés
        # pour cette scène au moment du changement, et une seule fois.
        perimes = self.memoire.retraits(str(scene["id"]))
        posees = self.plex.collections_element(str(scene["id"]), strict=bool(perimes))
        res = [c for c in posees if cle_titre(c) in perimes and cle_titre(c) not in voulues_t]
        candidates = [c for c in posees if c.startswith(prefixes) and normaliser(c) not in voulues_n and c not in res]
        if not candidates:
            return res
        try:
            connus = self.stash.noms_de_groupes() | self.noms_retires
        except Exception:
            return res
        titre = scene.get("title") or ""
        anciens = {normaliser(x) for x in (titre, titre_de_base(titre) or "") if x}
        for c in candidates:
            prefixe = next(p for p in prefixes if c.startswith(p))
            suffixe = normaliser(c[len(prefixe):])
            if suffixe in connus or (prefixe == self.reglages.prefixe_film and suffixe in anciens):
                res.append(c)
        return res

    def groupe_modifie(self, gid: str, scenes_actuelles: list[str], existe: bool) -> int:
        """Groupe créé, modifié ou supprimé dans Stash : ses scènes (d'avant et d'après) reçoivent de nouveau leurs
        collections, sans relecture complète par Plex (I3 d'Ultron)."""
        if not existe and gid in self.noms_des_groupes:
            self.noms_retires.add(normaliser(self.noms_des_groupes[gid]))
        ids = set(scenes_actuelles) | self.scenes_des_groupes.get(gid, set())
        for sid in ids:
            self.stash.oublier(sid)
            self.poser(sid, delai=self.reglages.delai_regroupement)
        self.scenes_des_groupes[gid] = set(scenes_actuelles)
        return len(ids)

    def _ordre_par_stash(self, enfants: list[dict], genre: str, gid: str) -> list[str]:
        """Ordre d'une collection tirée d'un groupe : position des scènes dans le groupe (Film / Scènes), ou position
        des films dans le groupe Collection (description posée par Bobine)."""
        par_cle = {cle_plex: sid for sid, (cle_plex, _) in self.plex.index.items()}

        def rang(e: dict) -> tuple:
            scene = self.stash.scene(par_cle.get(str(e["ratingKey"]), "")) or {}
            position = None
            for lien in scene.get("groups") or []:
                g = lien.get("group") or {}
                if genre == "groupe" and str(g.get("id")) == gid:
                    position = lien.get("scene_index")
                elif genre == "collection":
                    for c in g.get("containing_groups") or []:
                        if str((c.get("group") or {}).get("id")) == gid and str(c.get("description") or "").isdigit():
                            position = int(c["description"])
            return (position if isinstance(position, int) else 10**6, str(scene.get("date") or ""),
                    str(e.get("title") or ""))

        return [str(e["ratingKey"]) for e in sorted(enfants, key=rang)]

    def _pochette_groupe(self, cle: str, essai: int) -> None:
        """Pochette d'une collection Film / Scènes / Collection : l'image avant du groupe dans Stash (M8 d'Ultron) ;
        jamais sur une collection déjà illustrée (par nous ou à la main)."""
        infos = self.pochettes_groupes.get(cle)
        if not infos or not self.plex:
            return
        section, titre, adresse_image = infos
        collection = self.plex.collection(section, titre)
        if collection is None:
            if essai < 3:
                with self._verrou:
                    self.en_attente[("pochette_groupe", cle)] = (time.monotonic() + 60.0 * (essai + 1), essai + 1)
            return
        self.pochettes_groupes.pop(cle, None)
        self.pochettes_groupes_faites.add(cle)
        if self.plex.collection_illustree(str(collection["ratingKey"])):
            return
        try:
            octets, _ = self.stash.image(adresse_image)
        except Exception:
            self.etat.douteuse(f"collection « {titre} » : image du groupe illisible")
            return
        self.plex.illustrer_collection(str(collection["ratingKey"]), affiche(octets), titre)

    def _jaquette(self, cle: str, essai: int) -> None:
        infos = self.films.get(cle)
        if not infos or not self.plex:
            return
        section, titre, base = infos
        collection = self.plex.collection(section, titre)
        if collection is None:                       # Plex n'a pas encore créé la collection
            if essai < 3:
                with self._verrou:
                    self.en_attente[("jaquette", cle)] = (time.monotonic() + 60.0 * (essai + 1), essai + 1)
            return
        self.films.pop(cle, None)
        self.films_faits.add(cle)
        if self.plex.collection_illustree(str(collection["ratingKey"])):
            return                                   # déjà illustrée (par nous ou à la main) : on n'y touche pas
        trouvee = self.jaquettes.image(base)
        if trouvee is None:
            self.etat.douteuse(f"collection « {titre} » : aucune jaquette sûre (film entier, TMDB, ThePornDB)")
            return
        octets, source = trouvee
        self.plex.illustrer_collection(str(collection["ratingKey"]), affiche(octets), f"{titre} ({source})")

    def _affiche(self, sid: str, envoyer: bool, scene: dict | None = None) -> None:
        """Garantit qu'une affiche est CHOISIE dans Plex.

        Une affiche déjà choisie (par Plex ou à la main) est respectée. Sinon : celle envoyée par stash-plex
        celle que Plex a téléchargée chez le fournisseur, puis celle envoyée par stash-plex (upload://) ; en dernier recours,
        envoi de la capture recadrée (une seule fois par scène, pour ne pas empiler les affiches)."""
        affiches = self.plex.affiches(sid)
        if affiches is None:
            return
        choisie = next((a for a in affiches if str(a.get("selected")) in ("1", "True", "true")), None)
        if choisie is not None:
            if not (self._ancienne_des_notres(choisie) or self._paysage_du_fournisseur(choisie)):
                return                               # choisie par Plex ou à la main : on n'y touche pas
            if envoyer:                              # notre ancien dessin : on envoie le nouveau à la place
                self._envoyer_et_choisir(sid, scene, force=True)
            return
        adresses = [str(a.get("ratingKey") or "") for a in affiches]
        # L'affiche envoyée par stash-plex d'abord, puis celle téléchargée chez le fournisseur si elle est en hauteur.
        choix = next((u for u in adresses if u.startswith("upload://")), None) \
            or next((str(a.get("ratingKey")) for a in affiches if str(a.get("ratingKey") or "").startswith("metadata://")
                     and not self._paysage_du_fournisseur(a)), None)
        if choix is None and envoyer:
            self._envoyer_et_choisir(sid, scene)
            return
        if choix:
            self.plex.choisir_affiche(sid, choix)

    def _paysage_du_fournisseur(self, affiche_plex: dict) -> bool:
        """Vrai si Plex a choisi une image en paysage venue du fournisseur (la capture) : tronquée en affiche."""
        if not str(affiche_plex.get("ratingKey") or "").startswith("metadata://") or not affiche_plex.get("key"):
            return False
        try:
            with Image.open(io.BytesIO(self.plex.lire(str(affiche_plex["key"])))) as im:
                return im.width > im.height
        except Exception:
            return False

    def _ancienne_des_notres(self, affiche_plex: dict) -> bool:
        """Vrai si l'affiche choisie est une affiche envoyée par stash-plex avec un dessin plus ancien."""
        if not str(affiche_plex.get("ratingKey") or "").startswith("upload://") or not affiche_plex.get("key"):
            return False
        try:
            version = version_affiche(self.plex.lire(str(affiche_plex["key"])))
        except Exception:
            return False
        return version is not None and version < VERSION_AFFICHE

    def _envoyer_et_choisir(self, sid: str, scene: dict | None, force: bool = False) -> None:
        """Envoie la capture recadrée (une fois par scène et par démarrage) et la choisit."""
        scene = scene or self.stash.scene(sid)
        capture = ((scene or {}).get("paths") or {}).get("screenshot")
        cle = f"{capture}#v{VERSION_AFFICHE}" if force else capture
        if not capture or self.affiches_envoyees.get(sid) == cle:
            return
        image, _ = self.stash.image(capture)
        self.plex.envoyer_affiche(sid, affiche(image, *self.stash.logos(scene or {})))
        self.affiches_envoyees[sid] = cle
        affiches = self.plex.affiches(sid) or []
        envoyee = next((str(a.get("ratingKey")) for a in reversed(affiches)
                        if str(a.get("ratingKey") or "").startswith("upload://")), None)
        if envoyee:
            self.plex.choisir_affiche(sid, envoyee)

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
        with self._verrou:
            self.reperes_le = self.reperes_le or time.monotonic() + 120.0
        while not self._arret.wait(0.5):
            try:
                self.traiter_dus()
                self.traiter_nuit()
                if self.reperes_le is not None and time.monotonic() >= self.reperes_le:
                    self.verifier_reperes()
            except Exception as e:                           # mémoire illisible, disque plein : le fil continue
                self.etat.erreur(f"fil de fond : {e}")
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
                    self.trier_existantes()
                except Exception as e:
                    self.etat.erreur(f"index Plex : {e}")
