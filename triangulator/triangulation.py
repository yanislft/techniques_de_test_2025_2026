"""Algorithme de triangulation d'un ensemble de points 2D.

Le module ne connaît ni HTTP ni le format binaire, il ne
manipule que des listes de points en mémoire.
"""

from collections.abc import Sequence

from triangulator.models import Point, Triangle


class TriangulationError(ValueError):
    """Ensemble de points impossible à trianguler.

    Levée quand aucun triangle ne peut être construit : moins de 3 points
    distincts, ou points distincts tous alignés. Ce n'est pas une panne de
    l'algorithme mais une entrée inexploitable ; l'API la traduit en `400`.
    """


def triangulate(points: Sequence[Point]) -> list[Triangle]:
    """Triangule l'ensemble de points donné.

    Le résultat est une triangulation valide quelconque (pas nécessairement
    de Delaunay) : les triangles sont non dégénérés, ne se chevauchent pas,
    couvrent exactement l'enveloppe convexe et utilisent tous les points.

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
    raise NotImplementedError
