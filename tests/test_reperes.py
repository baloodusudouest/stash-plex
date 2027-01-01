"""Noms changés dans Stash (0.14.0) : comparaison, retrait ciblé, file de nuit, mémoire sur disque. Noms inventés."""

import copy
from datetime import datetime

import pytest

from app.config import Reglages
from app.memoire import Memoire
from app.nuit import dans_plage, lire_plage
from app.reperes import comparer, titres
from tests.conftest import JETON, fabriquer
from tests.faux import FauxPlex, FauxStash, scene

INFINI = float("inf")


def releve(**autres):
    r = {"tags": [{"id": "1", "name": "Tag Un", "aliases": [], "favorite": False},
                  {"id": "2", "name": "Tag Deux", "aliases": [], "favorite": True}],
         "studios": [{"id": "10", "name": "Site Test", "aliases": [], "parent_studio": {"id": "11", "name": "Réseau Test"}},
                     {"id": "11", "name": "Réseau Test", "aliases": [], "parent_studio": None}],
         "performers": [{"id": "7", "name": "Personne Sept", "alias_list": [], "favorite": True},
                        {"id": "8", "name": "Personne Huit", "alias_list": [], "favorite": False}]}
    r.update(autres)
    return r


@pytest.fixture
def banc(tmp_path):
    def faire(n=2, **reglages):
        stash = FauxStash([scene(str(i), f"f{i}.mp4") for i in range(1, n + 1)])
        stash.releve = releve()
        plex = FauxPlex({str(100 + i): str(i) for i in range(1, n + 1)})
        app, c = fabriquer(stash, plex, films=False, donnees=str(tmp_path), **reglages)
        app.state.plex.construire_index()
        t = app.state.travaux
        poser(app, c, n)
        t.verifier_reperes()                                  # premier relevé
        return stash, plex, app, c, t
    return faire


def poser(app, c, n):
    for i in range(1, n + 1):
        app.state.travaux.stash.oublier(str(i))
        c.get(f"/library/metadata/stash-{i}")
    for _ in range(4):
        app.state.travaux.traiter_dus(INFINI)


def rafraichies(plex):
    return [a[1].split("/")[3] for a in plex.appels if a[1].endswith("/refresh")]


def renommer(stash, genre, ident, nom):
    cle = {"tag": "tags", "studio": "studios", "performer": "performers"}[genre]
    next(x for x in stash.releve[cle] if x["id"] == ident)["name"] = nom
    for st in stash.releve["studios"]:
        if genre == "studio" and (st["parent_studio"] or {}).get("id") == ident:
            st["parent_studio"] = {"id": ident, "name": nom}
    for s in stash.scenes:
        for x in s["tags"] if genre == "tag" else s["performers"] if genre == "performer" else \
                [s["studio"], s["studio"]["parent_studio"]]:
            if x and x["id"] == ident:
                x["name"] = nom


def test_premier_releve_ne_touche_a_rien(banc):
    _, plex, _, _, t = banc()
    assert t.reperes.dernier["premier"] and rafraichies(plex) == []
    assert t.verifier_reperes() == 0 and t.memoire.retraits_nombre() == 0


def test_tag_non_favori_renomme_actualise_ses_scenes(banc):
    stash, plex, _, _, t = banc()
    stash.scenes[1]["tags"] = [{"id": "2", "name": "Tag Deux"}]       # la scène 2 n'a pas le tag 1
    renommer(stash, "tag", "1", "Étiquette Une")
    assert t.verifier_reperes() == 1
    t.traiter_dus(INFINI)
    assert rafraichies(plex) == ["101"]
    assert t.memoire.retraits_nombre() == 0                            # pas favori : aucune collection à retirer


