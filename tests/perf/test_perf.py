"""Tests de performance de la triangulation et du codec (PLAN.md §5).

Tous les tests de ce module portent le marker `perf` : ils sont exclus de
`make unit_test` et seuls exécutés par `make perf_test`.

Chaque test échoue au-delà d'un seuil, selon deux garde-fous :

- **budget absolu** : pour une opération et une taille données, la durée ne
  doit pas dépasser `MARGIN` fois la référence de `REFERENCE_S` ;
- **contrôle de croissance** : la durée pour 2N éléments ne doit pas dépasser
  `GROWTH_MAX` fois la durée pour N. Ce critère est relatif, donc
  indépendant de la machine.

Tous les seuils sont regroupés ci-dessous. Les références ne peuvent être
mesurées qu'une fois l'implémentation écrite : tant qu'une référence manque,
le test correspondant échoue en indiquant la durée mesurée, à reporter dans
`REFERENCE_S`.

Chaque durée est le minimum de `REPEAT` exécutions : le minimum est la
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
from triangulator.models import Point, Triangle
from triangulator.triangulation import triangulate

pytestmark = pytest.mark.perf

# --- Seuils -----------------------------------------------------------------

MARGIN = 4.0
"""Marge du budget absolu : tolère des machines ou exécutions 4x plus lentes."""

REFERENCE_S: dict[str, float] = {
    # Durées de référence en secondes, mesurées sur l'implémentation finale :
    # médiane de 8 mesures (chacune le minimum de REPEAT exécutions), sur
    # Apple M2 et Python 3.14. Écart entre mesures extrêmes : 10 % au plus.
    # Clé : "<opération>/n=<taille>", telle qu'affichée par le test en échec.
    "triangulate/random/n=4000": 0.0036,
    "encode_point_set/n=1000000": 0.078,
    "decode_point_set/n=1000000": 0.12,
    "encode_triangles/n=1000000": 0.36,
    "decode_triangles/n=1000000": 0.45,
}
"""Durées de référence du budget absolu, par opération et par taille.

Elles dépendent de la machine : sur une machine plus de `MARGIN` fois plus
lente, les budgets échouent et doivent être recalibrés (les contrôles de
croissance, eux, restent valables).
"""

GROWTH_MAX = {
    "triangulate": 3.0,
    "codec": 3.0,
}
"""Rapport maximal t(2N) / t(N), par famille d'opérations.

Doubler N multiplie la durée par ~2 pour un algorithme en O(N), par ~2,2
pour O(N log N), par 4 pour O(N²) et par 8 pour O(N³). La limite de 3
accepte O(N log N) avec une marge pour le bruit de mesure, et rejette
O(N²). À ajuster si l'algorithme retenu a une autre complexité.
"""

REPEAT = 5
"""Nombre d'exécutions par mesure."""

# --- Tailles mesurées --------------------------------------------------------

TRIANGULATION_SIZES = [4_000]
CODEC_SIZES = [1_000_000]

TRIANGULATION_GROWTH_N = 2_000
"""N du contrôle de croissance de la triangulation (comparé à 2N)."""

CODEC_GROWTH_N = 250_000
"""N du contrôle de croissance du codec (comparé à 2N)."""


# --- Jeux de données ---------------------------------------------------------


def random_points(n: int, seed: int = 0) -> list[Point]:
    """Points flottants aléatoires et reproductibles (cas général)."""
    rng = random.Random(seed)
    return [(rng.uniform(-1e3, 1e3), rng.uniform(-1e3, 1e3)) for _ in range(n)]


def circle_points(n: int) -> list[Point]:
    """Points sur un cercle (tous sur l'enveloppe convexe)."""
    return [
        (math.cos(2 * math.pi * k / n), math.sin(2 * math.pi * k / n))
        for k in range(n)
    ]


DISTRIBUTIONS: dict[str, Callable[[int], list[Point]]] = {
    "random": random_points,
    "circle": circle_points,
}


def fake_triangles(n: int) -> list[Triangle]:
    """~2n triangles aux indices valides, la taille d'une triangulation de n points.

    Seul le codec est mesuré : inutile de calculer une vraie triangulation.
    """
    return [(i % n, (i + 1) % n, (i + 2) % n) for i in range(2 * n)]


# --- Outils de mesure et de vérification -------------------------------------


def measure(func: Callable[[], object]) -> float:
    """Exécute `func` `REPEAT` fois et renvoie la meilleure durée (s)."""
    durations = []
    for _ in range(REPEAT):
        start = time.perf_counter()
        func()
        durations.append(time.perf_counter() - start)
    return min(durations)


