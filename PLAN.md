# Plan de tests — Triangulator

Ce document décrit, avant toute implémentation, les tests prévus pour le
composant `Triangulator`, ainsi que les choix qui les conditionnent. Certains
points ne sont pas précisés par l'énoncé ; quand c'est le cas, le choix retenu
est explicité ci-dessous comme une hypothèse assumée, pas comme une exigence du
sujet.

## 1. Choix préalables

### Algorithme de triangulation

On vise une **triangulation simple**. *(Précisé à l'implémentation : une
triangulation par balayage en O(N log N) — points triés par x puis y, chaque
nouveau point relié aux arêtes visibles de l'enveloppe courante. La
complexité est imposée par le contrôle de croissance des tests de perf, §5,
qui rejette O(N²).)*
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

- 0, 1 ou 2 points, ou N ≥ 3 points tous colinéaires : aucune triangulation
  n'est possible. Réponse attendue : `400` (*Bad Request*) avec un corps JSON
  conforme au schéma `Error`. Une seule règle, facile à énoncer et à tester :
  « aucun triangle constructible → `400` ».
- Le code `500` (*"triangulation algorithm failed"*) est réservé à une
  **panne interne réelle** (exception non prévue).

Justification, du point de vue des tests :

- Avec un `200` et 0 triangle, un test d'API doit décoder le contenu binaire
  pour savoir si l'appel a réussi ; avec un `400`, le code HTTP et le corps
  `Error` suffisent à vérifier le contrat.
- Un `200` laisse croire à un client que la triangulation a fonctionné ; un
  `400` rend l'échec visible, sans qu'il ait à inspecter la réponse.
- Les trois issues (succès, jeu de points inexploitable, panne interne)
  correspondent à trois codes distincts (`200`, `400`, `500`) : un test peut
  affirmer laquelle se produit sans ambiguïté.
- Mettre les points colinéaires dans le même cas que « moins de 3 points »
  évite une frontière arbitraire (2 points → `400`, 3 points alignés →
  `200`) qui multiplierait les cas à tester.

Le `400` n'est pas ici une erreur de format : c'est la requête, qui désigne un
`PointSet` impossible à trianguler, qui est refusée.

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
| Sommets sans triangle (permis par le format, même si l'API n'en produit jamais, cf. §1) | Compteur de triangles à 0, aller-retour correct |
| Aller-retour sur des valeurs représentables en float32 | Valeurs identiques |
| Aller-retour sur des valeurs non représentables (ex. 0.1) | Égalité à la précision float32 près |
| Coordonnée NaN, infinie (`inf` représente ±inf) ou hors de la plage float32 (encodage) | Erreur |
| Coordonnée NaN ou infinie (`inf` représente ±inf) dans les données (décodage) | Erreur |
| Données vides, ou tronquées dans un point, un indice ou la partie triangles | Erreur |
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

Quand aucune triangulation n'est possible (§1), la fonction lève une erreur
dédiée plutôt que de renvoyer une liste vide ; c'est l'API (§4) qui la
traduit en `400`.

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
| Moins de 3 points (0 et 2 points testés) | Erreur « triangulation impossible » |
| ≥ 3 points tous colinéaires | Erreur « triangulation impossible » |
| Points dupliqués se réduisant à moins de 3 points distincts, ou à des points distincts tous alignés | Erreur « triangulation impossible » |
| Frontière : points alignés et un point à 10⁻⁶ de leur droite | Triangulés (2 triangles), pas d'erreur |
| Exactement 3 points non alignés | 1 triangle, les 3 points |
| Points dupliqués (mêmes coordonnées) | Respect des invariants généraux, notamment "aucun triangle dégénéré" |
| Point strictement à l'intérieur du triangle formé par 3 autres | Respect des invariants généraux (le point interne doit être utilisé) |
| Point aligné sur un côté de l'enveloppe convexe | Le point est utilisé : 2 triangles et non 1 |
| N points alignés et un point hors de la ligne | Éventail de N - 1 triangles |
| Polygone convexe à n sommets | n - 2 triangles |
| Grille régulière 10 × 10 (nombreux points alignés et cocycliques) | 162 triangles |
| Coordonnées négatives ou grandes (±10⁶) | Respect des invariants généraux |
| Grand nombre de points (centaines), entiers avec doublons | Respect des invariants généraux (test de robustesse, pas de perf ici) |
| Liste d'entrée | Non modifiée par l'appel |