def test_nom_change_avant_le_premier_releve(tmp_path):
    """Vu par Julien le 01/01/2027 : tag renommé juste après l'installation de la 0.14.0, rien ne bougeait dans Plex.
    Plex lui-même dit quels noms n'existent plus dans Stash."""
    stash = FauxStash([scene(str(i), f"f{i}.mp4") for i in (1, 2, 3)])
    stash.releve = releve()
    plex = FauxPlex({"101": "1", "102": "2", "103": "3"})
    plex.genres = {"Ancien Nom": ["101"], "tag un": ["101", "102", "103"]}
    plex.acteurs = {"Personne Sept": ["102"], "Ancienne Personne": ["103"]}
    app, _ = fabriquer(stash, plex, films=False, donnees=str(tmp_path))
    app.state.plex.construire_index()
    t = app.state.travaux
    assert t.verifier_reperes() == 2
    t.traiter_dus(INFINI)
    assert rafraichies(plex) == ["101", "103"]
    plex.appels.clear()
    assert t.verifier_reperes() == 0                                  # une seule fois
    assert not any(a[1].endswith(("/genre", "/actor")) for a in plex.appels)


def test_rapprochement_aussi_apres_une_mise_a_jour_depuis_la_0_14_0(banc):
    """Le relevé de la 0.14.0 existe déjà, avec le nouveau nom : le rapprochement se fait quand même une fois."""
    _, plex, _, _, t = banc()
    with t.memoire.base:
        t.memoire.base.execute("DELETE FROM marques")
    plex.genres = {"Ancien Nom": ["102"]}
    plex.en_panne = True
    assert t.verifier_reperes() == 0                                  # Plex arrêté : rien de coché
    plex.en_panne = False
    assert t.verifier_reperes() == 1


def test_reseau_renomme_retire_l_ancienne_collection(banc):
    stash, plex, app, c, t = banc()
    a_la_main = plex.collections["Studio: Ma Sélection"] = "4990"
    plex.membres["4990"] = ["101"]
    vieux = plex.collections["Studio: Réseau Test"]
    renommer(stash, "studio", "11", "Réseau Neuf")
    assert t.verifier_reperes() == 2                                  # les scènes des sites du réseau
    poser(app, c, 2)
    assert plex.membres[vieux] == [] and plex.membres[plex.collections["Studio: Réseau Neuf"]] == ["101", "102"]
    assert plex.membres[plex.collections["Site: Site Test"]] == ["101", "102"]
    assert plex.membres[a_la_main] == ["101"]                         # posée à la main : jamais touchée


def test_site_change_de_reseau_sans_toucher_les_autres(banc):
    stash, plex, app, c, t = banc()
    autre = {"id": "12", "name": "Autre Site", "parent_studio": {"id": "11", "name": "Réseau Test"}}
    stash.releve["studios"].append({**autre, "aliases": []})
    stash.scenes[1]["studio"] = copy.deepcopy(autre)
    poser(app, c, 2)
    t.verifier_reperes()
    neuf = {"id": "13", "name": "Réseau Bis"}
    stash.releve["studios"].append({**neuf, "aliases": [], "parent_studio": None})
    stash.releve["studios"][0]["parent_studio"] = neuf
    stash.scenes[0]["studio"]["parent_studio"] = neuf
    assert t.verifier_reperes() == 1
    poser(app, c, 2)
    assert plex.membres[plex.collections["Studio: Réseau Test"]] == ["102"]
    assert "101" in plex.membres[plex.collections["Studio: Réseau Bis"]]


def test_performers_fusionnes_sans_signal_de_stash(banc):
    stash, plex, app, c, t = banc()
    vieux = plex.collections["Performer: Personne Sept"]
    stash.releve["performers"] = [{"id": "8", "name": "Personne Huit", "alias_list": ["Personne Sept"], "favorite": False}]
    for s in stash.scenes:
        s["performers"] = [{"id": "8", "name": "Personne Huit", "stash_ids": []}]
    assert t.verifier_reperes() == 2
    poser(app, c, 2)
    assert plex.membres[vieux] == []


