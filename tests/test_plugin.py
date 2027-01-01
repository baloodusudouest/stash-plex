"""PlexSync 2 : le plugin ne fait que prévenir stash-plex."""

import importlib.util
import pathlib

CHEMIN = pathlib.Path(__file__).parent.parent / "plugin" / "PlexSync" / "PlexSync.py"
spec = importlib.util.spec_from_file_location("plexsync", CHEMIN)
plexsync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plexsync)


def test_ignore_autres_hooks(monkeypatch):
    appels = []
    monkeypatch.setattr(plexsync, "prevenir", lambda *a: appels.append(a))
    plexsync.principal({"args": {"hookContext": {"type": "Scene.Create.Post", "id": 1}}})
    assert appels == []


def test_previent_avec_jeton(monkeypatch):
    appels = []
    monkeypatch.setattr(plexsync, "reglages", lambda c: {"adresse": "http://agent.test", "jeton": "j"})
    monkeypatch.setattr(plexsync, "prevenir", lambda a, j, s: appels.append((a, j, s)) or 202)
    plexsync.principal({"server_connection": {}, "args": {"hookContext": {"type": "Scene.Update.Post", "id": 42}}})
    assert appels == [("http://agent.test", "j", "42")]


def test_reglages_manquants(monkeypatch, capsys):
    monkeypatch.setattr(plexsync, "reglages", lambda c: {})
    monkeypatch.setattr(plexsync, "prevenir", lambda *a: (_ for _ in ()).throw(AssertionError("ne doit pas appeler")))
    plexsync.principal({"args": {"hookContext": {"type": "Scene.Update.Post", "id": 1}}})
    assert "manquant" in capsys.readouterr().err


def test_aucune_mutation_dans_le_plugin():
    assert "mutation" not in CHEMIN.read_text().lower()


def test_previent_un_groupe(monkeypatch):
    appels = []
    monkeypatch.setattr(plexsync, "reglages", lambda c: {"adresse": "http://agent.test", "jeton": "j"})
    monkeypatch.setattr(plexsync, "prevenir", lambda *a: appels.append(a) or 202)
    for genre in ("Group.Update.Post", "Group.Destroy.Post"):
        plexsync.principal({"server_connection": {}, "args": {"hookContext": {"type": genre, "id": 80}}})
    assert appels == [("http://agent.test", "j", "80", "groupe")] * 2


def test_previent_d_un_nom_change(monkeypatch):
    appels = []
    monkeypatch.setattr(plexsync, "reglages", lambda c: {"adresse": "http://agent.test", "jeton": "j"})
    monkeypatch.setattr(plexsync, "prevenir_reperes", lambda *a: appels.append(a) or 202)
    for genre in ("Tag.Merge.Post", "Studio.Update.Post", "Performer.Destroy.Post"):
        plexsync.principal({"server_connection": {}, "args": {"hookContext": {"type": genre, "id": 3}}})
    assert appels == [("http://agent.test", "j")] * 3


def test_declencheurs_du_yml_connus_du_script():
    import re
    yml = CHEMIN.with_suffix(".yml").read_text()
    assert set(re.findall(r"- (\w+\.\w+\.Post)", yml)) == set(plexsync.HOOKS)
