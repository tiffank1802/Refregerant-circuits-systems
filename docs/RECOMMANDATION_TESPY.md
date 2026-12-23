# Recommandation d'architecture — TESPy comme moteur, frontend conservé

Document rédigé le 23 décembre 2026 à la demande de Kevin, après évaluation
pratique de TESPy (projet créé avec `uv`, documentation lue, réseau de test
résolu) et comparaison avec EES, IPSEpro et OpenFLUME.

Ce document a deux rôles :

1. **Pour le visiteur** : expliquer la direction technique du projet.
2. **Pour l'agent IA (ou le développeur) qui fera la migration** : directive
   détaillée, étape par étape, de ce qu'il faut faire, dans quel ordre, et
   avec quels critères d'acceptation.

Il complète `AGENTS.md`, dont toutes les règles restent en vigueur (petites
étapes, tests après chaque étape, unités SI internes, statuts de calcul
explicites, aucune valeur de littérature inventée, documentation en français,
identifiants en anglais). En cas de conflit, `AGENTS.md` prime.

---

## 1. Décision

**Garder ce dépôt, le refactorer, et remplacer le solveur maison par TESPy.
Conserver le frontend React/TypeScript actuel et y réimplémenter le workflow
complet d'OpenFLUME — zones Model, Setup et Results — connecté au backend
FastAPI/TESPy. Développer le composant éjecteur diphasique dans ce dépôt et le
brancher au solveur TESPy.**

Précision de Kevin (23 décembre 2026, au soir) : par « la même interface
qu'OpenFLUME », il entend toute la structure et tout le workflow, pas
seulement le dashboard de profils. L'agent qui implémente doit cloner le
dépôt OpenFLUME comme référence de lecture, cartographier son workflow
d'éditeur, puis écrire l'équivalent en TypeScript/React dans ce dépôt, branché
sur notre backend. Le détail contraignant est à l'étape 6 ci-dessous et dans
`PROJETS_OPEN_SOURCE.md` §1.

Ne pas créer de nouveau dépôt : l'historique Git (topologies, choix, essais)
a de la valeur pour un lecteur extérieur, le frontend et l'API existent déjà
ici, et Git conserve l'ancien solver même après suppression. Si le nom du
dépôt doit changer un jour, renommer le dépôt existant dans les paramètres
GitHub (les anciennes adresses redirigent).

## 2. Pourquoi TESPy

Le point clé : **aucune bibliothèque ne contient de modèle d'éjecteur
diphasique eau–vapeur validé dans la plage du projet** (évaporation 5–15 °C,
condensation 25–45 °C). Ni TESPy, ni EES, ni IPSEpro, ni OpenFLUME. Ce bloc
devra donc être écrit par nous dans tous les cas. La vraie question est :
« où est-il le plus facile d'ajouter notre composant et de le faire dialoguer
avec le reste du cycle ? »

- **TESPy** (Python, open source) : modulaire par composants, réseau,
  connexions et solveur non linéaire éprouvés ; conçu pour les composants
  personnalisés (héritage de la classe de base, équations résiduelles) ;
  propriétés via CoolProp, donc eau/vapeur sous vide gérées proprement ;
  même langage que tout le stack du projet ; optimisation géométrique
  branchable dessus, ce qui sert l'objectif de dimensionnement de l'éjecteur.
- **EES** : excellent pour les cycles, très utilisé en recherche, mais
  commercial, fermé, langage propre. Il faudrait quand même coder
  l'éjecteur, avec moins de liberté pour l'optimisation et les comparaisons.
- **IPSEpro** : vrai simulateur de procédés, puissant pour les centrales,
  mais commercial et disproportionné pour tester six configurations et
  optimiser une géométrie.

Limites assumées de TESPy : solveur **stationnaire** uniquement (pas de
dynamique transitoire — acceptable pour comparer des configurations en régime
établi), et convergence à soigner avec de bonnes valeurs initiales, surtout
sur le taux d'entraînement de l'éjecteur, très faible dans la configuration
de pré-compression (de l'ordre de 0,01 d'après le test de seuils C1).

## 3. Pourquoi ne pas basculer vers OpenFLUME

