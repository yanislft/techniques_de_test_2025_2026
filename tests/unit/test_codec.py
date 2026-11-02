"""Tests du codec binaire `PointSet` / `Triangles` (PLAN.md §2).

Les octets de référence sont écrits en dur (et non recalculés par le code
testé) pour figer le format : nombre d'octets, ordre des champs et
endianness little-endian.

Les données d'entrée des tests de décodage sont construites avec `struct`
(ordre little-endian explicite `<`) et jamais avec les fonctions
d'encodage : un bug de l'encodeur ne doit pas faire échouer les tests du
décodeur.
"""

import math
import struct

import pytest

from triangulator.codec import (
    CodecError,
    decode_point_set,
    decode_triangles,
    encode_point_set,
    encode_triangles,
)

# 1 point (1.0, 2.0) : N = 1, puis 1.0f = 0x3F800000 et 2.0f = 0x40000000.
ONE_POINT_BYTES = bytes.fromhex("01000000" "0000803f" "00000040")

# Sommets (0, 0), (1, 0), (0, 1) et un triangle (0, 1, 2).
ONE_TRIANGLE_VERTICES = [(0.0, 0.0), (1.0, 0.0), (0.0, 1.0)]
ONE_TRIANGLE_BYTES = bytes.fromhex(
    "03000000"
    "00000000" "00000000"
    "0000803f" "00000000"
    "00000000" "0000803f"
    "01000000"
    "00000000" "01000000" "02000000"
)

# Valeurs exactement représentables en float 32 bits.
EXACT_POINTS = [(0.0, 0.0), (1.5, -2.25), (-1024.0, 3.0e6), (0.125, 65536.0)]

SQUARE = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
SQUARE_TRIANGLES = [(0, 1, 2), (0, 2, 3)]


def point_set_bytes(points) -> bytes:
    """Construit un `PointSet` binaire sans passer par le code testé."""
    coords = [c for point in points for c in point]
    return struct.pack(f"<I{len(coords)}f", len(points), *coords)


def triangles_part_bytes(triangles) -> bytes:
    """Construit la partie « triangles » binaire sans passer par le code testé."""
    indices = [i for triangle in triangles for i in triangle]
    return struct.pack(f"<I{len(indices)}I", len(triangles), *indices)


SQUARE_TRIANGLES_BYTES = point_set_bytes(SQUARE) + triangles_part_bytes(
    SQUARE_TRIANGLES
)


# --- PointSet : encodage -----------------------------------------------------


def test_encode_empty_point_set_is_only_the_count():
    """Un ensemble vide se réduit à un compteur à 0 sur 4 octets."""
    assert encode_point_set([]) == b"\x00\x00\x00\x00"


def test_encode_point_set_matches_reference_bytes():
    """Le format exact (compteur, X, Y, little-endian) est respecté."""
    assert encode_point_set([(1.0, 2.0)]) == ONE_POINT_BYTES


@pytest.mark.parametrize("n", [0, 1, 2, 100])
def test_encoded_point_set_size_is_4_plus_8_per_point(n):
    """La taille est de 4 + 8 x N octets."""
    points = [(float(i), float(-i)) for i in range(n)]
    assert len(encode_point_set(points)) == 4 + 8 * n


def test_encode_point_set_preserves_order():
    """Les points sont encodés dans l'ordre fourni."""
    points = [(1.0, 2.0), (3.0, 4.0), (-5.0, 6.0)]
    assert encode_point_set(points) == point_set_bytes(points)


def test_encode_point_set_accepts_a_tuple():
    """Un tuple de points est accepté au même titre qu'une liste."""
    assert encode_point_set(((1.0, 2.0),)) == ONE_POINT_BYTES


@pytest.mark.parametrize(
    "bad",
    [math.nan, math.inf, -math.inf, 1e39],
    ids=["nan", "inf", "-inf", "float32-overflow"],
)
def test_encode_point_set_rejects_unrepresentable_coordinates(bad):
    """Une coordonnée non finie ou hors de la plage float32 est refusée."""
    with pytest.raises(CodecError):
        encode_point_set([(0.0, 0.0), (bad, 1.0)])


