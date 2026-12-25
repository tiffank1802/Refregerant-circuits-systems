# Spike modélisateur graphique TESPy — faisabilité et proposition

Spike de faisabilité uniquement, hors API et frontend, TESPy 0.12.4
épinglé (déjà la version du dépôt). Le code du spike vit dans
`backend/r718_cycles/modeler/` (catalogue introspectif, constructeur
JSON, cas en données JSON), couvert par
`backend/tests/test_modeler_spike.py`. La migration des cycles
restants est en pause pendant ce spike, comme demandé.

Analogie FEM retenue pour cadrer la proposition : un modélisateur
graphique TESPy est un enchaînement **pré-traitement** (assembler un
modèle complet et vérifiable), **solveur** (construire le réseau
TESPy et le résoudre), **post-traitement** (lire résultats et
diagnostics, comparer). Le spike prouve les trois maillons côté
backend ; l'éditeur graphique reste à construire côté frontend.

## 1. Résultats mesurés du spike

### 1.1 Catalogue par introspection (tâche 1)

`catalog.generate_catalog()` dérive tout de TESPy et du paquet
maison, sans liste écrite à la main :

- 51 composants : les 49 classes de `tespy.components` et les deux
  éjecteurs maison découverts comme sous-classes de `EjectorBase`
  dans `r718_cycles.components.ejector_tespy`
  (`HemConstantPressureEjector`, `Elbel0DEjector`, ports
  `in1`/`in2`/`out1`, paramètres vérifiés au test) ;
- ports fluide (`inlets`/`outlets`) et puissance
  (`powerinlets`/`poweroutlets`) lus sur instances aux valeurs par
  défaut — les ports variables (`Merge`, `Splitter`, `PowerBus`)
  dépendent de `num_in`/`num_out`, rapportés tels quels ;
- paramètres de `get_parameters()` avec quantité TESPy, unité SI
  (`tespy.tools.units.SI_UNITS`) et bornes `min_val`/`max_val`
  (ex. `eta_s` : [0, 1] ; les bornes par défaut ±1e12 sont
  rapportées comme telles, jamais resserrées à la main) ;
- instantané commité `modeler/catalog.json`, régénéré par le code
  et confronté au catalogue frais par un test de fraîcheur ;
- seule la classe abstraite `Subsystem` n'est pas instanciable aux
  valeurs par défaut : son entrée porte l'erreur, le reste du
  catalogue est complet.

### 1.2 Modèle JSON et résolution (tâches 2 et 3)

Schéma (voir la docstring de `modeler/json_model.py`) : composants
(`id`, `type` du catalogue, `label`, arguments de construction,
paramètres, `position` libre pour le futur éditeur), connexions
fluide ou puissance avec spécifications, équations utilisateur
(ressource + dépendances), unités surchargeables. Le constructeur
est générique : il ne connaît aucune topologie.

Cas résolus depuis le JSON et confrontés aux réseaux codés en dur :

| Cas JSON | Référence codée en dur | Écart mesuré |
|---|---|---|
| `simple_stage` | `run_simple_stage_tespy` (5/45 °C) | COP et états confondus à 1e-9 relatif près |
| `c1_ejector` (éjecteur HEM, retour par détente, 10/35 °C) | `run_c1_valve_tespy` | `w`, rapport de pression, COP identiques aux chiffres imprimés |
| `simple_stage_power` | idem + `PowerConnection` | `E` exactement égal à la puissance compresseur |

Une équation utilisateur JSON remplaçant la spécification du débit
de référence résout le même modèle (test dédié). Limite assumée du
spike : l'expression est évaluée côté Python restreint ; un
analyseur restreint est un jalon explicite ci-dessous.

### 1.3 Diagnostics de spécification (tâche 4, première partie)

TESPy 0.12.4 fournit de quoi bâtir un retour utilisateur précis,
mesuré sur le modèle simple :

- sous-spécification (débit de référence retiré) : exception
  `TESPyNetworkError` comptable (« not provided enough parameters:
  2 required, 1 supplied », variables/équations d'origine et
  réduction par pré-solution dans le message) ;
