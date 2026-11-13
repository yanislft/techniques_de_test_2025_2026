"""Algorithme de triangulation d'un ensemble de points 2D.

Le module ne connaît ni HTTP ni le format binaire, il ne
manipule que des listes de points en mémoire.

Algorithme : triangulation par **balayage**, en O(N log N).

1. Les doublons sont écartés (seule la première occurrence d'un point sert
   de sommet) et les points distincts sont triés par x, puis par y.
2. Les premiers points peuvent être alignés : on cherche le premier point
   hors de leur droite et on le relie à chacun d'eux (un éventail). S'il
   n'existe pas, tous les points sont alignés.
3. Chaque point suivant est, grâce au tri, strictement à l'extérieur de
   l'enveloppe convexe des points déjà traités. On le relie à chaque arête
   de l'enveloppe qu'il « voit » (il est strictement à sa droite), puis on
   remplace ces arêtes par les deux qui le rejoignent.

Les arêtes visibles forment une chaîne qui contient toujours le point
ajouté juste avant (le plus grand dans l'ordre du tri) : on la parcourt à
partir de lui, dans les deux sens. Chaque arête parcourue disparaît de
l'enveloppe, donc ce parcours coûte O(N) au total ; le tri domine.

Les points alignés sur un côté de l'enveloppe restent des sommets de
l'enveloppe : les points suivants s'y relient, ce qui évite les
« jonctions en T ».
"""

from collections.abc import Sequence

from triangulator.models import Point, Triangle


def _cross(o: Point, a: Point, b: Point) -> float:
    """Produit vectoriel `(a - o) x (b - o)`.

    Positif si `b` est à gauche de la droite orientée `o -> a`, négatif s'il
    est à droite, nul si les trois points sont alignés.
    """
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


class TriangulationError(ValueError):
    """Ensemble de points impossible à trianguler.

    Levée quand aucun triangle ne peut être construit : moins de 3 points
    distincts, ou points distincts tous alignés. Ce n'est pas une panne de
    l'algorithme mais une entrée inexploitable ; l'API la traduit en `400`.
    """


def triangulate(points: Sequence[Point]) -> list[Triangle]:
    """Triangule l'ensemble de points donné.

    Le résultat est une triangulation valide quelconque : les triangles sont
    non dégénérés, ne se chevauchent pas, couvrent exactement l'enveloppe
    convexe et utilisent tous les points.

    Args:
        points: Les points à trianguler. Ils ne sont pas modifiés et peuvent
            contenir des doublons.

    Returns:
        Les triangles, dont chaque indice référence un élément de `points`.
        La liste n'est jamais vide.

    Raises:
        TriangulationError: Si moins de 3 points sont distincts, ou si les
            points distincts sont tous alignés.

    """
    # 1. Points distincts, triés ; `ids[i]` est l'indice dans `points` du
    #    i-ème point trié (sa première occurrence).
    first_index: dict[Point, int] = {}
    for index, point in enumerate(points):
        first_index.setdefault(point, index)
    pts = sorted(first_index)
    if len(pts) < 3:
        raise TriangulationError(
            f"{len(pts)} point(s) distinct(s) : il en faut au moins 3"
        )
    ids = [first_index[p] for p in pts]

    # 2. Éventail : pts[0..k-1] sont alignés, pts[k] est hors de leur droite.
    k = next(
        (i for i in range(2, len(pts)) if _cross(pts[0], pts[1], pts[i]) != 0),
        None,
    )
    if k is None:
        raise TriangulationError("les points distincts sont tous alignés")
    triangles = [(ids[i], ids[i + 1], ids[k]) for i in range(k - 1)]

    # Enveloppe convexe courante : liste doublement chaînée de positions
    # dans `pts`, dans le sens trigonométrique (intérieur à gauche).
    if _cross(pts[0], pts[1], pts[k]) > 0:
        ring = list(range(k + 1))
    else:
        ring = [0, k, *range(k - 1, 0, -1)]
    nxt = [0] * len(pts)
    prv = [0] * len(pts)
    for a, b in zip(ring, ring[1:] + ring[:1], strict=True):
        nxt[a] = b
        prv[b] = a

    # 3. Balayage des points restants.
    last = k
    for p in range(k + 1, len(pts)):
        point = pts[p]
        right = last
        while _cross(pts[right], pts[nxt[right]], point) < 0:
            triangles.append((ids[right], ids[nxt[right]], ids[p]))
            right = nxt[right]
        left = last
        while _cross(pts[prv[left]], pts[left], point) < 0:
            triangles.append((ids[prv[left]], ids[left], ids[p]))
            left = prv[left]
        # Les sommets entre `left` et `right` quittent l'enveloppe.
        nxt[left], prv[p], nxt[p], prv[right] = p, left, right, p
        last = p
    return triangles