# --- PointSet : décodage -----------------------------------------------------


def test_decode_empty_point_set():
    """Un compteur à 0 sans point donne une liste vide."""
    assert decode_point_set(b"\x00\x00\x00\x00") == []


def test_decode_point_set_from_reference_bytes():
    """Le décodage d'octets connus donne les bons points."""
    assert decode_point_set(ONE_POINT_BYTES) == [(1.0, 2.0)]


def test_decode_point_set_preserves_order():
    """Les points sont décodés dans l'ordre des données."""
    assert decode_point_set(point_set_bytes(EXACT_POINTS)) == EXACT_POINTS


def test_decode_point_set_returns_tuples_of_floats():
    """Les points décodés sont des tuples de deux `float`."""
    (point,) = decode_point_set(ONE_POINT_BYTES)
    assert type(point) is tuple
    assert all(type(c) is float for c in point)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"\x01\x00\x00",
        ONE_POINT_BYTES[:-1],
        bytes.fromhex("02000000") + ONE_POINT_BYTES[4:],
        bytes.fromhex("ffffffff"),
    ],
    ids=["empty", "truncated-count", "truncated-point", "count-too-big", "huge-count"],
)
def test_decode_point_set_rejects_truncated_data(data):
    """Des données plus courtes qu'annoncé sont refusées."""
    with pytest.raises(CodecError):
        decode_point_set(data)


def test_decode_point_set_rejects_trailing_bytes():
    """Des octets en trop après le dernier point sont refusés."""
    with pytest.raises(CodecError):
        decode_point_set(ONE_POINT_BYTES + b"\x00")


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_decode_point_set_rejects_non_finite_coordinates(bad):
    """Une coordonnée NaN ou infinie dans les données est refusée."""
    with pytest.raises(CodecError):
        decode_point_set(point_set_bytes([(0.0, 0.0), (0.0, bad)]))


# --- PointSet : aller-retour -------------------------------------------------


def test_point_set_round_trip_is_exact_for_float32_values():
    """Encode puis decode redonne exactement les points (valeurs float32)."""
    assert decode_point_set(encode_point_set(EXACT_POINTS)) == EXACT_POINTS


def test_point_set_round_trip_rounds_to_float32_precision():
    """Une valeur non représentable est arrondie à la précision simple."""
    ((x, y),) = decode_point_set(encode_point_set([(0.1, 1 / 3)]))
    assert x == pytest.approx(0.1, rel=1e-7)
    assert y == pytest.approx(1 / 3, rel=1e-7)


# --- Triangles : encodage ----------------------------------------------------


def test_encode_triangles_matches_reference_bytes():
    """Le format exact (sommets, compteur, indices) est respecté."""
    encoded = encode_triangles(ONE_TRIANGLE_VERTICES, [(0, 1, 2)])
    assert encoded == ONE_TRIANGLE_BYTES


def test_encode_triangles_starts_with_the_vertices_point_set():
    """La première partie est strictement le `PointSet` des sommets."""
    data = encode_triangles(SQUARE, SQUARE_TRIANGLES)
    assert data.startswith(point_set_bytes(SQUARE))


@pytest.mark.parametrize(("n_vertices", "n_triangles"), [(0, 0), (3, 0), (4, 2)])
def test_encoded_triangles_size(n_vertices, n_triangles):
    """La taille est de 4 + 8 x N + 4 + 12 x T octets."""
    vertices = SQUARE[:n_vertices]
    triangles = SQUARE_TRIANGLES[:n_triangles]
    size = len(encode_triangles(vertices, triangles))
    assert size == 4 + 8 * n_vertices + 4 + 12 * n_triangles


def test_encode_triangles_preserves_order():
    """Les triangles et leurs indices sont encodés dans l'ordre fourni."""
    triangles = [(2, 0, 1), (3, 2, 0)]
    expected = point_set_bytes(SQUARE) + triangles_part_bytes(triangles)
    assert encode_triangles(SQUARE, triangles) == expected


