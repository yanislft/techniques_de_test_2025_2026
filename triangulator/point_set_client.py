"""Client HTTP du `PointSetManager`.

Seule la bibliothèque standard (`urllib`) est utilisée, `flask` étant la
seule dépendance tierce autorisée.

Le client traduit les réponses du `PointSetManager` en exceptions, que
l'API traduit à son tour en codes HTTP :

- succès (`200`, et plus largement `2xx`) : le corps est décodé comme un
  `PointSet` ; des données invalides lèvent une
  `triangulator.codec.CodecError` ;
- `404` : `PointSetNotFoundError` ;
- erreur `5xx`, connexion impossible ou délai dépassé :
  `PointSetManagerUnavailableError` ;
- tout autre code d'erreur : `PointSetClientError` (réponse inattendue).

Un `2xx` autre que `200` n'est pas distingué : son corps passe par le même
décodage strict, et l'API traduit `CodecError` et `PointSetClientError` par
la même réponse (`500` `INVALID_POINT_SET_DATA`).
"""

from typing import Protocol
from urllib.error import HTTPError
from urllib.request import urlopen

from triangulator.codec import decode_point_set
from triangulator.models import Point


class PointSetClientError(Exception):
    """Réponse inattendue du `PointSetManager`."""


class PointSetNotFoundError(PointSetClientError):
    """Le `PointSetManager` ne connaît pas l'identifiant demandé."""


class PointSetManagerUnavailableError(PointSetClientError):
    """Le `PointSetManager` est injoignable ou en panne."""


class PointSetSource(Protocol):
    """Ce dont l'API a besoin pour obtenir un `PointSet`.

    `PointSetClient` en est l'implémentation réelle ; les tests de l'API lui
    substituent un double.
    """

    def get_point_set(self, point_set_id: str) -> list[Point]:
        """Renvoie les points du `PointSet` identifié par `point_set_id`."""
        ...


class PointSetClient:
    """Client HTTP du `PointSetManager`."""

    def __init__(self, base_url: str, timeout: float = 5.0) -> None:
        """Crée un client.

        Args:
            base_url: URL racine du `PointSetManager`, par exemple
                `http://localhost:5000`, avec ou sans `/` final.
            timeout: Délai maximal d'attente d'une réponse, en secondes.

        """
        self.base_url = base_url
        self.timeout = timeout

    def get_point_set(self, point_set_id: str) -> list[Point]:
        """Récupère un `PointSet` par `GET /pointset/{pointSetId}`.

        Args:
            point_set_id: Identifiant du `PointSet`, transmis tel quel.

        Returns:
            Les points du `PointSet`, dans l'ordre reçu.

        Raises:
            PointSetNotFoundError: Si le `PointSetManager` répond `404`.
            PointSetManagerUnavailableError: S'il répond une erreur `5xx`,
                ou si la connexion échoue ou dépasse `timeout`.
            PointSetClientError: Pour tout autre code d'erreur.
            triangulator.codec.CodecError: Si le corps d'une réponse de
                succès n'est pas un `PointSet` valide.

        """
        url = f"{self.base_url.rstrip('/')}/pointset/{point_set_id}"
        try:
            with urlopen(url, timeout=self.timeout) as response:
                body = response.read()
        except HTTPError as error:
            # Réponse reçue, mais avec un code d'erreur (4xx, 5xx).
            error.close()
            if error.code == 404:
                raise PointSetNotFoundError(point_set_id) from error
            if 500 <= error.code < 600:
                raise PointSetManagerUnavailableError(
                    f"le PointSetManager a répondu {error.code}"
                ) from error
            raise PointSetClientError(
                f"réponse inattendue du PointSetManager : {error.code}"
            ) from error
        except OSError as error:
            # Pas de réponse exploitable : connexion refusée, délai dépassé
            # (pendant l'envoi, l'attente ou la lecture), connexion coupée.
            # `URLError` et `TimeoutError` sont des `OSError`.
            raise PointSetManagerUnavailableError(
                f"PointSetManager injoignable : {error}"
            ) from error
        return decode_point_set(body)
