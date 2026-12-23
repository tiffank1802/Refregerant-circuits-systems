# Projets open source voisins — ce qu'on en réutilise

Fiche rédigée le 23 décembre 2026. Elle complète
[`RECOMMANDATION_TESPY.md`](RECOMMANDATION_TESPY.md) : TESPy reste le moteur
de calcul de référence, le frontend React actuel est conservé. Ici on décrit
trois projets voisins et, pour chacun, **ce qu'on en prend, ce qu'on n'en
prend pas, et comment l'agent qui implémente doit s'en servir**.

---

## 1. OpenFLUME — le frontend à prendre comme modèle

[OpenFLUME](https://github.com/OpenFLUME/OpenFLUME) (Open FLUid Model
Environment) est un solveur de réseaux thermo-fluidiques open source, dans la
tradition NASA GFSSP / SINDA-FLUINT : on dessine un réseau de nœuds et de
branches, il résout masse, quantité de mouvement et énergie, en stationnaire
ou transitoire, avec propriétés réelles et diphasique. Il tourne en
application desktop, dans le navigateur, en ligne de commande et depuis
Python (`pip install openflume`). Licence **MIT**.

Ce qui nous intéresse, c'est son **dashboard** : canvas du réseau coloré par
pression, profil de pression le long du chemin d'écoulement, profils de
température et de débit, comparaison de runs. C'est exactement la
visualisation qui manque à notre frontend pour « tout voir » d'un coup :
où la pression chute, où elle remonte dans l'éjecteur, ce que coûte chaque
composant.

### La question : greffer le dashboard, ou s'en inspirer ?

**Réponse : s'en inspirer et réimplémenter les motifs dans notre frontend
React. Ne pas greffer le dashboard tel quel.**

Raisons, vérifiées le 23 décembre 2026 :

- L'éditeur d'OpenFLUME n'est **pas une bibliothèque de composants web**
  réutilisable (pas de paquet React/npm à importer). C'est une application
  complète : cœur de solveur en **Rust**, compilé en WebAssembly pour le
  navigateur, éditeur construit par-dessus. Le « dashboard » et le solveur y
  sont couplés : les couleurs du canvas viennent de son modèle
  nœuds-branches et de ses types de branches.
- Le greffer reviendrait donc à forker toute l'application, puis à remplacer
  son solveur par nos appels FastAPI/TESPy : on hériterait d'une base Rust/
  WASM à maintenir, pour un gain faible, alors que notre frontend React +
  React Flow sait déjà dessiner le graphe servi par le backend (règle
  `AGENTS.md` n°13).
- La licence MIT autorise en revanche sans problème de **reprendre les idées
  d'interface**, et même de petits morceaux de code, à condition de conserver
  la mention de licence. Si un motif précis est copié (échelle de couleurs,
  logique de profil), citer OpenFLUME dans le fichier concerné.

### Ce que l'agent doit implémenter dans notre frontend

Dans cet ordre, en petites étapes avec rapport à chaque fois :

1. **Canvas coloré par pression** : chaque nœud/point d'état du graphe servi
   par le backend prend une couleur selon sa pression, avec une échelle
   logarithmique (nos pressions vont d'environ 1 kPa à l'évaporateur à
   quelques dizaines de kPa au condenseur : une échelle linéaire écraserait
   tout). Légende avec valeurs en kPa. Conversions uniquement dans
   `frontend/src/units.ts` (règle n°15).
2. **Profil de pression le long du circuit** : graphe pression en fonction de
   la position dans la boucle (points d'état numérotés de 1 à N, règle
   n°11), échelle log, un point par état, segments étiquetés par composant.
   C'est la vue qui rend l'éjecteur lisible : chute dans la tuyère primaire,
   remontée dans le diffuseur, gain net avant le compresseur.
3. **Profils de température et de débit** sur le même axe, activables.
4. **Comparaison de configurations** : deux profils superposés (par exemple
   référence sans éjecteur contre C1), avec les COP et leurs bases affichés
   sans jamais classer des bases différentes entre elles (règle n°12).
5. Rappel permanent : **aucun nombre affiché si le statut n'est pas `ok`**
   (règle n°14) ; le canvas montre alors le statut et sa raison.

Données nécessaires côté backend (à ajouter au contrat JSON versionné si
absentes) : pour chaque point d'état, pression, température, enthalpie,
titre, débit massique, et le composant qui relie deux points consécutifs.

### Ce qu'on ne prend pas d'OpenFLUME

Son moteur de calcul comme source des COP de référence : logiciel jeune
(0.5.x, annoncé alpha), pensé hydraulique/réseaux plutôt que cycle
frigorifique fermé, et sans composant éjecteur à entraînement. Usage
parallèle possible pour explorer un transitoire ou une ligne hydraulique,
jamais pour les chiffres comparés à la littérature.

