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

from flask import Flask, Response

from triangulator.point_set_client import PointSetSource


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
    def get_triangulation(point_set_id: str) -> Response:
        """Renvoie la triangulation du `PointSet` `point_set_id`."""
        raise NotImplementedError

    return app
