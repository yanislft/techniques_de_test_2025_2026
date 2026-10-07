"""Algorithme de triangulation d'un ensemble de points 2D.

Le module est pur : il ne connaît ni HTTP ni le format binaire, il ne
manipule que des listes de points en mémoire.
"""

from collections.abc import Sequence

from triangulator.models import Point, Triangle


def triangulate(points: Sequence[Point]) -> list[Triangle]:
    """Triangule l'ensemble de points donné.

    Le résultat est une triangulation valide quelconque (pas nécessairement
    de Delaunay) : les triangles sont non dégénérés, ne se chevauchent pas,
    couvrent exactement l'enveloppe convexe et utilisent tous les points.

    Les entrées dégénérées (moins de 3 points distincts, ou points tous
    alignés) ne sont pas des erreurs : elles donnent simplement 0 triangle.

    Args:
        points: Les points à trianguler. Ils ne sont pas modifiés et peuvent
            contenir des doublons.

    Returns:
        Les triangles, dont chaque indice référence un élément de `points`.

    """
    raise NotImplementedError
