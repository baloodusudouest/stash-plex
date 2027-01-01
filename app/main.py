"""Application FastAPI : fournisseur de métadonnées Plex + porte de PlexSync."""

from __future__ import annotations

import hmac
import json
import logging
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool

from . import __version__
from .affiche import affiche
from .config import IDENTIFIANT, Reglages
from .fiche import conteneur, fiche, scene_de_cle
from .memoire import Memoire
from .nuit import Nuit, lire_heure
from .photos import Photos
from .plex import Plex
from .stash import Stash, StashInjoignable
from .traducteur import DemandeRefusee, Traducteur
from .travaux import Etat, Travaux

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
# httpx écrit chaque adresse appelée en INFO, paramètres compris : la clé de TMDB passe dans l'adresse
# (api_key=…). On ne garde que ses avertissements : aucune clé dans le journal du conteneur.
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
journal = logging.getLogger("stash-plex")


def _nom_fichier(chemin: str) -> str:
    return (chemin or "").replace("\\", "/").rsplit("/", 1)[-1]


def creer_app(reglages: Reglages | None = None, stash: Stash | None = None, plex: Plex | None = None,
              fil_de_fond: bool = True, photos: Photos | None = None,
              traducteur: Traducteur | None = None) -> FastAPI:
    reglages = reglages or Reglages.depuis_environnement()
    stash = stash or Stash(reglages.stash_url, reglages.stash_cle, cache_secondes=reglages.cache_secondes)
    if plex is None and reglages.plex_actif:
        plex = Plex(reglages.plex_url, reglages.plex_jeton, reglages.lecture_seule)
    photos = photos or Photos(stash, actif=reglages.photos_acteurs)
    etat = Etat()
    memoire = Memoire(reglages.donnees)
    travaux = Travaux(reglages, stash, plex, etat, photos=photos, memoire=memoire)
    traducteur = traducteur or Traducteur(memoire, [reglages.ollama_url, reglages.ollama_secours])
    nuit = Nuit(stash, lire_heure(reglages.bobine_heure))

    def _index_au_demarrage() -> None:
        try:
            stash.construire_noms()
        except Exception as e:
            etat.erreur(f"index des noms de Stash au démarrage : {e}")
        if plex:
            try:
                plex.construire_index()
                travaux.trier_existantes()           # ordre de l'onglet Collections pour celles déjà créées
            except Exception as e:
                etat.erreur(f"index Plex au démarrage : {e}")

    @asynccontextmanager
    async def vie(_app: FastAPI):
        if fil_de_fond:
            threading.Thread(target=_index_au_demarrage, daemon=True).start()
            travaux.reprendre()
            travaux.demarrer()
            nuit.demarrer()
            traducteur.demarrer()
        yield
        travaux.arreter()
        nuit.arreter()
        traducteur.arreter()

    app = FastAPI(title="stash-plex", version=__version__, lifespan=vie, docs_url=None, redoc_url=None)
    app.state.traducteur = traducteur
    app.state.travaux, app.state.etat, app.state.plex, app.state.nuit = travaux, etat, plex, nuit

    def _verifier_jeton(jeton: str | None) -> None:
        if not reglages.jeton or not jeton or not hmac.compare_digest(jeton.encode(), reglages.jeton.encode()):
            raise HTTPException(status_code=403, detail="jeton refusé")

    # -- Plex : déclaration du fournisseur ----------------------------------------------------
    @app.get("/")
    def declaration():
        return {"MediaProvider": {
            "identifier": IDENTIFIANT,
            "title": "Stash (stash-plex)",
            "version": __version__,
            "Types": [{"type": 1, "Scheme": [{"scheme": IDENTIFIANT}]}],
            "Feature": [{"type": "metadata", "key": "/library/metadata"},
                        {"type": "match", "key": "/library/metadata/matches"}],
        }}

    # -- Plex : correspondance ------------------------------------------------------------------
    @app.post("/library/metadata/matches")
    async def correspondance(request: Request):
        try:
            corps = await request.json()
        except ValueError:
            corps = {}
        nom = _nom_fichier(corps.get("filename") or "")
        if not nom:
            return conteneur([])
        try:
            scenes = stash.scenes_par_nom(nom)
        except StashInjoignable as e:
            etat.erreur(f"correspondance : Stash injoignable ({e})")
            raise HTTPException(status_code=503, detail="Stash injoignable")
        if len(scenes) != 1:
            etat.douteuse(f"{len(scenes)} scène(s) pour le fichier « {nom} »")
            return conteneur([])
        m = fiche(scenes[0], reglages)
        for element in (corps.get("excludeElements") or "").split(","):
            m.pop(element.strip(), None)
        return conteneur([m])

    # -- Plex : fiche ------------------------------------------------------------------------------
    @app.get("/library/metadata/{rating_key}")
    def metadonnees(rating_key: str):
        sid = scene_de_cle(rating_key)
        if sid is None:
            raise HTTPException(status_code=404, detail="clé inconnue")
        try:
            scene = stash.scene(sid)
        except StashInjoignable as e:
            etat.erreur(f"fiche {sid} : Stash injoignable ({e})")
            raise HTTPException(status_code=503, detail="Stash injoignable")
        if not scene:
            raise HTTPException(status_code=404, detail="scène absente de Stash")
        etat.fiches_servies += 1
        reponse = conteneur([fiche(scene, reglages, photos.pour_scene(scene))])
        travaux.fiche_servie(sid)
        return reponse

    @app.get("/library/metadata/{rating_key}/extras")
    def extras(rating_key: str):
        return conteneur([])

    # -- images (identifiants numériques seulement) -------------------------------------------------
    def _capture(scene_id: int, avec_scene: bool = False):
        # Ces adresses ne servent que si STASH_PLEX_ADRESSE est remplie (images proposées à Plex) ;
        # sinon elles restent fermées : personne sur le réseau ne lit les captures par ce biais.
        if not reglages.adresse:
            raise HTTPException(status_code=404, detail="images désactivées")
        try:
            scene = stash.scene(str(scene_id))
            url = ((scene or {}).get("paths") or {}).get("screenshot")
            if not url:
                raise HTTPException(status_code=404, detail="pas de capture")
            octets = stash.image(url)[0]
            return (octets, scene) if avec_scene else octets
        except StashInjoignable:
            raise HTTPException(status_code=503, detail="Stash injoignable")

    @app.get("/stash/scene/{scene_id}/capture")
    def capture(scene_id: int):
        return Response(_capture(scene_id), media_type="image/jpeg")

    @app.get("/stash/scene/{scene_id}/affiche")
    def affiche_2_3(scene_id: int):
        octets, scene = _capture(scene_id, avec_scene=True)
        return Response(affiche(octets, *stash.logos(scene)), media_type="image/jpeg")

    # -- PlexSync -------------------------------------------------------------------------------------
    @app.post("/stash/scene/{scene_id}/actualiser", status_code=202)
    def actualiser(scene_id: int, x_stash_plex_jeton: str | None = Header(default=None)):
        _verifier_jeton(x_stash_plex_jeton)
        travaux.actualiser(str(scene_id))
        return {"ok": True, "scene": scene_id, "dans": reglages.delai_regroupement}

    @app.post("/stash/groupe/{groupe_id}/actualiser", status_code=202)
    def actualiser_groupe(groupe_id: int, x_stash_plex_jeton: str | None = Header(default=None)):
        """Groupe modifié dans Stash (tag Film / Scènes, sous-groupes d'une collection, nom) : ses scènes et celles de
        ses sous-groupes sont actualisées dans Plex (I4 d'Ultron)."""
        _verifier_jeton(x_stash_plex_jeton)
        ids, existe = stash.scenes_du_groupe(str(groupe_id))
        n = travaux.groupe_modifie(str(groupe_id), ids, existe)
        return {"ok": True, "groupe": groupe_id, "scenes": n, "dans": reglages.delai_regroupement}

    @app.post("/stash/reperes/verifier", status_code=202)
    def verifier_reperes(x_stash_plex_jeton: str | None = Header(default=None)):
        """Tag, studio ou performer modifié, fusionné ou supprimé dans Stash : les noms sont comparés au dernier
        relevé 30 s après le dernier signal, et les scènes touchées sont actualisées dans Plex."""
        _verifier_jeton(x_stash_plex_jeton)
        travaux.demander_reperes()
        return {"ok": True}

    @app.post("/stash/affiches/revoir", status_code=202)
    def revoir_affiches(x_stash_plex_jeton: str | None = Header(default=None)):
        """Après un changement de dessin : revoit toutes les affiches sans attendre Plex (une par seconde)."""
        _verifier_jeton(x_stash_plex_jeton)
        return {"ok": True, "scenes": travaux.revoir_affiches()}

    # -- traduction (relais vers l'IA du PC, pour le plugin Générique) ------------------------------
    async def _corps(request: Request) -> dict:
        octets = b""
        async for morceau in request.stream():
            octets += morceau
            if len(octets) > 8_000_000:
                raise HTTPException(status_code=413, detail="demande trop grosse")
        try:
            corps = json.loads(octets or b"{}")
        except ValueError:
            corps = None
        if not isinstance(corps, dict):
            raise HTTPException(status_code=400, detail="JSON illisible")
        return corps

    @app.post("/traduire", status_code=202)
    async def traduire(request: Request, x_stash_plex_jeton: str | None = Header(default=None)):
        """Dépose des textes ({cle, modele, consigne, texte, json}) ; traduits en fond, dans l'ordre des modèles."""
        _verifier_jeton(x_stash_plex_jeton)
        try:
            return await run_in_threadpool(traducteur.deposer, (await _corps(request)).get("demandes"))
        except DemandeRefusee as e:
            raise HTTPException(status_code=400, detail=str(e)) from None

    @app.post("/traduire/resultats")
    async def traductions(request: Request, x_stash_plex_jeton: str | None = Header(default=None)):
        _verifier_jeton(x_stash_plex_jeton)
        cles = (await _corps(request)).get("cles")
        return {"resultats": await run_in_threadpool(traducteur.resultats, cles if isinstance(cles, list) else []),
                "en_attente": traducteur.en_attente(), "ia_joignable": traducteur.joignable}

    @app.get("/traduire/etat")
    def etat_traduction(x_stash_plex_jeton: str | None = Header(default=None)):
        _verifier_jeton(x_stash_plex_jeton)
        modeles = traducteur.modeles()
        return {"configuree": bool(traducteur.urls), "ia_joignable": traducteur.joignable, "modeles": modeles,
                "en_attente": traducteur.en_attente()}

    # -- suivi --------------------------------------------------------------------------------------------
    @app.get("/health")
    def sante():
        return {"ok": True, "version": __version__,
                "scenes_indexees": len(plex.index) if plex else 0,
                "noms_stash": len(stash.noms or {}),
                "file": travaux.taille, "file_nuit": memoire.file_taille("nuit"), "memoire_durable": memoire.durable,
                "traductions_en_attente": traducteur.en_attente(), "ia_joignable": traducteur.joignable,
                "a_relire": len(travaux.envoyees), "noms_de_stash": travaux.reperes.dernier if travaux.reperes else {},
                "fiches_servies": etat.fiches_servies, "erreurs": etat.erreurs}

    @app.get("/status")
    def statut(x_stash_plex_jeton: str | None = Header(default=None)):
        _verifier_jeton(x_stash_plex_jeton)
        return {"version": __version__, "lecture_seule": reglages.lecture_seule,
                "plex_configure": bool(plex), "scenes_indexees": len(plex.index) if plex else 0,
                "noms_stash": len(stash.noms or {}),
                "file": travaux.taille, "fiches_servies": etat.fiches_servies, "erreurs": etat.erreurs,
                "derniere_erreur": etat.derniere_erreur, "correspondances_douteuses": list(etat.douteuses),
                "films_regroupes": {"traites": len(travaux.films_faits), "en_attente": len(travaux.films),
                                    "jaquettes": dict(sorted({src: list(travaux.jaquettes.trouvees.values()).count(src)
                                                              for src in set(travaux.jaquettes.trouvees.values())}.items()))},
                "photos_acteurs": {"actif": photos.actif, "en_cache": len(photos.cache),
                                   "trouvees": sum(1 for v in photos.cache.values() if v[1]),
                                   "demandes": photos.demandes, "echecs": photos.echecs},
                "bobine_nuit": nuit.etat(),
                "memoire": {"durable": memoire.durable, "raison": memoire.raison,
                            "file_nuit": memoire.file_taille("nuit"), "plage": reglages.nuit if travaux.plage else None,
                            "retraits_en_attente": memoire.retraits_nombre()},
                "noms_de_stash": travaux.reperes.dernier if travaux.reperes else {},
                "ecritures": list(plex.ecritures[-50:]) if plex else []}

    return app
