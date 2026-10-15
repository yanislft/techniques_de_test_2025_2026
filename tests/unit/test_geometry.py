"""Tests de l'oracle géométrique `tests.geometry`.

Un oracle faux rendrait tous les tests de triangulation sans valeur : on
vérifie donc qu'il accepte des triangulations correctes connues et, surtout,
qu'il rejette chacun des défauts qu'il est censé détecter.
"""

import pytest

from tests.geometry import (
    assert_valid_triangulation,
    convex_hull_area,
    triangles_overlap,
)

SQUARE = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
SQUARE_WITH_CENTER = [*SQUARE, (0.5, 0.5)]


def test_convex_hull_area_ignores_interior_and_collinear_points():
    """L'aire de l'enveloppe ne dépend que des points extrêmes."""
    points = [*SQUARE_WITH_CENTER, (0.5, 0.0), (0.0, 0.5)]
    assert convex_hull_area(points) == pytest.approx(1.0)


def test_convex_hull_area_of_collinear_points_is_zero():
    """Des points alignés ont une enveloppe d'aire nulle."""
    assert convex_hull_area([(0, 0), (1, 1), (2, 2), (3, 3)]) == 0


def test_triangles_sharing_an_edge_do_not_overlap():
    """Un côté commun n'est pas un chevauchement."""
    t1 = [(0, 0), (1, 0), (0, 1)]
    t2 = [(1, 0), (1, 1), (0, 1)]
    assert not triangles_overlap(t1, t2)


def test_triangles_sharing_a_vertex_do_not_overlap():
    """Un sommet commun n'est pas un chevauchement."""
    assert not triangles_overlap([(0, 0), (1, 0), (0, 1)], [(0, 0), (-1, 0), (0, -1)])


@pytest.mark.parametrize(
    "t2",
    [
        [(0.25, 0.25), (2, 0), (0, 2)],
        [(0.1, 0.1), (0.2, 0.1), (0.1, 0.2)],
        [(0, 0), (1, 0), (0, 1)],
    ],
    ids=["partial", "contained", "identical"],
)
def test_overlapping_triangles_are_detected(t2):
    """Recouvrement partiel, inclusion et triangles identiques sont détectés."""
    assert triangles_overlap([(0, 0), (1, 0), (0, 1)], t2)


@pytest.mark.parametrize(
    ("points", "triangles"),
    [
        (SQUARE, [(0, 1, 2), (0, 2, 3)]),
        (SQUARE_WITH_CENTER, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)]),
        ([*SQUARE, (1.0, 1.0), (0.0, 0.0)], [(0, 1, 2), (0, 2, 3)]),
        (
            [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (1.0, 1e-3)],
            [(0, 1, 3), (1, 2, 3)],
        ),
        (
            [(-1e6, -1e6), (1e6, -1e6), (0.0, 1e6), (0.5, 0.25)],
            [(0, 1, 3), (1, 2, 3), (2, 0, 3)],
        ),
    ],
    ids=["square", "square-center", "duplicates", "nearly-flat", "large"],
)
def test_valid_triangulations_are_accepted(points, triangles):
    """Des triangulations correctes connues passent la vérification."""
    assert_valid_triangulation(points, triangles)


@pytest.mark.parametrize(
    ("points", "triangles"),
    [
        (SQUARE, [(0, 1, 2)]),
        (SQUARE, [(0, 1, 2), (0, 2, 3), (1, 2, 3)]),
        (SQUARE, [(0, 1, 2), (0, 2, 4)]),
        (SQUARE, [(0, 1, 2), (0, 2, 2)]),
        (SQUARE, [(0, 1, 2), (0, 2, -1)]),
        (SQUARE, [(0, 1, 2), (0, 2, 3.0)]),
        ([*SQUARE, (1.0, 1.0)], [(0, 1, 2), (0, 2, 3), (1, 2, 4)]),
        ([(0, 0), (1, 0), (2, 0), (1, 1)], [(0, 2, 3)]),
        (SQUARE_WITH_CENTER, [(0, 1, 2), (0, 2, 3)]),
        ([(0, 0), (1, 1), (2, 2), (0, 2)], [(0, 1, 2), (0, 2, 3)]),
    ],
    ids=[
        "hole",
        "overlap",
        "index-out-of-range",
        "repeated-index",
        "negative-index",
        "non-int-index",
        "degenerate-triangle",
        "point-on-edge-unused",
        "interior-point-unused",
        "collinear-triangle",
    ],
)
def test_invalid_triangulations_are_rejected(points, triangles):
    """Chaque type de défaut fait échouer la vérification."""
    with pytest.raises(AssertionError):
        assert_valid_triangulation(points, triangles)
