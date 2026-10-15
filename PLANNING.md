# Planning de réalisation du TP — Triangulator

> Hypothèse : 4 séances au total (le minimum mentionné dans le [README](README.md)).
> ⚠️ Point d'attention : l'énoncé prévoit que la version "tests only" soit rendue
> **fin de séance 4** et que la version complète soit rendue **fin de la dernière
> séance**. Si le TP compte réellement 4 séances, ces deux rendus tombent le même
> jour, ce qui est très serré (il ne resterait quasiment plus de temps pour
> implémenter après avoir fini le setup de tests). **À vérifier auprès de
> l'enseignant** — si le TP compte en réalité plus de séances, il suffit de
> répartir les tâches de la séance 4 ci-dessous sur les séances supplémentaires
> (le contenu reste valable, seul le découpage temporel change).

## Vue d'ensemble des rendus

| Rendu | Contenu | Échéance |
|---|---|---|
| `PLAN.md` | Plan de tests (quoi tester, pourquoi, comment) | Fin séance 1 |
| Squelette + tests | Setup de test complet, implémentation absente (tests en échec attendu) | Fin séance 4 |
| Version finale | Implémentation complète, tests verts, lint clean, doc générée | Fin dernière séance |
| `RETEX.md` | Retour d'expérience | Fin dernière séance |

---

## Séance 1 — Analyse & plan de tests

**Objectif : produire `PLAN.md`, sans écrire de code.**

- [x] Lire en détail les specs OpenAPI [`api/triangulator.yml`](api/triangulator.yml)
      et [`api/point_set_manager.yml`](api/point_set_manager.yml).
- [x] Clarifier les formats binaires `PointSet` et `Triangles` (tailles, ordre des
      champs, endianness à choisir puisqu'elle n'est pas précisée — la fixer et
      la documenter).
- [x] Esquisser l'architecture interne du `Triangulator` :
  - module de (dé)sérialisation binaire (`codec`)
  - module algorithme de triangulation (pur, sans dépendance HTTP)
  - module client HTTP vers le `PointSetManager` (stdlib `urllib`, `flask` étant
    la seule dépendance tierce autorisée)
  - module API Flask (routes, gestion des codes d'erreur)
- [x] Rédiger `PLAN.md` en listant, pour chaque niveau, les cas à tester :
  - **Codec binaire** : encode/decode `PointSet` (0 point, 1 point, N points),
    encode/decode `Triangles`, round-trip encode→decode, données tronquées ou
    malformées, valeurs limites (float NaN/inf, grands nombres de points).
  - **Algorithme de triangulation** : propriétés générales (tous les points sont
    utilisés comme sommets, les indices de triangles sont valides, pas de
    triangle dégénéré/aire nulle), cas particuliers (points colinéaires, points
    dupliqués, < 3 points, points formant un polygone convexe simple, etc.).
  - **API HTTP bout en bout** : happy path (`GET /triangulation/{id}` → 200 +
    binaire correct), `pointSetId` invalide → 400, id inconnu (404 renvoyé par le
    `PointSetManager`) → 404, `PointSetManager` injoignable → 503, échec de
    l'algorithme → 500. Comme le `PointSetManager` est une dépendance externe,
    prévoir de le simuler (mock/fake) pour ces tests.
  - **Tests de performance** : temps de triangulation en fonction de N (ex. 10,
    100, 1 000, 10 000 points), temps d'encode/decode binaire en fonction de N ;
    prévoir de les isoler (marker `pytest` dédié, ex. `@pytest.mark.perf`) pour
    respecter la contrainte `make unit_test` / `make perf_test`.
- [x] Relire `PLAN.md` en se demandant "est-ce que 100% de couverture avec ces
      tests voudrait vraiment dire que le composant marche ?" pour éviter les
      tests creux.

**Livrable fin de séance 1 : `PLAN.md` complet.**

---

## Séance 2 — Squelette du projet & tests du codec / algorithme

**Objectif : structure de projet posée, premiers tests écrits (en échec).**

- [x] Créer l'environnement virtuel, installer `requirements.txt` +
      `dev_requirements.txt`.
- [x] Mettre en place l'arborescence du package (ex. `triangulator/`,
      `tests/unit/`, `tests/perf/`, `tests/api/`).
- [x] Écrire le `Makefile` avec les cibles demandées : `test`, `unit_test`,
      `perf_test`, `coverage`, `lint`, `doc` (même si les commandes sous-jacentes
      échouent encore faute d'implémentation).
- [x] Configurer `pytest` pour séparer tests normaux et tests de performance
      (marker + `pyproject.toml`/`pytest.ini`, `addopts` pour exclure `perf` par
      défaut sur `unit_test`).
- [x] Écrire les squelettes de modules (`codec.py`, `triangulation.py`, etc.) avec
      signatures de fonctions, types, et docstrings (pour être `ruff`-compliant
      dès le départ sur la règle `D`), corps `raise NotImplementedError`.
- [x] Écrire les tests unitaires du **codec binaire** (encode/decode `PointSet` et
      `Triangles`) d'après `PLAN.md`.
- [x] Écrire les tests unitaires de l'**algorithme de triangulation** (propriétés
      + cas particuliers) d'après `PLAN.md`.
