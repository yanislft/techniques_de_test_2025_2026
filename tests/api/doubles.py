"""Doubles de test du `PointSetManager`.

Deux niveaux de simulation :

- `FakePointSetSource` remplace le client HTTP dans les tests de l'API :
  on choisit directement les points renvoyés ou l'exception levée, sans
  réseau.
- `StubPointSetManager` est un vrai serveur HTTP local (bibliothèque
  standard) qui joue le rôle du `PointSetManager` dans les tests du client :
  les échecs réseau (connexion refusée, délai dépassé) sont alors réels et
  non simulés.
"""

import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from triangulator.models import Point


class FakePointSetSource:
    """Source de `PointSet` contrôlée par le test.

    Renvoie `points`, ou lève `error` si elle est fournie. Les identifiants
    demandés sont enregistrés dans `requested_ids`, pour vérifier que l'API
    transmet le bon identifiant, ou n'appelle pas la source du tout.
    """

    def __init__(
        self, points: list[Point] | None = None, error: Exception | None = None
    ) -> None:
        """Prépare la réponse : `points`, ou l'exception `error`."""
        self.points = points if points is not None else []
        self.error = error
        self.requested_ids: list[str] = []

    def get_point_set(self, point_set_id: str) -> list[Point]:
        """Enregistre l'appel puis renvoie les points ou lève l'erreur."""
        self.requested_ids.append(point_set_id)
        if self.error is not None:
            raise self.error
        return list(self.points)


class StubPointSetManager:
    """Serveur HTTP local qui répond ce que le test a configuré.

    Attributs modifiables par le test avant la requête :

    - `status`, `body`, `content_type` : la réponse à renvoyer ;
    - `hang` : si vrai, le serveur ne répond pas (jusqu'à `stop`), pour
      provoquer un dépassement de délai côté client.

    Les requêtes reçues sont enregistrées dans `requests` sous la forme
    `(méthode, chemin)`.
    """

    def __init__(self) -> None:
        """Démarre le serveur sur un port libre de `127.0.0.1`."""
        self.status = 200
        self.body = b""
        self.content_type = "application/octet-stream"
        self.hang = False
        self.requests: list[tuple[str, str]] = []
        self._release = threading.Event()

        stub = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802 (nom imposé par http.server)
                # Chemin lu dans la ligne de requête brute : `self.path` est
                # normalisé par `http.server` (`//pointset` y devient
                # `/pointset`), ce qui masquerait un `//` envoyé par le client.
                stub.requests.append(("GET", self.requestline.split()[1]))
                if stub.hang:
                    stub._release.wait(timeout=10)
                try:
                    self.send_response(stub.status)
                    self.send_header("Content-Type", stub.content_type)
                    self.send_header("Content-Length", str(len(stub.body)))
                    self.end_headers()
                    self.wfile.write(stub.body)
                except OSError:
                    pass  # Le client a abandonné (délai dépassé).

            def log_message(self, format: str, *args: object) -> None:
                pass  # Pas de journal sur la sortie des tests.

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self._server.block_on_close = False
        # Par défaut, `serve_forever` ne voit la demande d'arrêt qu'au bout de
        # 0,5 s, soit 0,5 s de plus pour chaque test qui utilise le serveur.
        self._thread = threading.Thread(
            target=self._server.serve_forever, kwargs={"poll_interval": 0.05}
        )
        self._thread.start()

    @property
    def url(self) -> str:
        """URL racine du serveur, par exemple `http://127.0.0.1:54321`."""
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def stop(self) -> None:
        """Libère une éventuelle requête bloquée et arrête le serveur."""
        self._release.set()
        self._server.shutdown()
        self._server.server_close()
        self._thread.join()


def unused_url() -> str:
    """URL d'un port local sur lequel rien n'écoute (connexion refusée)."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}"