def check_budget(record_property, key: str, duration: float) -> None:
    """Affiche une mesure et vérifie qu'elle respecte son budget absolu."""
    record_property(f"{key}_seconds", duration)
    print(f"\n[perf] {key:<34} {duration * 1e3:10.3f} ms")
    reference = REFERENCE_S.get(key)
    if reference is None:
        pytest.fail(
            f"référence non calibrée pour {key!r} : mesuré {duration:.6f} s, "
            f"à reporter dans REFERENCE_S"
        )
    budget = reference * MARGIN
    assert duration <= budget, (
        f"{key} : {duration:.6f} s dépasse le budget de {budget:.6f} s "
        f"(référence {reference:.6f} s x marge {MARGIN})"
    )


def check_growth(
    record_property, key: str, family: str, t_n: float, t_2n: float
) -> None:
    """Affiche le rapport t(2N) / t(N) et vérifie qu'il reste sous la limite."""
    ratio = t_2n / t_n
    record_property(f"{key}_growth_ratio", ratio)
    print(f"\n[perf] {key:<34} t(2N)/t(N) = {ratio:5.2f}")
    limit = GROWTH_MAX[family]
    assert ratio <= limit, (
        f"{key} : doubler N multiplie la durée par {ratio:.2f} "
        f"(limite {limit}) — complexité plus élevée que prévu ?"
    )


# --- Triangulation : budget absolu -------------------------------------------


@pytest.mark.parametrize("n", TRIANGULATION_SIZES)
def test_triangulation_budget(n, record_property):
    """Durée de la triangulation de `n` points aléatoires."""
    points = random_points(n)
    duration = measure(lambda: triangulate(points))
    check_budget(record_property, f"triangulate/random/n={n}", duration)


# --- Triangulation : contrôle de croissance ----------------------------------


@pytest.mark.parametrize("distribution", DISTRIBUTIONS)
def test_triangulation_growth(distribution, record_property):
    """Doubler le nombre de points ne doit pas exploser la durée."""
    n = TRIANGULATION_GROWTH_N
    points_n = DISTRIBUTIONS[distribution](n)
    points_2n = DISTRIBUTIONS[distribution](2 * n)
    t_n = measure(lambda: triangulate(points_n))
    t_2n = measure(lambda: triangulate(points_2n))
    key = f"triangulate/{distribution}/n={n}"
    check_growth(record_property, key, "triangulate", t_n, t_2n)


# --- Codec : budget absolu ---------------------------------------------------


@pytest.mark.parametrize("n", CODEC_SIZES)
def test_point_set_encode_budget(n, record_property):
    """Durée d'encodage d'un `PointSet` de `n` points."""
    points = random_points(n)
    duration = measure(lambda: encode_point_set(points))
    check_budget(record_property, f"encode_point_set/n={n}", duration)


@pytest.mark.parametrize("n", CODEC_SIZES)
def test_point_set_decode_budget(n, record_property):
    """Durée de décodage d'un `PointSet` de `n` points."""
    data = encode_point_set(random_points(n))
    duration = measure(lambda: decode_point_set(data))
    check_budget(record_property, f"decode_point_set/n={n}", duration)


@pytest.mark.parametrize("n", CODEC_SIZES)
def test_triangles_encode_budget(n, record_property):
    """Durée d'encodage de `Triangles` (n sommets, ~2n triangles)."""
    points, triangles = random_points(n), fake_triangles(n)
    duration = measure(lambda: encode_triangles(points, triangles))
    check_budget(record_property, f"encode_triangles/n={n}", duration)


@pytest.mark.parametrize("n", CODEC_SIZES)
def test_triangles_decode_budget(n, record_property):
    """Durée de décodage de `Triangles` (n sommets, ~2n triangles)."""
    data = encode_triangles(random_points(n), fake_triangles(n))
    duration = measure(lambda: decode_triangles(data))
    check_budget(record_property, f"decode_triangles/n={n}", duration)


# --- Codec : contrôle de croissance ------------------------------------------


def _codec_operations(n: int) -> dict[str, Callable[[], object]]:
    """Les quatre opérations du codec, prêtes à être mesurées pour `n`."""
    points, triangles = random_points(n), fake_triangles(n)
    point_set_data = encode_point_set(points)
    triangles_data = encode_triangles(points, triangles)
    return {
        "encode_point_set": lambda: encode_point_set(points),
        "decode_point_set": lambda: decode_point_set(point_set_data),
        "encode_triangles": lambda: encode_triangles(points, triangles),
        "decode_triangles": lambda: decode_triangles(triangles_data),
    }


@pytest.mark.parametrize(
    "operation",
    ["encode_triangles", "decode_triangles"],
)
def test_codec_growth(operation, record_property):
    """Doubler la taille des données ne doit pas exploser la durée du codec."""
    n = CODEC_GROWTH_N
    t_n = measure(_codec_operations(n)[operation])
    t_2n = measure(_codec_operations(2 * n)[operation])
    check_growth(record_property, f"{operation}/n={n}", "codec", t_n, t_2n)