@pytest.mark.parametrize(
    "triangle", [(0, 1, 4), (0, 1, -1)], ids=["too-big", "negative"]
)
def test_encode_triangles_rejects_out_of_range_indices(triangle):
    """Un indice qui ne référence aucun sommet est refusé."""
    with pytest.raises(CodecError):
        encode_triangles(SQUARE, [(0, 1, 2), triangle])


def test_encode_triangles_rejects_invalid_vertices():
    """Les sommets sont validés comme pour un `PointSet`."""
    with pytest.raises(CodecError):
        encode_triangles([(0.0, 0.0), (1.0, 0.0), (math.nan, 1.0)], [(0, 1, 2)])


# --- Triangles : décodage ----------------------------------------------------


def test_decode_triangles_from_reference_bytes():
    """Le décodage d'octets connus donne les bons sommets et triangles."""
    assert decode_triangles(ONE_TRIANGLE_BYTES) == (
        ONE_TRIANGLE_VERTICES,
        [(0, 1, 2)],
    )


def test_decode_triangles_without_triangles():
    """Des sommets suivis d'un compteur à 0 donnent une liste vide de triangles."""
    data = point_set_bytes(SQUARE[:2]) + triangles_part_bytes([])
    assert decode_triangles(data) == (SQUARE[:2], [])


def test_decode_triangles_returns_tuples_of_ints():
    """Les triangles décodés sont des tuples de trois `int`."""
    _, triangles = decode_triangles(SQUARE_TRIANGLES_BYTES)
    assert all(type(t) is tuple and len(t) == 3 for t in triangles)
    assert all(type(i) is int for t in triangles for i in t)


@pytest.mark.parametrize(
    "removed",
    [1, 12, 24, 26],
    ids=["mid-last-index", "last-triangle", "all-triangles", "mid-count"],
)
def test_decode_triangles_rejects_truncated_data(removed):
    """Des données tronquées, à divers endroits, sont refusées."""
    with pytest.raises(CodecError):
        decode_triangles(SQUARE_TRIANGLES_BYTES[:-removed])


def test_decode_triangles_rejects_data_truncated_in_vertices():
    """Une coupure au milieu d'un sommet est refusée."""
    with pytest.raises(CodecError):
        decode_triangles(point_set_bytes(SQUARE)[:-1])


def test_decode_triangles_rejects_missing_triangle_part():
    """Un `PointSet` seul n'est pas une structure `Triangles` valide."""
    with pytest.raises(CodecError):
        decode_triangles(point_set_bytes(SQUARE))


def test_decode_triangles_rejects_trailing_bytes():
    """Des octets en trop après le dernier triangle sont refusés."""
    with pytest.raises(CodecError):
        decode_triangles(SQUARE_TRIANGLES_BYTES + b"\x00")


def test_decode_triangles_rejects_out_of_range_index():
    """Un indice qui ne référence aucun sommet décodé est refusé."""
    data = point_set_bytes(SQUARE) + triangles_part_bytes([(0, 1, 4)])
    with pytest.raises(CodecError):
        decode_triangles(data)


def test_decode_triangles_rejects_non_finite_vertex():
    """Un sommet NaN est refusé comme pour un `PointSet`."""
    vertices = [(0.0, 0.0), (1.0, 0.0), (math.nan, 1.0)]
    data = point_set_bytes(vertices) + triangles_part_bytes([(0, 1, 2)])
    with pytest.raises(CodecError):
        decode_triangles(data)


# --- Triangles : aller-retour ------------------------------------------------


def test_triangles_round_trip():
    """Encode puis decode redonne les sommets et les triangles."""
    data = encode_triangles(SQUARE, SQUARE_TRIANGLES)
    assert decode_triangles(data) == (SQUARE, SQUARE_TRIANGLES)


def test_triangles_round_trip_without_triangles():
    """Un compteur de triangles à 0, permis par le format, fait l'aller-retour."""
    data = encode_triangles(SQUARE[:2], [])
    assert decode_triangles(data) == (SQUARE[:2], [])
