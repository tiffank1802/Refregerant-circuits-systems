# Hypothèses et limites

Page générée par `scripts/gen_hypotheses.py` depuis les sections « Hypothèses » et « Limites » des docstrings du code (`backend/r718_cycles` et `backend/api`). Le code est la source de vérité.

<!-- GENERATED:begin -->
## backend/api/app.py

### `create_app`

**Hypothèses**

Le processus sert le code du dépôt ; le commit git affiché par
/health est celui du dépôt au démarrage (mis en cache).

**Limites**

Usage local mono-processus : cache en mémoire, pas d'authentification,
aucun balayage à la demande (cartes précalculées servies telles quelles).
CORS : origines localhost seules, sauf si ``R718_API_CORS_ALLOW_E2B_APP``
est explicitement activée, auquel cas les origines e2b.app sont aussi
admises.

## backend/api/criteria_inputs.py

### `resolve_criteria`

**Hypothèses**

Les valeurs explicites du client ont une provenance illustrative
inconnue (None) : le serveur ne peut pas les certifier sourcées.

**Limites**

Ne lit que le preset nommé ; ne touche jamais au cœur physique.

## backend/api/errors.py

### `ApiError`

**Hypothèses**

Le champ est un nom de champ du contrat, jamais une valeur physique.

**Limites**

Ne porte ni corps de requête ni en-têtes.

### `error_body`

**Hypothèses**

Le champ null signifie « pas de champ précis » (404, 500, timeout).

**Limites**

Ne formate ni ne traduit les messages (ils sont en anglais, littéraux du contrat).

### `install_error_handlers`

**Hypothèses**

L'exception inattendue est journalisée (trace complète) et répondue en 500 générique.

**Limites**

Ne masque jamais les statuts physiques, qui ne passent pas par ces handlers.

## backend/api/logging_mw.py

### `JsonLogMiddleware`

**Hypothèses**

Aucun corps ni en-tête n'est journalisé (vie privée et volume).

**Limites**

Ne modifie ni la réponse ni le flux de contrôle (relance les exceptions).

### `install_logging`

**Hypothèses**

À installer avant le CORS pour que tout soit journalisé.

**Limites**

Sans effet sur les réponses.

## backend/api/maps_store.py

### `list_maps`

**Hypothèses**

La provenance de chaque carte est lue dans son champ « provenance ».

**Limites**

Ne crée ni ne modifie aucun fichier.

### `load_map`

**Hypothèses**

« index » et tout nom avec « .. » sont refusés avant tout accès disque.

**Limites**

Ne modifie aucun fichier ; ne recalcule rien.

## backend/api/runtime.py

### `run_with_timeout`

**Hypothèses**

Le calcul continue après un dépassement, mais sa réponse est abandonnée.

**Limites**

Ne met pas en cache et ne relance pas le calcul.

## backend/api/schemas.py

### `unit_field`

**Hypothèses**

Le texte de l'unité est recopié tel quel ; sa validité est testée contre les tables d'unités.

**Limites**

Ne valide pas la chaîne d'unité ni le défaut fourni.

## backend/api/serialization.py

### `result_to_json`

**Hypothèses**

Les valeurs non finies deviennent null ; en statut non-ok, les champs
numériques sont null et les points d'état sont ceux du Result (vides).

**Limites**

Le débit massique d'un état est null aux rôles de branchement
(cond_outlet du jet de vapeur et du boost) ; les champs par étage
absents restent des listes vides (voir les lacunes connues du contrat).

### `criteria_to_json`

**Hypothèses**

Chaque valeur null conserve sa raison.

**Limites**

Ne recalcule aucun critère.

### `graph_to_json`

**Hypothèses**

Sans résultat, tous les débits d'arêtes sont null.

**Limites**

Ne recalcule ni ne modifie la structure du graphe.

### `topology_to_json`

**Hypothèses**

Aucune physique n'est évaluée.

**Limites**

Lève ValueError si la topologie est inconnue (via le builder).

## backend/api/service.py

### `SimulationBundle`

**Hypothèses**

Les objets sont ceux produits par ``_compute`` puis mis en cache.

**Limites**

Ne porte ni les entrées ni la provenance des critères (enveloppe HTTP).

### `SimulationService`

**Hypothèses**

Le calcul reste déterministe : un hit est exact, jamais périmé
dans la vie du processus.

**Limites**

Cache local au processus : perdu à l'arrêt, non partagé entre processus.

### `SimulationService.simulate`

**Hypothèses**

Les paramètres sont supposés déjà validés par la couche HTTP.

**Limites**

Un hit ne relance aucun calcul ; un miss calcule hors verrou.

## backend/api/settings.py

### `Settings`

**Hypothèses**

Le dossier de cartes est un chemin local ; absent = liste vide côté API.

**Limites**

Ne valide pas les variables d'environnement (une valeur non numérique
lève l'erreur standard de conversion au démarrage).

## backend/api/topology.py

### `build_topology_spec`

**Hypothèses**

Les efficacités et facteurs sans source sont marqués illustrative
avec source null (règle 12) ; seul un défaut définitoire est permis.

**Limites**

Ne lit aucun preset et ne calcule aucun cycle.

## backend/api/validation.py

### `validate_params`

**Hypothèses**

La spec est construite par ``build_topology_spec`` (source unique).

**Limites**

Ne calcule aucun cycle et ne juge aucune faisabilité physique.

## backend/api/water.py

### `saturation_curve`

**Hypothèses**

Le dernier point est forcé à exactement T_max_K.

**Limites**

Aucun point au-delà du critique (exclu) ni sous le triple.

## backend/r718_cycles/_graph_c1_tespy.py

### `build_c1_return_pump_tespy_graph`

**Hypothèses**

Les 12 points d'état de ``c1_return_pump_tespy`` sont tous portés par
une arête réfrigérante (aucun rôle interne) ; chaque compresseur et
pompe reçoit une arête de travail depuis ``power_source``.

**Limites**

Les positions portent la disposition complète (convention de
``graphs.py``) : boucle fermée condenseur en haut, évaporateur en
bas, compression à droite vers le haut, détente à gauche.

## backend/r718_cycles/components/compressor.py

### `compress`

**Hypothèses**

Celles du module : adiabatique, rendements constants, pas de perte
de pression interne, énergies cinétique/potentielle négligées.

**Limites**

Rendement constant indépendant du point (pas de carte de compresseur) ;
aucun couplage géométrie/performance (voir la feuille de route, D1).

### `specific_work_J_per_kg`

**Hypothèses**

Celles du module (adiabatique, énergies négligées).

**Limites**

Ne dit rien du rendement ni de la puissance (débit × w).

## backend/r718_cycles/components/ejector_point.py

### `EjectorPoint`

**Hypothèses**

HEM, écoulement 1D permanent adiabatique, aspiration au repos (E5),
mélange à pression constante, sortie du diffuseur à l'arrêt (E12).

**Limites**

Aucun nombre de Mach (son diphasique non fiable dans CoolProp) ;
pas de choc ni de blocage de l'écoulement secondaire ; vitesses de
tuyère supérieures à 1000 m/s irréalistes en HEM.

### `_ejector_point_impl`

**Hypothèses**

HEM partout ; tuyère adaptée à P_s ; mélange à pression constante
P_s, complet et uniforme en fin de section ; diffuseur adiabatique à
vitesse de sortie nulle ; rendements constants fournis par l'appelant.

**Limites**

Condensation/flash hors équilibre non modélisés (vitesses ~1000 m/s) ;
pas de nombre de Mach en diphasique ; pas de choc explicite (absorbé
dans eta_mix/eta_diffuser) ; pas de blocage de l'écoulement secondaire.

### `ejector_point`

**Hypothèses**

Équilibre homogène (HEM) ; écoulement 1D permanent adiabatique ;
tuyère adaptée à P_s ; mélange à pression constante avec u_s = 0 (E5) ;
rendements constants fournis par l'appelant ; sortie du diffuseur à
vitesse nulle (E12). Le cache (50000 entrées) ne change aucun résultat.

