"""Micro-service de triangulation d'ensembles de points 2D.

Sous-modules :

- `triangulator.models` : types de données partagés (points, triangles).
- `triangulator.codec` : (dé)sérialisation des formats binaires `PointSet`
  et `Triangles`.
- `triangulator.triangulation` : algorithme de triangulation, pur et sans
  dépendance HTTP.
- `triangulator.point_set_client` : client HTTP du `PointSetManager`.
- `triangulator.app` : API HTTP Flask (`GET /triangulation/{pointSetId}`).

Lancement du serveur (module `triangulator.__main__`), avec le Python de
l'environnement virtuel du projet (créé par `make install`), seul à
disposer de `flask` :

    .venv/bin/python -m triangulator --point-set-manager-url http://localhost:5000

ou `make run POINT_SET_MANAGER_URL=http://localhost:5000`. Après
`source .venv/bin/activate`, `python -m triangulator` suffit.

L'URL peut aussi venir de la variable `POINT_SET_MANAGER_URL`. Options :
`--host` (défaut `127.0.0.1`), `--port` (défaut `8000`), `--timeout`
(délai d'attente du `PointSetManager`, défaut 5 s).
"""

__pdoc__ = {"__main__": True}
"""Inclut `triangulator.__main__` dans la documentation, que pdoc omet par
défaut (nom commençant par `_`)."""
