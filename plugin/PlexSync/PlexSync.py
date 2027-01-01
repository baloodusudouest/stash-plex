"""PlexSync 2.2 : prévient stash-plex qu'une scène, un groupe, un tag, un studio ou un performer a changé. Bibliothèque standard seulement.

Stash lance ce script à chaque Scene.Update.Post, Group.Create.Post et Group.Update.Post (2.1.0 : tag Film / Scènes,
sous-groupes d'une collection de Bobine) avec, sur l'entrée standard, un JSON
contenant la connexion au serveur et le contexte du hook. Le script ne modifie jamais Stash.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

ID_PLUGIN = "PlexSync"


def journal(niveau: str, texte: str) -> None:
    # Protocole des journaux de Stash : \x01 + niveau (t, d, i, w, e) + \x02 + message.
    sys.stderr.write(f"\x01{niveau}\x02{texte}\n")
    sys.stderr.flush()


def adresse_stash(connexion: dict) -> str:
    schema = connexion.get("Scheme", "http")
    hote = connexion.get("Host") or "localhost"
    if hote == "0.0.0.0":
        hote = "localhost"
    return f"{schema}://{hote}:{connexion.get('Port', 9999)}"


def reglages(connexion: dict) -> dict:
    """Lit les réglages du plugin dans la configuration de Stash (lecture seule)."""
    entetes = {"Content-Type": "application/json"}
    cookie = (connexion.get("SessionCookie") or {})
    if cookie.get("Name"):
        entetes["Cookie"] = f"{cookie['Name']}={cookie.get('Value', '')}"
    corps = json.dumps({"query": "query { configuration { plugins } }"}).encode()
    req = urllib.request.Request(adresse_stash(connexion) + "/graphql", data=corps, headers=entetes)
    with urllib.request.urlopen(req, timeout=10) as r:
        donnees = json.load(r)
    return ((donnees.get("data") or {}).get("configuration") or {}).get("plugins", {}).get(ID_PLUGIN) or {}


HOOKS = {"Scene.Update.Post": "scene", "Group.Create.Post": "groupe", "Group.Update.Post": "groupe",
         "Group.Destroy.Post": "groupe",
         # 2.2.0 : un nom changé ou une fusion ne déclenche jamais Scene.Update ; stash-plex compare lui-même les noms.
         "Tag.Update.Post": "reperes", "Tag.Merge.Post": "reperes", "Tag.Destroy.Post": "reperes",
         "Studio.Update.Post": "reperes", "Studio.Destroy.Post": "reperes",
         "Performer.Update.Post": "reperes", "Performer.Destroy.Post": "reperes"}


def prevenir(adresse: str, jeton: str, scene_id: str, genre: str = "scene") -> int:
    req = urllib.request.Request(f"{adresse.rstrip('/')}/stash/{genre}/{int(scene_id)}/actualiser",
                                 data=b"", method="POST", headers={"X-Stash-Plex-Jeton": jeton})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status


def prevenir_reperes(adresse: str, jeton: str) -> int:
    req = urllib.request.Request(f"{adresse.rstrip('/')}/stash/reperes/verifier", data=b"", method="POST",
                                 headers={"X-Stash-Plex-Jeton": jeton})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status


def principal(entree: dict) -> int:
    contexte = (entree.get("args") or {}).get("hookContext") or {}
    genre = HOOKS.get(contexte.get("type") or "")
    if not genre or (genre != "reperes" and not contexte.get("id")):
        journal("d", "PlexSync : rien à faire")
        return 0
    r = reglages(entree.get("server_connection") or {})
    if not r.get("adresse") or not r.get("jeton"):
        journal("w", "PlexSync : adresse ou jeton de stash-plex manquant (Réglages › Plugins)")
        return 0
    try:
        if genre == "reperes":
            statut = prevenir_reperes(r["adresse"], r["jeton"])
            journal("i", f"PlexSync : {contexte['type']} signalé à stash-plex ({statut})")
            return 0
        if genre == "scene":
            statut = prevenir(r["adresse"], r["jeton"], str(contexte["id"]))
        else:
            statut = prevenir(r["adresse"], r["jeton"], str(contexte["id"]), genre)
        libelle = "scène" if genre == "scene" else "groupe"
        journal("i", f"PlexSync : {libelle} {contexte['id']} signalé à stash-plex ({statut})")
    except urllib.error.HTTPError as e:
        journal("e", f"PlexSync : stash-plex a refusé ({e.code})")
    except (urllib.error.URLError, OSError) as e:
        journal("e", f"PlexSync : stash-plex injoignable ({e})")
    return 0


if __name__ == "__main__":
    principal(json.loads(sys.stdin.read() or "{}"))
    print(json.dumps({"output": "ok"}))
