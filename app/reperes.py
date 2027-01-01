"""Ce qui a changé dans Stash sans prévenir : tags, studios et performers renommés, fusionnés, supprimés, ou studios
changés de réseau.

Stash n'envoie « Scene.Update » dans aucun de ces cas (et rien du tout pour une fusion de performers). stash-plex
compare donc les noms de Stash à son dernier relevé, puis demande l'actualisation des seules scènes touchées et retient
les titres de collections devenus faux. Il ne fait que lire Stash."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field

from .config import Reglages
from .memoire import cle_titre

journal = logging.getLogger("stash-plex.reperes")
GENRES = ("tag", "studio", "performer")
FILTRES = (("tag", "genre"), ("performer", "actor"))    # fiche de Stash → filtre de Plex
RAPPROCHEMENT = "noms de Plex rapprochés de Stash"


@dataclass
class Changements:
    renommes: dict[str, set[str]] = field(default_factory=lambda: {g: set() for g in GENRES})
    supprimes: list[tuple[str, str]] = field(default_factory=list)          # (genre, ancien nom)
    reseaux: dict[str, str] = field(default_factory=dict)                   # studio → ancien titre « Studio: … »
    anciens: list[str] = field(default_factory=list)                        # titres de collections devenus faux

    def __bool__(self) -> bool:
        return bool(any(self.renommes.values()) or self.supprimes or self.reseaux)


def titres(genre: str, v: dict, est_reseau: bool, r: Reglages) -> list[str]:
    """Titres de collections que stash-plex tire d'une fiche (tags et performers : favoris seulement ; « Studio: »
    seulement pour un réseau, ou un site sans réseau)."""
    if genre == "studio":
        return [r.prefixe_site + v["nom"]] + ([r.prefixe_studio + v["nom"]] if est_reseau or not v["parent_id"] else [])
    if not v["favori"]:
        return []
    return [(r.prefixe_tag if genre == "tag" else r.prefixe_performer) + v["nom"]]


def comparer(avant: dict[tuple[str, str], dict], apres: dict[tuple[str, str], dict], r: Reglages) -> Changements:
    c = Changements()
    reseaux = {v["parent_id"] for v in avant.values() if v["parent_id"]}
    for (genre, ident), vieux in avant.items():
        neuf = apres.get((genre, ident))
        if neuf is None:
            c.supprimes.append((genre, vieux["nom"]))
        elif neuf["nom"] != vieux["nom"]:
            c.renommes[genre].add(ident)
        if neuf is None or neuf["nom"] != vieux["nom"]:
            c.anciens += titres(genre, vieux, genre == "studio" and ident in reseaux, r)
        if neuf and genre == "studio" and neuf["parent_id"] != vieux["parent_id"]:
            c.reseaux[ident] = r.prefixe_studio + (vieux["parent_nom"] or vieux["nom"])
    return c


def heritiers(genre: str, nom: str, alias: dict[tuple[str, str], list[str]]) -> set[str]:
    """Fiches qui portent maintenant l'ancien nom en alias : là où une fusion a envoyé les scènes."""
    voulu = cle_titre(nom)
    return {i for (g, i), liste in alias.items() if g == genre and any(cle_titre(a) == voulu for a in liste)}


