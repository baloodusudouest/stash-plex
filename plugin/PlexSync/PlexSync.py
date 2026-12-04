"""PlexSync 2 : prévient stash-plex qu'une scène a changé. Bibliothèque standard seulement.

Stash lance ce script à chaque Scene.Update.Post avec, sur l'entrée standard, un JSON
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


def prevenir(adresse: str, jeton: str, scene_id: str) -> int:
    req = urllib.request.Request(f"{adresse.rstrip('/')}/stash/scene/{int(scene_id)}/actualiser",
                                 data=b"", method="POST", headers={"X-Stash-Plex-Jeton": jeton})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status


def principal(entree: dict) -> int:
    contexte = (entree.get("args") or {}).get("hookContext") or {}
    if contexte.get("type") != "Scene.Update.Post" or not contexte.get("id"):
        journal("d", "PlexSync : rien à faire")
        return 0
    r = reglages(entree.get("server_connection") or {})
    if not r.get("adresse") or not r.get("jeton"):
        journal("w", "PlexSync : adresse ou jeton de stash-plex manquant (Réglages › Plugins)")
        return 0
    try:
        statut = prevenir(r["adresse"], r["jeton"], str(contexte["id"]))
        journal("i", f"PlexSync : scène {contexte['id']} signalée à stash-plex ({statut})")
    except urllib.error.HTTPError as e:
        journal("e", f"PlexSync : stash-plex a refusé ({e.code})")
    except (urllib.error.URLError, OSError) as e:
        journal("e", f"PlexSync : stash-plex injoignable ({e})")
    return 0


if __name__ == "__main__":
    principal(json.loads(sys.stdin.read() or "{}"))
    print(json.dumps({"output": "ok"}))
