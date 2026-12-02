# Retour d'expérience

Ce document fait le bilan du projet `Triangulator` : un micro-service Flask
qui récupère un `PointSet` auprès du `PointSetManager`, le triangule et
renvoie une structure `Triangles` binaire, développé en *test first*.

Les sections 1 à 6 sont la synthèse finale. L'annexe reprend le journal tenu
au fil des séances, d'où viennent les faits cités ici.

## 1. Bilan en chiffres

| Élément | État final |
|---|---|
| Tests | 89 : 80 hors perf, 9 de perf |
| Répartition | codec 27, triangulation 16, oracle géométrique 8, API 14, client HTTP 8, lancement 7, perf 9 |
| Couverture | 100 % des branches sur chaque module, seuils par module vérifiés par `make coverage` |
| `make lint` | Aucune erreur |
| `make doc` | Générée sans avertissement, page de lancement comprise |
| Dépendances de production | Bibliothèque standard et `flask` uniquement |
| Triangulation | Balayage en O(N log N) : 3,6 ms pour 4 000 points, t(2N)/t(N) ≈ 2,1 |
| Codec | 0,08 s à 0,45 s par opération pour un million de points |

Toutes les cibles demandées (`test`, `unit_test`, `perf_test`, `coverage`,
`lint`, `doc`) fonctionnent, ainsi que `make run` pour lancer le serveur.

## 2. Ce qui a bien fonctionné

- **Les tests ont servi de spécification.** Les quatre modules (codec,
  triangulation, client, API) sont passés au vert dès la première
  implémentation, sans qu'aucun test doive être corrigé. Le seul
  ajustement a été de retirer un contournement devenu inutile
  (`raising=False`, propre au squelette). Les octets de référence du codec,
  écrits en dur, et la table des erreurs de l'API (statut et `code` JSON)
  ont laissé très peu de place à l'interprétation.
- **Un oracle par invariants, lui-même testé.** Plusieurs triangulations
  valides existent pour un même ensemble de points : comparer à un
  résultat attendu aurait figé un algorithme. L'oracle vérifie des
  propriétés (couverture de l'enveloppe, absence de chevauchement, de
  triangle plat et de jonction en T, nombre de triangles). Il est
  lui-même testé contre des triangulations fausses construites pour
  n'avoir qu'un seul défaut, ce qui a révélé un cas de test erroné dès son
  écriture.
- **Tester les tests par mutation.** À chaque étape, des versions
  volontairement buggées du code ont été soumises à la suite. Cela a
  révélé un test qui ne pouvait pas échouer (un `//` masqué par
  `http.server`) et, à la dernière étape, une détection d'alignement avec
  tolérance qu'aucun test ne voyait, désormais couverte. Sur
  l'implémentation finale, 7 mutants du client, 11 de l'API et 6 du
  lancement sont tous détectés.
- **Des seuils écrits avant le code ont orienté la conception.** La limite
  de croissance des tests de perf (t(2N)/t(N) ≤ 3) a écarté la
  triangulation incrémentale naïve en O(N²) prévue au départ, au profit
  d'un balayage en O(N log N), avant la première ligne de code.
- **Vérifier plus que le statut HTTP.** Sans implémentation, Flask renvoie
  de lui-même un `500` en HTML. Vérifier aussi le JSON `Error` et son
  `code` a empêché des tests de passer au vert sur le squelette.
- **Deux niveaux de simulation du `PointSetManager`.** Un faux client
  injecté règle chaque scénario de l'API en une ligne. Un vrai serveur HTTP
  local rend réels les échecs réseau du client (délai dépassé, connexion
  refusée), qu'un objet Python ne pourrait pas prouver.
- **La qualité au fil de l'eau.** Les docstrings écrites dès les
  squelettes (règle `D` de `ruff`) n'ont demandé aucun rattrapage à la fin.

## 3. Ce qui a moins bien fonctionné

