"""Tests de l'oracle géométrique `tests.geometry`.

Un oracle faux rendrait tous les tests de triangulation sans valeur : on
vérifie donc qu'il accepte des triangulations correctes connues et, surtout,
qu'il rejette chacun des défauts qu'il est censé détecter.
"""

import pytest

from tests.geometry import assert_valid_triangulation

SQUARE = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
SQUARE_WITH_CENTER = [*SQUARE, (0.5, 0.5)]


@pytest.mark.parametrize(
    ("points", "triangles"),
    [
        (
            [(0.0, 0.0), (1.0, 0.0), (2.0, 0.0), (1.0, 1e-3)],
            [(0, 1, 3), (1, 2, 3)],
        ),
        (
            [(-1e6, -1e6), (1e6, -1e6), (0.0, 1e6), (0.5, 0.25)],
            [(0, 1, 3), (1, 2, 3), (2, 0, 3)],
        ),
    ],
    ids=["nearly-flat", "large"],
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
        ([(0, 0), (1, 0), (2, 0), (1, 1)], [(0, 2, 3)]),
        (SQUARE_WITH_CENTER, [(0, 1, 2), (0, 2, 3)]),
        ([(0, 0), (1, 1), (2, 2), (0, 2)], [(0, 1, 2), (0, 2, 3)]),
    ],
    ids=[
        "hole",
        "overlap",
        "index-out-of-range",
        "point-on-edge-unused",
        "interior-point-unused",
        "collinear-triangle",
    ],
)
def test_invalid_triangulations_are_rejected(points, triangles):
    """Chaque type de défaut fait échouer la vérification."""
    with pytest.raises(AssertionError):
        assert_valid_triangulation(points, triangles)
