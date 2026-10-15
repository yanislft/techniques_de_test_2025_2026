"""Tests de l'algorithme de triangulation (sans HTTP ni format binaire).

Sauf pour les cas triviaux, le résultat n'est pas unique : on vérifie les
invariants de `tests.geometry.assert_valid_triangulation` plutôt qu'une
liste de triangles codée en dur. Le nombre de triangles est en revanche
fixé par la géométrie (2n - h - 2 pour n points distincts dont h sur le bord
de l'enveloppe) et peut donc être vérifié.
"""

import math
import random

import pytest

from tests.geometry import assert_valid_triangulation
from triangulator.triangulation import TriangulationError, triangulate

SQUARE = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]


# --- Triangulation impossible : TriangulationError (PLAN §1) -----------------


@pytest.mark.parametrize(
    "points",
    [
        [],
        [(1.0, 2.0)],
        [(0.0, 0.0), (1.0, 1.0)],
        [(0.0, 0.0), (1.0, 1.0), (2.0, 2.0)],
        [(3.0, 0.0), (0.0, 0.0), (7.0, 0.0), (1.0, 0.0), (5.0, 0.0)],
        [(2.0, 5.0), (2.0, -1.0), (2.0, 0.0), (2.0, 3.0)],
        [(1.0, 1.0)] * 3,
        [(0.0, 0.0), (0.0, 0.0), (1.0, 1.0), (1.0, 1.0)],
        [(0.0, 0.0), (1.0, 1.0), (1.0, 1.0), (2.0, 2.0), (0.0, 0.0)],
    ],
    ids=[
        "empty",
        "one-point",
        "two-points",
        "three-collinear",
        "horizontal-unsorted",
        "vertical-unsorted",
        "three-duplicates",
        "two-distinct-with-duplicates",
        "collinear-with-duplicates",
    ],
)
def test_impossible_triangulation_raises(points):
    """Moins de 3 points distincts ou des points alignés : erreur dédiée."""
    with pytest.raises(TriangulationError):
        triangulate(points)


def test_nearly_collinear_points_are_triangulated():
    """Frontière : un point très légèrement hors de la ligne suffit.

    Les points ne sont pas tous alignés, la triangulation est donc possible
    et ne doit pas lever d'erreur, même si le triangle obtenu est très plat.
    """
    points = [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (1.0, 1e-3)]
    triangles = triangulate(points)
    assert len(triangles) == 2
    assert_valid_triangulation(points, triangles)


# --- Petits cas ----------------------------------------------------------


def test_three_points_give_one_triangle():
    """3 points non alignés forment exactement un triangle."""
    triangles = triangulate([(0.0, 0.0), (4.0, 0.0), (1.0, 3.0)])
    assert len(triangles) == 1
    assert sorted(triangles[0]) == [0, 1, 2]


def test_convex_quadrilateral_gives_two_triangles():
    """Un quadrilatère convexe donne 2 triangles, quelle que soit la diagonale."""
    triangles = triangulate(SQUARE)
    assert len(triangles) == 2
    assert_valid_triangulation(SQUARE, triangles)


def test_interior_point_is_used():
    """Un point strictement intérieur à un triangle est utilisé : 3 triangles."""
    points = [(0.0, 0.0), (6.0, 0.0), (0.0, 6.0), (1.0, 1.0)]
    triangles = triangulate(points)
    assert len(triangles) == 3
    assert_valid_triangulation(points, triangles)


def test_square_with_center_gives_four_triangles():
    """Un carré et son centre donnent 4 triangles."""
    points = [*SQUARE, (0.5, 0.5)]
    triangles = triangulate(points)
    assert len(triangles) == 4
    assert_valid_triangulation(points, triangles)


def test_point_on_hull_edge_is_used():
    """Un point aligné sur un côté de l'enveloppe est utilisé (pas de jonction en T)."""
    points = [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (1.0, 2.0)]
    triangles = triangulate(points)
    assert len(triangles) == 2
    assert_valid_triangulation(points, triangles)


def test_duplicate_points_do_not_create_degenerate_triangles():
    """Les doublons sont ignorés comme sommets supplémentaires."""
    points = [*SQUARE, (1.0, 1.0), (0.0, 0.0), (1.0, 1.0)]
    triangles = triangulate(points)
    assert len(triangles) == 2
    assert_valid_triangulation(points, triangles)


def test_collinear_points_plus_one_off_line():
    """Un éventail : n points alignés et un sommet hors de la ligne."""
    points = [(float(i), 0.0) for i in range(10)] + [(4.5, 3.0)]
    triangles = triangulate(points)
    assert len(triangles) == 9
    assert_valid_triangulation(points, triangles)


# --- Formes régulières ---------------------------------------------------


@pytest.mark.parametrize("n", [5, 12, 50])
def test_convex_polygon_gives_n_minus_2_triangles(n):
    """Un polygone convexe à n sommets donne n - 2 triangles."""
    points = [
        (math.cos(2 * math.pi * k / n), math.sin(2 * math.pi * k / n))
        for k in range(n)
    ]
    triangles = triangulate(points)
    assert len(triangles) == n - 2
    assert_valid_triangulation(points, triangles)


def test_grid_with_many_collinear_and_cocircular_points():
    """Une grille 10x10 (nombreux alignements) donne 2 x 9 x 9 triangles."""
    points = [(float(x), float(y)) for x in range(10) for y in range(10)]
    triangles = triangulate(points)
    assert len(triangles) == 2 * 9 * 9
    assert_valid_triangulation(points, triangles)


def test_negative_and_large_coordinates():
    """Des coordonnées négatives ou grandes ne posent pas de problème."""
    points = [(-1e6, -1e6), (1e6, -1e6), (0.0, 1e6), (-3.5, 2.25), (100.0, -7.0)]
    triangles = triangulate(points)
    assert len(triangles) == 5
    assert_valid_triangulation(points, triangles)


# --- Robustesse ----------------------------------------------------------


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_random_integer_points(seed):
    """Quelques centaines de points entiers aléatoires (doublons possibles)."""
    rng = random.Random(seed)
    points = [
        (float(rng.randint(0, 50)), float(rng.randint(0, 50))) for _ in range(300)
    ]
    assert_valid_triangulation(points, triangulate(points))


def test_random_float_points():
    """Quelques centaines de points flottants aléatoires."""
    rng = random.Random(42)
    points = [(rng.uniform(-100, 100), rng.uniform(-100, 100)) for _ in range(300)]
    assert_valid_triangulation(points, triangulate(points))


def test_input_is_not_modified():
    """La liste de points passée en entrée n'est pas modifiée."""
    points = [(2.0, 0.0), (0.0, 0.0), (1.0, 1.0), (0.0, 0.0)]
    snapshot = list(points)
    triangulate(points)
    assert points == snapshot


def test_result_does_not_depend_on_input_container():
    """Un tuple est accepté au même titre qu'une liste."""
    triangles = triangulate(tuple(SQUARE))
    assert_valid_triangulation(SQUARE, triangles)
