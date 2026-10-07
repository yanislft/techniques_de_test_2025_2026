"""Micro-service de triangulation d'ensembles de points 2D.

Sous-modules :

- `triangulator.models` : types de données partagés (points, triangles).
- `triangulator.codec` : (dé)sérialisation des formats binaires `PointSet`
  et `Triangles`.
- `triangulator.triangulation` : algorithme de triangulation, pur et sans
  dépendance HTTP.
"""