def test_tag_supprime_retrouve_par_plex(banc):
    stash, plex, _, _, t = banc()
    stash.releve["tags"] = stash.releve["tags"][1:]                   # supprimé : plus aucune scène de Stash ne le porte
    for s in stash.scenes:
        s["tags"] = s["tags"][1:]
    plex.genres = {"Autre": ["101"], "tag un": ["102"]}
    assert t.verifier_reperes() == 1
    t.traiter_dus(INFINI)
    assert rafraichies(plex) == ["102"]


def test_collection_faite_a_la_main_apres_une_suppression(banc):
    """C2 d'Ultron : un tag favori supprimé, puis une collection du même nom faite à la main."""
    stash, plex, app, c, t = banc()
    stash.releve["tags"].pop(1)
    for s in stash.scenes:
        s["tags"] = s["tags"][:1]
    assert t.verifier_reperes() == 2
    poser(app, c, 2)
    cle = plex.collections["Tag Deux"]
    assert plex.membres[cle] == [] and t.memoire.retraits_nombre() == 0
    plex.membres[cle] = ["101"]                                       # Julien refait « Tag Deux » à la main
    poser(app, c, 2)
    assert plex.membres[cle] == ["101"]


def test_renomme_puis_fusionne_avant_la_relecture(banc):
    """M2 d'Ultron : l'ancien titre est noté par scène, pas par fiche."""
    stash, plex, app, c, t = banc()
    renommer(stash, "tag", "2", "Étiquette Deux")
    t.verifier_reperes()
    stash.releve["tags"] = [{"id": "1", "name": "Tag Un", "aliases": ["Étiquette Deux"], "favorite": False}]
    for s in stash.scenes:
        s["tags"] = [{"id": "1", "name": "Tag Un"}]
    t.verifier_reperes()
    poser(app, c, 2)
    assert plex.membres[plex.collections["Tag Deux"]] == []


def test_titres_d_un_site_avec_reseau():
    r, v = Reglages(), {"nom": "S", "parent_id": "11", "parent_nom": "R", "favori": False}
    assert titres("studio", v, False, r) == ["Site: S"]               # jamais « Studio: S » : stash-plex ne la pose pas
    assert titres("studio", v, True, r) == ["Site: S", "Studio: S"]


def test_deux_noms_echanges():
    f = lambda nom: {"nom": nom, "parent_id": "", "parent_nom": "", "favori": True}
    c = comparer({("performer", "1"): f("A"), ("performer", "2"): f("B")},
                 {("performer", "1"): f("B"), ("performer", "2"): f("A")}, Reglages())
    assert c.anciens == ["Performer: A", "Performer: B"] and c.renommes["performer"] == {"1", "2"}


def test_listes_de_plex_lues_une_seule_fois(banc):
    """M3 d'Ultron : des centaines de suppressions ne relisent pas des centaines de fois la liste des acteurs."""
    stash, plex, _, _, t = banc()
    stash.releve["performers"] += [{"id": str(100 + i), "name": f"P{i}", "alias_list": [], "favorite": False} for i in range(300)]
    t.verifier_reperes()
    stash.releve["performers"] = stash.releve["performers"][:2]
    plex.appels.clear()
    t.verifier_reperes()
    assert sum(a[1].endswith("/actor") for a in plex.appels) == 1


def test_panne_ou_stash_vide_ne_fait_rien_oublier(banc):
    stash, plex, app, _, t = banc()
    renommer(stash, "tag", "1", "Étiquette Une")
    stash.en_panne = True
    assert t.verifier_reperes() == 0
    stash.en_panne = False
    vrai, stash.releve = stash.releve, {"tags": [], "studios": [], "performers": []}
    assert t.verifier_reperes() == 0 and "comparaison refusée" in app.state.etat.derniere_erreur
    stash.releve = vrai
    assert t.verifier_reperes() == 2                                  # le changement est toujours vu


