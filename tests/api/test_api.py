"""Tests de l'API HTTP du `Triangulator` (PLAN.md §4).

Les requêtes passent par le client de test Flask. Le `PointSetManager` est
remplacé par un `FakePointSetSource` injecté dans `create_app` : chaque
scénario se règle en une ligne, sans réseau. Quelques tests de bout en bout,
en fin de fichier, branchent l'API sur le vrai client HTTP et le serveur
local, pour vérifier l'assemblage.

Une erreur doit être un JSON conforme au schéma `Error` avec le `code`
attendu, et pas seulement un statut : sans implémentation, Flask renvoie de
lui-même un `500` en HTML, qu'un test sur le seul statut prendrait pour un
succès.
"""

import struct

import pytest

from tests.api.doubles import FakePointSetSource, unused_url
from tests.geometry import assert_valid_triangulation
from triangulator.app import create_app
from triangulator.codec import CodecError, decode_triangles
from triangulator.point_set_client import (
    PointSetClient,
    PointSetClientError,
    PointSetManagerUnavailableError,
    PointSetNotFoundError,
)

POINT_SET_ID = "123e4567-e89b-12d3-a456-426614174000"

# Carré et son centre : 2n - h - 2 = 10 - 4 - 2 = 4 triangles.
# Valeurs exactement représentables en float 32 bits.
SQUARE_WITH_CENTER = [(0.0, 0.0), (2.0, 0.0), (2.0, 2.0), (0.0, 2.0), (1.0, 1.0)]


def make_client(source):
    """Client de test Flask d'une API branchée sur `source`.

    En mode `testing`, une exception non gérée remonte dans le test au lieu
    d'être convertie en `500` : un squelette échoue alors sur
    `NotImplementedError`, et non sur un statut trompeur.
    """
    app = create_app(source)
    app.testing = True
    return app.test_client()


def get_triangulation(source, point_set_id=POINT_SET_ID):
    """Envoie `GET /triangulation/{point_set_id}` à une API branchée sur `source`."""
    return make_client(source).get(f"/triangulation/{point_set_id}")


def assert_error(response, status: int, code: str) -> None:
    """Vérifie une réponse d'erreur : statut, JSON `Error`, `code` attendu."""
    assert response.status_code == status
    assert response.mimetype == "application/json"
    body = response.get_json()
    assert body["code"] == code
    assert isinstance(body["message"], str)
    assert body["message"]


# --- 200 : triangulation réussie ---------------------------------------------


def test_returns_a_valid_triangulation_of_the_point_set():
    """Réponse binaire `Triangles` : sommets = points reçus, triangles valides.

    Le corps est re-décodé avec le codec, ce qui vérifie aussi que l'API
    produit bien le format binaire attendu.
    """
    response = get_triangulation(FakePointSetSource(points=SQUARE_WITH_CENTER))

    assert response.status_code == 200
    assert response.mimetype == "application/octet-stream"
    vertices, triangles = decode_triangles(response.data)
    assert vertices == SQUARE_WITH_CENTER
    assert_valid_triangulation(vertices, triangles)
    assert len(triangles) == 4


def test_vertices_keep_duplicates_and_order():
    """Les sommets sont les points reçus, doublons compris, dans le même ordre.

    Les indices des triangles référencent ces points : supprimer un doublon
    ou réordonner les points décalerait les indices.
    """
    points = [(1.0, 1.0), (0.0, 0.0), (2.0, 0.0), (1.0, 1.0), (1.0, 2.0)]
    response = get_triangulation(FakePointSetSource(points=points))

    assert response.status_code == 200
    vertices, triangles = decode_triangles(response.data)
    assert vertices == points
    assert_valid_triangulation(vertices, triangles)


def test_asks_the_source_for_the_requested_id_once():
    """L'identifiant de l'URL est transmis tel quel, en une seule demande."""
    source = FakePointSetSource(points=SQUARE_WITH_CENTER)
    get_triangulation(source)

    assert source.requested_ids == [POINT_SET_ID]


def test_uppercase_uuid_is_accepted():
    """Les chiffres hexadécimaux d'un UUID sont insensibles à la casse."""
    source = FakePointSetSource(points=SQUARE_WITH_CENTER)
    response = get_triangulation(source, POINT_SET_ID.upper())

    assert response.status_code == 200
    assert source.requested_ids == [POINT_SET_ID.upper()]


# --- 400 : requête refusée ---------------------------------------------------