---

## 2. simpy_ejector — la source de modèle pour notre éjecteur

[simpy_ejector](https://pypi.org/project/simpy-ejector/) (dépôt GitHub :
`AdamBuruzs/simpy_ejector`) est un simulateur Python 1D rapide d'éjecteurs
pour pompes à chaleur et réfrigération. Il contient des modules de tuyère
supersonique diphasique, calcule les débits primaire (moteur) et secondaire
(aspiré) à partir d'une géométrie définie par l'utilisateur, et trace les
profils de vitesse, pression et titre le long de l'axe de l'éjecteur.
Propriétés via CoolProp ou REFPROP. Notebooks d'exemples fournis. Limites :
testé sous Windows seulement, éjecteur seul sans cycle autour.

### Comment s'en servir

C'est la **référence de test** de notre composant éjecteur TESPy (étape 2 de
`RECOMMANDATION_TESPY.md`), pas une dépendance du projet :

1. Installer `simpy-ejector` dans un environnement séparé de test (pas dans
   les dépendances du backend tant que Kevin n'a pas validé).
2. Choisir un cas documenté de ses notebooks, le reproduire, et comparer
   notre modèle 0D (efficacité d'Elbel) puis notre futur modèle 1D sur les
   mêmes entrées : taux d'entraînement, rapport de pression, profils.
3. Consigner les écarts et leurs causes probables (hypothèses de mélange,
   pertes, modèle diphasique) dans `docs/ejector_model.md`. Un écart
   inexpliqué bloque le passage à l'étape suivante.
4. Ne copier aucun code sans vérifier sa licence dans le dépôt d'origine ;
   par défaut, on s'inspire des équations et on cite la source, comme pour
   la littérature (règle n°3 : rien d'inventé, `# TODO: verify source` si
   non vérifié).

Attention au domaine : simpy_ejector vise d'abord les éjecteurs de pompes à
chaleur au CO2 ou aux HFC, à des pressions très supérieures aux nôtres
(eau sous vide, environ 1 kPa). Vérifier explicitement son comportement dans
notre plage avant d'en faire un étalon ; si le modèle y sort de son domaine,
le dire et revenir à la littérature R718.

---

## 3. ThermoCycle (Modelica) — comparer les modèles de composants

[ThermoCycle](https://github.com/thermocycle/thermocycle-library) est une
bibliothèque Modelica open source (licence Modelica 2) de modélisation
dynamique de systèmes thermiques : ORC, pompes à chaleur, cycles à
absorption. Propriétés via CoolProp (interface ExternalMedia). Ses
composants : échangeurs à volumes finis ou à frontière mobile, détendeurs
simplifiés et détaillés, vannes et pertes de charge, pompes, modèles de
compresseur semi-empiriques, corrélations empiriques dans un paquet
`Functions`.

Précision importante : à la lecture de sa documentation, **ThermoCycle ne
contient pas de modèle d'éjecteur prêt à l'emploi**. Il ne servira donc pas
d'étalon pour l'éjecteur lui-même. Son intérêt est ailleurs :

- **Comparer les hypothèses** de nos autres composants : comment un modèle
  de compresseur semi-empirique, un échangeur à frontière mobile ou une
  vanne y sont formulés, quelles corrélations sont utilisées, et ce que ça
  changerait chez nous.
- **Lire ses équations** comme on lit un article : chaque modèle y documente
  ses bilans, c'est une bonne école pour écrire nos docstrings d'hypothèses
  (règle n°6).
- Kevin n'ayant pas Modelica, on ne l'exécute pas : lecture de la
  documentation et du code source uniquement. Si un modèle nous inspire,
  on réimplémente les équations en Python en citant la source, sans copier
  le code Modelica.

---

## 4. Synthèse

| Projet | On prend | On ne prend pas |
|---|---|---|
| OpenFLUME | Les motifs du dashboard : canvas coloré par pression, profils, comparaison, réimplémentés en React | Le dashboard tel quel (application Rust/WASM couplée à son solveur), son moteur pour les COP |
| simpy_ejector | Référence de test du composant éjecteur : cas, profils, taux d'entraînement à comparer | Une dépendance du backend, du code copié sans licence vérifiée |
| ThermoCycle | Lecture comparative des modèles de composants et de leurs hypothèses | L'exécution Modelica, un étalon éjecteur (il n'en contient pas) |
| TESPy | Le moteur de calcul et le solveur de référence | — |

Aucun projet open source trouvé ne combine cycle R718 complet, éjecteur
diphasique et interface interactive de comparaison : c'est la niche de ce
dépôt.
