"""Calcul de nuit de Bobine lancé par stash-plex (0.11.0)."""

from datetime import datetime

import httpx
import pytest

from app.nuit import Nuit, lire_heure, prochaine
from app.stash import MUT_CALCUL_BOBINE, Stash


@pytest.mark.parametrize("texte, attendu", [("03:00", (3, 0)), ("3h", (3, 0)), ("3", (3, 0)), ("23:45", (23, 45)),
                                            ("", None), ("non", None), ("25:00", None), ("3:75", None)])
def test_lire_heure(texte, attendu):
    assert lire_heure(texte) == attendu


def test_prochaine():
    assert prochaine(datetime(2026, 12, 6, 16, 0), (3, 0)) == datetime(2026, 12, 7, 3, 0)
    assert prochaine(datetime(2026, 12, 6, 2, 59), (3, 0)) == datetime(2026, 12, 6, 3, 0)
    assert prochaine(datetime(2026, 12, 6, 3, 0), (3, 0)) == datetime(2026, 12, 7, 3, 0)


def stash_qui_repond(recues, reponse=None):
    def repondre(requete: httpx.Request) -> httpx.Response:
        import json
        corps = json.loads(requete.content)
        recues.append(corps["query"])
        return httpx.Response(200, json=reponse or {"data": {"runPluginTask": "42"}})
    return Stash("http://stash.test", client=httpx.Client(transport=httpx.MockTransport(repondre)))


class Horloge:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t


def test_lance_une_fois_par_nuit():
    recues = []
    h = Horloge(datetime(2026, 12, 6, 16, 0))
    n = Nuit(stash_qui_repond(recues), (3, 0), horloge=h)
    assert not n.tour() and recues == []
    h.t = datetime(2026, 12, 7, 3, 0, 20)
    assert n.tour() and recues == [MUT_CALCUL_BOBINE]
    assert n.derniere["ok"] and n.derniere["travail"] == "42"
    assert not n.tour()                                          # pas deux fois la même nuit
    assert n.etat()["prochain"] == "2026-12-08T03:00"
    h.t = datetime(2026, 12, 8, 3, 1)
    assert n.tour() and len(recues) == 2


def test_stash_injoignable_note_l_erreur():
    s = Stash("http://stash.test", client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(502))))
    h = Horloge(datetime(2026, 12, 7, 3, 0))
    n = Nuit(s, (3, 0), horloge=Horloge(datetime(2026, 12, 6, 16, 0)))
    n.horloge = h
    assert n.tour() and n.derniere["ok"] is False and n.etat()["prochain"] == "2026-12-08T03:00"


def test_coupe():
    n = Nuit(stash_qui_repond([]), None)
    assert n.etat() == {"heure": None, "prochain": None, "dernier": None} and not n.tour()


def test_garde_fou_toujours_la_pour_les_autres_mutations():
    s = stash_qui_repond([])
    with pytest.raises(ValueError):
        s.requete('mutation { sceneDestroy(input: {id: "1"}) }')
    with pytest.raises(ValueError):
        s.requete(MUT_CALCUL_BOBINE + " ")


def test_status_montre_le_calcul_de_nuit(client):
    from tests.conftest import JETON
    corps = client[1].get("/status", headers={"X-Stash-Plex-Jeton": JETON}).json()
    assert corps["bobine_nuit"]["heure"] == "03:00" and corps["bobine_nuit"]["prochain"]
