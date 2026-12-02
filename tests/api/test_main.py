"""Tests du lancement du serveur (`python -m triangulator`).

`Flask.run` est remplacé par un enregistreur : on vérifie que l'application
est construite sur un vrai `PointSetClient` correctement configuré et servie
à l'adresse demandée, sans ouvrir de port. Le démarrage réel du serveur est
vérifié à la main (voir RETEX), pas dans la suite.
"""

import runpy
import sys

import pytest
from flask import Flask

import triangulator.__main__ as entry_point
from triangulator.point_set_client import PointSetClient

PSM_URL = "http://psm.example:5000"


@pytest.fixture
def served(monkeypatch):
    """Remplace `Flask.run` par un enregistreur des applications servies."""
    calls = []

    def fake_run(self, host=None, port=None, **kwargs):
        calls.append({"app": self, "host": host, "port": port})

    monkeypatch.setattr(Flask, "run", fake_run)
    monkeypatch.delenv("POINT_SET_MANAGER_URL", raising=False)
    return calls


@pytest.fixture
def sources(monkeypatch):
    """Enregistre la source de `PointSet` passée à `create_app`."""
    received = []
    real_create_app = entry_point.create_app

    def recording_create_app(source):
        received.append(source)
        return real_create_app(source)

    monkeypatch.setattr(entry_point, "create_app", recording_create_app)
    return received


def test_serves_an_app_wired_to_the_point_set_manager(served, sources):
    """L'option `--point-set-manager-url` configure un vrai client HTTP."""
    entry_point.main(["--point-set-manager-url", PSM_URL, "--timeout", "2.5"])

    [source] = sources
    assert type(source) is PointSetClient
    assert source.base_url == PSM_URL
    assert source.timeout == 2.5
    [call] = served
    assert isinstance(call["app"], Flask)


def test_default_address_is_local(served, sources):
    """Par défaut : `127.0.0.1:8000`, pour ne rien exposer sans le vouloir."""
    entry_point.main(["--point-set-manager-url", PSM_URL])

    assert (served[0]["host"], served[0]["port"]) == ("127.0.0.1", 8000)
    assert sources[0].timeout == 5.0


def test_host_and_port_can_be_chosen(served, sources):
    """`--host` et `--port` sont transmis à Flask."""
    entry_point.main(
        ["--point-set-manager-url", PSM_URL, "--host", "0.0.0.0", "--port", "9001"]
    )

    assert (served[0]["host"], served[0]["port"]) == ("0.0.0.0", 9001)


def test_url_can_come_from_the_environment(served, sources, monkeypatch):
    """Sans option, l'URL est lue dans `POINT_SET_MANAGER_URL`."""
    monkeypatch.setenv("POINT_SET_MANAGER_URL", PSM_URL)
    entry_point.main([])

    assert sources[0].base_url == PSM_URL


def test_option_overrides_the_environment(served, sources, monkeypatch):
    """L'option, plus explicite, l'emporte sur la variable d'environnement."""
    monkeypatch.setenv("POINT_SET_MANAGER_URL", "http://ignored.example")
    entry_point.main(["--point-set-manager-url", PSM_URL])

    assert sources[0].base_url == PSM_URL


def test_missing_url_stops_before_serving(served, capsys):
    """Sans URL, le lancement échoue avec un message, et rien n'est servi.

    Un serveur démarré sans `PointSetManager` répondrait `503` à toutes les
    requêtes : mieux vaut refuser de démarrer.
    """
    with pytest.raises(SystemExit) as exc_info:
        entry_point.main([])

    assert exc_info.value.code != 0
    assert "POINT_SET_MANAGER_URL" in capsys.readouterr().err
    assert served == []


def test_python_dash_m_triangulator_starts_the_server(served, monkeypatch):
    """`python -m triangulator` passe par `main` avec les arguments reçus.

    Le module, déjà importé par ce fichier, est retiré de `sys.modules` le
    temps du test : `runpy` l'exécute alors comme le ferait `python -m`.
    """
    monkeypatch.delitem(sys.modules, "triangulator.__main__", raising=False)
    monkeypatch.setattr(
        "sys.argv", ["triangulator", "--point-set-manager-url", PSM_URL]
    )
    runpy.run_module("triangulator", run_name="__main__")

    assert len(served) == 1
