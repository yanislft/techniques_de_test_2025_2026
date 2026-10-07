"""(Dé)sérialisation des représentations binaires `PointSet` et `Triangles`.

L'énoncé ne fixe pas l'ordre des octets : ce module utilise le
**little-endian** pour tous les champs.

- `PointSet` : un `unsigned long` (4 octets) donnant le nombre N de points,
  puis N fois deux `float` (4 octets chacun) pour X et Y.
- `Triangles` : un `PointSet` décrivant les sommets, puis un `unsigned long`
  donnant le nombre T de triangles, puis T fois trois `unsigned long` qui
  sont les indices des sommets de chaque triangle.

Les coordonnées étant stockées en `float` 32 bits, un aller-retour
encodage/décodage arrondit les valeurs à la précision simple.

Le décodage est strict : toute incohérence lève une `CodecError` plutôt que
d'être ignorée ou corrigée silencieusement.
"""

from collections.abc import Sequence

from triangulator.models import Point, Triangle


class CodecError(ValueError):
    """Données binaires invalides, ou valeurs impossibles à encoder."""


def encode_point_set(points: Sequence[Point]) -> bytes:
    """Encode une liste de points au format binaire `PointSet`.

    Args:
        points: Les points à encoder.

    Returns:
        La représentation binaire du `PointSet`.

    Raises:
        CodecError: Si une coordonnée n'est pas finie (NaN, infini) ou ne
            tient pas dans un `float` 32 bits.

    """
    raise NotImplementedError


def decode_point_set(data: bytes) -> list[Point]:
    """Décode une représentation binaire `PointSet`.

    Args:
        data: Les octets à décoder, qui doivent contenir exactement un
            `PointSet`.

    Returns:
        La liste des points, dans l'ordre de la représentation binaire.

    Raises:
        CodecError: Si les données sont tronquées, trop longues, ou
            contiennent une coordonnée non finie.

    """
    raise NotImplementedError


def encode_triangles(
    vertices: Sequence[Point], triangles: Sequence[Triangle]
) -> bytes:
    """Encode des sommets et des triangles au format binaire `Triangles`.

    Args:
        vertices: Les sommets, encodés comme un `PointSet`.
        triangles: Les triangles, dont chaque indice référence `vertices`.

    Returns:
        La représentation binaire de `Triangles`.

    Raises:
        CodecError: Si un indice de sommet est hors des bornes de `vertices`,
            ou si une coordonnée est invalide (voir `encode_point_set`).

    """
    raise NotImplementedError


def decode_triangles(data: bytes) -> tuple[list[Point], list[Triangle]]:
    """Décode une représentation binaire `Triangles`.

    Args:
        data: Les octets à décoder, qui doivent contenir exactement une
            structure `Triangles`.

    Returns:
        Le couple `(sommets, triangles)`.

    Raises:
        CodecError: Si les données sont tronquées, trop longues, contiennent
            une coordonnée non finie ou un indice de sommet hors bornes.

    """
    raise NotImplementedError
