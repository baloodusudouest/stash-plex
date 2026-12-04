"""Photos des performers depuis les stash-box (StashDB, ThePornDB) : adresses publiques, seules acceptées par Plex.

Mesuré sur une vraie installation (04/12/2026) : le transcodeur photo de Plex refuse toute adresse privée
(réseau local, Tailscale) dans `Role.thumb` ; il accepte les adresses Internet. Stash garde les photos chez lui
(adresse locale), mais les performers reliés à une stash-box y ont une photo publique.

Les clés des stash-box sont lues dans la configuration de Stash (jamais écrites dans un journal ni dans /status).
Une seule requête par stash-box et par fiche (alias GraphQL), délai court : une stash-box lente ne retarde pas Plex
de plus de quelques secondes, et un échec donne simplement des rôles sans photo.
"""

from __future__ import annotations

import logging
import re
import time

import httpx

from .stash import Stash

journal = logging.getLogger("stash-plex.photos")

ORDRE_PREFERE = ("stashdb.org", "theporndb.net")   # StashDB d'abord, puis ThePornDB, puis les autres
DUREE_TROUVEE = 7 * 86400
DUREE_ABSENTE = 86400
DUREE_BOITES = 3600
MOTIF_ID = re.compile(r"^[A-Za-z0-9-]{1,64}$")


def _rang(endpoint: str) -> int:
    for i, nom in enumerate(ORDRE_PREFERE):
        if nom in endpoint:
            return i
    return len(ORDRE_PREFERE)


def choisir_image(images: list[dict]) -> str | None:
    """Une photo en hauteur de préférence (format des rôles de Plex), sinon la première."""
    images = [i for i in images or [] if str(i.get("url") or "").startswith("https://")]
    portrait = [i for i in images if (i.get("height") or 0) >= (i.get("width") or 0) > 0]
    choisie = (portrait or images or [None])[0]
    return choisie["url"] if choisie else None


class Photos:
    def __init__(self, stash: Stash, client: httpx.Client | None = None, actif: bool = True):
        self.stash = stash
        self.client = client or httpx.Client(timeout=4)
        self.actif = actif
        self.cache: dict[tuple[str, str], tuple[float, str | None]] = {}
        self._boites: tuple[float, list[tuple[str, str]]] = (0.0, [])
        self.demandes = 0
        self.echecs = 0

    def boites(self) -> list[tuple[str, str]]:
        """(adresse, clé) des stash-box configurées dans Stash, dans l'ordre de préférence."""
        lu_a, valeur = self._boites
        if time.monotonic() - lu_a < DUREE_BOITES and lu_a:
            return valeur
        donnees = self.stash.requete("query StashBoxes { configuration { general { stashBoxes { endpoint api_key } } } }")
        liste = (((donnees.get("configuration") or {}).get("general") or {}).get("stashBoxes")) or []
        valeur = sorted(((b["endpoint"], b.get("api_key") or "") for b in liste
                         if str(b.get("endpoint") or "").startswith("https://")), key=lambda b: _rang(b[0]))
        self._boites = (time.monotonic(), valeur)
        return valeur

    def _en_cache(self, endpoint: str, stash_id: str) -> tuple[bool, str | None]:
        v = self.cache.get((endpoint, stash_id))
        if not v:
            return False, None
        duree = DUREE_TROUVEE if v[1] else DUREE_ABSENTE
        return (time.monotonic() - v[0] < duree), v[1]

    def _demander(self, endpoint: str, cle: str, ids: list[str]) -> None:
        """Une requête pour plusieurs performers d'une même stash-box (alias p0, p1…)."""
        ids = [i for i in ids if MOTIF_ID.match(i)]
        if not ids:
            return
        morceaux = " ".join(f'p{n}: findPerformer(id: "{i}") {{ images {{ url width height }} }}' for n, i in enumerate(ids))
        self.demandes += 1
        try:
            r = self.client.post(endpoint, json={"query": "query { " + morceaux + " }"},
                                 headers={"ApiKey": cle, "Content-Type": "application/json"})
            r.raise_for_status()
            donnees = r.json().get("data") or {}
        except (httpx.HTTPError, ValueError) as e:
            self.echecs += 1
            journal.warning("stash-box %s injoignable : %s", endpoint.split("/")[2], type(e).__name__)
            return   # rien en cache : nouvel essai à la prochaine fiche
        maintenant = time.monotonic()
        for n, i in enumerate(ids):
            performer = donnees.get(f"p{n}") or {}
            self.cache[(endpoint, i)] = (maintenant, choisir_image(performer.get("images") or []))

    def pour_scene(self, scene: dict) -> dict[str, str]:
        """Identifiant Stash du performer → adresse publique de sa photo (absents : pas de photo)."""
        if not self.actif:
            return {}
        performers = scene.get("performers") or []
        if not any(p.get("stash_ids") for p in performers):
            return {}
        try:
            boites = self.boites()
        except Exception as e:   # Stash muet : la fiche part sans photos
            journal.warning("configuration de Stash illisible : %s", type(e).__name__)
            return {}
        ordre = {b[0]: n for n, b in enumerate(boites)}
        a_demander: dict[str, list[str]] = {}
        for p in performers:
            for s in p.get("stash_ids") or []:
                ep, sid = s.get("endpoint"), str(s.get("stash_id") or "")
                if ep in ordre and not self._en_cache(ep, sid)[0]:
                    a_demander.setdefault(ep, []).append(sid)
        for ep, cle in boites:
            if a_demander.get(ep):
                self._demander(ep, cle, list(dict.fromkeys(a_demander[ep])))
        resultat: dict[str, str] = {}
        for p in performers:
            liens = sorted((s for s in p.get("stash_ids") or [] if s.get("endpoint") in ordre),
                           key=lambda s: ordre[s["endpoint"]])
            for s in liens:
                ok, url = self._en_cache(s["endpoint"], str(s.get("stash_id") or ""))
                if ok and url:
                    resultat[str(p["id"])] = url
                    break
        return resultat