class Reperes:
    def __init__(self, reglages: Reglages, stash, plex, memoire):
        self.reglages, self.stash, self.plex, self.memoire = reglages, stash, plex, memoire
        self.dernier: dict = {}

    def verifier(self, nuit_si: Callable[[int], bool]) -> list[str]:
        """Compare, enregistre, et rend les scènes à actualiser tout de suite (`nuit_si(nombre)` vrai : elles sont
        gardées pour la nuit et la liste est vide). Une panne de Stash ou de Plex lève une erreur AVANT tout
        enregistrement : la comparaison sera refaite."""
        avant = self.memoire.reperes()
        releve, alias = self.stash.releve()
        for genre in GENRES:
            if any(g == genre for g, _ in avant) and not any(g == genre for g, _ in releve):
                raise ValueError(f"Stash ne rend plus aucun {genre} : comparaison refusée")
        c = comparer(avant, releve, self.reglages)               # premier relevé : rien à comparer
        scenes, retraits = self._scenes(c, alias) if c else ([], [])
        rapprocher = not self.memoire.marque(RAPPROCHEMENT)
        perimes = 0
        if rapprocher:
            # Une seule fois : un nom changé avant le premier relevé est déjà la référence. Plex, lui, garde l'ancien.
            inconnus = self._perimees_dans_plex(releve)
            perimes = len(inconnus)
            scenes = self._ranger(set(scenes) | inconnus)
        en_nuit = nuit_si(len(scenes))
        self.dernier = {"renommes": {g: len(v) for g, v in c.renommes.items()}, "supprimes": len(c.supprimes),
                        "reseaux": len(c.reseaux), "scenes": len(scenes), "nuit": bool(scenes and en_nuit)}
        if not avant:
            self.dernier["premier"] = True
        if rapprocher:
            self.dernier["perimees_dans_plex"] = perimes
        if c or rapprocher:
            journal.info("noms de Stash (%d fiches) : %s", len(releve), self.dernier)
        if self.reglages.lecture_seule:                       # rien n'est consommé : ce sera fait une fois l'écriture permise
            if not avant:
                self.memoire.valider(releve, [], "actualiser", [])
            return []
        self.memoire.valider(releve, retraits, "nuit" if en_nuit else "actualiser", scenes,
                             marque=RAPPROCHEMENT if rapprocher else "")
        return [] if en_nuit else scenes

    def _ranger(self, scenes: set[str]) -> list[str]:
        connues = self.plex.index
        return sorted((s for s in scenes if s in connues), key=lambda s: (len(s), s))

    def _perimees_dans_plex(self, releve: dict[tuple[str, str], dict]) -> set[str]:
        """Scènes dont Plex montre un genre ou un acteur qui n'existe plus dans Stash. Relecture seulement : les
        collections ne sont pas touchées, rien ne dit qui a posé une collection au nom inconnu."""
        res: set[str] = set()
        for genre, filtre in FILTRES:
            vivants = {v["nom"].strip().casefold() for (g, _), v in releve.items() if g == genre}
            inconnus = {n for n in self.plex.noms_connus(filtre) if n.strip().casefold() not in vivants}
            if inconnus:
                res |= self.plex.scenes_par_noms(filtre, inconnus)
        return res

    def _scenes(self, c: Changements, alias: dict) -> tuple[list[str], list[tuple[str, str]]]:
        """(scènes à actualiser, collections à retirer : (scène, titre)). Les retraits sont les vidéos qui SONT dans
        l'ancienne collection au moment du changement : une collection faite plus tard sous ce nom n'est pas visée."""
        ids = {g: set(v) for g, v in c.renommes.items()}
        orphelins: dict[str, set[str]] = {"tag": set(), "performer": set()}
        for genre, nom in c.supprimes:
            suite = heritiers(genre, nom, alias)
            ids[genre] |= suite
            if not suite and genre in orphelins:
                orphelins[genre].add(nom)
        trouvees: set[str] = set()
        for genre in GENRES:
            if ids[genre]:                                # studio : ses sites aussi (collection du réseau)
                trouvees |= set(self.stash.scenes_des_fiches(genre, sorted(ids[genre]), 1 if genre == "studio" else 0))
        retraits = {(s, t) for t in dict.fromkeys(c.anciens) for s in self.plex.scenes_de_collection(t)}
        for studio, titre in c.reseaux.items():           # le site seulement : le réseau garde ses autres sites
            du_site = set(self.stash.scenes_des_fiches("studio", [studio], 0))
            trouvees |= du_site
            retraits |= {(s, titre) for s in self.plex.scenes_de_collection(titre) & du_site}
        # Supprimés sans suite : Plex dit lui-même quelles vidéos portent encore le nom.
        for genre, filtre in FILTRES:
            if orphelins[genre]:
                trouvees |= self.plex.scenes_par_noms(filtre, orphelins[genre])
        trouvees |= {s for s, _ in retraits}
        return self._ranger(trouvees), sorted(retraits)
