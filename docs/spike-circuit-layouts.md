# Spike — ELK (elkjs) vs routeur actuel + pénalité de crossing

Comparaison sans remplacement, sur trois topologies
(`open_ejector_evap_cond`, `c1_return_pump_tespy`, `simple_stage`),
mêmes symboles et même sérialiseur SVG pour toutes les variantes
(`frontend/scripts/spike-layouts.ts`, sorties dans `exports/spike/`).

## Méthode

- **base** : routeur actuel inchangé (positions grille du backend).
- **cross** : même routeur avec `crossingCost = 4000` (nouvelle option,
  désactivée par défaut) — pénalité par croisement avec un tracé déjà
  routé, comptée au nœud de grille d'arrivée.
- **elk-right / elk-down** : elkjs, algorithme `layered`, routage
  `ORTHOGONAL`, ports en côtés fixés (`FIXED_SIDE`, côté issu de la
  définition du symbole), nœuds 72×56 (notre boîte), espacements
  nodeNode 56 / betweenLayers 84. Les polylignes ELK sont recalées
  exactement sur nos ports (petite jonction de 8px le long de la
  normale) ; stubs et cadres d'étages identiques ; rendu par
  `circuitToSvg` comme en production.
- Métriques identiques : crossings = paires de segments se croisant en
  leurs intérieurs (stubs inclus) ; coudes et longueur = arêtes routées
  uniquement (les coudes ELK incluent les jonctions de recalage) ;
  « boucle fermée » = condenseur strictement au-dessus de
  l'évaporateur ; déterminisme = double exécution comparée (en
  processus, puis SVGs bit-identiques entre deux processus).

Pendant le spike, un premier passage de `cross` était identique à
`base` : le comptage de crossings exigeait un point intérieur au pas
candidat, impossible sur une grille de Hanan (tout croisement tombe
sur un nœud). Corrigé (comptage au nœud d'arrivée) et couvert par un
test de régression (`circuitGeneralisation.test.ts`, cas synthétique).

## Résultats

| Topologie | Variante | Crossings | Coudes | Longueur | Boucle fermée | Déterministe |
|---|---|---|---|---|---|---|
| open_ejector_evap_cond | base | 9 | 42 | 5224 | oui (cond 66, évap 858) | oui |
| | cross (4000) | 1 | 45 | 6784 | oui | oui |
| | elk-right | 2 | 41 | 5298 | oui (cond 51, évap 215) | oui |
| | elk-down | 6 | 59 | 6530 | oui | oui |
| c1_return_pump_tespy | base | 7 | 32 | 4324 | oui (cond 66, évap 594) | oui |
| | cross (4000) | 1 | 34 | 4870 | oui | oui |
| | elk-right | 1 | 23 | 3386 | oui (cond 40, évap 194) | oui |
| | elk-down | 5 | 39 | 5054 | oui | oui |
| simple_stage | base | 1 | 10 | 2076 | oui (cond 66, évap 594) | oui |
| | cross (4000) | 0 | 10 | 2160 | oui | oui |
| | elk-right | 0 | 12 | 1050 | **non** (cond 40, évap 40) | oui |
| | elk-down | 1 | 18 | 1430 | oui (cond 40, évap 320) | oui |

Faits saillants :

- ELK respecte parfaitement les côtés de ports fixés (0 mismatch sur
  les 62 ancres), ne traverse jamais un symbole, et produit des
  routages déterministes bit-identiques d'un processus à l'autre.
- ELK-right égale la qualité « cross » en crossings (2/1/0 contre
  1/1/0) à longueur quasi égale à la base sur la grosse topologie
  (+1,4 %), et nettement plus courte sur c1 (−22 %) et simple_stage
  (−49 %). Sur c1, les coudes chutent aussi (23 contre 32).
- La pénalité de crossing élimine presque tous les croisements
  (9→1, 7→1, 1→0) au prix de détours extérieurs : +30 %, +13 %, +4 %
  de longueur, quelques coudes en plus.
- ELK-down est dominé par ELK-right partout sauf la lecture de boucle
  sur simple_stage.
- Lecture visuelle : ELK-right produit un schéma de procédé compact
  gauche→droite (condenseur en haut, mais évaporateur en bas à droite
  ou, sur simple_stage, condenseur et évaporateur sur la même rangée :
  la boucle thermodynamique ne se lit plus comme un rectangle fermé).
  `cross` conserve la disposition grille (condenseur en haut,
  évaporateur en bas) et la lecture en boucle, avec des arêtes plus
  longues qui contournent l'extérieur.

## Recommandation

**Adopter (b) — le routeur actuel avec pénalité de crossing — à court
terme.** Il supprime l'essentiel des croisements des circuits
aujourd'hui jugés pauvres tout en préservant la lecture en boucle
(condenseur haut / évaporateur bas) que les exports et les positions
backend encodent, sans nouvelle dépendance ni changement de langage
visuel ; l'option existe déjà dans le routeur (désactivée par défaut,
couverte par test) — il restera à l'activer par défaut dans
`layoutCircuit`. ELK-right est géométriquement supérieur (longueurs,
coudes, crossings) mais impose un style « flowsheet » horizontal qui
abandonne la boucle fermée ; ce serait un choix de produit, pas un
remplacement à périmètre constant. Si ce style est un jour souhaité,
ELK est prêt : côtés de ports, déterminisme et recalage sur les ports
sont démontrés par ce spike.

Rien n'a été remplacé : elkjs a été retiré des dépendances après le
spike (le script `scripts/spike-layouts.ts` le signale proprement s'il
est relancé sans réinstallation) ; les SVGs comparés sont dans
`exports/spike/<topologie>-<variante>.svg`.
