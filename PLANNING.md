# Planning de réalisation du TP — Triangulator

> Le rendu de la séance 4 ne comprend **aucune implémentation** : la logique du
> composant reste absente et il est normal que les tests soient en erreur.
> L'implémentation commence après ce rendu et tient en deux séances de 3 h
> (séances 5 et 6, la dernière).

## Vue d'ensemble des rendus

| Rendu | Contenu | Échéance |
|---|---|---|
| `PLAN.md` | Plan de tests (quoi tester, pourquoi, comment) | Fin séance 1 |
| Squelette + tests | Setup de test complet, implémentation absente (tests en échec attendu) | Fin séance 4 |
| Version finale | Implémentation complète, tests verts, lint clean, doc générée | Fin séance 6 (dernière) |
| `RETEX.md` | Retour d'expérience | Fin séance 6 (dernière) |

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

## Séance 4 — Finalisation et rendu du setup de tests

**Objectif : rendre le plan mis en application, sans implémenter la logique du
composant.**

- [x] Revue rapide de `PLAN.md` vs. tests écrits : combler les trous éventuels.
- [x] S'assurer que les tests échouent proprement (pas d'erreurs de config,
      juste des échecs liés à l'absence d'implémentation).
- [x] Commit/tag de cette version "tests only" → **rendu intermédiaire**.

**Livrable fin de séance 4 : le projet avec tout son setup de test, sans
implémentation.**

---

## Séances 5 et 6 — Implémentation complète (2 × 3 h)

Une étape = un commit. Chaque étape se termine quand ses tests passent, sans
régression sur les étapes précédentes.

### Choix de l'algorithme imposé par les tests de perf

Les tests de perf bornent le rapport t(2N) / t(N) à 3 (`GROWTH_MAX`) : une
complexité en O(N log N) passe, une complexité en O(N²) échoue. La
triangulation incrémentale naïve envisagée au départ (O(N²)) est donc
écartée au profit d'un **balayage** :

1. trier les points par x puis par y (O(N log N)) ;
2. les ajouter un par un en reliant chaque nouveau point aux arêtes de
   l'enveloppe convexe courante qu'il « voit » (coût amorti linéaire).

Avant le balayage : élimination des doublons et détection des cas
impossibles (moins de 3 points distincts, ou tous alignés →
`TriangulationError`).

### Séance 5 — La logique pure (3 h)

| # | Étape | Temps | Tests visés |
|---|---|---|---|
| 1 | Codec : encode/decode `PointSet` et `Triangles`, little-endian, décodage strict | ~1 h | `tests/unit/test_codec.py` |
| 2 | Triangulation : doublons, cas impossibles, balayage | ~1 h 45 | `tests/unit/test_triangulation.py` (via l'oracle) |
| | Marge | ~15 min | |

- [x] Étape 1 — codec binaire.
- [x] Étape 2 — algorithme de triangulation.

**Fin de séance 5 : logique pure terminée, tests unitaires du codec et de
l'algorithme verts.**

### Séance 6 — Intégration, qualité et rendu (3 h)

| # | Étape | Temps | Tests visés |
|---|---|---|---|
| 3 | Client HTTP (`urllib`) : 404, 5xx, délai dépassé, autres codes | ~40 min | `tests/api/test_point_set_client.py` |
| 4 | Route Flask : validation de l'UUID, traduction des exceptions en statut + `code` JSON | ~40 min | `tests/api/test_api.py` (dont bout en bout) |
| 5 | Calibrage des perfs (`REFERENCE_S`), `make test` entièrement vert | ~20 min | `tests/perf/test_perf.py` |
| 6 | Qualité : `make lint`, couverture réelle (seuils par module), `make doc` | ~20 min | `make coverage` |
| 7 | `RETEX.md` final, rédigé à partir des notes en cours | ~1 h | |

- [x] Étape 3 — client HTTP du `PointSetManager`.
- [x] Étape 4 — route Flask et gestion des erreurs.
- [x] Ajout hors planning — lancement du serveur (`python -m triangulator`,
      `make run`), oublié par le plan initial.
- [x] Étape 5 — calibrage des tests de performance.
- [ ] Étape 6 — lint, couverture, documentation.
- [ ] Étape 7 — RETEX final : ce qui a bien/mal fonctionné, ce qui serait
      fait différemment, pertinence de `PLAN.md` a posteriori, écarts entre
      tests prévus et tests utiles (dont le passage de 142 à 81 tests lors
      des ajustements avant le rendu intermédiaire).

**Livrable fin de séance 6 : implémentation complète + `RETEX.md`.**

### Règles pour tenir le temps

- **RETEX au fil de l'eau** : après chaque étape, 2-3 lignes dans les notes
  en cours de `RETEX.md`, pour que l'étape 7 soit une mise en forme et non
  une rédaction from scratch.
- **Si la triangulation déborde** sur la séance 6, la terminer en priorité ;
  les étapes 3 et 4 sont courtes et peuvent se resserrer.
- **Dernier recours si le balayage résiste** : une version O(N²) correcte,
  avec `GROWTH_MAX` relevé et justifié dans `RETEX.md`. Un algorithme juste
  avec un seuil assumé vaut mieux qu'un algorithme faux.
- **Mettre à jour `PLAN.md` §1** une fois l'algorithme écrit (il n'y est
  décrit que comme une « triangulation simple »).
- Ajuster un test seulement si la réalité de l'implémentation le justifie,
  et noter l'écart dans `RETEX.md`.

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