- **Le plan initial était incomplet.** Il a fallu y ajouter, dans
  l'ordre : les tests du codec (absents du premier jet), deux invariants
  sans lesquels un point ignoré passait inaperçu, de vrais seuils de
  performance (le plan se contentait d'afficher des durées), puis, à
  l'implémentation, le lancement du serveur. Le plan pensait aux
  comportements du composant, pas à sa mise en service.
- **Des seuils qui dépendent d'une liste à tenir à jour.** Les minimums de
  couverture sont fixés fichier par fichier : `__main__.py`, ajouté après
  le plan, n'était contrôlé par rien jusqu'à l'étape 6.
- **Une marge de perf qui ne voit pas tout.** Le budget absolu tolère un
  ralentissement jusqu'à ×4 pour rester valable sur d'autres machines : un
  encodage 2,4 fois plus lent passe inaperçu. Seules les dérives de
  complexité sont détectées de façon fiable.

## 4. Ce que je ferais autrement

- **Outiller la mutation dès le départ.** Elle a été faite à la main, à
  chaque étape, avec des scripts jetables. Un petit script conservé dans
  le dépôt, avec la liste des mutants, aurait rendu l'exercice rejouable
  à chaque modification des tests.
- **Inclure la mise en service dans le plan** : lancement, configuration,
  et un essai réel du serveur.
- **Ajouter un seuil de couverture global**, en plus des seuils par
  module, pour qu'un nouveau fichier ne puisse pas échapper au contrôle.
- **Envisager des prédicats géométriques exacts** (arithmétique
  rationnelle) si le service devait traiter des coordonnées flottantes
  presque alignées : c'est la principale limite de justesse restante (§6).

## 5. Le plan initial, a posteriori

Ce qui a tenu jusqu'au bout :

- l'architecture en quatre modules (codec, algorithme pur, client HTTP,
  API), qui a permis de tester chaque niveau isolément ;
- la vérification par invariants plutôt que par résultat attendu ;
- les décisions sur les cas limites : little-endian, décodage strict,
  triangulation impossible traduite en `400` ;
- la table des erreurs de l'API et ses six `code` ;
- les deux garde-fous de performance (budget absolu et croissance) et les
  seuils de couverture par module, ajoutés lors de la révision du plan.

Ce qui a changé :

| Prévu | Réalité | Pourquoi |
|---|---|---|
| Pas de tests du codec | Section complète, octets en dur | Le format laisse des choix ouverts, et le sujet cite son coût |
| Quatre invariants | Six, plus le nombre de triangles | Un point ignoré passait les quatre premiers |
| Triangulation impossible : `200` et 0 triangle | `400` `NOT_TRIANGULABLE` | Échec visible au statut, trois issues distinctes |
| Perf : afficher des durées | Budget ×4 et croissance ≤ 3, calibrés | Une mesure sans seuil ne détecte rien |
| « Triangulation simple » | Balayage en O(N log N) | Imposé par le contrôle de croissance |
| Aucun lancement prévu | `python -m triangulator`, `make run`, 7 tests | Exigé par le sujet, oublié par le plan |

Le plan a donc bien joué son rôle sur ce qu'il couvrait : aucune
implémentation n'a contredit un test écrit d'après lui. Ses manques
étaient des oublis, pas des erreurs.

## 6. Limites connues

- **Prédicats en flottants.** Le signe du produit vectoriel est calculé en
  flottants : pour des points flottants presque alignés, l'arrondi peut
  donner le mauvais signe et produire une triangulation invalide. Les
  tests utilisent des coordonnées entières ou modérées, calculées
  exactement.
- **Seuil du test de frontière.** Il place un point à 10⁻⁶ d'une droite de
  points alignés : une tolérance d'alignement plus petite (10⁻⁸ par
  exemple) ne serait pas détectée.
- **Points aléatoires rarement alignés.** Seuls les tests sur entiers, sur
  grille et sur points alignés détectent les bugs liés aux alignements.
- **Marge de perf ×4** : un ralentissement d'un facteur constant plus
  faible passe inaperçu. Les références sont celles d'un Apple M2 sous
  Python 3.14 ; sur une autre machine, seuls les contrôles de croissance
  restent pleinement significatifs.
- **Perf mesurée hors HTTP** : algorithme et codec, dans le processus de
  pytest.
- **Le faux client** respecte le même contrat que le vrai, mais rien ne le
  garantit mécaniquement. Les deux tests de bout en bout limitent ce
  risque sans l'éliminer.
- **Délai dépassé** : testé sur l'attente de la réponse, pas sur une
  réponse qui arriverait trop lentement en cours de lecture.
- **Compteur énorme** : le test vérifie qu'une erreur est levée, pas
  qu'aucune allocation géante n'est tentée (le code n'en fait aucune par
  construction).
- **Mutant équivalent connu** : garder la dernière occurrence d'un point
  dupliqué au lieu de la première donne aussi une triangulation valide.
  Il n'est pas testé, pour ne pas figer un choix arbitraire.