def test_gros_changement_attend_la_nuit_et_survit_au_redemarrage(banc, tmp_path):
    stash, plex, _, _, t = banc(n=6, lot_seuil=3)
    renommer(stash, "tag", "1", "Étiquette Une")
    assert t.verifier_reperes() == 0
    assert t.memoire.file_taille("nuit") == 6 and rafraichies(plex) == []
    t.memoire.fermer()
    app, _ = fabriquer(stash, plex, films=False, donnees=str(tmp_path), lot_seuil=3)
    app.state.plex.construire_index()
    t = app.state.travaux
    t.horloge = lambda: datetime(2027, 1, 2, 14, 0)
    assert not t.traiter_nuit(0)
    t.horloge = lambda: datetime(2027, 1, 2, 1, 30)
    assert t.traiter_nuit(0) and not t.traiter_nuit(1)                # une toutes les 3 secondes
    for n in range(1, 8):
        t.traiter_nuit(n * 3.0)
    assert sorted(rafraichies(plex)) == ["101", "102", "103", "104", "105", "106"]
    assert t.memoire.file_taille("nuit") == 0
    assert len(t.memoire.file_lire("actualiser")) == 6                # gardées jusqu'à la relecture par Plex


def test_lot_de_scenes_la_nuit_modification_isolee_tout_de_suite(banc):
    _, plex, app, c, t = banc(n=6, lot_seuil=3)
    for i in range(1, 7):
        assert c.post(f"/stash/scene/{i}/actualiser", headers={"X-Stash-Plex-Jeton": JETON}).status_code == 202
    t.traiter_dus(INFINI)
    assert rafraichies(plex) == ["101", "102", "103"] and t.memoire.file_lire("nuit") == ["4", "5", "6"]
    t.recentes.clear()                                                # plus tard : une seule scène
    t.actualiser("5")
    t.traiter_dus(INFINI)
    assert "105" in rafraichies(plex) and "104" not in rafraichies(plex) and t.memoire.file_lire("nuit") == ["4", "6"]


def test_plage_vide_tout_part_tout_de_suite(banc):
    _, plex, _, _, t = banc(n=6, lot_seuil=3, nuit="")
    for i in range(1, 7):
        t.actualiser(str(i))
    t.traiter_dus(INFINI)
    assert len(rafraichies(plex)) == 6 and t.memoire.file_taille("nuit") == 0


def test_plex_arrete_la_nuit_rien_n_est_perdu(banc):
    _, plex, _, _, t = banc()
    t.horloge = lambda: datetime(2027, 1, 2, 2, 0)
    t.memoire.file_mettre("nuit", ["1", "2"])
    plex.en_panne = True
    for n in range(8):
        t.traiter_nuit(n * 601.0)
    assert t.memoire.file_taille("nuit") == 2
    plex.en_panne = False
    assert t.traiter_nuit(8000.0) and t.traiter_nuit(8004.0)
    assert t.memoire.file_taille("nuit") == 0


def test_reprise_apres_coupure_et_fiche_enfin_relue(banc, tmp_path):
    stash, plex, _, _, t = banc()
    t.actualiser("1")
    t.poser("2")
    t.memoire.fermer()
    app, c = fabriquer(stash, plex, films=False, donnees=str(tmp_path))
    app.state.plex.construire_index()
    t = app.state.travaux
    assert t.reprendre() == 2
    t.traiter_dus(INFINI)
    assert rafraichies(plex) == ["101"] and t.memoire.file_lire("poser") == []
    assert t.memoire.file_lire("actualiser") == ["1"]                 # acceptée par Plex, pas encore relue
    stash.en_panne = True
    assert c.get("/library/metadata/stash-1").status_code == 503      # Stash redémarre : la scène reste due
    stash.en_panne = False
    t.traiter_dus(INFINI)                                             # relance
    assert rafraichies(plex) == ["101", "101"]
    c.get("/library/metadata/stash-1")
    assert t.memoire.file_lire("actualiser") == [] and not t.envoyees


def test_plex_arrete_le_jour_rien_n_est_perdu(banc):
    """C1 d'Ultron."""
    _, plex, _, c, t = banc()
    t.actualiser("1")
    plex.en_panne = True
    for _ in range(3):
        t.traiter_dus(INFINI)
    assert t.memoire.file_lire("actualiser") == ["1"]
    plex.en_panne = False
    plex.appels.clear()
    t.traiter_dus(INFINI)
    assert rafraichies(plex) == ["101"]


