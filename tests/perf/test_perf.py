"""Mesures de performance de la triangulation et du codec (PLAN.md §5).

Tous les tests de ce module portent le marker `perf` : ils sont exclus de
`make unit_test` et seuls exécutés par `make perf_test`.

Ils mesurent et affichent des durées pour des tailles d'entrée croissantes,
afin d'observer la tendance : une durée qui croît beaucoup plus vite que la
taille trahit un algorithme mal implémenté. Le temps dépendant de la
machine, ils n'imposent qu'un garde-fou volontairement large
(`TIME_LIMIT_S`), qui ne détecte que les dérives grossières.

Chaque mesure est le minimum de plusieurs exécutions : le minimum est la
valeur la moins perturbée par le reste de la machine (autres processus,
ramasse-miettes).
"""

import math
import random
import time
from collections.abc import Callable

import pytest

from triangulator.codec import (
    decode_point_set,
    decode_triangles,
    encode_point_set,
    encode_triangles,
)
from triangulator.models import Point
from triangulator.triangulation import triangulate

pytestmark = pytest.mark.perf

TIME_LIMIT_S = 30.0
"""Garde-fou large contre une dérive grossière, pas un objectif de perf."""

REPEAT = 3
"""Nombre d'exécutions par mesure."""


def random_points(n: int, seed: int = 0) -> list[Point]:
    """Points flottants aléatoires et reproductibles (cas général)."""
    rng = random.Random(seed)
    return [(rng.uniform(-1e3, 1e3), rng.uniform(-1e3, 1e3)) for _ in range(n)]


def grid_points(n: int) -> list[Point]:
    """Grille d'environ `n` points (nombreux points alignés)."""
    side = max(2, math.isqrt(n))
    return [(float(x), float(y)) for x in range(side) for y in range(side)]


def circle_points(n: int) -> list[Point]:
    """Points sur un cercle (tous sur l'enveloppe convexe)."""
    return [
        (math.cos(2 * math.pi * k / n), math.sin(2 * math.pi * k / n))
        for k in range(n)
    ]


DISTRIBUTIONS: dict[str, Callable[[int], list[Point]]] = {
    "random": random_points,
    "grid": grid_points,
    "circle": circle_points,
}


def measure(func: Callable[[], object]) -> float:
    """Exécute `func` `REPEAT` fois et renvoie la meilleure durée (s)."""
    durations = []
    for _ in range(REPEAT):
        start = time.perf_counter()
        func()
        durations.append(time.perf_counter() - start)
    return min(durations)


def report(record_property, label: str, n: int, duration: float) -> None:
    """Affiche une mesure et l'enregistre dans le rapport JUnit de pytest."""
    record_property(f"{label}[n={n}]_seconds", duration)
    per_item_us = duration / n * 1e6 if n else 0.0
    print(
        f"\n[perf] {label:<26} n={n:>9,}  {duration * 1e3:10.2f} ms"
        f"  ({per_item_us:7.2f} µs/point)"
    )


# --- Triangulation -----------------------------------------------------------


@pytest.mark.parametrize("n", [10, 100, 1_000, 5_000])
@pytest.mark.parametrize("distribution", DISTRIBUTIONS)
def test_triangulation_time(distribution, n, record_property):
    """Durée de la triangulation selon la taille et la répartition des points."""
    points = DISTRIBUTIONS[distribution](n)
    duration = measure(lambda: triangulate(points))
    report(record_property, f"triangulate/{distribution}", len(points), duration)
    assert duration < TIME_LIMIT_S


# --- Codec -------------------------------------------------------------------


@pytest.mark.parametrize("n", [1_000, 100_000, 1_000_000])
def test_point_set_codec_time(n, record_property):
    """Durée d'encodage puis de décodage d'un `PointSet` de `n` points."""
    points = random_points(n)
    data = encode_point_set(points)

    encode_duration = measure(lambda: encode_point_set(points))
    decode_duration = measure(lambda: decode_point_set(data))

    report(record_property, "encode_point_set", n, encode_duration)
    report(record_property, "decode_point_set", n, decode_duration)
    assert encode_duration < TIME_LIMIT_S
    assert decode_duration < TIME_LIMIT_S


@pytest.mark.parametrize("n", [1_000, 100_000, 1_000_000])
def test_triangles_codec_time(n, record_property):
    """Durée d'encodage puis de décodage de `Triangles` (n sommets, ~2n triangles).

    Une triangulation de n points compte au plus 2n - 5 triangles : on
    mesure donc sur 2n triangles aux indices valides, sans calculer de vraie
    triangulation (seul le codec est mesuré ici).
    """
    points = random_points(n)
    triangles = [(i % n, (i + 1) % n, (i + 2) % n) for i in range(2 * n)]
    data = encode_triangles(points, triangles)

    encode_duration = measure(lambda: encode_triangles(points, triangles))
    decode_duration = measure(lambda: decode_triangles(data))

    report(record_property, "encode_triangles", n, encode_duration)
    report(record_property, "decode_triangles", n, decode_duration)
    assert encode_duration < TIME_LIMIT_S
    assert decode_duration < TIME_LIMIT_S
