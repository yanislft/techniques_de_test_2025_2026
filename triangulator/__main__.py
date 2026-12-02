"""Lancement du serveur `Triangulator`.

Usage, avec le Python de l'environnement virtuel du projet (créé par
`make install`) : le Python du système n'a pas `flask`.

    .venv/bin/python -m triangulator --point-set-manager-url http://localhost:5000

Équivalents : `make run POINT_SET_MANAGER_URL=http://localhost:5000`, ou
`python -m triangulator ...` après `source .venv/bin/activate`.

L'URL du `PointSetManager` peut aussi être fournie par la variable
d'environnement `POINT_SET_MANAGER_URL` ; l'option l'emporte sur la
variable. Sans URL, le serveur refuse de démarrer : il répondrait `503` à
toutes les requêtes. L'URL n'est en revanche pas vérifiée au démarrage :
si rien n'y répond, chaque requête reçoit `503`.

Le serveur écoute par défaut sur `127.0.0.1:8000` (`--host`, `--port`).
Il s'agit du serveur de développement de Flask, seul serveur disponible
avec les dépendances de `requirements.txt`.
"""

import argparse
import os
from collections.abc import Sequence

from triangulator.app import create_app
from triangulator.point_set_client import PointSetClient

URL_VARIABLE = "POINT_SET_MANAGER_URL"
"""Variable d'environnement donnant l'URL racine du `PointSetManager`."""


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Lit les options de lancement.

    Args:
        argv: Arguments de la ligne de commande, sans le nom du programme ;
            `None` pour lire `sys.argv`.

    Returns:
        Les options : `point_set_manager_url`, `timeout`, `host`, `port`.

    """
    parser = argparse.ArgumentParser(
        prog="python -m triangulator",
        description="Micro-service de triangulation d'ensembles de points 2D.",
    )
    parser.add_argument(
        "--point-set-manager-url",
        default=os.environ.get(URL_VARIABLE),
        help=f"URL racine du PointSetManager (défaut : ${URL_VARIABLE})",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="délai maximal d'attente du PointSetManager, en secondes",
    )
    parser.add_argument("--host", default="127.0.0.1", help="adresse d'écoute")
    parser.add_argument("--port", type=int, default=8000, help="port d'écoute")
    args = parser.parse_args(argv)
    if not args.point_set_manager_url:
        parser.error(
            f"URL du PointSetManager manquante : --point-set-manager-url "
            f"ou variable {URL_VARIABLE}"
        )
    return args


def main(argv: Sequence[str] | None = None) -> None:
    """Construit l'application et la sert jusqu'à son arrêt.

    Args:
        argv: Arguments de la ligne de commande, sans le nom du programme ;
            `None` pour lire `sys.argv`.

    """
    args = parse_args(argv)
    client = PointSetClient(args.point_set_manager_url, timeout=args.timeout)
    create_app(client).run(host=args.host, port=args.port)


if __name__ == "__main__":
    main()