- **Serveur de développement de Flask** : le seul disponible avec les
  dépendances autorisées. Il n'est pas prévu pour la production.

---

## Annexe — Journal de bord

Notes prises au fil des séances, conservées telles quelles. Une précision
ajoutée après coup est signalée entre crochets ; la note « À l'usage » et
la section « Bilan » ont été écrites à la dernière étape.

### Plan initial (séance 1)

- **Section codec absente.** Le premier `PLAN.md` ne prévoyait aucun test du
  codec binaire, alors que le README cite la conversion binaire comme une
  opération coûteuse et que le format laisse des choix ouverts (ordre des
  octets, données tronquées, NaN/inf, précision float32). Ajoutée avant la
  fin de la séance 1.
- **Invariant mal placé.** « Tous les points d'entrée se retrouvent comme
  sommets en sortie » figurait dans les tests de l'algorithme, alors que la
  fonction ne renvoie que des indices de triangles : la propriété concerne
  la réponse HTTP et a été déplacée vers les tests API.

### Écriture des tests (séance 2)

- **Invariants insuffisants.** En écrivant l'oracle géométrique, on a
  constaté qu'un résultat ignorant un point intérieur respectait tous les
  invariants prévus (l'aire couverte reste celle de l'enveloppe convexe).
  Deux invariants ajoutés : chaque point distinct est utilisé, et aucun
  point ne se trouve sur un triangle sans en être un sommet (pas de
  « jonction en T »). Le nombre de triangles (`2n - h - 2`) est aussi
  vérifié quand il est connu.
- **Tester l'oracle.** Un oracle trop permissif rendrait tous les tests de
  triangulation verts à tort ; il est donc testé (triangulations correctes
  acceptées, triangulations fausses à un seul défaut rejetées). Cela a
  servi immédiatement : un cas de test de l'oracle affirmait un
  chevauchement entre deux triangles qui ne se touchaient qu'en un point.
  C'est le cas de test qui était faux, pas l'oracle.
- **Tolérance numérique.** Une tolérance fixe (`1e-9`) aurait rejeté des
  triangulations correctes avec de grandes coordonnées, les produits
  vectoriels grandissant comme le carré des coordonnées. Rendue
  proportionnelle au carré de l'échelle des points.
- **Indépendance des tests du codec.** Les octets de référence sont écrits
  en dur, et les entrées du décodeur sont construites avec `struct` plutôt
  qu'avec l'encodeur, pour qu'un bug de l'encodeur ne fasse pas échouer les
  tests du décodeur.
- **Validation des tests eux-mêmes.** Avant l'implémentation, les tests ont
  été exécutés contre des implémentations jetables : une correcte (tous
  verts, donc satisfaisables) et des versions volontairement buggées
  (`<` remplacé par `<=`, ancien contrat renvoyant `[]`, tolérance trop
  large, algorithme quadratique), chacune détectée.

### Révision du plan (après la séance 2)

- **Cas dégénérés : `200` + 0 triangle → `400`.** Changement de contrat :
  une triangulation impossible devient une erreur dédiée
  (`TriangulationError`) traduite en `400` par l'API. Conséquences : tests
  réécrits avec `pytest.raises`, ajout d'un test de **frontière** (points
  presque alignés, qui doivent être triangulés), cas de l'oracle acceptant
  `[]` retirés.
- **Performance : mesurer ne suffit pas.** Le plan initial se contentait
  d'afficher des durées, ce qui ne détecte aucune régression puisque
  personne ne relit les sorties. Ajout d'un budget absolu (référence ×
  marge) et d'un contrôle de croissance (t(2N) / t(N) borné), indépendant
  de la machine. Les références restent vides tant que l'implémentation
  n'existe pas : un test non calibré échoue en indiquant la valeur à
  reporter, pour que le calibrage ne puisse pas être oublié.
- **Couverture : objectif chiffré par module.** 100 % pour l'algorithme et
  le codec, 90 % pour l'API, vérifiés par `make coverage`.

### Tests de l'API et du client (séance 3)

- **Deux niveaux de simulation.** Un faux client injecté dans l'API suffit
  pour régler chaque scénario, mais ne prouve rien sur la traduction des
  vraies pannes réseau. Le client est donc testé contre un vrai serveur HTTP
  local (connexion refusée et délai dépassé réels), et trois tests de bout
  en bout vérifient l'assemblage API + client + serveur. [Il en reste deux
  dans la version finale.]