@pytest.mark.parametrize(
    "point_set_id",
    [
        "not-a-uuid",
        "42",
        POINT_SET_ID[:-1],
        POINT_SET_ID + "0",
        POINT_SET_ID[:-1] + "g",
        POINT_SET_ID.replace("-", ""),
        "{" + POINT_SET_ID + "}",
        "urn:uuid:" + POINT_SET_ID,
    ],
    ids=[
        "text",
        "number",
        "too-short",
        "too-long",
        "non-hex",
        "no-hyphens",
        "braces",
        "urn",
    ],
)
def test_invalid_id_is_rejected_without_asking_the_source(point_set_id):
    """Seule la forme canonique 8-4-4-4-12 est acceptée.

    `uuid.UUID` accepte aussi les formes sans tirets, entre accolades ou en
    URN : elles sont refusées ici pour qu'un même `PointSet` n'ait qu'une
    seule URL. Le `PointSetManager` n'est pas sollicité pour un identifiant
    invalide.
    """
    source = FakePointSetSource(points=SQUARE_WITH_CENTER)
    response = get_triangulation(source, point_set_id)

    assert_error(response, 400, "INVALID_POINT_SET_ID")
    assert source.requested_ids == []


@pytest.mark.parametrize(
    "points",
    [
        [],
        [(1.0, 2.0)],
        [(0.0, 0.0), (1.0, 1.0)],
        [(0.0, 0.0), (1.0, 1.0), (2.0, 2.0)],
        [(1.0, 1.0)] * 3,
    ],
    ids=["empty", "one-point", "two-points", "collinear", "duplicates"],
)
def test_point_set_that_cannot_be_triangulated_is_rejected(points):
    """Aucun triangle constructible : `400` (PLAN §1), pas `200` vide."""
    response = get_triangulation(FakePointSetSource(points=points))

    assert_error(response, 400, "NOT_TRIANGULABLE")


# --- 404, 500, 503 : erreurs du PointSetManager ou internes ------------------


def test_unknown_point_set_is_not_found():
    """Le `404` du `PointSetManager` est relayé."""
    source = FakePointSetSource(error=PointSetNotFoundError())

    assert_error(get_triangulation(source), 404, "POINT_SET_NOT_FOUND")


def test_unavailable_point_set_manager_gives_503():
    """`PointSetManager` injoignable ou en panne : `503`."""
    source = FakePointSetSource(error=PointSetManagerUnavailableError())

    assert_error(get_triangulation(source), 503, "POINT_SET_MANAGER_UNAVAILABLE")


@pytest.mark.parametrize(
    "error",
    [CodecError("données tronquées"), PointSetClientError("statut 418")],
    ids=["corrupt-data", "unexpected-status"],
)
def test_invalid_data_from_point_set_manager_gives_500(error):
    """Données invalides venant d'un service interne : `500`, pas `400`.

    Le client de l'API n'y est pour rien (PLAN §4).
    """
    source = FakePointSetSource(error=error)

    assert_error(get_triangulation(source), 500, "INVALID_POINT_SET_DATA")


def test_unexpected_internal_error_gives_500():
    """Une exception imprévue devient un `500` JSON, sans détail interne."""
    source = FakePointSetSource(error=RuntimeError("secret interne"))
    response = get_triangulation(source)

    assert_error(response, 500, "TRIANGULATION_FAILED")
    assert "secret interne" not in response.get_data(as_text=True)


def test_triangulation_algorithm_failure_gives_500(monkeypatch):
    """Une panne de l'algorithme devient un `500` JSON, sans détail interne.

    La source fonctionne : seule la protection autour de l'algorithme est
    vérifiée ici. `raising=False` car le squelette de `app` n'importe pas
    encore `triangulate`.
    """

    def failing_triangulate(points):
        raise RuntimeError("secret interne")

    monkeypatch.setattr(
        "triangulator.app.triangulate", failing_triangulate, raising=False
    )
    response = get_triangulation(FakePointSetSource(points=SQUARE_WITH_CENTER))

    assert_error(response, 500, "TRIANGULATION_FAILED")
    assert "secret interne" not in response.get_data(as_text=True)


# --- Bout en bout : API + vrai client HTTP + serveur local -------------------


def test_end_to_end_success(stub_manager):
    """Le `PointSet` binaire du `PointSetManager` aboutit à des triangles."""
    coords = [c for point in SQUARE_WITH_CENTER for c in point]
    stub_manager.body = struct.pack(
        f"<I{len(coords)}f", len(SQUARE_WITH_CENTER), *coords
    )
    response = get_triangulation(PointSetClient(stub_manager.url))

    assert response.status_code == 200
    vertices, triangles = decode_triangles(response.data)
    assert vertices == SQUARE_WITH_CENTER
    assert_valid_triangulation(vertices, triangles)
    assert stub_manager.requests == [("GET", f"/pointset/{POINT_SET_ID}")]


def test_end_to_end_not_found(stub_manager):
    """Un `404` réel du `PointSetManager` est relayé par l'API."""
    stub_manager.status = 404
    stub_manager.content_type = "application/json"
    stub_manager.body = b'{"code": "NOT_FOUND", "message": "inconnu"}'
    response = get_triangulation(PointSetClient(stub_manager.url))

    assert_error(response, 404, "POINT_SET_NOT_FOUND")


def test_end_to_end_point_set_manager_down():
    """Rien n'écoute à l'adresse du `PointSetManager` : `503`."""
    response = get_triangulation(PointSetClient(unused_url()))

    assert_error(response, 503, "POINT_SET_MANAGER_UNAVAILABLE")
