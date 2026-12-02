# Retour d'expérience

> Version finale à rédiger en fin de projet. En attendant, la section
> ci-dessous recense au fil de l'eau les écarts entre le plan et la réalité,
> les décisions prises et les limites constatées.

## Notes en cours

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
  en bout vérifient l'assemblage API + client + serveur.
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

### Limites constatées (à surveiller)

- ~~La couverture de 100 % est triviale tant que chaque fonction se réduit
  à `raise NotImplementedError`.~~ Résolu : avec l'implémentation, la
  couverture reste à 100 % des branches et les seuils par module sont
  significatifs.
- Le test « compteur énorme » du codec vérifie qu'une erreur est levée, mais
  ne peut pas prouver qu'aucune allocation géante n'a été tentée.
- Des points flottants aléatoires ne sont presque jamais alignés : seuls les
  tests sur entiers, sur grille et sur points alignés détectent les bugs
  liés aux alignements.
- Le budget absolu ne détecte que les régressions de plus de `MARGIN`
  (×4) : un ralentissement d'un facteur constant plus faible passe
  inaperçu (cf. étape 5).
- Les tests de perf mesurent l'algorithme et le codec dans le processus de
  pytest, sans le coût HTTP.
- Le faux client des tests de l'API respecte le même contrat que le vrai,
  mais rien ne le garantit mécaniquement : si le client évolue, le faux
  doit suivre. Les tests de bout en bout limitent ce risque sans
  l'éliminer.
- Le délai dépassé n'est testé que sur l'attente de la réponse, pas sur une
  réponse qui arriverait trop lentement en cours de lecture.
- Le test d'orientation de la triangulation (produit vectoriel en
  flottants) n'est pas exact : pour des points flottants presque alignés,
  l'arrondi peut donner le mauvais signe et produire un triangle invalide.
  Les entrées entières ou modérées des tests sont calculées exactement ;
  des prédicats exacts (arithmétique rationnelle) régleraient le problème au
  prix de la performance.
