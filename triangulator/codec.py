"""(Dé)sérialisation des représentations binaires `PointSet` et `Triangles`.

Tous les champs sont encodés en **little-endian**.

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

import math
import struct
from collections.abc import Sequence

from triangulator.models import Point, Triangle

_COUNT = struct.Struct("<I")
"""Un compteur `unsigned long` : 4 octets, little-endian."""

_POINT_SIZE = 8
"""Taille d'un point : deux `float` de 4 octets."""

_TRIANGLE_SIZE = 12
"""Taille d'un triangle : trois `unsigned long` de 4 octets."""


class CodecError(ValueError):
    """Données binaires invalides, ou valeurs impossibles à encoder."""


def _check_finite(coords: Sequence[float]) -> None:
    """Lève une `CodecError` si une coordonnée est NaN ou infinie."""
    if not all(map(math.isfinite, coords)):
        raise CodecError("coordonnée non finie (NaN ou infini)")


def _read_count(data: bytes, offset: int, what: str) -> int:
    """Lit le compteur situé à `offset`, en vérifiant qu'il est présent."""
    if len(data) < offset + _COUNT.size:
        raise CodecError(f"données tronquées : compteur de {what} absent")
    return _COUNT.unpack_from(data, offset)[0]


def _read_points(data: bytes) -> tuple[list[Point], int]:
    """Lit le `PointSet` en tête de `data`.

    Returns:
        Les points et la position du premier octet qui suit le `PointSet`.

    """
    count = _read_count(data, 0, "points")
    end = _COUNT.size + count * _POINT_SIZE
    # La longueur est vérifiée avant tout décodage : un compteur énorme
    # dans des données courtes n'entraîne aucune allocation.
    if len(data) < end:
        raise CodecError(
            f"données tronquées : {count} points annoncés, "
            f"{len(data)} octets reçus au lieu d'au moins {end}"
        )
    coords = struct.unpack_from(f"<{2 * count}f", data, _COUNT.size)
    _check_finite(coords)
    return list(zip(coords[0::2], coords[1::2], strict=True)), end


def _check_no_trailing_bytes(data: bytes, end: int) -> None:
    """Lève une `CodecError` si des octets suivent la position `end`."""
    if len(data) != end:
        raise CodecError(f"{len(data) - end} octet(s) en trop après la structure")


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
    coords = [c for point in points for c in point]
    # `struct` refuse les valeurs hors de la plage float32 mais accepte NaN
    # et l'infini : ceux-ci doivent être vérifiés à part.
    _check_finite(coords)
    try:
        return struct.pack(f"<I{len(coords)}f", len(points), *coords)
    except OverflowError as error:
        raise CodecError("coordonnée hors de la plage d'un float 32 bits") from error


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
    points, end = _read_points(data)
    _check_no_trailing_bytes(data, end)
    return points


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
    indices = [i for triangle in triangles for i in triangle]
    if indices and (min(indices) < 0 or max(indices) >= len(vertices)):
        raise CodecError(
            f"indice de sommet hors bornes ({len(vertices)} sommets)"
        )
    triangles_part = struct.pack(
        f"<I{len(indices)}I", len(triangles), *indices
    )
    return encode_point_set(vertices) + triangles_part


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
    vertices, offset = _read_points(data)
    count = _read_count(data, offset, "triangles")
    start = offset + _COUNT.size
    end = start + count * _TRIANGLE_SIZE
    if len(data) < end:
        raise CodecError(
            f"données tronquées : {count} triangles annoncés, "
            f"{len(data)} octets reçus au lieu d'au moins {end}"
        )
    _check_no_trailing_bytes(data, end)
    indices = struct.unpack_from(f"<{3 * count}I", data, start)
    # Les indices sont non signés : seule la borne haute est à vérifier.
    if indices and max(indices) >= len(vertices):
        raise CodecError(
            f"indice de sommet hors bornes ({len(vertices)} sommets)"
        )
    triangles = list(
        zip(indices[0::3], indices[1::3], indices[2::3], strict=True)
    )
    return vertices, triangles