## 4. Tests au niveau de l'API HTTP bout en bout

### Simulation du `PointSetManager`

Le `PointSetManager` est un service externe : on le simule, à deux niveaux.

- **Tests de l'API** (client de test Flask) : l'application reçoit sa
  source de `PointSet` en paramètre (`create_app(source)`). Les tests lui
  injectent un faux client qui renvoie les points voulus ou lève
  l'exception voulue, et qui enregistre les identifiants demandés. Chaque
  scénario se règle en une ligne, sans réseau.
- **Tests du client HTTP** : un vrai serveur HTTP local (bibliothèque
  standard, port libre) joue le `PointSetManager` et répond ce que le test a
  configuré. Les échecs réseau (connexion refusée, délai dépassé) sont alors
  réels : un faux objet ne peut pas prouver que le client les traduit
  correctement.

Quelques tests de **bout en bout** branchent enfin l'API sur le vrai client
et le serveur local, pour vérifier l'assemblage des deux.

### Réponses d'erreur

Toute erreur est un JSON conforme au schéma `Error`, avec un `code` qui
distingue les situations partageant un même statut. Les tests vérifient le
statut **et** le `code` : sans implémentation, Flask renvoie de lui-même un
`500` en HTML, qu'un test sur le seul statut prendrait pour un succès.

| Situation | Statut | `code` |
|---|---|---|
| `pointSetId` n'est pas un UUID | `400` | `INVALID_POINT_SET_ID` |
| Triangulation impossible (§1) | `400` | `NOT_TRIANGULABLE` |
| `PointSet` inconnu du `PointSetManager` | `404` | `POINT_SET_NOT_FOUND` |
| `PointSet` reçu invalide ou réponse inattendue | `500` | `INVALID_POINT_SET_DATA` |
| Toute autre erreur interne | `500` | `TRIANGULATION_FAILED` |
| `PointSetManager` injoignable ou en panne | `503` | `POINT_SET_MANAGER_UNAVAILABLE` |

**Format de l'identifiant** : seule la forme canonique `8-4-4-4-12` est
acceptée, sans tenir compte de la casse. Les formes que `uuid.UUID` accepte
aussi (sans tirets, entre accolades, `urn:uuid:`) sont refusées, pour qu'un
`PointSet` n'ait qu'une seule URL.

### Scénarios de l'API

| Scénario | Réponse attendue |
|---|---|
| `pointSetId` valide, `PointSetManager` renvoie un `PointSet` correct | `200`, `Triangles` au format binaire correct (contenu re-décodé : sommets identiques aux points du `PointSet`, en coordonnées, en effectif et en ordre, et triangles vérifiés via les invariants du §3, ce qui exerce aussi le codec) |
| `Content-Type` de la réponse `200` | `application/octet-stream` |
| `pointSetId` en majuscules | Accepté, transmis tel quel |
| `pointSetId` mal formé (trop long, non hexadécimal, sans tirets) | `400` `INVALID_POINT_SET_ID`, et le `PointSetManager` n'est pas sollicité |
| `PointSet` de points tous alignés (les autres cas impossibles sont couverts au §3) | `400` `NOT_TRIANGULABLE` |
| `PointSetManager` renvoie 404 | `404` `POINT_SET_NOT_FOUND` |
| `PointSetManager` injoignable ou en panne | `503` `POINT_SET_MANAGER_UNAVAILABLE` |
| Données corrompues, ou réponse inattendue du `PointSetManager` | `500` `INVALID_POINT_SET_DATA` — une entrée invalide venant d'un service interne n'est pas imputable au client, d'où `500` et non `400` |
| Exception imprévue dans l'algorithme | `500` `TRIANGULATION_FAILED`, sans divulguer le message interne |

### Scénarios du client HTTP

| Réponse du `PointSetManager` | Comportement attendu du client |
|---|---|
| `200` et `PointSet` valide (vide compris) | Points décodés ; décider si l'ensemble est triangulable n'est pas son rôle |
| `200` et corps tronqué (les autres rejets sont couverts au §2) | `CodecError` |
| `404` | `PointSetNotFoundError` |
| `500` (représente les `5xx`), délai dépassé | `PointSetManagerUnavailableError` ; le délai est vérifié (échec en moins de 2 s pour un `timeout` de 0,2 s). La connexion refusée est vérifiée par un test de bout en bout |
| Autre code (`418`) | `PointSetClientError`, type exact (ni « introuvable » ni « indisponible ») |
| Requête envoyée | Un seul `GET /pointset/{pointSetId}`, sans `//` si l'URL racine finit par `/` |

