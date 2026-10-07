"""Outils géométriques servant d'oracle aux tests de triangulation.

Une triangulation n'est pas unique : on ne compare donc pas le résultat à une
valeur attendue, on vérifie des propriétés que toute triangulation valide
respecte (voir `assert_valid_triangulation`).

Ces fonctions sont volontairement simples, indépendantes de
l'implémentation testée, et elles-mêmes testées dans
`tests/unit/test_geometry.py`.

Les comparaisons à zéro utilisent une tolérance `eps`. Les produits
vectoriels et les projections grandissant comme le carré des coordonnées,
`assert_valid_triangulation` adapte cette tolérance à l'échelle des points
(voir `tolerance`).
"""

from collections.abc import Sequence

import pytest

from triangulator.models import Point, Triangle

EPS = 1e-12
"""Tolérance relative, pour des coordonnées d'ordre de grandeur 1."""


def tolerance(points: Sequence[Point]) -> float:
    """Tolérance absolue adaptée à l'échelle des coordonnées de `points`."""
    scale = max((abs(c) for p in points for c in p), default=1.0)
    return EPS * max(scale, 1.0) ** 2


def cross(o: Point, a: Point, b: Point) -> float:
    """Produit vectoriel `(a - o) x (b - o)` : > 0 si o, a, b tournent à gauche."""
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def triangle_area(a: Point, b: Point, c: Point) -> float:
    """Aire (non signée) du triangle abc."""
    return abs(cross(a, b, c)) / 2


def convex_hull(points: Sequence[Point]) -> list[Point]:
    """Enveloppe convexe (algorithme de la chaîne monotone d'Andrew).

    Les points alignés sur les côtés de l'enveloppe sont exclus du résultat.
    """
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def half_hull(sequence: list[Point]) -> list[Point]:
        hull: list[Point] = []
        for p in sequence:
            while len(hull) >= 2 and cross(hull[-2], hull[-1], p) <= 0:
                hull.pop()
            hull.append(p)
        return hull

    lower = half_hull(pts)
    upper = half_hull(list(reversed(pts)))
    return lower[:-1] + upper[:-1]


def polygon_area(polygon: Sequence[Point]) -> float:
    """Aire d'un polygone simple (formule du lacet)."""
    total = 0.0
    for i, (x1, y1) in enumerate(polygon):
        x2, y2 = polygon[(i + 1) % len(polygon)]
        total += x1 * y2 - x2 * y1
    return abs(total) / 2


def convex_hull_area(points: Sequence[Point]) -> float:
    """Aire de l'enveloppe convexe des points (0 si dégénérée)."""
    hull = convex_hull(points)
    return polygon_area(hull) if len(hull) >= 3 else 0.0


def triangles_overlap(
    t1: Sequence[Point], t2: Sequence[Point], eps: float = EPS
) -> bool:
    """Indique si les intérieurs de deux triangles se chevauchent.

    Théorème de l'axe séparateur : deux triangles convexes ont des intérieurs
    disjoints si et seulement si, sur l'une des normales à leurs côtés, leurs
    projections se touchent au plus en un point. Partager un côté ou un
    sommet n'est donc pas un chevauchement. Les deux triangles doivent être
    non dégénérés.
    """
    for tri in (t1, t2):
        for i in range(3):
            (x1, y1), (x2, y2) = tri[i], tri[(i + 1) % 3]
            axis = (y1 - y2, x2 - x1)
            proj1 = [axis[0] * x + axis[1] * y for x, y in t1]
            proj2 = [axis[0] * x + axis[1] * y for x, y in t2]
            if max(proj1) <= min(proj2) + eps or max(proj2) <= min(proj1) + eps:
                return False
    return True


def point_in_closed_triangle(
    p: Point, tri: Sequence[Point], eps: float = EPS
) -> bool:
    """Indique si `p` est dans le triangle ou sur l'un de ses côtés."""
    a, b, c = tri
    signs = (cross(a, b, p), cross(b, c, p), cross(c, a, p))
    has_neg = any(s < -eps for s in signs)
    has_pos = any(s > eps for s in signs)
    return not (has_neg and has_pos)


def assert_valid_triangulation(
    points: Sequence[Point], triangles: Sequence[Triangle]
) -> None:
    """Vérifie que `triangles` est une triangulation valide de `points`.

    Propriétés vérifiées (cf. PLAN.md §3) :

    1. chaque triangle a 3 indices entiers, dans les bornes, distincts ;
    2. aucun triangle n'est dégénéré (aire nulle) ;
    3. deux triangles ne se chevauchent jamais ;
    4. la somme des aires est égale à l'aire de l'enveloppe convexe (pas de
       trou) ;
    5. chaque point distinct est sommet d'au moins un triangle ;
    6. aucun point ne se trouve dans un triangle ou sur un de ses côtés sans
       en être un sommet (pas de « jonction en T »).
    """
    n = len(points)
    eps = tolerance(points)
    for tri in triangles:
        assert len(tri) == 3, f"triangle {tri} n'a pas 3 indices"
        assert all(type(i) is int for i in tri), f"indices non entiers : {tri}"
        assert all(0 <= i < n for i in tri), f"indice hors bornes : {tri}"
        assert len(set(tri)) == 3, f"indices répétés : {tri}"

    coords = [tuple(points[i] for i in tri) for tri in triangles]
    for tri, pts in zip(triangles, coords, strict=True):
        assert triangle_area(*pts) > eps, f"triangle dégénéré : {tri} = {pts}"

    # Boîtes englobantes : on ne teste le chevauchement que des triangles
    # dont les boîtes se recouvrent, pour rester rapide sur des centaines
    # de triangles.
    boxes = [
        (min(x for x, _ in p), max(x for x, _ in p),
         min(y for _, y in p), max(y for _, y in p))
        for p in coords
    ]
    for i in range(len(coords)):
        for j in range(i + 1, len(coords)):
            bi, bj = boxes[i], boxes[j]
            if bi[1] <= bj[0] or bj[1] <= bi[0] or bi[3] <= bj[2] or bj[3] <= bi[2]:
                continue
            assert not triangles_overlap(coords[i], coords[j], eps), (
                f"chevauchement : {triangles[i]} et {triangles[j]}"
            )

    total = sum(triangle_area(*pts) for pts in coords)
    assert total == pytest.approx(convex_hull_area(points), rel=1e-9, abs=eps), (
        "la somme des aires ne correspond pas à l'aire de l'enveloppe convexe"
    )

    used = {p for pts in coords for p in pts}
    if convex_hull_area(points) > 0:
        unused = set(points) - used
        assert not unused, f"points non utilisés : {sorted(unused)[:10]}"

    for p in set(points):
        for tri, pts in zip(triangles, coords, strict=True):
            if p not in pts:
                assert not point_in_closed_triangle(p, pts, eps), (
                    f"le point {p} est couvert par {tri} sans en être un sommet"
                )