**Limites**

Condensation/flash hors équilibre non modélisés (vitesses de tuyère
~1000 m/s) ; aucun nombre de Mach (son diphasique non fiable) ;
pas de choc explicite ; pas de blocage de l'écoulement secondaire
(w algébrique) ; cache local au processus (perdu à l'arrêt).

## backend/r718_cycles/components/ejector_sections.py

### `EjectorSections`

**Hypothèses**

Col sur la détente isentropique HEM, sans eta_nozzle (choix documenté
en §5 du modèle) ; aires proportionnelles au débit moteur.

**Limites**

Le col isentropique est indicatif (le col réel est en amont de la
sortie, où les pertes existent déjà partiellement) ; aucun nombre de
Mach ; les sections sont des conséquences du point calculé et ne
contraignent pas w.

### `ejector_sections`

**Hypothèses**

Col isentropique HEM sans eta_nozzle ; sortie de tuyère sur l'état
réel (eta_nozzle appliqué via le point) ; mélange sur l'état statique.

**Limites**

Voir la classe : col indicatif, pas de Mach, sections non contraignantes.

## backend/r718_cycles/components/ejector_tespy/base.py

### `EjectorBase`

**Hypothèses**

Écoulement permanent adiabatique sans travail ; fluide unique
à composition fixée par le réseau (pas de bilan de composition
variable : le projet ne traite que de l'eau R718 pure) ;
enthalpies statiques aux ports (les énergies cinétiques sont
internes au modèle d'éjecteur, pas aux connexions TESPy).

**Limites**

Le résidu du modèle héberge le modèle maison complet : si les
itérés du solveur sortent de son domaine, le résidu lève
``EjectorModelDomainError`` au lieu d'inventer une valeur.

## backend/r718_cycles/components/ejector_tespy/elbel_0d.py

### `Elbel0DEjector`

**Hypothèses**

Rendement ``eta`` unique et constant (modèle 0D, aucune
géométrie ni section du diffuseur) ; écoulement permanent
adiabatique sans travail aux ports (bilans de la base) ;
les états de sortie construits par le bilan ne sont validés
qu'après coup par la garde de seconde loi.

**Limites**

Pas d'homologue dans ``components/ejector_models.py`` (registre
des modèles maison) : enregistré dans ``TESPY_EJECTOR_COMPONENTS``
sous ``elbel_0d`` et sélectionnable par
``get_tespy_ejector_component("elbel_0d")`` ou par construction
directe. ``eta`` est toujours requis (pas de mode « eta calculé »).
La garde de seconde loi ne s'exerce qu'après convergence
(``model_at_solution``), pas pendant les itérations.

## backend/r718_cycles/components/ejector_tespy/hem_constant_pressure.py

### `HemConstantPressureEjector`

**Hypothèses**

Celles du modèle HEM (constantes dans son registre) : HEM,
écoulement 1D permanent adiabatique, aspiration au repos,
mélange à pression constante, sortie diffuseur à l'arrêt,
rendements constants fournis par l'appelant.

**Limites**

Hérite des limites du modèle HEM (pas de choc ni de blocage
sonique explicites) ; validation « non validé » inchangée.

## backend/r718_cycles/components/ejector_tespy/registry.py

### `get_tespy_ejector_component`

**Hypothèses**

Les modèles adossés au registre maison partagent leur
identifiant (``hem_constant_pressure``) ; un composant TESPy
sans homologue maison porte son propre identifiant stable
(``elbel_0d``). Un identifiant inconnu n'est jamais remplacé
silencieusement.

**Limites**

Ne couvre que les modèles enregistrés dans
``TESPY_EJECTOR_COMPONENTS`` ; les autres modèles du registre
maison restent utilisables uniquement par le solveur maison.

## backend/r718_cycles/criteria/core.py

### `CriteriaParams`

**Hypothèses**

Les valeurs invalides sont des erreurs de programmation (voir Statuts) ;
la faisabilité physique est jugée par ``evaluate_criteria`` critère
par critère, jamais par exception.
ILLUSTRATIVE : T0_K, primary_energy_per_electric,
primary_energy_per_heat, tip_speed_m_per_s, work_coefficient.

**Limites**

Ne porte ni scénario nommé ni conversion d'unités d'affichage.

### `CriteriaResult`

**Hypothèses**

Un ``None`` a toujours une raison dans ``reasons`` ; les COPs de bases
différentes ne sont jamais classés les uns contre les autres.

**Limites**

Ne porte ni le résultat source ni les paramètres d'entrée (pour la
provenance complète, voir le preset et ses champs illustratifs).

### `evaluate_criteria`

**Hypothèses**

Chaleur supposée fournie de façon isotherme à T_heat (optimiste :
le préchauffage du liquide se fait sous T_gen — voir le module) ;
paramètres ILLUSTRATIVE (choix de l'appelant, pas des valeurs de
littérature) : T0_K, les facteurs d'énergie primaire,
tip_speed_m_per_s et work_coefficient ;
travaux par étage dérivés des points d'état et des rôles
(stage_map) ; vitesse du son du backend (gaz seulement).

**Limites**

Le rendement exergétique suppose la chaleur isotherme ci-dessus ;
le COP primaire à pe_heat = 0 ne reflète que la pompe (avertissement) ;
le comptage de roues est un modèle simple en psi et u_tip imposés.

## backend/r718_cycles/criteria/stage_map.py

### `StageSpec`

**Hypothèses**

Les rôles existent dans les résultats du cycle concerné (testé).

**Limites**

Pour les cascades, les rôles sont générés par ``stage_specs_for``
selon le nombre d'étages présent dans le résultat.

### `TopologyStages`

**Hypothèses**

``steam_jet_single`` est explicitement « none » (pas de compresseur,
seulement une pompe).

**Limites**

Les cascades n'ont pas de liste fixe : leurs rôles sont générés.

### `stage_specs_for`

**Hypothèses**

Les rôles et clés suivent la convention des cycles (contrat v1.0).

**Limites**

Une topologie future sans entrée ici renvoie une raison explicite
plutôt qu'un travail inventé.

## backend/r718_cycles/cycles/_cycle_spec.py

### `CycleSpec`

**Hypothèses**

Chaque fonction de cycle suit la signature canonique et renvoie un Result avec statut ; les paramètres sans défaut sont requis (pas de valeur de littérature inventée).

**Limites**

Le registre est l'unique endroit où une topologie se déclare ; un CycleSpec incomplet serait détecté par les tests de contrat.

## backend/r718_cycles/cycles/_ejector_expansion_elbel.py

### `run_ejector_expansion_elbel`

**Hypothèses**

Composant ``Elbel0DEjector`` du registre ``TESPY_EJECTOR_COMPONENTS`` ;
liquide moteur saturé à ``T_cond`` ; vapeur aspirée saturée à ``T_evap`` ;
séparation complète ; détente isenthalpique ; compresseur à ``eta_is``
constant ; pas d'aires de sections 1D pour Elbel 0D.

**Limites**

Pas de géométrie 1D de tuyère (sections non calculées, rapportées nulles
dans les critères avec raison explicite) ; flashing hors équilibre non
modélisé.

## backend/r718_cycles/cycles/_roots.py

### `RootScanResult`

**Hypothèses**

Les racines sont dédoublonnées à 1e-7 près en ln(w).

**Limites**

Une racine située entièrement dans une zone invalide du résidu
n'est pas détectée (pas de bracket à travers un trou).

### `find_log_roots`

**Hypothèses**

Le résidu est continu sur les zones valides ; un point médian invalide
rétrécit la borne haute (heuristique documentée) ; un résidu nul exact
sur la grille compte comme une racine et supprime les brackets voisins.

**Limites**

Une racine uniquement dans une zone invalide n'est pas trouvée ;
les racines plus proches que 1e-7 en ln(w) sont fusionnées.

## backend/r718_cycles/cycles/_specs_ejector_tespy.py

### `ejector_expansion_ejector_parameters`

**Hypothèses**

Le choix par défaut ``ejector_model = 0`` correspond au modèle HEM 1D
historique (mêmes équations, composant TESPy adossé au modèle maison).

**Limites**

Aucune valeur numérique par défaut pour les rendements requis (``None``).

## backend/r718_cycles/cycles/c1_return_pump_tespy.py

### `c1_return_pump_tespy_parameters`

**Hypothèses**

Convention unifiée à tous les cycles : ``ejector_model = 0`` active
``hem_constant_pressure`` et ``ejector_model = 1`` active ``elbel_0d``
(``Elbel0DEjector``). Le défaut unifié (index 0) est identique partout.

**Limites**

Les valeurs par défaut numériques sont ``None`` (requises par l'appelant).

### `run_c1_return_pump_tespy_cycle`

**Hypothèses**

Celles du réseau TESPy V2 ; valeurs initiales TESPy simples ; le
test de seuils C1 non vérifié n'est pas utilisé comme critère.

**Limites**

Une non-convergence TESPy près des limites de domaine est rapportée
honnêtement en ``not_converged`` sans nombre inventé.

## backend/r718_cycles/cycles/common.py

### `model_inactive_warnings`

**Hypothèses**

Les registres de modèles exposent leurs sélecteurs et dépendances via ``depends_on`` et ``active_values``.

**Limites**

Ne vérifie que les paramètres portés par les registres de modèles de compresseur et d'éjecteur.

### `inactive_param_warnings`

**Hypothèses**

En l'absence du sélecteur dans ``params``, sa valeur par défaut déclarée dans ``specs`` est utilisée.

**Limites**

Ne modifie pas ``params`` et ne rejette aucun type : seuls les avertissements sont produits.

### `check_param_types`

**Hypothèses**

Les booléens sont refusés bien qu'entiers en Python ; les types des autres paramètres sont supposés ensuite vérifiés par les appelants.

**Limites**

Ne juge ni bornes ni faisabilité : seuls les types sont contrôlés ici.

### `eta_problem`

**Hypothèses**

Appartenance ouverte en 0 : un rendement nul n'a pas de sens physique.

**Limites**

Ne vérifie pas les autres paramètres du cycle.

### `conditions_problem`

**Hypothèses**

La vérification du point triple est séparée (``triple_point_problem``).

**Limites**

Ne juge pas la faisabilité thermodynamique fine (pincements, titres).

### `triple_point_problem`

**Hypothèses**

Borne lue dans la constante du module (273.16 K, valeur du backend).

**Limites**

Ne couvre que l'évaporateur ; les températures intermédiaires plus hautes héritent de la même garde par construction des cycles.

### `parameters_used_dict`

**Hypothèses**

Les opérations booléennes sont omises ; None est conservé tel quel.

**Limites**

Ne complète aucun défaut du registre : seuls les paramètres fournis et effectivement présents sont étalés.

### `failure_result`

**Hypothèses**

Les listes par étage restent vides (défauts du Result).

**Limites**

Ne tente aucune valeur de repli ni aucun calcul partiel.

### `to_state_point`

**Hypothèses**

Le titre x reste None hors saturation (sentinelle du backend traduite en amont).

**Limites**

Ne calcule ni ne valide aucune propriété : le backend a déjà répondu.

### `parse_n_stages`

**Hypothèses**

Les types ont été vérifiés par ``check_param_types`` en amont.

**Limites**

N'impose aucune borne haute : le nombre d'étages est borné par la couche API (garde de ressource), pas ici.

### `intermediate_pressures`

**Hypothèses**

Types supposés vérifiés en amont ; une clé P_int_* inattendue est infeasible plutôt qu'ignorée.

**Limites**

N = 1 donne [p_evap, p_cond] sans pression intermédiaire.

## backend/r718_cycles/cycles/ejector_boost.py

### `run_ejector_boost`

**Hypothèses**

Celles du module ; l'état 5 est traité comme l'aspiration à l'arrêt
du compresseur (modèle eta_is existant).

**Limites**

Le COP affiché exclut la chaleur (voir les avertissements) ; HEM et
absence de blocage hérités du composant ; entrée compresseur humide
exclue du domaine modélisé.

## backend/r718_cycles/cycles/ejector_boost_tespy.py

### `run_ejector_boost_tespy_cycle`

**Hypothèses**

Celles du cycle maison (sorties saturées aux échangeurs,
aucune perte de pression hors éjecteur et compresseur, pompe
incompressible à rendement constant côté TESPy) ; conversion
des états convergés par ``DEFAULT_BACKEND.state("P", p, "H", h)``
avec titres saturés restaurés sur les rôles saturés
(générateur si moteur saturé, évaporateur, condenseur) ; le
solveur maison demeure l'implémentation de référence de
parité et n'intervient jamais dans ce chemin.

**Limites**

Rendements constants sans carte ; l'échelle linéaire cesse
d'être exacte dès qu'un composant dimensionné entre dans le
réseau ; le backend de propriétés personnalisé du cycle
maison n'est pas applicable (TESPy impose son fluide eau).
Le réseau ne dénombre pas les racines de la fermeture et ne
sélectionne pas par COP électrique maximal comme le
balayage maison : il converge vers une racine de la même
fermeture (E18) ; sur le domaine de parité mesuré par les
tests, la recherche maison ne trouve qu'une racine, sèche.
Gardes post-résolution (spike) : aspiration ou moteur non
vapeur, entrée compresseur humide, ou modèle désavouant la
solution convergée, rejettent la solution sans nombre ;
aucun repli sur le solveur maison.

## backend/r718_cycles/cycles/ejector_expansion.py

### `run_ejector_expansion`

**Hypothèses**

Celles du module : séparation complète, HEM sur un liquide saturé qui
se détend (flashing), mélange à pression constante.

**Limites**

Voir le module et docs/ejector_model.md §9 : HEM de flashing,
col indicatif pour un liquide, pas de blocage du débit aspiré.

## backend/r718_cycles/cycles/ejector_expansion_tespy.py

### `run_ejector_expansion_tespy_cycle`

**Hypothèses**

Sorties évaporateur/condenseur saturées, séparation complète
au séparateur, aucune perte de pression (``pr`` = 1 sur les
pompe primaire en quasi-no-op numérique
(``pump_pr = 1 + 1e-6``, ``pump_eta_s = 0,7`` sans effet à
cette limite) alors que le cycle maison n'a pas de pompe —
l'écart induit est mesuré en parité (COP/w à ~1e-9 près) ; états
internes 4/5 issus du point éjecteur réévalué à la solution
(HEM) ou reconstruits aux références isentropique/mélangée
(Elbel) ; titres saturés restaurés sur les rôles saturés, la
paire (P,H) étant ambiguë au bord du dôme.

**Limites**

Un seul point de fonctionnement par résolution, sans carte ni
géométrie dimensionnée dans le réseau (les sections HEM sont
dimensionnées après résolution, comme chez la maison ; l'aire
de col reste sensible à l'état moteur à la saturation : écart
résiduel mesuré ~4e-4 relatif aux points fixtures, toutes les
autres aires à ~1e-8) ; pas
de balayage en w : lorsque la fermeture admet plusieurs
racines, le réseau retourne celle que son solveur atteint
depuis ses valeurs initiales génériques, sans sélection au
COP maximal ; les diagnostics de balayage maison (``n_roots``,
``w_solver_iterations``) n'ont pas d'équivalent réseau et sont
absents ; le backend de propriétés personnalisé des branches
maison n'est pas applicable (TESPy impose son fluide eau).

## backend/r718_cycles/cycles/n_stage_flash.py

### `run_n_stage_flash`

**Hypothèses**

Celles du module : même eta_is partout, séparation complète,
détentes isenthalpiques, sorties saturées.

**Limites**

Pour N = 1, aucun ballon : le cycle se réduit au cycle simple.
Les pressions intermédiaires ne sont pas optimisées ici (2c ne
concerne que le cas à deux étages).

## backend/r718_cycles/cycles/n_stage_flash_tespy.py

### `run_n_stage_flash_tespy_cycle`

**Hypothèses**

Celles du cycle maison (bouteilles = mélange direct
adiabatique puis séparation complète, sorties saturées,
aucune perte de pression, détentes isenthalpiques) ;
conversion des états convergés par
``DEFAULT_BACKEND.state("P", p, "H", h)`` avec titres saturés
restaurés sur les rôles saturés (évaporateur, condenseur,
sorties de bouteille) ; le solveur maison demeure
l'implémentation de référence de parité.

**Limites**

Rendement constant sans carte ; l'échelle linéaire cesse
d'être exacte dès qu'un composant dimensionné entre dans le
réseau ; le backend de propriétés personnalisé du cycle
maison n'est pas applicable (TESPy impose son fluide eau).
Gardes post-résolution (module commun
``cycles_tespy/intercooler_common.py``) : toute aspiration de
compresseur non vapeur ou sortie de bouteille hors de sa
phase attendue rejette la solution en ``not_converged`` sans
nombre ; aucun repli sur le solveur maison.

## backend/r718_cycles/cycles/n_stage_intercooler.py

### `run_n_stage_intercooler`

**Hypothèses**

Celles du module ; à N = 1, T_int_out_K est ignoré (aucun échangeur,
aucun avertissement de puits, duty total None).

**Limites**

Même température de sortie pour tous les échangeurs ; puits externe
non modélisé ; pressions intermédiaires non optimisées.

## backend/r718_cycles/cycles/n_stage_intercooler_tespy.py

### `run_n_stage_intercooler_tespy_cycle`

**Hypothèses**

Celles du cycle maison (sorties saturées aux échangeurs,
aucune perte de pression, température de sortie commune
imposée) ; les contrôles de bornes dépendant d'états
(températures de refoulement par étage pour les limites de
saturation et de refroidissement nul) sont répliqués à
l'identique de la maison avant la résolution réseau ;
conversion des états convergés par
``DEFAULT_BACKEND.state("P", p, "H", h)`` avec titres saturés
restaurés sur les rôles saturés (évaporateur, condenseur, et
toute sortie d'échangeur dans la bande de saturation de la
maison, hors refroidissement nul) ; le solveur maison demeure
l'implémentation de référence de parité.

**Limites**

Rendement constant sans carte ; l'échelle linéaire cesse
d'être exacte dès qu'un composant dimensionné entre dans le
réseau ; le backend de propriétés personnalisé du cycle
maison n'est pas applicable (TESPy impose son fluide eau).
Bande de saturation : dans la tolérance maison autour de
chaque ``Tsat(P_k)``, la sortie d'échangeur correspondante est
imposée au réseau en vapeur saturée (x=1) plutôt qu'en
température — traitement commun du module
``cycles_tespy/intercooler_common.py`` (la spécification en
température y fait échouer le solveur TESPy, mesuré, et juste
sous Tsat décrirait un liquide aspiré là où la maison construit
une vapeur saturée) ; la garde d'aspiration du même module
rejette en outre toute solution convergée à aspiration non
vapeur, sans nombre ; aucun repli sur le solveur maison.

## backend/r718_cycles/cycles/open_base.py

### `run_open_base`

**Hypothèses**

Sorties vapeur et liquide saturées dans les deux enceintes ; aucune
perte de charge interne ; retour condensat vers l'évaporateur par
détendeur isenthalpique ; travail des pompes dissipé en enthalpie.

**Limites**

Modèle stationnaire sans pertes thermiques d'enceinte ni gaz
incondensables ; non validé contre des mesures expérimentales.

## backend/r718_cycles/cycles/open_ejector_evap.py

### `run_open_ejector_evap`

**Hypothèses**

Sorties saturées dans ``sep1``, ``sep2`` et le condenseur ; séparation
complète ; éjecteur HEM (avertissement flashing) ; tout le débit de
boucle froide alimente la tuyère motrice ; pertes de charge internes nulles.

**Limites**

Modèle stationnaire HEM sans hors-équilibre de détente flash ni vanne
de by-pass partiel ; non validé contre des mesures expérimentales.

## backend/r718_cycles/cycles/open_ejector_evap_cond.py

### `run_open_ejector_evap_cond`

**Hypothèses**

Sorties saturées dans ``sep1``, ``sep2`` et le condenseur ; éjecteurs HEM ;
pertes de charge internes nulles.

**Limites**

Modèle stationnaire HEM non validé expérimentalement.

## backend/r718_cycles/cycles/open_ejector_evap_two_stage.py

### `run_open_ejector_evap_two_stage`

**Hypothèses**

Sorties saturées dans ``sep1``, ``sep2`` et le condenseur ; éjecteur HEM
(avertissement flashing) ; échangeur intermédiaire isobare à P_int ;
pertes de charge internes nulles.

**Limites**

Modèle stationnaire HEM sans hors-équilibre flash ni vanne de by-pass ;
non validé contre des mesures expérimentales.

## backend/r718_cycles/cycles/open_ejector_expansion.py

### `run_open_ejector_expansion`

**Hypothèses**

Sorties saturées ; éjecteur HEM (avertissement flashing) ; pertes de charge nulles.

**Limites**

Modèle stationnaire HEM non validé expérimentalement.

## backend/r718_cycles/cycles/simple_stage.py

### `run_simple_stage`

**Hypothèses**

Celles du module : sorties saturées, détendeur isenthalpique,
aucune perte de pression.

**Limites**

Un seul étage (refoulement très chaud aux forts rapports de
pression) ; rendement constant sans carte de compresseur ; pas de
surchauffe ni de sous-refroidissement imposés.

## backend/r718_cycles/cycles/simple_stage_tespy.py

### `run_simple_stage_tespy_cycle`

**Hypothèses**

Sorties évaporateur/condenseur saturées (titres restaurés sur les
rôles évap_outlet/cond_outlet, la paire (P,H) étant ambiguë au
bord de saturation), aucune perte de pression
(``pr`` = 1 sur les échangeurs) ; conversion des états convergés
par ``DEFAULT_BACKEND.state("P", p, "H", h)`` afin de restaurer la
sémantique du contrat pour le titre (``None`` hors saturation, par
exemple au refoulement surchauffé) et pour la densité ; le
solveur maison demeure l'implémentation de référence de parité.

**Limites**

Un seul étage, rendement constant sans carte ; l'échelle linéaire
cesse d'être exacte dès qu'un composant dimensionné entre dans le
réseau ; le backend de propriétés personnalisé du cycle maison
n'est pas applicable (TESPy impose son fluide eau).

## backend/r718_cycles/cycles/steam_jet.py

### `run_steam_jet`

**Hypothèses**

Celles du module (HEM, mélange à pression constante, aspiration au
repos) ; géométrie issue du point calculé, jamais en entrée.

**Limites**

Voir le module : HEM à ~1000 m/s, pas de blocage sonique du débit aspiré
aspiré, rendement constants, point de conception unique.

## backend/r718_cycles/cycles/steam_jet_tespy.py

### `run_steam_jet_tespy_cycle`

**Hypothèses**

Celles du cycle maison (sorties saturées aux échangeurs,
aucune perte de pression hors éjecteur, pompe incompressible
à rendement constant côté TESPy) ; conversion des états
convergés par ``DEFAULT_BACKEND.state("P", p, "H", h)`` avec
titres saturés restaurés sur les rôles saturés (générateur si
moteur saturé, évaporateur, condenseur) ; le solveur maison
demeure l'implémentation de référence de parité et n'intervient
jamais dans ce chemin.

**Limites**

Rendements constants sans carte ; l'échelle linéaire cesse
d'être exacte dès qu'un composant dimensionné entre dans le
réseau ; le backend de propriétés personnalisé du cycle
maison n'est pas applicable (TESPy impose son fluide eau).
Gardes post-résolution (spike) : aspiration ou moteur non
vapeur, ou modèle désavouant la solution convergée, rejettent
la solution en ``not_converged`` sans nombre ; aucun repli sur
le solveur maison.

## backend/r718_cycles/cycles/two_stage_flash.py

### `run_two_stage_flash`

**Hypothèses**

Celles du module : même eta_is aux deux étages, séparation complète
au ballon, détentes isenthalpiques, sorties saturées.

**Limites**

Gain de l'expansion éjectée ici remplacée par un ballon : voir les
limites du module ; la pression intermédiaire est imposée, pas optimisée.

## backend/r718_cycles/cycles/two_stage_flash_tespy.py

### `run_two_stage_flash_tespy_cycle`

**Hypothèses**

Celles du cycle maison (bouteille = mélange direct adiabatique
puis séparation complète, sorties saturées, aucune perte de
pression, détentes isenthalpiques) ; conversion des états
convergés par ``DEFAULT_BACKEND.state("P", p, "H", h)`` avec
titres saturés restaurés sur les rôles saturés (évaporateur,
condenseur, sorties de bouteille) ; le solveur maison demeure
l'implémentation de référence de parité.

**Limites**

Rendement constant sans carte ; l'échelle linéaire cesse
d'être exacte dès qu'un composant dimensionné entre dans le
réseau ; le backend de propriétés personnalisé du cycle
maison n'est pas applicable (TESPy impose son fluide eau).
Gardes post-résolution (module commun
``cycles_tespy/intercooler_common.py``) : toute aspiration de
compresseur non vapeur ou sortie de bouteille hors de sa
phase attendue rejette la solution en ``not_converged`` sans
nombre ; aucun repli sur le solveur maison.

## backend/r718_cycles/cycles/two_stage_intercooler.py

### `run_two_stage_intercooler`

**Hypothèses**

Celles du module ; à T_int_out_K = Tsat(P_int) l'aspiration du
compresseur 2 est une vapeur saturée (évaluée par (P, x=1)).

**Limites**

Le puits externe n'est pas modélisé (ni débit ni température variable) ;
l'échangeur est réduit à sa température de sortie imposée.

## backend/r718_cycles/cycles/two_stage_intercooler_tespy.py

### `run_two_stage_intercooler_tespy_cycle`

**Hypothèses**

Celles du cycle maison (sorties saturées aux échangeurs,
aucune perte de pression, échangeur à température de sortie
imposée) ; les contrôles de bornes dépendant d'un état
(température de refoulement du 1er étage pour la limite de
refroidissement nul) sont répliqués à l'identique de la
maison avant la résolution réseau ; conversion des états
convergés par ``DEFAULT_BACKEND.state("P", p, "H", h)`` avec
titres saturés restaurés sur les rôles saturés (évaporateur,
condenseur, et sortie d'échangeur dans la bande de saturation
de la maison) ; le solveur maison demeure l'implémentation de
référence de parité.

**Limites**

Rendement constant sans carte ; l'échelle linéaire cesse
d'être exacte dès qu'un composant dimensionné entre dans le
réseau ; le backend de propriétés personnalisé du cycle
maison n'est pas applicable (TESPy impose son fluide eau).
Bande de saturation : dans la tolérance maison autour de
``Tsat(P_int_Pa)``, la sortie d'échangeur est imposée au
réseau en vapeur saturée (x=1) plutôt qu'en température —
la spécification en température y fait échouer le solveur
TESPy (mesuré, « bad input for other », TESPy 0.12.4) et,
juste sous Tsat, décrirait un liquide aspiré là où la
maison construit une vapeur saturée ; aucun repli sur le
solveur maison dans les deux formulations.

## backend/r718_cycles/cycles_tespy/c1_precompression.py

### `build_c1_valve_network`

**Hypothèses**

Celles du module : sorties saturées aux échangeurs, ``pr`` = 1
sur les échangeurs, débit de référence de 1 kg/s en ``ev_in``,
pompe primaire à ``pr`` et ``eta_s`` imposés.

**Limites**

Construction seule : la convergence, la garde de seconde loi et
la mise à l'échelle appartiennent aux fonctions de niveau cycle
(``run_c1_valve_tespy`` et l'enveloppe ``ejector_expansion``).

### `run_c1_valve_tespy`

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; pr=1 sur les
échangeurs ; fluide eau pur (R718) ; énergies cinétique et
potentielle négligées (composants TESPy standards) ; primaire
pompé depuis le condenseur avec pump_pr>1 (montée imposée par
le paramètre, pas par une courbe de pompe) ; aucune perte entre
éjecteur et séparateur ; réseau en unités SI ; résolution au
débit de référence de 1 kg/s puis échelle linéaire (le réseau
n'a aucun composant dimensionné — même protocole que
``simple_stage_ref``).

**Limites**

Construction interne du solveur TESPy : le cycle enregistré
``ejector_expansion`` passe par l'enveloppe
``cycles/ejector_expansion_tespy.py`` adossée au constructeur
public ``build_c1_valve_network``. Variante V1 uniquement —
ni la variante repompage (V2) ni la
spécification directe de p_d ne sont couvertes ici. En V1, p_d
est un résultat du réseau : le test de seuils « à rapport de
pression 1,3 » ne s'applique qu'à V2 (arbitrage C1/D2). Pas de
valeurs initiales dédiées (à venir) ; les points d'état ne sont
pas exposés dans le résultat.

## backend/r718_cycles/cycles_tespy/c1_return_pump.py

### `build_c1_return_pump_network`

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; pr=1 sur les
échangeurs ; fluide eau pur (R718) ; énergies cinétique et
potentielle négligées (composants TESPy standards) ; résolution
au débit secondaire de référence 1 kg/s puis échelle linéaire
(réseau intensif, aucun composant dimensionné).

**Limites**

Variante V2 uniquement (V1 reste dans ``c1_precompression.py``
comme référence de parité) ; valeurs initiales TESPy simples
sans amorçage dédié ; en V2 ``p_d`` doit rester strictement
compris entre ``p_evap`` et ``p_cond`` pour que le compresseur
et la pompe de retour travaillent dans le sens physique.

### `run_c1_return_pump_tespy`

**Hypothèses**

Mêmes hypothèses physiques que ``build_c1_return_pump_network`` ;
valeurs initiales TESPy simples (sans stratégie d'amorçage
dédiée) ; aucune comparaison du COP à des seuils externes.

**Limites**

Spike non enregistré dans TOPOLOGIES ni exposé par l'API. Les
valeurs initiales simples peuvent échouer à converger près des
limites de domaine ou à fort rapport ``p_d / p_evap`` (mesuré
et retourné honnêtement en ``not_converged``, valeurs initiales
dédiées à traiter ultérieurement).

## backend/r718_cycles/cycles_tespy/c1_states.py

### `build_c1_v2_state_points`

**Hypothèses**

Les connexions du réseau TESPy convergé portent des valeurs SI
finies et cohérentes avec le modèle eau pure R718.

**Limites**

Ne vérifie ni la convergence du réseau ni la seconde loi ; suppose
ces contrôles effectués en amont par ``_extract_and_scale``.

## backend/r718_cycles/cycles_tespy/ejector_boost_ref.py

### `run_ejector_boost_tespy`

**Hypothèses**

Vapeur motrice saturée à ``T_gen`` (ou surchauffée à pression
de saturation du générateur), vapeur aspirée saturée à
``T_evap``, condensat saturé liquide à ``T_cond``, aucune
perte de pression hors éjecteur et compresseur (``pr = 1`` sur
les échangeurs, dont la pression de sortie moteur est celle du
générateur) ; réseau TESPy en unités SI ; résolutions au débit
de référence sur l'aspiration puis échelle linéaire (le réseau
partage le pas de différences finies commun du paquet, imposé
sur toutes les connexions avant la première résolution) ; la
phase du port moteur de l'éjecteur suit l'état moteur réel
imposé (composant de base), ce qui couvre les deux branches
saturée et surchauffée.

**Limites**

Construction interne du solveur TESPy : le résultat est
converti en ``Result`` uniforme par l'enveloppe
``cycles/ejector_boost_tespy.py`` enregistrée dans TOPOLOGIES.
Rendements constants sans carte ; validité de l'échelle
linéaire limitée à l'absence de composant dimensionné dans le
réseau (les sections éjecteur sont dimensionnées après
résolution, côté enveloppe). Ce module ne décide jamais seul
de l'infaisabilité physique : un échec de résolution y vaut
``not_converged`` ; la preuve explicite d'infaisabilité
(absence de racine aux bornes de recherche, entrée compresseur
humide sur toute racine possible) relève de l'enveloppe, qui
seule connaît la politique de statuts du contrat.

## backend/r718_cycles/cycles_tespy/fd_steps.py

### `set_mass_flow_fd_step`

**Hypothèses**

Toutes les connexions du réseau exposent un conteneur ``m`` de
type paramètre de connexion TESPy (cas de tout réseau ajouté
avec ``add_conns``).

**Limites**

Ne s'applique pas aux pas de pression ni d'enthalpie ; ne
change pas les valeurs initiales ni les tolérances du solveur.

## backend/r718_cycles/cycles_tespy/intercooler_common.py

### `intercooler_outlet_saturated`

**Hypothèses**

Même tolérance que la maison, fournie par l'appelant ; aucun
état n'est construit ici.

**Limites**

Voir le module : la bande existe parce que la spécification
TESPy en température y échoue ou y décrirait un liquide
aspiré (mesuré).

### `set_intercooler_outlet_spec`

**Hypothèses**

L'échangeur amont porte ``pr=1``, de sorte que la branche
saturée hérite bien de ``p_int_Pa`` ; la pression de la
connexion n'est pas réimposée ici.

**Limites**

Voir le module : hors bande, une consigne sous ``Tsat`` décrirait
un liquide aspiré côté réseau comme côté maison rejette
(infeasible) ; dans la bande, seule la branche ``x=1`` décrit
l'état maison.

### `liquid_compressor_inlet`

**Hypothèses**

Le titre TESPy d'une aspiration surchauffée vaut 1 (et non
``> 1``) : le critère vapeur est donc ``x`` au voisinage de 1
par le bas, jamais au-dessus.

**Limites**

La garde ne distingue pas les branches fautives à aspiration
restée vapeur (autres erreurs de convergence) ; elle ne couvre
que l'aspiration de liquide, seul mode fautif mesuré sur ces
réseaux. Elle ne remplace ni la bande de saturation (qui
évite la branche fautive en specifiant la vapeur saturée) ni
les bornes de faisabilité des enveloppes.

### `unexpected_flash_outlet`

**Hypothèses**

Les rôles fournis par l'appelant décrivent bien les sorties
de la bouteille modélisée ; le point d'entrée de la bouteille
(mélange quelconque) n'est jamais testé ici.

**Limites**

La garde ne couvre que la phase des sorties listées, pas les
autres modes de convergence fautive (débits nuls sur une
branche : ils restent visibles dans les débits rapportés et
traités par les contrôles d'enveloppe).

## backend/r718_cycles/cycles_tespy/n_stage_flash_ref.py

### `run_n_stage_flash_tespy`

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; pressions
intermédiaires imposées (aucune perte dans les bouteilles,
égalités de pression des composants de nœud) ; bouteilles =
mélange adiabatique suivi d'une séparation d'équilibre
complète (même hypothèse que le cycle maison) ; réseau TESPy
en unités SI ; énergies cinétique/potentielle négligées ;
résolution au débit de référence de 1 kg/s sur la boucle
basse puis échelle linéaire (le réseau partage le pas de
différences finies commun du paquet, imposé sur toutes les
connexions avant la première résolution).

**Limites**

Construction interne du solveur TESPy : le résultat est
converti en ``Result`` uniforme par l'enveloppe
``cycles/n_stage_flash_tespy.py`` enregistrée dans
TOPOLOGIES. Rendement constant sans carte ; validité de
l'échelle linéaire limitée à l'absence de composant
dimensionné dans le réseau (même remarque que les autres
constructions du paquet). Aucune borne haute sur N ici (la
maison n'en impose pas ; la couche API borne les ressources).
Les bornes fines de faisabilité (pressions strictement entre
les saturations, bilans de bouteilles, débits positifs)
relèvent de l'enveloppe, qui applique la même politique que
la maison.

## backend/r718_cycles/cycles_tespy/n_stage_intercooler_ref.py

### `run_n_stage_intercooler_tespy`

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; pressions
intermédiaires imposées (aucune perte dans les échangeurs,
pr=1) ; sortie de chaque échangeur imposée à la température
commune T_int_out_K, chaleur rejetée hors boucle ; réseau
TESPy en unités SI ; énergies cinétique/potentielle
négligées ; résolution au débit de référence de 1 kg/s puis
échelle linéaire (le réseau partage le pas de différences
finies commun du paquet).

**Limites**

Construction interne du solveur TESPy : le résultat est
converti en ``Result`` uniforme par l'enveloppe
``cycles/n_stage_intercooler_tespy.py`` enregistrée dans
TOPOLOGIES. Rendement constant sans carte ; validité de
l'échelle linéaire limitée à l'absence de composant
dimensionné dans le réseau (même remarque que les autres
constructions du paquet). Aucune borne haute sur N ici (la
maison n'en impose pas ; la couche API borne les ressources).
Les bornes fines de faisabilité (pressions strictement entre
les saturations, T_int_out entre chaque Tsat(P_k) et chaque
température de refoulement) relèvent de l'enveloppe, qui
applique la même politique que la maison.

## backend/r718_cycles/cycles_tespy/simple_stage_ref.py

### `run_simple_stage_tespy`

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; rapports de
pression des échangeurs pr=1 (aucune perte de pression) ;
réseau TESPy en unités SI ; énergies cinétique/potentielle
négligées (composants TESPy standards) ; résolution au débit
de référence de 1 kg/s puis mise à l'échelle linéaire des
débits et puissances vers Q_evap_W (le réseau partage le pas
de différences finies commun du paquet).

**Limites**

Construction interne du solveur TESPy : le résultat est converti
en ``Result`` uniforme par l'enveloppe
``cycles/simple_stage_tespy.py`` enregistrée dans TOPOLOGIES.
Un seul étage, rendement constant, sans carte.
Validité de l'échelle linéaire : elle repose sur l'absence de
composant dépendant de la taille dans le réseau — aucune
géométrie n'est dimensionnée (ni diamètre de perte de charge,
ni surface d'échange imposée) et les équations TESPy sont
intensives, donc COP et points d'état sont indépendants du
débit absolu. Dès qu'un composant dimensionné serait ajouté,
la mise à l'échelle linéaire des débits et puissances cesserait
d'être exacte et devrait être revue.

## backend/r718_cycles/cycles_tespy/steam_jet_ref.py

### `run_steam_jet_tespy`

**Hypothèses**

Vapeur motrice saturée à ``T_gen`` (ou surchauffée à pression
de saturation du générateur), vapeur aspirée saturée à
``T_evap``, condensat saturé liquide à ``T_cond``, aucune
perte de pression hors éjecteur (``pr = 1`` sur les
échangeurs, dont la pression de sortie moteur est celle du
générateur) ; réseau TESPy en unités SI ; résolutions au
débit de référence sur l'aspiration puis échelle linéaire (le
réseau partage le pas de différences finies commun du paquet,
imposé sur toutes les connexions avant la première
résolution) ; la phase du port moteur de l'éjecteur suit
l'état moteur réel imposé (composant de base), ce qui couvre
les deux branches saturée et surchauffée.

**Limites**

Construction interne du solveur TESPy : le résultat est
converti en ``Result`` uniforme par l'enveloppe
``cycles/steam_jet_tespy.py`` enregistrée dans TOPOLOGIES.
Rendements constants sans carte ; validité de l'échelle
linéaire limitée à l'absence de composant dimensionné dans le
réseau (les sections éjecteur sont dimensionnées après
résolution, côté enveloppe). Ce module ne décide jamais seul
de l'infaisabilité physique : un échec de résolution y vaut
``not_converged`` ; la preuve explicite d'infaisabilité par
évaluations directes du modèle d'éjecteur relève de
l'enveloppe, qui seule connaît la politique de statuts du
contrat.

## backend/r718_cycles/cycles_tespy/two_stage_flash_ref.py

### `run_two_stage_flash_tespy`

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; pression
intermédiaire imposée à P_int (aucune perte dans la bouteille,
égalités de pression des composants de nœud) ; bouteille =
mélange adiabatique suivi d'une séparation d'équilibre
complète (même hypothèse que le cycle maison) ; réseau TESPy
en unités SI ; énergies cinétique/potentielle négligées ;
résolution au débit de référence de 1 kg/s sur la boucle
basse puis échelle linéaire (le réseau partage le pas de
différences finies commun du paquet, imposé sur toutes les
connexions avant la première résolution).

**Limites**

Construction interne du solveur TESPy : le résultat est
converti en ``Result`` uniforme par l'enveloppe
``cycles/two_stage_flash_tespy.py`` enregistrée dans
TOPOLOGIES. Rendement constant sans carte ; validité de
l'échelle linéaire limitée à l'absence de composant
dimensionné dans le réseau (même remarque que
``simple_stage_ref``). Les bornes fines de faisabilité
(P_int entre les saturations, bilans de bouteille) relèvent
de l'enveloppe, qui applique la même politique que la maison.

## backend/r718_cycles/cycles_tespy/two_stage_intercooler_ref.py

### `run_two_stage_intercooler_tespy`

**Hypothèses**

Sortie évaporateur en vapeur saturée (T_evap, x=1) ; sortie
condenseur en liquide saturé (T_cond, x=0) ; pression
intermédiaire imposée à P_int (aucune perte dans
l'échangeur, pr=1) ; sortie d'échangeur imposée à
T_int_out_K, chaleur rejetée hors boucle ; réseau TESPy en
unités SI ; énergies cinétique/potentielle négligées ;
résolution au débit de référence de 1 kg/s puis échelle
linéaire (le réseau partage le pas de différences finies
commun du paquet).

**Limites**

Construction interne du solveur TESPy : le résultat est
converti en ``Result`` uniforme par l'enveloppe
``cycles/two_stage_intercooler_tespy.py`` enregistrée dans
TOPOLOGIES. Rendement constant sans carte ; validité de
l'échelle linéaire limitée à l'absence de composant
dimensionné dans le réseau (même remarque que
``simple_stage_ref``). Les bornes fines de faisabilité
(P_int entre les saturations, T_int_out entre Tsat(P_int)
et la température de refoulement du 1er étage) relèvent de
l'enveloppe, qui applique la même politique que la maison.

## backend/r718_cycles/graphs.py

### `GraphNode`

**Hypothèses**

``position`` est la disposition autoritaire servie au frontend,
qui la rend telle quelle (convention de la docstring du module).

**Limites**

Les noms de paramètres éditables doivent exister dans la spec de la topologie.

### `GraphEdge`

**Hypothèses**

Seules les arêtes réfrigérantes portent un débit massique.

**Limites**

Un rôle inconnu des points d'état serait détecté par les tests de contrat.

### `Graph`

**Hypothèses**

``params_echo`` est recopié, jamais interprété au-delà de n_stages.

**Limites**

Les invariants sont testés par topologie dans les tests de contrat.

### `graph_for`

**Hypothèses**

Aucune physique n'est recalculée : seules la structure et les références
(state_role, flow_key, mass_flow_key) sont construites.

**Limites**

Sans résultat associé, les débits massiques des arêtes restent à résoudre
(null côté API) ; les positions portent la disposition complète
(voir la convention de la docstring du module).

## backend/r718_cycles/modeler/analysis.py

### `analyze_model`

**Hypothèses**

Le modèle respecte le schéma hors les défauts que la validation
rapporte ; TESPy 0.12.4 fournit l'analyse structurelle.

**Limites**

L'analyse est structurelle : des équations structurellement
indépendantes peuvent rester numériquement dégénérées, et un
modèle bien posé peut ne pas converger. Les valeurs initiales
(``initial_guesses``) ne sont jamais comptées comme contraintes.
Le budget de vérification des candidates borne le coût sur les
grands modèles.

## backend/r718_cycles/modeler/catalog.py

### `discover_component_classes`

**Hypothèses**

TESPy 0.12.4 épinglé expose ses composants dans
``tespy.components`` ; les éjecteurs maison héritent de
``EjectorBase`` et vivent dans le paquet ``ejector_tespy``.

**Limites**

Un composant tiers non importé dans ces deux périmètres
n'est pas découvert ; l'enregistrement explicite reste un
point d'extension du modélisateur (voir le rapport du spike).

### `generate_catalog`

**Hypothèses**

TESPy 0.12.4 épinglé ; unités SI de référence de
``tespy.tools.units.SI_UNITS``.

**Limites**

Bornes souvent celles, larges, du conteneur quand le
composant n'en déclare pas ; ports des nœuds à nombre
variable lus aux valeurs par défaut de construction.

## backend/r718_cycles/modeler/diagrams.py

### `diagram_data`

**Hypothèses**

Fluide pur CoolProp ; températures strictement entre les points
triple et critique par défaut (sous-critique).

**Limites**

Les points hors domaine du backend — et les états valides mais
très hors échelle du graphe (surchauffe extrême à basse pression)
— sont omis (segments brisés, jamais extrapolés) ; aucun point
d'état de cycle n'est calculé
ici — la fenêtre des lignes peut donc manquer une partie du
domaine transcritique, non couvert.

## backend/r718_cycles/modeler/json_model.py

### `build_network`

**Hypothèses**

Identifiants uniques ; types de composants présents dans le
registre introspectif ; ports tels que déclarés au catalogue.

**Limites**

Aucune validation de complétude des spécifications ici : la
sous/sur-spécification est le fait du solveur et de ses
diagnostics (voir ``specification_diagnostics``).

### `solve_json_model`

**Hypothèses**

``catalog`` a la forme de ``generate_catalog`` ; le modèle
JSON respecte le schéma du module hors les défauts que la
validation rapporte.

**Limites**

Le dépassement de borne abandonne le résultat du fil de
résolution sans le tuer (il se termine seul, ignoré) ; les
équations utilisateur restent rejetées faute d'analyseur.

## backend/r718_cycles/modeler/validation.py

### `validate_model`

**Hypothèses**

Le catalogue vient de ``generate_catalog`` (schéma complet) ;
un catalogue partiel dégrade les contrôles *_de* port en
listes vides plutôt qu'en exception.

**Limites**

La complétude des spécifications (modèle sous/sur-spécifié)
n'est pas jugée ici : c'est le diagnostic du solveur.

## backend/r718_cycles/optimization/intermediate_pressure.py

### `IntermediatePressureOptimum`

**Hypothèses**

``at_feasibility_boundary`` n'est vrai que si le candidat retenu est le
point de frontière Tsat(P_int) = T_int_out_K du cycle intercooler.

**Limites**

Ne porte ni la courbe complète ni les autres paramètres (dans ``result``).

### `optimize_P_int`

**Hypothèses**

Recherche déterministe (aucun aléatoire) ; les autres paramètres sont
figés pendant l'optimisation ; le COP à la moyenne géométrique
vient du point 13 de la grille (None s'il est infaisable).
Garantie : l'optimum retenu ne peut pas être inférieur au meilleur
point de grille ni à la moyenne géométrique quand elle est faisable
(les candidats sont comparés avant la sélection).

**Limites**

Affinage seulement autour du meilleur point de grille : un objectif
multimodal pourrait donc faire manquer un optimum situé ailleurs.
Seuls les deux cycles à deux étages sont optimisés ; objectif = COP
électrique (pas l'exergie) ; tous les autres paramètres sont figés.

## backend/r718_cycles/props.py

### `PropertyDomainError`

**Hypothèses**

Aucune sur les valeurs : toute entrée peut être signalée.

**Limites**

Ne porte pas la valeur fautive normalisée, seulement sa description.

### `FluidState`

**Hypothèses**

État d'équilibre homogène défini par deux propriétés indépendantes.

**Limites**

``x`` est None en monophasique (surchauffe ou liquide sous-refroidi).

### `PropertyBackend`

**Hypothèses**

Toute implémentation respecte les mêmes conventions d'unités et la
convention de titre (None hors du dôme).

**Limites**

Les domaines valides dépendent du backend (par exemple l'extrapolation
CoolProp sous le point triple n'est pas du contrat). La vitesse du son
n'est définie qu'en phase gazeuse (``PropertyDomainError`` sinon, y
compris en diphasique). La garde du point triple (températures
>= 273,16 K) est appliquée par les cycles, pas par le backend :
``saturation_pressure`` peut extrapoler en dessous du point triple.

### `PropertyBackend.state`

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

### `PropertyBackend.h`

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

### `PropertyBackend.s`

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

### `PropertyBackend.p`

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

### `PropertyBackend.T`

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

### `PropertyBackend.rho`

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

### `PropertyBackend.quality`

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

### `PropertyBackend.saturation_pressure`

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

### `PropertyBackend.saturation_temperature`

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

### `PropertyBackend.sound_speed`

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

### `PropertyBackend.triple_point_temperature`

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

### `PropertyBackend.critical_temperature`

**Hypothèses**

La paire d'entrée est une paire valide pour le fluide ; les unités
sont celles du contrat (K, Pa, J/kg, J/(kg K), kg/m3, 1).

**Limites**

Domaine de validité propre au backend (par exemple CoolProp près du
point triple).

### `coolprop_fluid_names`

**Hypothèses**

Les noms renvoyés sont ceux que ``PropsSI`` et ``AbstractState``
acceptent tels quels pour ce fluide.

**Limites**

Les mélanges pré-mélangés de CoolProp (pseudo-fluides) n'y figurent
pas : seuls les fluides purs y sont listés, ce qui borne le domaine
du sélecteur aux états à un seul constituant.

### `backend_for_fluid`

**Hypothèses**

Le fluide demandé est un fluide pur présent dans la table CoolProp
de la version installée.

**Limites**

Tout nom inconnu ou vide lève ``PropertyDomainError``
immédiatement : aucun fluide de repli n'est jamais substitué
silencieusement à celui demandé.

### `CoolPropBackend`

**Hypothèses**

Celles du protocole, plus les domaines de validité de CoolProp.

**Limites**

Extrapolation silencieuse sous le point triple pour les saturations
(les cycles protègent ce point) ; vitesse du son refusée en diphasique.

### `connection_properties`

**Hypothèses**

Le point provient d'une résolution convergée ; pour un fluide
pur, ``(p, h)`` suffit à fixer l'état, y compris en diphasique.

**Limites**

Les mélanges (plusieurs constituants) ne sont pas évalués :
toutes les clés valent ``None`` plutôt qu'une valeur approchée.
La vitesse du son peut être indéfinie en diphasique selon le
backend ; chaque clé dégradée indépendamment.

## backend/r718_cycles/sweeps/maps.py

### `to_map`

**Hypothèses**

Les points de grille absents donnent des cellules nulles, pas des erreurs.

**Limites**

Ne recalcule ni ne classe : reflète exactement ``df_best``.

## backend/r718_cycles/sweeps/selection.py

### `apply_constraints`

**Hypothèses**

Les contraintes compresseur ne s'appliquent que si has_compressor.

**Limites**

Ne modifie pas le DataFrame d'entrée (copie).

### `compute_breakeven`

**Hypothèses**

Sans contrainte passée, la faisabilité vient de la colonne du
DataFrame si présente, sinon du seul statut ok.

**Limites**

Négatif = ne gagne jamais, même avec chaleur gratuite ; NaN si pas
de référence électrique ou pas de Q_gen > 0 (raison dans la colonne).

### `select_best`

**Hypothèses**

Les NaN de critère sont exclus ; les contraintes passées sont
réappliquées (la colonne feasible stockée n'est crue que sans
argument constraints).

**Limites**

Aucun classement inter-bases implicite : restreindre avec
restrict_basis pour comparer des familles séparément.

### `best_per_family`

**Hypothèses**

Chaque famille conserve son propre gagnant (jamais de classement
entre bases).

**Limites**

Sans candidat faisable dans une famille : ligne avec winner None.

### `smallest_feasible_limits`

**Hypothèses**

Sensibilité à une contrainte à la fois (pas de combinaison conjointe).

**Limites**

NaN si aucune limite listée ne suffit, ou aucun critère présent.

## backend/r718_cycles/sweeps/sweep.py

### `Constraints`

**Hypothèses**

Une contrainte sur un critère absent (NaN) vaut violation « unknown »,
sauf les contraintes compresseur pour les cycles sans compresseur
(non applicables = satisfaites, voir la sélection).

**Limites**

Le compteur continu (pas l'entier) est contraint pour max_n_wheels.

### `run_sweep`

**Hypothèses**

Ordre déterministe et résultats déterministes (deux exécutions
identiques) ; le cache backend des propriétés est partagé.

**Limites**

Aucun classement : une ligne par point, les échecs inclus ; la
sélection est un traitement séparé (selection.py).

## backend/r718_cycles/sweeps/variants.py

### `Variant`

**Hypothèses**

Les constructeurs sont purs et déterministes (pressions de saturation
lues via le backend pour les exposants de P_mid).

**Limites**

Les noms sont stables (ils apparaissent dans les cartes exportées) :
les changer est un changement de schéma pour les lecteurs des cartes.

### `default_variants`

**Hypothèses**

Les températures de génération basses (liste en °C) sont volontaires :
les points infaisables qui en résultent sont de l'information.

**Limites**

Les noms de variantes font partie du schéma des cartes exportées.

## backend/r718_cycles/types.py

### `Conditions`

**Hypothèses**

Les températures sont celles des saturations évaporateur/condenseur ;
``Q_evap_W`` est le duty frigorifique requis (> 0 pour un résultat ok).

**Limites**

Ne valide pas la faisabilité physique (voir le module) ; ne convertit
pas d'unités (``from_celsius`` est un constructeur de confort).

### `Conditions.from_celsius`

**Hypothèses**

La conversion est exacte par définition de l'échelle Celsius.

**Limites**

N'applique aucune validation physique supplémentaire.

### `StatePoint`

**Hypothèses**

Les points sont numérotés contigu de 1 à N (règle du projet) ; l'ordre
de boucle est documenté par chaque module de cycle.

**Limites**

``x`` est None en monophasique ; aucun débit massique ici (il se
déduit des rôles côté sérialisation, voir docs/contract.md).

### `Result`

**Hypothèses**

``mass_flow_kg_per_s`` est le débit d'évaporateur (primaire) ;
les champs par étage sont alignés sur les étages de compression.

**Limites**

Pas de champ pour les puissances compresseur/pompe séparées (voir
``diagnostics`` des cycles concernés) ni pour les aires éjecteur.

### `Result.COP`

**Hypothèses**

``cop`` est déjà calculé par le cycle.

**Limites**

Ne dit rien de la base (voir ``cop_basis``).

### `ParameterSpec`

**Hypothèses**

``default is None`` signifie « requis, sans valeur inventée » pour les
paramètres physiques (règle du projet) ; les défauts définitoires
(par ex. une surchauffe nulle) sont explicites dans la description.

**Limites**

Ne porte ni groupe ni indicateur « illustrative » : ces métadonnées
d'interface sont ajoutées dans ``api/topology.py``.
<!-- GENERATED:end -->
