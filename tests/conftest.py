import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Reglages
from app.main import creer_app
from app.plex import Plex
from app.stash import Stash
from app.photos import Photos
from tests.faux import FauxPlex, FausseStashBox, FauxStash, scene

JETON = "jeton-de-test"


@pytest.fixture
def faux_stash():
    return FauxStash([scene("1", "film-a.mp4"), scene("2", "film-b.mp4"), scene("3", "film-b.mp4.bak"),
                      scene("4", "double.mp4"), scene("5", "double.mp4")])


@pytest.fixture
def faux_plex():
    return FauxPlex({"101": "1", "102": "2"})


def fabriquer(faux_stash, faux_plex, boite=None, **reglages):
    r = Reglages(stash_url="http://stash.test", plex_url="http://plex.test", plex_jeton="p",
                 adresse="http://agent.test", jeton=JETON, delai_regroupement=0, **{"films": True, **reglages})
    stash = Stash(r.stash_url, client=httpx.Client(transport=httpx.MockTransport(faux_stash)))
    plex = Plex(r.plex_url, r.plex_jeton, r.lecture_seule, client=httpx.Client(transport=httpx.MockTransport(faux_plex)))
    photos = Photos(stash, client=httpx.Client(transport=httpx.MockTransport(boite or FausseStashBox())))
    app = creer_app(r, stash, plex, fil_de_fond=False, photos=photos)
    return app, TestClient(app)


@pytest.fixture
def client(faux_stash, faux_plex):
    return fabriquer(faux_stash, faux_plex)