- **Un `500` gratuit.** Sans implémentation, Flask renvoie de lui-même un
  `500` en HTML : un test vérifiant seulement le statut serait passé au vert
  sur le squelette. Les erreurs sont donc vérifiées sur le statut, le JSON
  `Error` et un `code` qui distingue les situations de même statut. Le mode
  `testing` de Flask fait en outre remonter les exceptions non gérées, pour
  qu'un squelette échoue sur `NotImplementedError` et non sur un statut
  trompeur.
- **Type exact des exceptions.** `pytest.raises` accepte les sous-classes :
  pour une réponse inattendue, le test vérifie que l'erreur n'est ni
  « introuvable » ni « indisponible », qui seraient traduites en `404` ou
  `503` à tort.
- **Décision sur l'identifiant.** Seule la forme canonique d'un UUID est
  acceptée, alors que `uuid.UUID` accepte aussi des variantes (sans tirets,
  accolades, URN), pour qu'un `PointSet` n'ait qu'une seule URL.
- **Validation par mutants.** Comme en séance 2, les tests ont été exécutés
  contre une implémentation jetable (142 tests verts), puis contre 20
  versions volontairement buggées du client et de l'API. Un mutant a
  survécu : un client envoyant `//pointset/...`. Le test correspondant
  existait, mais le serveur de test ne pouvait pas le faire échouer :
  `http.server` réécrit de lui-même un chemin commençant par `//`. Le double
  lit désormais la ligne de requête brute, et les 20 mutants sont détectés.
  Sans cette étape, le test serait resté vert sans rien vérifier.
- **Lenteur du double.** L'arrêt du serveur local coûtait 0,5 s par test
  (intervalle de scrutation par défaut de `serve_forever`), soit 8,6 s pour
  18 tests. Réduit à 0,05 s.

### Implémentation du codec (séance 5, étape 1)

- **Tests verts du premier coup**, 100 % de couverture des branches, sans
  ajuster aucun test : les octets de référence écrits en dur ont joué leur
  rôle de spécification.
- **`struct` n'est pas un filet complet.** Il refuse une valeur hors de la
  plage float32 (`OverflowError`) mais encode NaN et l'infini sans broncher.
  Le test « NaN/inf refusés » a donc imposé une vérification explicite :
  sans lui, ces valeurs seraient passées silencieusement.
- **Longueur vérifiée avant le décodage.** Le compteur annoncé est comparé
  à la taille réelle des données avant tout `unpack`, ce qui règle d'un
  coup les cas tronqué, compteur énorme et octets en trop. Le test ne peut
  toujours pas prouver l'absence d'allocation géante (voir limites), mais
  le code n'en fait aucune par construction.
- **Perf du codec.** Les contrôles de croissance passent ; les budgets
  attendent le calibrage (étape 5), ~0,07 s à 0,43 s pour un million de
  points.

### Implémentation de la triangulation (séance 5, étape 2)

- **Le choix de l'algorithme est venu des tests.** Le planning initial
  prévoyait une triangulation incrémentale naïve ; en relisant les tests de
  perf avant de coder, on a vu que la limite t(2N)/t(N) ≤ 3 la rejetterait
  (O(N²)). Le balayage retenu (tri puis ajout des points en reliant les
  arêtes visibles de l'enveloppe) est en O(N log N) et à peine plus long à
  écrire. Un seuil écrit avant le code a donc orienté la conception, ce qui
  est le but du test-first.
- **Tests verts sans ajustement**, 100 % de couverture des branches.
  Croissance mesurée : ×2,11 (aléatoire) et ×2,05 (cercle), 3,6 ms pour
  4 000 points.
- **Les cas d'alignement ont guidé le code.** Les tests sur grille, sur
  colonne verticale et sur point aligné avec un côté de l'enveloppe ont
  imposé deux décisions : un éventail initial pour les premiers points
  alignés, et un test de visibilité strict (`< 0`) qui garde sur
  l'enveloppe les points alignés avec un côté, pour éviter les jonctions
  en T.
- **Mutants.** Trois versions buggées (visibilité `<=`, mauvaise détection
  d'alignement, enveloppe initiale orientée à l'envers) sont détectées. Une
  survit : garder la dernière occurrence d'un doublon au lieu de la
  première. C'est un mutant **équivalent** (les deux donnent une
  triangulation valide) ; le tester figerait un choix arbitraire, on ne le
  fait pas.