### Lancement du serveur

*(Ajouté à l'implémentation : le plan initial ne prévoyait aucun moyen de
démarrer le service, que le sujet exige pourtant.)* `python -m triangulator`
construit l'API sur un vrai client HTTP. Les tests remplacent `Flask.run`
par un enregistreur, pour ne pas ouvrir de port.

| Lancement | Résultat attendu |
|---|---|
| `--point-set-manager-url` et `--timeout` | Vrai `PointSetClient` configuré avec cette URL et ce délai |
| Sans `--host` ni `--port` | Écoute sur `127.0.0.1:8000`, pour ne rien exposer par défaut |
| `--host` et `--port` | Transmis à Flask |
| URL seulement dans `POINT_SET_MANAGER_URL` | Utilisée |
| Option et variable toutes deux présentes | L'option l'emporte |
| Aucune URL | Arrêt avec un message citant la variable, rien n'est servi |
| `python -m triangulator` | Passe par la même fonction `main` |

## 5. Tests de performance

Isolés du reste (marker `pytest` dédié, exclus de `make unit_test`, seuls
exécutés par `make perf_test`), pour respecter la contrainte de temps
d'exécution des tests courants.

- Temps de triangulation : budget sur 4 000 points aléatoires, et croissance
  entre N et 2N sur des points aléatoires et sur un cercle (dérive non-linéaire
  suspecte si l'algorithme est mal implémenté).
- Temps d'encodage et de décodage : budget de `PointSet` et `Triangles` sur un
  million de points, et croissance de `Triangles`, qui contient un `PointSet`.
  Le README cite explicitement la conversion binaire comme opération
  potentiellement coûteuse.

Personne ne relit les sorties de ces tests en conditions réelles : un test de
performance sans seuil ne détecte aucune régression. Chaque test **échoue**
donc au-delà d'un seuil de validité, selon deux garde-fous complémentaires :

- **Budget absolu** par taille de jeu de données : le temps mesuré ne doit pas
  dépasser une valeur de référence multipliée par une marge (de l'ordre de ×3
  à ×5). La valeur de référence est mesurée une fois l'implémentation
  disponible ; la marge absorbe la variabilité entre machines et exécutions,
  de sorte qu'une dégradation franche est détectée sans faux positifs
  fréquents.
- **Contrôle de croissance** : le temps pour 2N éléments ne doit pas dépasser
  k fois le temps pour N (k étant déduit de la complexité de l'algorithme
  retenu). Ce critère est relatif, donc indépendant de la machine, et détecte
  une dérive de complexité qu'un budget absolu large laisserait passer.

Les valeurs chiffrées ne sont volontairement pas figées dans ce plan : elles
dépendent de l'algorithme finalement implémenté et seront calibrées après
mesure. Elles seront regroupées en constantes nommées, au même endroit, pour
qu'un recalibrage ne touche qu'une ligne. *(Calibrées à l'implémentation :
marge ×4, croissance ≤ 3, références de 3,6 ms à 0,45 s, médianes de
mesures répétées sur la machine de développement.)*

## 6. Stratégie de couverture

La couverture est mesurée avec les branches activées et fait échouer
`make coverage` en dessous des minimums suivants :

| Module | Couverture minimale |
|---|---|
| Algorithme de triangulation | 100 % |
| Codec binaire | 100 % |
| Lancement du serveur (`__main__.py`, ajouté à l'implémentation) | 100 % |
| API HTTP (`app.py`, `point_set_client.py`) | 90 % |

Ces seuils sont plus stricts pour l'algorithme et le codec : leur logique est
pure, déterministe et entièrement testable sans service externe. C'est aussi
le cas du lancement, une fois `Flask.run` remplacé dans les tests. L'API fait
intervenir des chemins difficiles à provoquer (pannes réseau réelles, erreurs
internes imprévues), d'où un seuil plus bas.

Une ligne ou une branche non couverte est d'abord traitée comme un signal sur
le **code**, pas sur les tests : si un test pertinent ne parvient pas à
l'atteindre, c'est souvent que le code est trop complexe, redondant ou
inutile, et on le simplifie ou on le supprime. On n'ajoute un test que s'il
vérifie un vrai risque (§2 à §5), jamais uniquement pour faire monter le
chiffre. Aucune exclusion de couverture (`# pragma: no cover`) n'est admise
sans justification écrite à côté.