def test_fiche_jamais_relue_finit_par_etre_signalee(banc):
    _, plex, app, _, t = banc()
    t.actualiser("1")
    for _ in range(10):
        t.traiter_dus(INFINI)
    assert len(rafraichies(plex)) == 6 and t.memoire.file_lire("actualiser") == []
    assert "pas relu" in app.state.etat.douteuses[-1]


def test_disque_plein_la_fiche_est_servie_quand_meme(banc):
    """M5 d'Ultron."""
    _, plex, _, c, t = banc()
    t.memoire.base.execute("PRAGMA query_only = 1")
    assert c.get("/library/metadata/stash-1").status_code == 200
    t.traiter_dus(INFINI)
    assert not t.memoire.durable and "écriture impossible" in t.memoire.raison
    assert c.get("/health").json()["ok"] is True


def test_changement_refuse_par_le_disque_est_revu_ensuite(banc):
    stash, _, _, _, t = banc()
    renommer(stash, "tag", "1", "Étiquette Une")
    t.memoire.base.execute("PRAGMA query_only = 1")
    assert t.verifier_reperes() == 0
    t.memoire.base.execute("PRAGMA query_only = 0")
    assert t.verifier_reperes() == 2


def test_conteneur_sans_volume_annonce_la_perte(tmp_path, monkeypatch):
    """M4 d'Ultron."""
    import os
    vrai = os.path.exists
    monkeypatch.setattr(os.path, "exists", lambda p: True if p == "/.dockerenv" else vrai(p))
    m = Memoire(str(tmp_path))
    assert not m.durable and "volume" in m.raison


def test_dossier_inutilisable_reste_en_memoire(tmp_path):
    (tmp_path / "fichier").write_text("x")
    m = Memoire(str(tmp_path / "fichier"))
    m.file_mettre("nuit", ["1"])
    assert not m.durable and m.raison and m.file_lire("nuit") == ["1"]


def test_porte_et_regroupement_des_signaux(banc):
    _, _, _, c, t = banc()
    assert c.post("/stash/reperes/verifier").status_code == 403
    avant = t.reperes_le
    for _ in range(3):
        assert c.post("/stash/reperes/verifier", headers={"X-Stash-Plex-Jeton": JETON}).status_code == 202
    assert t.reperes_le < avant                                       # avancée à 30 s, une seule comparaison
    assert c.get("/health").json()["memoire_durable"] is True
    assert c.get("/status", headers={"X-Stash-Plex-Jeton": JETON}).json()["memoire"]["plage"] == "01:00-07:00"


def test_lecture_seule_n_ecrit_pas_dans_plex(banc):
    stash, plex, app, c, t = banc(lecture_seule=True)
    renommer(stash, "studio", "11", "Réseau Neuf")
    t.verifier_reperes()
    poser(app, c, 2)
    assert plex.ecritures() == []
    assert t.memoire.reperes()[("studio", "11")]["nom"] == "Réseau Test"   # rien de consommé : vu plus tard (m5)


def test_plages():
    assert lire_plage("01:00-07:00") == ((1, 0), (7, 0)) and lire_plage("non") is None and lire_plage("") is None
    assert lire_plage("01:00 – 07:00") == lire_plage("n'importe quoi") == ((1, 0), (7, 0))
    minuit = lire_plage("23h-5h")
    assert dans_plage(datetime(2027, 1, 1, 23, 30), minuit) and dans_plage(datetime(2027, 1, 1, 4, 59), minuit)
    assert not dans_plage(datetime(2027, 1, 1, 5, 0), minuit)


def test_reglages_illisibles(monkeypatch):
    monkeypatch.setenv("STASH_PLEX_NUIT_ECART", "3,5")
    monkeypatch.setenv("STASH_PLEX_LOT_SEUIL", "beaucoup")
    r = Reglages.depuis_environnement()
    assert r.nuit_ecart == 3.5 and r.lot_seuil == 50