- [x] Lancer `ruff check` et corriger ce qui peut l'être dès maintenant (docstrings
      manquantes, imports, style) sur le code déjà écrit.

**Fin de séance 2 : codec + algorithme couverts par des tests (rouges), lint
propre sur le code existant.**

---

## Séance 3 — Squelette API Flask, tests d'intégration & tests de perf

**Objectif : setup de test complet à l'exception des derniers ajustements.**

- [x] Écrire le squelette de l'app Flask : routes définies conformément à
      `triangulator.yml`, corps non implémenté (ex. 501 ou `NotImplementedError`).
- [x] Concevoir comment simuler le `PointSetManager` dans les tests (ex. une petite
      classe/fonction fake injectée à la place du vrai client HTTP, ou un serveur
      Flask factice démarré en mémoire pour les tests bout en bout) — pas de lib
      de mock HTTP tierce, `unittest.mock` de la stdlib est disponible.
      → Les deux : faux client injecté pour l'API, serveur HTTP local
      (stdlib) pour le client, et quelques tests de bout en bout.
- [x] Écrire les tests d'intégration API HTTP (via le test client Flask) pour
      chaque cas listé dans `PLAN.md` (200, 400, 404, 500, 503).
- [x] Écrire les tests de performance (`tests/perf/`), avec le marker dédié, pour
      la triangulation et le codec, sur plusieurs tailles de jeux de points.
      (Fait en avance, après la séance 2.)
- [x] Vérifier que `make test`, `make unit_test`, `make perf_test` s'exécutent
      bien (échouent pour cause de `NotImplementedError`, mais ne plantent pas
      pour des raisons de configuration).
- [x] Vérifier la config de `coverage` (`make coverage` doit tourner, même avec un
      taux de couverture encore partiel côté implémentation).
- [x] `ruff check` sur l'ensemble du projet, correction au fil de l'eau.

**Fin de séance 3 : tout le setup de test est en place et exécutable.**

---

## Séance 4 — Finalisation du setup de tests puis implémentation complète

**Attention : séance chargée si c'est bien la dernière (cf. remarque en tête de
document). Prioriser dans l'ordre ci-dessous, et être prêt à couper large sur
l'algorithme de triangulation (une version simple mais correcte plutôt
qu'une Delaunay optimisée) si le temps manque.**

### Bloc A — Finaliser et livrer le setup de tests (à faire en tout premier)

- [ ] Revue rapide de `PLAN.md` vs. tests écrits : combler les trous éventuels.
- [ ] S'assurer que tous les tests échouent proprement (pas d'erreurs de config,
      juste des échecs liés à l'absence d'implémentation).
- [ ] Commit/tag de cette version "tests only" → **rendu intermédiaire**.

### Bloc B — Implémentation

- [ ] Implémenter le codec binaire (encode/decode `PointSet`, `Triangles`) jusqu'à
      faire passer les tests correspondants.
- [ ] Implémenter l'algorithme de triangulation jusqu'à faire passer les tests
      correspondants (ex. triangulation incrémentale simple ; viser une
      implémentation correcte et testée plutôt qu'optimale).
- [ ] Implémenter le client HTTP vers le `PointSetManager` (gestion des erreurs
      réseau → 503, 404 relayé, etc.).
- [ ] Implémenter les routes Flask et le mapping vers les codes d'erreur HTTP
      attendus par `triangulator.yml`.
- [ ] Faire passer `make test` en entier (ajuster les tests si la réalité de
      l'implémentation le justifie — c'est prévu et attendu par l'énoncé).

### Bloc C — Qualité & documentation

- [ ] `make lint` → 0 erreur `ruff`.
- [ ] `make coverage` → vérifier que l'ensemble du code est couvert, repérer et
      combler les trous non pertinents (pas juste faire du chiffre).
- [ ] `make doc` → vérifier que la documentation générée est cohérente et lisible.

### Bloc D — Rétrospective

- [ ] Rédiger `RETEX.md` : ce qui a bien/mal fonctionné, ce qui serait fait
      différemment, pertinence du plan initial (`PLAN.md`) a posteriori, écarts
      entre les tests prévus et les tests finalement utiles.

**Livrable fin de séance 4 (= dernière séance dans cette hypothèse) :
implémentation complète + `RETEX.md`.**

---

## Notes transverses (à garder en tête sur toutes les séances)

- **Test-first strict** : ne pas céder à la tentation d'écrire l'implémentation
  avant le test correspondant, même quand la solution semble évidente.
- **Pas de dépendance tierce hors `flask`** pour le code de production — vérifier
  à chaque ajout d'import que ça reste dans `requirements.txt`.
- **Couverture ≠ pertinence** : à chaque test ajouté, se demander ce qu'il
  détecterait comme régression réelle.
- Tenir `PLAN.md` à jour si des tests prévus s'avèrent finalement non pertinents
  ou si de nouveaux cas apparaissent en implémentant — et noter ces écarts pour
  `RETEX.md`.
