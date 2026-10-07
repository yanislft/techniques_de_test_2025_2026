# Plan de tests — Triangulator

Ce document décrit, avant toute implémentation, les tests prévus pour le
composant `Triangulator`, ainsi que les choix qui les conditionnent. Certains
points ne sont pas précisés par l'énoncé ; quand c'est le cas, le choix retenu
est explicité ci-dessous comme une hypothèse assumée, pas comme une exigence du
sujet.

## 1. Choix préalables

### Algorithme de triangulation

On vise une **triangulation simple**.
Conséquence directe sur les tests : pour un jeu de points donné, il n'existe
pas un unique résultat correct (plusieurs triangulations valides sont
possibles, par exemple selon la diagonale choisie dans un quadrilatère
convexe). Les tests ne pourront donc pas comparer le résultat à une valeur
attendue codée en dur, sauf pour les cas les plus triviaux (≤ 3 points). Ils
devront plutôt vérifier des **propriétés invariantes** que toute triangulation
valide doit respecter, quel que soit l'algorithme utilisé (voir §3).

### Comportement sur les cas dégénérés

L'énoncé ne précise rien sur les points colinéaires, ni sur le cas où le
`PointSet` contient moins de 3 points. Décision retenue :

- 0, 1 ou 2 points, ou N ≥ 3 points tous colinéaires : ce sont des entrées
  **valides mais dégénérées**. Aucun triangle non-dégénéré n'est
  géométriquement possible. Réponse attendue : `200` avec les sommets fournis
  et **0 triangle**, pas une erreur.
- Le code `500` (*"triangulation algorithm failed"*) est réservé à une
  **panne interne réelle** (exception non prévue), pas à ces cas d'entrée
  prévisibles.

Ce choix est motivé par le fait que ces entrées sont bien définies et
prévisibles côté algorithme ; les traiter en erreur reviendrait à confondre
"résultat trivial" et "échec".

### Format binaire

L'énoncé fixe la taille et l'ordre des champs, mais pas tout :

- **Ordre des octets** : non précisé. On retient le **little-endian** pour
  tous les champs (`unsigned long` sur 4 octets non signés, `float` IEEE 754
  sur 4 octets).
- **Précision** : les coordonnées sont des `float` 32 bits, alors que Python
  manipule des flottants 64 bits. Un aller-retour encodage → décodage
  arrondit donc les valeurs à la précision simple ; ce n'est pas une erreur.
- **Décodage strict** : des données tronquées, des octets en trop après la
  structure, une coordonnée NaN/infinie ou un indice de triangle qui ne
  référence aucun sommet sont refusés avec une erreur explicite, plutôt
  qu'ignorés ou corrigés silencieusement. Une entrée incohérente signale un
  problème en amont ; la masquer produirait une triangulation fausse.

## 2. Tests du codec binaire

Tests unitaires des fonctions d'encodage et de décodage de `PointSet` et
`Triangles`, sans HTTP.

Les octets attendus sont **écrits en dur** dans les tests (et non recalculés
avec `struct`) : recalculer l'attendu avec le même outil que
l'implémentation ne détecterait pas une erreur d'endianness ou d'ordre des
champs.

| Cas | Résultat attendu |
|---|---|
| `PointSet` vide | 4 octets, compteur à 0 |
| `PointSet` d'un point connu, ex. `(1.0, 2.0)` | Octets de référence exacts |
| `PointSet` de N points | Taille `4 + 8N`, ordre des points conservé |
| `Triangles` connu (3 sommets, 1 triangle) | Octets de référence exacts |
| `Triangles` de N sommets et T triangles | Taille `4 + 8N + 4 + 12T`, la 1re partie est exactement le `PointSet` des sommets |
| Sommets sans triangle (cas dégénéré) | Compteur de triangles à 0, aller-retour correct |
| Aller-retour sur des valeurs représentables en float32 | Valeurs identiques |
| Aller-retour sur des valeurs non représentables (ex. 0.1) | Égalité à la précision float32 près |
| Coordonnée NaN, ±inf ou hors de la plage float32 (encodage) | Erreur |
| Coordonnée NaN ou ±inf dans les données (décodage) | Erreur |
| Données vides, ou tronquées dans le compteur, un point, un indice ou la partie triangles | Erreur |
| Compteur annonçant plus de points que présents (ex. `0xFFFFFFFF`) | Erreur, sans tenter d'allouer la mémoire annoncée |
| Octets en trop après la structure | Erreur |
| Indice de triangle négatif ou ≥ nombre de sommets | Erreur (à l'encodage et au décodage) |

## 3. Tests au niveau de l'algorithme de triangulation

Tests unitaires appelant directement la fonction de triangulation (sans
passer par HTTP), sur des `PointSet` construits en mémoire.

La fonction renvoie uniquement les triangles, sous forme d'indices dans la
liste de points reçue : les sommets de la réponse sont les points d'entrée
eux-mêmes. La propriété « tous les points d'entrée se retrouvent comme
sommets en sortie, avec les mêmes coordonnées et le même effectif » relève
donc de la réponse HTTP et est vérifiée au §4.

### Propriétés invariantes (vérifiées sur chaque jeu de points testé)

- Chaque triangle référence 3 indices de sommets valides (dans les bornes) et
  distincts entre eux.
- Aucun triangle dégénéré (aire nulle / sommets alignés) — cette propriété
  couvre aussi, sans cas particulier à coder, le cas de points dupliqués
  utilisés dans un même triangle.
- Aucun chevauchement entre deux triangles (intersection d'aire nulle).
- La somme des aires des triangles est égale à l'aire de l'enveloppe convexe
  du nuage de points. Cette propriété garantit une couverture complète sans
  trou ni recouvrement, sans exiger un résultat unique.
- Chaque point distinct est sommet d'au moins un triangle (dès que les
  points ne sont pas tous alignés).
- Aucun point ne se trouve à l'intérieur d'un triangle ou sur l'un de ses
  côtés sans en être un sommet (pas de « jonction en T »).

Les deux dernières propriétés ont été ajoutées en écrivant les tests : sans
elles, un résultat qui ignore un point intérieur, ou qui laisse un point au
milieu du côté d'un triangle, respecterait tous les autres invariants
(l'aire couverte reste celle de l'enveloppe convexe) sans être une
triangulation de l'ensemble de points.

Quand il est connu, le **nombre de triangles** est aussi vérifié : il est
fixé par la géométrie et vaut `2n - h - 2` pour n points distincts dont h
sur le bord de l'enveloppe convexe (n - 2 pour un polygone convexe,
2 × 9 × 9 pour une grille 10 × 10).