- sur-spécification (trois propriétés d'état sur une connexion) :
  erreur explicite « overdetermines the state of the fluid » ;
- API structurée exploitable sans parser de message :
  `get_structural_analysis()` (blocs `underdetermined` avec
  équations et variables fautives), `get_presolve_log()` (journal
  par rondes des réductions de pré-solution), `check_topology()`.

Le spike expose ces diagnostics en données JSON-sûres
(`specification_diagnostics`) ; le futur éditeur peut donc souligner
composants et connexions fautifs au lieu d'afficher une erreur du
solveur globale.

### 1.4 Export/import natif TESPy (tâche 4, seconde partie)

Mesuré sur le cas C1 (éjecteur personnalisé) : `Network.export`
sérialise le type de composant avec son module complet ;
`Network.from_json` le réimporte dans la même classe
(`r718_cycles.components.ejector_tespy.hem_constant_pressure.HemConstantPressureEjector`)
dès que la classe est importable dans le processus, les deux
réseaux convergent et l'écart maximal sur les débits est de
1,3e-15. Conséquence : le format natif convient à l'échange de
modèles **dans** un environnement où nos classes sont présentes ;
il ne suffit pas comme format d'archivage autonome (voir risques).

## 2. Architecture proposée

```
Éditeur (frontend, ReactFlow existant)
  |  catalogue JSON (ports/params bornés)         ^  résultats + diagnostics
  v                                                |
API modélisateur (nouveaux endpoints, hors TOPOLOGIES)
  |  modèle JSON                                   ^  statut + valeurs + fautes
  v                                                |
Moteur backend (r718_cycles/modeler, promu hors spike)
  pré-traitement : schéma JSON validé, catalogue, contrôles
                   pré-solve (ports, degrés de liberté approchés)
  solveur        : construction TESPy 0.12.4, équations
                   utilisateur encadrées, statuts explicites
  post-traitement: extraction générique, diagnostics structurés,
                   comparaison versionnée des modèles
```

Principes directeurs, dans la continuité des règles du dépôt :

1. **Le JSON est le contrat**, pas le réseau TESPy : versionné,
   unités SI internes, identifiants stables. TESPy reste un moteur
   remplaçable derrière le constructeur générique.
2. **Le catalogue est généré, jamais maintenu à la main** ; les
   composants tiers s'y ajoutent par découverte (module scanné ou
   enregistrement explicite), nos éjecteurs y figurent déjà.
3. **Statuts explicites partout** : modèle mal formé, solveur en
   échec, modèle sous/sur-spécifié sont trois sorties distinctes,
   avec diagnostics structurés — aucun nombre inventé en échec.
4. **Séparer les espaces** : les modèles libres du modélisateur ne
   passent pas par le registre `TOPOLOGIES` des cycles (contrat
   1.1 inchangé) ; un futur pont « figer un modèle en cycle »
   serait un jalon séparé, explicite.
5. **Les limites TESPy mesurées deviennent des règles produit** :
   bornes larges par défaut (l'éditeur affiche les bornes du
   conteneur sans les durcir), format natif non autonome pour
   l'archivage (notre JSON fait foi, l'export TESPy est un échange).

## 3. Jalons proposés

Chaque jalon : tests backend verts, rapport, validation avant le
suivant (même discipline que la migration en cours).

- **M0 — Spike (fait, ce document)** : catalogue introspectif,
  schéma JSON minimal, construction/résolution générique, cas
  simple/C1/puissance en parité, diagnostics et export/import
  mesurés.
- **M1 — API modélisateur minimale** : endpoints catalogue, modèle
  (validation de schéma), résolution avec statuts et diagnostics
  structurés ; aucun changement au contrat des cycles. Critère :
  les cas du spike résolus via HTTP avec les mêmes valeurs.