[OpenFLUME](https://openflume.github.io/) est un solveur de réseaux
thermo-fluidiques open source (tradition NASA GFSSP / SINDA-FLUINT) : réseau
de nœuds et de branches, masse/quantité de mouvement/énergie, stationnaire
ou transitoire, propriétés réelles CoolProp, diphasique. Son interface est
très réussie : canvas coloré par pression, profil de pression le long du
chemin d'écoulement, profils de température et de débit, comparaison de
runs. C'est ce **workflow d'interface complet** qu'on veut reprendre :
conception du modèle, réglages (setup), résultats et profils de propriétés.

Mais pas son moteur, pour trois raisons :

1. **Jeunesse** : la version 0.5.0 est annoncée comme un logiciel alpha, à
   vérifier avant de lui faire confiance. Pour de la R&D où les COP doivent
   être justifiés face à la littérature, il faut un solveur éprouvé.
2. **Domaine** : OpenFLUME est pensé hydraulique (branches imposant une
   relation ΔP en fonction du débit : tuyaux, vannes, orifices, pompes,
   lignes d'alimentation). Notre problème est un cycle thermodynamique fermé
   (compresseur, évaporateur, condenseur, détendeur, séparateur) avec un COP
   à optimiser : c'est le domaine naturel de TESPy.
3. **Éjecteur** : dans les deux cas il faut l'écrire ; dans TESPy il entre
   proprement comme composant à deux entrées, alors que le modèle
   nœuds-branches d'OpenFLUME ne prévoit pas un composant à entraînement.

OpenFLUME peut rester un outil d'exploration en parallèle (transitoire,
hydraulique d'une ligne), jamais la source des COP de référence.

## 4. Architecture cible

```
frontend/ (React + TS, conservé ; workflow complet type OpenFLUME)
  Model    canvas du circuit coloré par pression (React Flow, graphe servi
           par le backend), inspecteur composant / point d'état
  Setup    unités du réseau TESPy, solveur, fluide, paramètres des
           composants, spécifications des connexions
  Results  profils pression / température / enthalpie / entropie / titre /
           débit le long du circuit, tableau des états, comparaison
        │  contrat JSON versionné (docs/contract.md), SI entre les deux
backend/api/ (FastAPI, conservé et adapté)
  endpoints modèle + réglages + résolution : modèle complet → états des
  points, puissances par composant, COP + statut
backend/r718_cycles/ (refactoré)
  components/   dont ejector.py : composant TESPy personnalisé (nouveau)
  cycles/       une fonction par configuration, registre TOPOLOGIES (conservé)
  criteria/     critères communs de comparaison (conservé)
  props.py      interface PropertyBackend (conservée, règle AGENTS.md)
  moteur        TESPy (remplace le solveur maison)
legacy/ (temporaire, pendant la migration)
  ancien solver maison, archivé puis supprimé une fois la migration validée
```

Données que le backend doit renvoyer pour chaque résolution réussie, en plus
du contrat actuel : pour chaque nœud/point d'état, pression, température,
enthalpie, entropie, titre (si diphasique), débit massique, densité si
disponible ; par composant, puissances et débits de chaleur ; le COP avec sa base
(`electric` / `thermal` / `hybrid`) ; et toujours un statut (`ok`,
`not_converged`, `infeasible`, `out_of_domain`) avec raison. Jamais de nombre
affiché quand le statut n'est pas `ok` (règle AGENTS.md n°14).

## 5. Directive de migration, étape par étape

Travailler en **petites étapes** (règle AGENTS.md n°1) : une étape, les
tests, un rapport avec hypothèses et questions ouvertes, puis l'étape
suivante seulement après validation de Kevin.

### Étape 0 — Filet de sécurité
- Poser un tag `v0-solver-maison` sur l'état actuel de `main`.
- Créer la branche de travail `tespy-backend`. Ne rien casser sur `main`
  avant la validation complète.
- Critère d'acceptation : tag et branche visibles sur GitHub.

### Étape 1 — TESPy en dépendance, cycle de référence
- Ajouter TESPy aux dépendances du backend (gestion par `uv`).
- Réimplémenter **uniquement** le cycle de référence sans éjecteur
  (compression simple) en réseau TESPy, dans un module séparé, sans toucher
  encore à l'API ni au frontend.
- Critère d'acceptation (test de non-régression) : à évaporation 10 °C /
  condensation 35 °C, rendement isentropique compresseur 0,75, le COP
  retrouvé est **7,38** (à la tolérance de test près), comme le modèle
  actuel. Bilans de masse et d'énergie fermés à 1e-6 (règle n°8).

### Étape 2 — Composant éjecteur autonome
- Créer `backend/r718_cycles/components/ejector.py` : composant TESPy
  personnalisé, deux entrées (primaire : liquide pompé depuis le condenseur ;
  secondaire : vapeur en sortie d'évaporateur), une sortie (mélange vers le
  séparateur).
- Équations : bilans de masse et d'énergie ; taux d'entraînement ; rapport
  de pression ; efficacité d'éjecteur au sens d'Elbel comme paramètre
  explicite, pour rester cohérent avec le test de seuils C1 et avec
  `docs/ejector_model.md`. Toute corrélation ou valeur non vérifiée dans la
  littérature est marquée `# TODO: verify source` (règle n°3). Documenter
  les hypothèses dans la docstring (règle n°6), en français, en référençant
  les étiquettes d'équations du document de modèle (règle n°16).
- Tester le composant **hors réseau** avant toute intégration : comparer aux
  valeurs de la littérature disponibles dans `docs/ejector_model.md`, à
  hypothèses égales ; diagnostiquer tout écart avant d'aller plus loin.
- Critère d'acceptation : tests unitaires du composant verts, bilans fermés,
  comportement sain aux bornes de la plage (5–15 °C / 25–45 °C), statuts
  explicites hors domaine.

### Étape 3 — Configuration C1 complète dans TESPy
- Assembler le cycle C1 : éjecteur en pré-compression en sortie
  d'évaporateur, séparateur après l'éjecteur (seule la vapeur va au
  compresseur), primaire liquide pompé depuis le condenseur. Le retour du
  liquide séparé (détente vers l'évaporateur ou repompage vers le
  condenseur) reste une option à arbitrer : implémenter les deux comme
  variantes comparables, ne pas figer le choix.
- Soigner les valeurs initiales du solveur (taux d'entraînement faible).
- Critère d'acceptation : reproduction du test de seuils C1 — à rapport de
  pression d'éjecteur 1,3 et 10/35 °C, battre le COP de référence 7,38
  exige une efficacité d'éjecteur d'environ 0,65 ; à efficacité 0,30 le COP
  tombe vers 6,07. Tout écart significatif doit être expliqué, pas masqué.

### Étape 4 — Autres configurations et registre
- Porter les autres topologies une par une dans TESPy, en gardant la même
  signature de fonction et la même structure de résultat, enregistrées dans
  le registre `TOPOLOGIES` (règle n°7). Ajouter une configuration ne doit
  exiger aucune modification de l'API ni du frontend.
- Ne jamais classer entre eux des COP de bases différentes (règle n°12) ;
  la comparaison passe par `criteria/`.
- Critère d'acceptation : chaque topologie portée a ses tests et ses
  fichiers golden régénérés (`scripts/make_golden.py`), comparés avec
  tolérances explicites.

### Étape 5 — API et contrat
- Brancher FastAPI sur le nouveau backend en gardant le contrat JSON
  versionné de `docs/contract.md` ; le contrat doit évoluer pour le workflow
  complet de l'étape 6, donc incrémenter sa version et documenter le
  changement dans le même commit.
- Le contrat doit exposer, en unités SI internes : le modèle (composants,
  connexions, points d'état numérotés, paramètres et spécifications avec
  leurs unités d'affichage), les réglages du réseau TESPy (unités par défaut
  du `Network`, tolérances et nombre maximal d'itérations du solveur, fluide),
  et, après résolution, pour chaque point d'état : pression, température,
  enthalpie, **entropie**, titre, débit massique, densité si disponible, plus
  par composant les puissances/débits de chaleur et le COP avec sa base.
- Le backend reste seul juge de la validité physique : degrés de liberté,
  spécifications manquantes ou en trop, convergence et statut explicite
  reviennent dans la réponse ; le frontend affiche, il ne recalcule pas.
- Critère d'acceptation : le frontend actuel fonctionne sans modification
  de logique, ou avec des adaptations limitées et listées.

### Étape 6 — Interface complète type OpenFLUME (Model / Setup / Results)

Directive explicite de Kevin : reproduire la structure et le workflow
d'OpenFLUME dans notre frontend TypeScript/React, connecté au backend
FastAPI/TESPy. Pas seulement des graphiques ajoutés à l'écran actuel.

Méthode imposée à l'agent :

1. Cloner `https://github.com/OpenFLUME/OpenFLUME` **hors de ce dépôt**, en
   référence de lecture uniquement. Cartographier son workflow d'éditeur
   (zones, panneaux, inspecteur, réglages, résultats, unités, statuts) dans
   un court tableau de correspondance « motif OpenFLUME → composant
   TypeScript/React chez nous », déposé dans `docs/` avant de coder l'UI.
2. Ne pas forker ni greffer son application Rust/WebAssembly, et ne pas
   utiliser son solveur pour nos COP. Licence MIT : les idées d'interface
   sont libres ; si un morceau de code précis est repris, conserver la
   mention de licence et citer OpenFLUME dans le fichier concerné.
3. Implémenter en petites étapes testées, dans cet ordre : coquille à trois
   zones, Model, Setup, Results, puis comparaison.

Les trois zones :

- **Model (conception)** : canvas du circuit servi par le backend (règle
  n°13), composants et points d'état sélectionnables, inspecteur du composant
  ou du point sélectionné, canvas coloré par pression en échelle
  logarithmique avec légende en kPa. Phase A : les topologies prédéfinies du
  registre `TOPOLOGIES`, choisies puis éditées. Phase B, seulement après
  validation de la phase A par Kevin : constructeur libre (ajouter, relier,
  supprimer des composants), en s'appuyant sur le même schéma JSON
  composants/connexions/spécifications — l'architecture de la phase A ne doit
  pas bloquer cette extension, mais ne pas la construire par anticipation.
- **Setup (réglages)** : tous les paramètres TESPy exposés proprement, pas
  un sous-ensemble codé en dur par topologie : unités du réseau
  (`Network.units.set_defaults` côté backend : température, pression,
  enthalpie, entropie, débit massique, puissance, etc.), tolérances et
  itérations du solveur, fluide, paramètres de chaque composant
  (`set_attr` : efficacités, rapports de pression, UA, pertes de charge,
  paramètres de l'éjecteur…), spécifications des connexions et valeurs
  initiales quand elles comptent pour la convergence. Conversions d'unités
  uniquement dans `frontend/src/units.ts` (règle n°15) ; le backend reçoit
  et renvoie du SI. Avant résolution, afficher les erreurs de degrés de
  liberté ou de spécification renvoyées par le backend, sans lancer un
  calcul voué à échouer en silence.
- **Results (résultats)** : profils le long du circuit, sur l'axe des points
  d'état numérotés de 1 à N (règle n°11), pour pression (échelle log),
  température, enthalpie, entropie, titre et débit massique, activables et
  superposables ; tableau complet des points d'état ; puissances et débits
  de chaleur par composant ; COP avec sa base explicite ; statut du solveur
  et, en cas d'échec, sa raison. Comparaison de configurations côte à côte
  (profils superposés, par exemple référence sans éjecteur contre C1), sans
  jamais classer entre eux des COP de bases différentes (règle n°12).

Critères d'acceptation :

- Ouvrir le cycle de référence, changer une unité d'affichage et un
  paramètre dans Setup, relancer depuis l'interface, et retrouver le COP de
  référence 7,38 à 10/35 °C avec les profils pression, température,
  enthalpie et entropie affichés.
- Aucun résultat numérique affiché quand le statut n'est pas `ok`
  (règle n°14) ; le statut et sa raison s'affichent à la place, dans les
  trois zones.
- Le tableau de correspondance OpenFLUME → notre UI est à jour et chaque
  écart assumé par rapport à son workflow y est justifié en une ligne.

### Étape 7 — Nettoyage et fusion
- Une fois toutes les topologies portées et les tests verts : supprimer
  l'ancien solver (le tag `v0-solver-maison` le conserve), mettre à jour le
  README et `docs/ROADMAP.md`, fusionner `tespy-backend` dans `main`.
- Critère d'acceptation : suite de tests complète verte sur `main`, README
  décrivant l'architecture TESPy.

### Étape 8 — Hébergement partageable, serverless et gratuit

Objectif de Kevin : un lien que n'importe qui peut ouvrir, sans serveur à
administrer. Architecture validée par Kevin le 23 décembre 2026 au soir —
il a déjà un compte Cloudflare (projet `hf-file-viewer` hébergé dessus) et
un compte Google Cloud Run :

- **Frontend statique sur Cloudflare Pages** (build React/TypeScript, compte
  Cloudflare existant de Kevin) : requêtes statiques gratuites et
  illimitées, déploiement depuis Git.
- **Backend FastAPI/TESPy sur Google Cloud Run** (compte existant de
  Kevin) : conteneur Docker ordinaire, passage à zéro entre les requêtes,
  démarrage à la demande. Palier gratuit mensuel vérifié le 23 décembre
  2026 : 2 millions de requêtes, 180 000 vCPU-secondes et 360 000
  GB-secondes de mémoire — à environ une seconde de calcul par résolution,
  cela couvre de l'ordre de 180 000 résolutions par mois, très au-delà du
  trafic attendu. Région européenne proche des utilisateurs (par exemple
  `europe-west9`, Paris) ; vérifier au déploiement comment le palier
  gratuit, calculé aux tarifs de référence, s'y applique.
- **Garde-fous obligatoires avant mise en ligne publique**, car Google
  facture tout dépassement du palier gratuit sur un compte de facturation
  actif : nombre maximal d'instances bas (par exemple 3), alerte de budget
  sur le compte, limitation de débit et cache sur les endpoints coûteux
  (balayages, optimisations), pas d'instance minimale (elle annulerait le
  passage à zéro et coûterait plus que le palier gratuit).
- Alternatives écartées après comparaison le 23 décembre 2026, à ne
  rouvrir que si Cloud Run pose problème : Cloudflare Containers (même
  principe, mais plan Workers Paid à 5 USD/mois obligatoire) ; Python
  Workers Cloudflare (Pyodide, 128 MB de mémoire, 10 ms de CPU par requête
  en gratuit : trop fragile pour TESPy + CoolProp + SciPy/pandas) ; Render
  gratuit (512 MB, 0,1 CPU, sommeil après 15 minutes, réveil d'environ une
  minute : démo seulement) ; Oracle Cloud Always Free (VM ARM généreuse,
  mais un serveur à administrer) ; Hugging Face Docker Spaces et Koyeb
  (plus d'offre gratuite pour les nouveaux comptes à cette date).
- Contraintes à respecter dans le code dès maintenant pour que ce soit
  possible sans réécriture : backend **sans état** (aucune session en
  mémoire, aucun fichier local indispensable), `Dockerfile` reproductible
  avec `uv`, écoute sur le port fourni par l'hébergeur (`$PORT`), endpoint
  de santé, démarrage à froid mesuré, secrets uniquement par variables
  d'environnement de l'hébergeur.
- Critère d'acceptation : depuis le lien public, première résolution après
  inactivité (démarrage à froid inclus) et résolutions suivantes mesurées et
  consignées ; cycle de référence toujours à COP 7,38 à 10/35 °C ; garde-fous
  de coût en place et coût mensuel estimé à trafic faible (objectif : 0 €)
  écrit dans le README avant mise en ligne.

## 6. Ce qu'il ne faut pas faire

- Ne pas créer de nouveau dépôt pour cette migration.
- Ne pas basculer le moteur de calcul vers OpenFLUME, EES ou IPSEpro.
- Ne pas inventer de valeurs de littérature (efficacités, corrélations,
  COP publiés) : marquer `# TODO: verify source` et demander.
- Ne pas cacher un échec de calcul derrière un nombre par défaut.
- Ne pas figer une configuration gagnante à l'avance : l'objectif est de
  tester les configurations les unes contre les autres et de comprendre
  pourquoi certaines ne fonctionnent pas.
- Ne pas importer CoolProp hors de `props.py` (règle de portabilité), ni
  mettre d'I/O ou d'état global dans `components/` et `cycles/`.
- Ne pas dépasser 300 lignes de code par fichier (règle n°10) ; découper.

## 7. Questions ouvertes à trancher avec Kevin

- Retour du liquide séparé en C1 : détente vers l'évaporateur ou repompage
  vers le condenseur ? (À comparer, pas à décider a priori.)
- Modèle d'éjecteur de départ : efficacité d'Elbel paramétrique (0D), puis
  modèle 1D, puis CFD COMSOL pour les pertes locales ? Ordre et critères de
  passage d'un niveau à l'autre.
- La plage d'évaporation 5–15 °C reste-t-elle la bonne si les boucles de
  centres de données montent vers 30 °C ?
- Interface, phase B : constructeur libre de réseaux (ajouter/relier des
  composants) après validation des topologies prédéfinies, ou rester sur les
  topologies du registre ? (Phase A d'abord dans les deux cas.)
- Hébergement : tranché le 23 décembre 2026 — frontend Cloudflare Pages
  (compte existant), backend Google Cloud Run dans son palier gratuit
  (compte existant), garde-fous de coût obligatoires. Voir étape 8.