- **Vérifications hors suite.** L'oracle a aussi validé 400 flottants
  aléatoires, un cercle de 200 points, 500 entiers avec doublons et des
  configurations en colonnes, sans ajouter ces cas à la suite (ils ne
  détecteraient aucun bug que les tests existants ne détectent déjà).

### Implémentation du client HTTP (séance 6, étape 3)

- **Tests verts du premier coup**, 100 % de couverture des branches par les
  seuls tests du client, sans ajuster aucun test.
- **La hiérarchie des exceptions de `urllib` a dicté la structure.**
  `HTTPError` (réponse reçue avec un code d'erreur) est une `URLError`,
  elle-même une `OSError`, comme `TimeoutError`. Deux `except` suffisent :
  `HTTPError` d'abord pour lire le code, puis `OSError` pour tout échec
  réseau. Le délai dépassé pendant l'attente de la réponse n'est pas
  enveloppé dans une `URLError` par `urllib` : un `except URLError` seul
  l'aurait laissé passer, et le test du délai l'aurait détecté.
- **Un `2xx` autre que `200` n'est pas distingué.** Le contrat écrit avant
  l'implémentation disait « tout autre code → `PointSetClientError` »,
  mais aucun test ne fournit un `204`, et l'API traduit `CodecError` et
  `PointSetClientError` par la même réponse (`500`
  `INVALID_POINT_SET_DATA`). Plutôt qu'une branche que rien ne vérifie, la
  docstring a été corrigée : un `2xx` passe par le décodage strict.
- **Mutants.** Sept versions buggées (sans `rstrip`, mauvais code pour
  « introuvable », borne des `5xx` décalée, `timeout` ignoré, `5xx` et
  `418` inversés, corps non décodé) sont toutes détectées.

### Implémentation de la route Flask (séance 6, étape 4)

- **Tests verts du premier coup** (72/72 hors perf), y compris les deux
  tests de bout en bout, qui valident l'assemblage avec le client de
  l'étape 3. `make coverage` passe tous ses seuils, à 100 % partout.
- **L'ordre des `except` compte.** `PointSetNotFoundError` et
  `PointSetManagerUnavailableError` héritent de `PointSetClientError` :
  attrapée en premier, celle-ci transformerait un `404` ou un `503` en
  `500`. Le mutant correspondant fait échouer trois tests.
- **Le `500` de panne est un filet explicite.** Le mode `testing` de Flask
  fait remonter les exceptions non gérées : sans `except Exception` autour
  de l'algorithme et de l'encodage, le test de panne ne recevrait pas de
  réponse du tout. Le détail de l'exception va dans le journal, pas dans le
  corps de la réponse, ce que le test vérifie avec un message « secret ».
- **Un test ajusté, un seul.** `raising=False` dans le test de panne de
  l'algorithme n'était là que parce que le squelette n'importait pas
  `triangulate`. Retiré : si `app` cessait d'importer `triangulate` par son
  nom, le test échouerait désormais sur la cause réelle et non sur un
  statut `200`.
- **Mutants.** Onze versions buggées sont détectées : `match` au lieu de
  `fullmatch`, casse prise en compte, `uuid.UUID` permissif, ordre des
  `except` inversé, `CodecError` oubliée, `NOT_TRIANGULABLE` en `500`,
  message interne divulgué, filet d'exception absent, mauvais `mimetype`,
  points dédoublonnés avant l'encodage, identifiant normalisé en
  minuscules.

### Lancement du serveur (séance 6, ajout hors planning)

- **Un oubli du plan.** Le sujet exige que le serveur puisse être lancé,
  mais ni `PLAN.md` ni le planning ne le prévoyaient : tous les tests
  passaient par `create_app`, et le service n'avait aucun moyen de
  démarrer ni de connaître l'URL du `PointSetManager`. Le plan pensait aux
  comportements, pas à la mise en service. Ajout de `python -m
  triangulator` (et de `make run`), tests écrits avant le code.
- **Tester sans ouvrir de port.** `Flask.run` est remplacé par un
  enregistreur : les tests vérifient que l'application est construite sur
  un vrai `PointSetClient` configuré et servie à la bonne adresse. Le
  passage par `python -m` est couvert avec `runpy`, sans
  `# pragma: no cover`.
- **Refuser de démarrer sans URL.** Un serveur sans `PointSetManager`
  répondrait `503` à tout : l'absence d'URL arrête le lancement avec un
  message, ce qu'un test vérifie.
- **Essai réel, hors suite.** Un vrai processus `python -m triangulator`
  branché sur le serveur local de test a répondu `200` (5 sommets,
  4 triangles), `400`, `404`, puis `503` avec un `PointSetManager` absent.
  Six mutants du lancement (adresse, variable ignorée ou prioritaire, URL
  absente tolérée, `timeout` ou port ignorés) sont détectés.
- **À l'usage** : lancé avec le `python3` du système, le serveur échoue
  faute de `flask`, installé seulement dans l'environnement virtuel. La
  documentation de lancement le précise désormais. Ouvrir la racine `/`
  dans un navigateur donne un `404` : seule la route de la spécification
  existe.

### Calibrage des perfs (séance 6, étape 5)

- **Mesurer plusieurs fois avant de figer.** Chaque référence est la
  médiane de 8 mesures (chacune déjà le minimum de 5 exécutions), arrondie
  à deux chiffres. L'écart entre mesures extrêmes ne dépasse pas 10 %, puis
  la suite de perf est passée trois fois de suite sans échec.
- **La crainte des références sous la milliseconde ne s'est pas
  vérifiée** : la plus petite est de 3,6 ms (triangulation de 4 000
  points). Les tailles choisies avant l'implémentation étaient assez
  grandes.
- **Croissance mesurée** : t(2N)/t(N) entre 1,99 et 2,13 pour toutes les
  opérations, loin de la limite de 3.
- **Ce que la marge ×4 laisse passer.** Deux régressions réalistes ont été
  essayées. Une recherche de doublons dans une liste (O(N²)) est détectée
  par les deux garde-fous (111 ms pour un budget de 14 ms, croissance
  ×3,9). Un encodage point par point, 2,4 fois plus lent, **passe** : le
  budget absolu ne voit que les régressions de plus de ×4. C'est le prix de
  la portabilité entre machines ; une marge de ×2 l'aurait détecté, mais
  échouerait sur une machine deux fois plus lente que celle de calibrage.
  **Décision : marge ×4 conservée**, la suite devant passer sur la machine
  de correction ; les régressions de complexité restent couvertes par le
  contrôle de croissance, indépendant de la machine.
- **Références liées à une machine** (Apple M2, Python 3.14), notées à
  côté des valeurs : sur une autre machine, seuls les contrôles de
  croissance restent pleinement significatifs.

### Qualité et documentation (séance 6, étape 6)

- **Tout passait déjà**, depuis un dépôt nettoyé (`make clean`) :
  `make lint` sans erreur, `make coverage` à 100 % des branches sur chaque
  module, `make doc` générée. Avoir écrit les docstrings dès les
  squelettes (règle `D` de `ruff`) a évité tout rattrapage ici.
- **Un module oublié par les seuils.** `__main__.py`, ajouté après le plan,
  n'avait pas de minimum dans `COVERAGE_MIN` : rien n'aurait signalé une
  baisse. Ajouté à 100 %, puisqu'il est testable sans réseau. La liste
  par fichier a ce défaut : un nouveau module n'est contrôlé que si on
  pense à l'y ajouter.
- **Une page de doc manquante.** pdoc omet les modules dont le nom commence
  par `_` : la page de lancement n'était pas générée, et le lien vers
  elle produisait un avertissement. `__pdoc__` l'inclut désormais, sans
  avertissement.
- **Dépendances vérifiées** : une analyse des imports du package ne trouve
  que la bibliothèque standard et `flask`, seule dépendance autorisée.
- **Avertissements de `ruff` conservés.** La configuration fournie
  sélectionne toutes les règles `D`, dont deux paires incompatibles
  (D203/D211, D212/D213) : `ruff` en écarte une de chaque paire et le
  signale. Les faire taire demanderait d'ignorer des règles ou de choisir
  une convention, qui en désactive d'autres ; le sujet interdit d'en
  retirer, ils restent donc affichés.

### Bilan (séance 6, étape 7)

- **Un trou trouvé en rédigeant.** Une détection d'alignement avec
  tolérance (`abs(cross) > 1e-2` au lieu de `cross != 0`) a survécu à
  toute la suite : elle aurait refusé avec un `400` des points pourtant
  triangulables. Un test de frontière, qui place un point à 10⁻⁶ d'une
  droite de points alignés, la détecte désormais, ainsi qu'une tolérance
  de 10⁻⁵.
