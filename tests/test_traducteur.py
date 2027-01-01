"""Relais vers l'IA du PC : faux Ollama, aucun réseau, textes inventés."""

import json

import httpx
import pytest

from app.memoire import Memoire
from app.traducteur import DemandeRefusee, Traducteur
from tests.conftest import JETON, fabriquer
from tests.faux import FauxPlex, FauxStash


class FauxOllama:
    def __init__(self):
        self.eteints, self.appels, self.panne = set(), [], 0

    def __call__(self, requete):
        if requete.url.host in self.eteints:
            raise httpx.ConnectError("éteint")
        if requete.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "petit:7b"}, {"name": "grand:14b"}]})
        corps = json.loads(requete.content)
        self.appels.append((requete.url.host, corps))
        if self.panne:
            self.panne -= 1
            return httpx.Response(500)
        if corps["model"] == "absent":
            return httpx.Response(404)
        return httpx.Response(200, json={"message": {"content": "FR " + corps["messages"][-1]["content"]}})


def demande(n, modele="petit:7b", **autres):
    return {"cle": f"{n:032x}", "modele": modele, "consigne": "Traduis.", "texte": f"texte {n}", **autres}


@pytest.fixture
def banc(tmp_path):
    ia = FauxOllama()
    return ia, Traducteur(Memoire(str(tmp_path)), ["http://wifi.test", "http://cable.test"],
                          httpx.Client(transport=httpx.MockTransport(ia)))


def test_traduit_modele_par_modele_et_oublie_l_original(banc):
    ia, t = banc
    t.deposer([demande(1), demande(2, "grand:14b"), demande(3, json=True)])
    while t.tour():
        pass
    assert [c["model"] for _, c in ia.appels] == ["grand:14b", "petit:7b", "petit:7b"]
    assert ia.appels[2][1]["format"] == "json" and "format" not in ia.appels[1][1]
    assert t.resultats([f"{1:032x}", "inconnue"]) == {f"{1:032x}": {"etat": "fait", "texte": "FR texte 1", "secondes": 0.0}}
    assert t._lire("SELECT DISTINCT texte, consigne FROM traductions") == [("", "")]


def test_pc_eteint_rien_n_est_perdu_puis_cable(banc):
    ia, t = banc
    ia.eteints = {"wifi.test", "cable.test"}
    t.deposer([demande(1)])
    assert not t.tour(0) and t.joignable is False and not t.tour(30)
    assert t.en_attente() == 1 and ia.appels == []
    ia.eteints = {"wifi.test"}
    assert t.tour(61) and ia.appels[0][0] == "cable.test" and t.en_attente() == 0


def test_erreurs_et_modele_absent(banc):
    ia, t = banc
    ia.panne = 3
    t.deposer([demande(1)])
    for n in range(3):
        t.tour(n * 10)
    assert t.resultats([f"{1:032x}"])[f"{1:032x}"]["etat"] == "echec"
    t.deposer([demande(1)])                                    # redéposer un échec le relance
    assert t.tour(100) and t.resultats([f"{1:032x}"])[f"{1:032x}"]["etat"] == "fait"
    t.deposer([demande(1)])                                    # déjà fait : pas retraduit
    assert t.en_attente() == 0
    t.deposer([demande(2, "absent")])
    t.tour(200)
    assert "absent" in t.resultats([f"{2:032x}"])[f"{2:032x}"]["texte"]


@pytest.mark.parametrize("mauvaise", [[], [{}], [demande(1, cle="../x")], [demande(1, texte=" ")],
                                      [demande(1, texte="x" * 12001)], [demande(1)] * 201, "texte"])
def test_demandes_refusees(banc, mauvaise):
    with pytest.raises(DemandeRefusee):
        banc[1].deposer(mauvaise)


def test_portes(tmp_path):
    app, c = fabriquer(FauxStash(), FauxPlex(), donnees=str(tmp_path), ollama_url="http://wifi.test")
    app.state.traducteur.client = httpx.Client(transport=httpx.MockTransport(FauxOllama()))
    j = {"X-Stash-Plex-Jeton": JETON}
    assert c.post("/traduire", json={"demandes": [demande(1)]}).status_code == 403
    assert c.get("/traduire/etat").status_code == 403
    assert c.post("/traduire", content=b"[", headers=j).status_code == 400
    assert c.post("/traduire", json={"demandes": [{}]}, headers=j).status_code == 400
    assert c.post("/traduire", json={"demandes": [demande(1)]}, headers=j).json()["en_attente"] == 1
    assert c.get("/traduire/etat", headers=j).json()["modeles"] == ["grand:14b", "petit:7b"]
    app.state.traducteur.tour()
    r = c.post("/traduire/resultats", json={"cles": [f"{1:032x}"]}, headers=j).json()
    assert r["resultats"][f"{1:032x}"]["texte"] == "FR texte 1" and c.get("/health").json()["traductions_en_attente"] == 0


def test_disque_en_erreur_ne_retraduit_pas_sans_fin(banc):
    ia, t = banc
    t.deposer([demande(1)])
    t.memoire.base.execute("PRAGMA query_only = 1")
    assert not t.tour()
    assert not t.tour() and len(ia.appels) == 1


def test_memoire_inutilisable_coupe_seulement_la_traduction(tmp_path):
    m = Memoire(str(tmp_path))
    m.base.execute("PRAGMA query_only = 1")
    t = Traducteur(m, ["http://wifi.test"])
    assert t.coupee and t.en_attente() == 0 and not t.tour() and t.resultats(["a"]) == {}
    with pytest.raises(DemandeRefusee):
        t.deposer([demande(1)])


def test_sans_consigne_un_seul_message_et_fenetre_selon_la_longueur(banc):
    ia, t = banc
    t.deposer([demande(1, consigne=""), demande(2, texte="x" * 6000)])
    while t.tour():
        pass
    a, b = (c for _, c in ia.appels)
    assert [m["role"] for m in a["messages"]] == ["user"] and a["options"]["num_ctx"] == 4096
    assert [m["role"] for m in b["messages"]] == ["system", "user"] and b["options"]["num_ctx"] == 8192