- **M2 — Éditeur en lecture/écriture** : palette issue du catalogue
  (ports fluide/puissance, paramètres bornés), saisie des
  spécifications et des positions, sauvegarde JSON du modèle,
  résolution depuis l'interface. Critère : reconstruire
  `simple_stage` et `c1_ejector` à la souris, mêmes résultats.
- **M3 — Équations utilisateur encadrées** : analyseur d'expressions
  à liste blanche (variables et constantes déclarées, fonctions
  autorisées), dépendances dérivées du graphe ; suppression de
  l'`eval` du spike. Critère : cas M2 avec équation de débit,
  résultats inchangés, expressions hostiles rejetées au test.
- **M4 — Diagnostics guidés** : contrôles pré-solve (ports manquants,
  degrés de liberté approchés côté modèle), surlignage des fautes
  issues de l'analyse structurelle TESPy, messages en langage clair
  adossés aux identifiants du modèle. Critère : les deux défauts du
  spike (débit manquant, état surdéterminé) localisés dans l'UI.
- **M5 — Bibliothèque de modèles** : cas fournis versionnés,
  comparaison de variantes (même modèle, paramètres différents),
  export natif TESPy proposé en connaissance de cause (classes
  requises documentées). Critère : aller-retour fichier complet
  sans perte pour le cas C1.

## 4. Risques et questions ouvertes

- **Archivage** : faut-il un format autonome (sérialiser aussi le
  code des composants personnalisés) ou suffit-il que notre JSON
  reste la référence et que l'environnement d'exécution fournisse
  les classes ? Le spike montre que l'import casse hors
  environnement — décision produit avant M5.
