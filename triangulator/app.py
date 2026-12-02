"""API HTTP du `Triangulator` (spécification `api/triangulator.yml`).

Une seule route, `GET /triangulation/{pointSetId}`, qui récupère le
`PointSet` auprès du `PointSetManager`, le triangule et renvoie la
structure `Triangles` au format binaire.

Les erreurs sont renvoyées en JSON, au format `Error` de la spécification
(`{"code": ..., "message": ...}`) :

| Situation | Statut | `code` |
|---|---|---|
| `pointSetId` n'est pas un UUID | `400` | `INVALID_POINT_SET_ID` |
| Triangulation impossible (cf. `TriangulationError`) | `400` | `NOT_TRIANGULABLE` |
| `PointSet` inconnu du `PointSetManager` | `404` | `POINT_SET_NOT_FOUND` |
| `PointSet` reçu invalide ou réponse inattendue | `500` | `INVALID_POINT_SET_DATA` |
| Toute autre erreur interne | `500` | `TRIANGULATION_FAILED` |
| `PointSetManager` injoignable ou en panne | `503` | `POINT_SET_MANAGER_UNAVAILABLE` |
"""

import re

from flask import Flask, Response, jsonify

from triangulator.codec import CodecError, encode_triangles
from triangulator.point_set_client import (
    PointSetClientError,
    PointSetManagerUnavailableError,
    PointSetNotFoundError,
    PointSetSource,
)
from triangulator.triangulation import TriangulationError, triangulate

_UUID = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    re.IGNORECASE,
)
"""Forme canonique 8-4-4-4-12 d'un UUID, sans tenir compte de la casse.

`uuid.UUID` accepterait aussi les formes sans tirets, entre accolades ou
`urn:uuid:` : elles sont refusées pour qu'un `PointSet` n'ait qu'une URL.
"""


def _error(status: int, code: str, message: str) -> tuple[Response, int]:
    """Construit une réponse d'erreur au format `Error` de la spécification."""
    return jsonify(code=code, message=message), status


def create_app(point_set_source: PointSetSource) -> Flask:
    """Crée l'application Flask du `Triangulator`.

    Args:
        point_set_source: D'où proviennent les `PointSet` : un
            `triangulator.point_set_client.PointSetClient` en production,
            un double dans les tests.

    Returns:
        L'application, prête à être servie.

    """
    app = Flask(__name__)

    @app.get("/triangulation/<point_set_id>")
    def get_triangulation(point_set_id: str) -> Response | tuple[Response, int]:
        """Renvoie la triangulation du `PointSet` `point_set_id`."""
        if not _UUID.fullmatch(point_set_id):
            return _error(
                400,
                "INVALID_POINT_SET_ID",
                "pointSetId doit être un UUID de la forme 8-4-4-4-12",
            )

        # Les deux sous-classes avant `PointSetClientError`, qui les englobe.
        try:
            points = point_set_source.get_point_set(point_set_id)
        except PointSetNotFoundError:
            return _error(404, "POINT_SET_NOT_FOUND", "PointSet introuvable")
        except PointSetManagerUnavailableError:
            return _error(
                503,
                "POINT_SET_MANAGER_UNAVAILABLE",
                "le PointSetManager est injoignable ou en panne",
            )
        except (PointSetClientError, CodecError):
            app.logger.exception("PointSet invalide reçu pour %s", point_set_id)
            return _error(
                500,
                "INVALID_POINT_SET_DATA",
                "le PointSet reçu du PointSetManager est invalide",
            )

        try:
            body = encode_triangles(points, triangulate(points))
        except TriangulationError as error:
            return _error(400, "NOT_TRIANGULABLE", str(error))
        except Exception:
            # Le détail reste dans le journal : il ne regarde pas le client.
            app.logger.exception("échec de la triangulation de %s", point_set_id)
            return _error(500, "TRIANGULATION_FAILED", "la triangulation a échoué")

        return Response(body, mimetype="application/octet-stream")

    return app
