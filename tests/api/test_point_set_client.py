"""Tests du client HTTP du `PointSetManager`.

Le client parle à un vrai serveur HTTP local (`StubPointSetManager`) : la
requête envoyée, les codes de réponse, la connexion refusée et le délai
dépassé sont donc réels, et non simulés par un objet Python.

Les corps de réponse `PointSet` sont construits avec `struct`, et non avec
l'encodeur du codec, pour qu'un bug de l'encodeur ne fasse pas échouer ces
tests.
"""

import struct
import time

import pytest

from tests.api.doubles import StubPointSetManager
from triangulator.codec import CodecError
from triangulator.point_set_client import (
    PointSetClient,
    PointSetClientError,
    PointSetManagerUnavailableError,
    PointSetNotFoundError,
)

POINT_SET_ID = "123e4567-e89b-12d3-a456-426614174000"

# Valeurs exactement représentables en float 32 bits.
POINTS = [(0.0, 0.0), (1.5, -2.25), (-1024.0, 3.0e6)]


def point_set_bytes(points) -> bytes:
    """Construit un `PointSet` binaire sans passer par le code testé."""
    coords = [c for point in points for c in point]
    return struct.pack(f"<I{len(coords)}f", len(points), *coords)


def respond(stub: StubPointSetManager, status: int, body: bytes = b"") -> None:
    """Configure la prochaine réponse du serveur local."""
    stub.status = status
    stub.body = body
    stub.content_type = (
        "application/octet-stream" if status == 200 else "application/json"
    )


# --- Réponse 200 -------------------------------------------------------------


def test_returns_the_decoded_points(stub_manager):
    """Le corps d'une réponse 200 est décodé comme un `PointSet`."""
    respond(stub_manager, 200, point_set_bytes(POINTS))
    client = PointSetClient(stub_manager.url)

    assert client.get_point_set(POINT_SET_ID) == POINTS


def test_returns_an_empty_point_set_as_is(stub_manager):
    """Un `PointSet` vide n'est pas une erreur pour le client.

    Décider si un ensemble est triangulable n'est pas son rôle.
    """
    respond(stub_manager, 200, point_set_bytes([]))
    client = PointSetClient(stub_manager.url)

    assert client.get_point_set(POINT_SET_ID) == []


def test_sends_one_get_without_double_slash(stub_manager):
    """Une seule requête `GET /pointset/{pointSetId}`, même avec un `/` final."""
    respond(stub_manager, 200, point_set_bytes(POINTS))
    PointSetClient(stub_manager.url + "/").get_point_set(POINT_SET_ID)

    assert stub_manager.requests == [("GET", f"/pointset/{POINT_SET_ID}")]


def test_invalid_body_raises_codec_error(stub_manager):
    """Un corps qui n'est pas un `PointSet` valide est refusé, pas corrigé."""
    respond(stub_manager, 200, point_set_bytes(POINTS)[:-4])
    client = PointSetClient(stub_manager.url)

    with pytest.raises(CodecError):
        client.get_point_set(POINT_SET_ID)


# --- Réponses d'erreur du PointSetManager -------------------------------------


def test_404_raises_not_found(stub_manager):
    """Un identifiant inconnu du `PointSetManager` lève `PointSetNotFoundError`."""
    respond(stub_manager, 404, b'{"code": "NOT_FOUND", "message": "inconnu"}')
    client = PointSetClient(stub_manager.url)

    with pytest.raises(PointSetNotFoundError):
        client.get_point_set(POINT_SET_ID)


def test_server_error_raises_unavailable(stub_manager):
    """Une erreur 5xx du `PointSetManager` le rend indisponible."""
    respond(stub_manager, 500, b'{"code": "ERROR", "message": "panne"}')
    client = PointSetClient(stub_manager.url)

    with pytest.raises(PointSetManagerUnavailableError):
        client.get_point_set(POINT_SET_ID)


def test_unexpected_status_raises_client_error(stub_manager):
    """Tout autre code est une réponse inattendue.

    On vérifie le type exact : ni « introuvable » ni « indisponible », qui
    seraient traduits en `404` et `503` alors que le client n'y est pour rien.
    """
    respond(stub_manager, 418, b'{"code": "ERROR", "message": "?"}')
    client = PointSetClient(stub_manager.url)

    with pytest.raises(PointSetClientError) as exc_info:
        client.get_point_set(POINT_SET_ID)
    assert type(exc_info.value) is PointSetClientError


# --- Échecs réseau -----------------------------------------------------------


def test_timeout_raises_unavailable(stub_manager):
    """Un `PointSetManager` qui ne répond pas est abandonné après `timeout`.

    La durée est bornée : un client qui ignorerait `timeout` attendrait que
    le serveur local se débloque (10 s au plus).
    """
    stub_manager.hang = True
    client = PointSetClient(stub_manager.url, timeout=0.2)

    start = time.perf_counter()
    with pytest.raises(PointSetManagerUnavailableError):
        client.get_point_set(POINT_SET_ID)
    assert time.perf_counter() - start < 2.0