Ces invariants sont vérifiés par un **oracle** de test réutilisable
(`tests/geometry.py` : aire d'un triangle, enveloppe convexe, détection de
chevauchement, point dans un triangle) plutôt que dupliqués dans chaque
test. Un oracle trop permissif rendrait tous ces tests verts à tort : il est
donc lui-même testé, en vérifiant qu'il accepte des triangulations correctes
connues et qu'il rejette des triangulations fausses construites pour
présenter chacune un seul défaut. Ses comparaisons à zéro utilisent une
tolérance proportionnelle au carré de l'échelle des coordonnées, les
produits vectoriels grandissant comme ce carré.

### Cas particuliers

| Entrée | Résultat attendu |
|---|---|
| 0, 1 ou 2 points | 0 triangle, sommets renvoyés tels quels |
| ≥ 3 points tous colinéaires | 0 triangle |
| Exactement 3 points non alignés | 1 triangle, les 3 points |
| 4 points formant un quadrilatère convexe | 2 triangles (propriétés générales du §3, sans imposer quelle diagonale) |
| Points dupliqués (mêmes coordonnées) | Respect des invariants généraux, notamment "aucun triangle dégénéré" |
| Point strictement à l'intérieur du triangle formé par 3 autres | Respect des invariants généraux (le point interne doit être utilisé) |
| Point aligné sur un côté de l'enveloppe convexe | Le point est utilisé : 2 triangles et non 1 |
| N points alignés et un point hors de la ligne | Éventail de N - 1 triangles |
| Polygone convexe à n sommets | n - 2 triangles |
| Grille régulière 10 × 10 (nombreux points alignés et cocycliques) | 162 triangles |
| Coordonnées négatives ou grandes (±10⁶) | Respect des invariants généraux |
| Grand nombre de points (centaines), entiers avec doublons ou flottants | Respect des invariants généraux (test de robustesse, pas de perf ici) |
| Liste d'entrée | Non modifiée par l'appel ; un tuple est accepté comme une liste |

## 4. Tests au niveau de l'API HTTP bout en bout

Tests utilisant le client de test Flask, avec le `PointSetManager` simulé
(double/fake injecté à la place du vrai client HTTP, pour contrôler
précisément chaque scénario sans dépendre d'un service externe réel).

| Scénario | Réponse attendue |
|---|---|
| `pointSetId` valide, `PointSetManager` renvoie un `PointSet` correct | `200`, `Triangles` au format binaire correct (contenu re-décodé : sommets identiques aux points du `PointSet`, en coordonnées et en effectif, et triangles vérifiés via les invariants du §3, ce qui exerce aussi le codec) |
| `pointSetId` mal formé (pas un UUID) | `400`, corps JSON conforme au schéma `Error` |
| `PointSetManager` renvoie 404 pour cet id | `404`, relayé tel quel |
| `PointSetManager` injoignable (connexion refusée / timeout) | `503` |
| `PointSetManager` renvoie des données corrompues/incohérentes (ex. taille annoncée ≠ taille réelle) | `500` — hypothèse : une entrée invalide venant d'un service interne (pas du client) est traitée comme une erreur interne, pas une erreur `400` (réservée aux erreurs imputables au client) |
| `Content-Type` de la réponse `200` | Vérifié conforme à `application/octet-stream` |

## 5. Tests de performance

Isolés du reste (marker `pytest` dédié, exclus de `make unit_test`, seuls
exécutés par `make perf_test`), pour respecter la contrainte de temps
d'exécution des tests courants.

- Temps de triangulation mesuré pour plusieurs tailles de `PointSet` (ordres
  de grandeur croissants, ex. dizaines / centaines / milliers de points), pour
  observer la tendance (dérive non-linéaire suspecte si l'algorithme est mal
  implémenté).
- Temps d'encodage et de décodage de `PointSet` et `Triangles` pour des
  tailles croissantes (milliers à millions de points), le README citant
  explicitement la conversion binaire comme opération potentiellement
  coûteuse.
- Ces tests enregistrent/affichent des mesures plutôt que d'imposer un seuil
  strict et arbitraire (le temps dépend de la machine) ; un seuil large peut
  être ajouté comme garde-fou de non-régression si jugé utile en cours
  d'implémentation.

## 6. Stratégie de couverture

L'objectif est une couverture complète du code, mais la priorité reste la
pertinence des tests plutôt que le pourcentage affiché. Les tests des §2 à §5
sont construits pour couvrir un risque identifié (format binaire, invariants géométriques,
chemins d'erreur HTTP, cas dégénérés, robustesse aux données externes) plutôt
que pour simplement exécuter des lignes de code. Si la couverture mesurée
révèle des lignes non couvertes par ces tests, elles seront examinées au cas
par cas pour décider si un test pertinent manque, plutôt que d'ajouter un test
uniquement pour faire monter le chiffre.