- **Composants TESPy exotiques** (sorption, subsystems, géométries
  détaillées) : le catalogue les liste, mais l'instanciation et les
  paramètres tabulaires/characteristiques n'ont pas été éprouvés ;
  périmètre M2 à arrêter (probablement : turbomachines, échangeurs,
  nœuds, puissances, éjecteurs maison d'abord).
- **Équations utilisateur** : niveau de langage cible (expression
  arithmétique seule, ou fonctions TESPy `calc_*` exposées) ?
- **Performance d'édition** : chaque résolution reconstruit le
  réseau ; acceptable en interactif, à mesurer quand M2 chargera
  des modèles plus gros.
- **Frontière avec les cycles** : le modélisateur libre et les
  cycles du registre partagent le même moteur ; faut-il à terme un
  cycle = un modèle JSON versionné parmi les autres ? Question
  d'architecture à trancher après M2, sans toucher au contrat 1.1
  d'ici là.

## 5. Ce que le spike ne prétend pas

Aucun code du spike n'est branché à l'API, au registre ou au
frontend ; les cycles continuent d'être servis par les réseaux
codés en dur validés. Le constructeur JSON n'a été éprouvé que sur
trois topologies simples : il prouve le mécanisme, pas encore la
couverture du catalogue complet.

## 6. Mise à jour M1 — API modélisateur minimale (faite)

Le jalon M1 ci-dessus est implémenté côté backend uniquement
(pas d'éditeur), sous l'espace de noms ``/api/v1/model`` ; les
endpoints existants et le contrat 1.1 des cycles sont inchangés,
et le JSON du modélisateur reste le format de référence versionné
(l'export natif TESPy n'est pas servi : échange seulement).

| Endpoint | Rôle |
|---|---|
| ``GET /api/v1/model/catalog`` | Catalogue introspectif complet (ports fluide/puissance, paramètres bornés, arguments de construction), généré une fois par processus |
| ``POST /api/v1/model/validate`` | Validation structurelle contre le catalogue, sans résoudre |
| ``POST /api/v1/model/solve`` | Validation, construction, résolution bornée en temps |

Règles de sécurité appliquées (``modeler/validation.py``,
couvertes par ``backend/tests/test_modeler_api.py`` dont des
entrées malveillantes) : types de composants uniquement au
catalogue (aucun module ni classe nommé par l'entrée n'est
importé — les chemins pointés et ``__import__`` sont rejetés
comme types inconnus) ; arguments de construction et paramètres
uniquement dans les listes du catalogue, valeurs numériques
finies (``num_in``/``num_out`` entiers bornés) ; ports vérifiés
pour le genre fluide/puissance compte tenu des nombres construits ;
spécifications limitées aux propriétés du catalogue ; équations
utilisateur rejetées sans exception tant qu'aucun analyseur à
liste blanche n'existe — le chemin ``eval`` du spike a été
supprimé du moteur, et un test prouve qu'une expression hostile
ne produit aucun effet ; corps de requête limité à 1 Mo (413),
modèle limité en nombre de composants/connexions ; borne de
temps de résolution = ``request_timeout_s`` des réglages (statut
``timeout`` explicite, sans valeurs). Les erreurs sont
structurées (``kind``, ``message``, ``component_id``,
``connection_id``, ``field``) et pointent le composant ou la
connexion fautif ; hors statut ``ok``, ``components`` et
``connections`` sont vides. Le constructeur a gagné
``constructor_arguments`` au catalogue (les constructeurs TESPy
sont en ``(label, **kwargs)`` : admis = noms de paramètres de
l'instance, mesuré) et ``solve_json_model`` accepte un catalogue
injecté et une borne de temps, sans changer les cas JSON fournis.

## 7. Notes d'hébergement (modélisateur)

Points d'exploitation relevés pendant M1/M2a, à garder en tête
avant toute exposition plus large du Studio :

- **Mono-processus** : le service est conçu pour un seul processus
  uvicorn (comme le reste de l'API, usage local, sans
  authentification). Le catalogue introspectif (~140 Ko de JSON)
  est généré une fois au premier usage puis servi depuis la
  mémoire du processus ; un redémarrage le régénère.
- **Borne de temps de résolution — limite connue des fils** :
  chaque résolution tourne dans un fil dédié d'un
  ``ThreadPoolExecutor`` éphémère, borné par
  ``request_timeout_s`` (10 s par défaut, ``R718_API_TIMEOUT_S``).
  Si la borne est dépassée, la réponse ``timeout`` part
  immédiatement mais **le fil de calcul n'est pas tué** : il
  termine son solve TESPy en arrière-plan et son résultat est
  abandonné. Conséquence : des timeouts répétés accumulent des
  fils calculateurs qui consomment du CPU jusqu'à la fin de leur
  solve. Avant une exposition large, prévoir au choix : bornes
  plus courtes, file de solveurs unique, ou isolation par
  processus (un worker tué à la borne).
- **Limites d'entrée** : corps de requête ≤ 1 Mo (413), modèle
  ≤ 100 composants / ≤ 300 connexions, erreurs rapportées ≤ 50.
  Les modèles de référence sont une liste fermée servie depuis
  les fichiers ``cases/`` livrés — aucun chemin fourni par
  l'entrée n'est lu.
- **Persistance** : aucune côté serveur. Sauvegarde/chargement du
  Studio = fichiers JSON côté navigateur ; l'état du modèle vit
  dans la page.
- **CORS** : inchangé (origines localhost ; extension e2b
  uniquement si l'exploitant l'active explicitement).

## 8. Analyse structurelle des contraintes (Studio)

- ``POST /api/v1/model/analysis`` prépare le problème TESPy
  (``init_only``, aucune itération) et rapporte l'analyse
  structurelle native (décomposition de Dulmage-Mendelsohn) :
  statut sous/bien/sur-déterminé, degrés de liberté, variables
  libres et conflits, traduits en identifiants du modèle. Une
  structure bien posée ne garantit pas la convergence du solveur —
  ce rappel accompagne chaque réponse.
- Les suggestions de spécifications sont vérifiées par
  reconstruction : une candidate n'est émise que si les degrés de
  liberté diminuent effectivement ; budget borné (12 essais sur les
  modèles ≤ 24 composants).
- ``initial_guesses`` (``val0`` TESPy) est un champ de connexion
  distinct de ``specifications`` : validé (propriétés numériques du
  catalogue, jamais en double d'une contrainte), appliqué par le
  constructeur, ignoré du comptage structurel.
