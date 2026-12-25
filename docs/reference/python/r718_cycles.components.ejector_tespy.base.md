# r718_cycles.components.ejector_tespy.base

Module : `backend/r718_cycles/components/ejector_tespy/base.py`

<!-- GENERATED:begin -->
## `class EjectorModelDomainError(TESPyComponentError)`

Le modèle d'éjecteur est hors domaine aux valeurs courantes du solveur.

Levée par le résidu de pression lorsque les états courants (y compris
les itérés intermédiaires du solveur) sont physiquement inacceptables
pour le modèle : débit primaire non positif, débit secondaire
négatif, paramètre requis absent, ou réponse du modèle en statut
différent de ``ok``. Le comportement de TESPy 0.12.4 face à cette
exception pendant ``Network.solve`` est mesuré par les tests du
composant (il n'est pas supposé récupérer).

## `class EjectorBase(NodeBase)`

Base commune des éjecteurs TESPy : ports fixes et bilans de mélange.

Fournir les ports (in1 primaire, in2 secondaire, out1 mélange),
les bilans communs masse/énergie et le patron du résidu de
pression du modèle, à spécialiser par sous-classe pour chaque
modèle d'éjecteur enregistré.

**Entrées (unités)**

```text
Connexions fluide in1/in2 (SI chez TESPy : kg/s, J/kg, Pa) ;
paramètres propres à la sous-classe, toujours requis.
```

**Sorties (unités)**

```text
Connexion out1 (SI) ; paramètre calculé ``w`` (1, taux
d'entraînement = débit secondaire / débit primaire).
```

**Équations**

```text
Masse totale : m_in1 + m_in2 - m_out = 0 (``NodeBase``) ;
énergie adiabatique : somme(m_in * h_in) - m_out * h_out = 0 ;
modèle : p_out - P_out_modèle(in1, in2, w) = 0 (sous-classe).
Aucune égalité de pression entre ports (contrairement à Merge).
```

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

**Statuts**

``TESPyComponentError`` en pré-traitement si un paramètre requis
n'est pas spécifié ; ``EjectorModelDomainError`` si le modèle
est hors domaine aux valeurs courantes. La réévaluation finale
par ``model_at_solution`` ne retourne un point que si le modèle
répond ``ok`` à la solution convergée.

**Références**

Documentation TESPy 0.12.4, « Customize Components » ;
``docs/ejector_model.md`` pour les équations (E1)-(E16) des
modèles concrets.

### `def inlets() -> list[str]`

Ports d'entrée fixes : in1 primaire (moteur), in2 secondaire (aspiré).

### `def outlets() -> list[str]`

Port de sortie fixe : out1, le mélange après diffuseur.

### `def port_descriptions() -> dict[str, str]`

Rôles des ports pour l'interface (zone Model).

### `def initial_state(self, port: str) -> dict[str, str] | None`

Phases attendues aux ports, pour les valeurs initiales du solveur.

Le port moteur suit l'état moteur réel de la connexion in1
(``_motive_phase_hint``) : liquide pour les réseaux à moteur
liquide, gaz pour les réseaux à moteur vapeur — l'historique
« liquide » fixe ne vaut que comme repli quand l'état n'est pas
encore lisible à cet appel.

### `def get_parameters(self) -> dict`

Paramètres communs : ``w`` calculé en post-traitement (pattern A).

### `def get_mandatory_constraints(self) -> dict`

Contraintes obligatoires : masse totale, énergie, pression du modèle.

### `def energy_balance_func(self) -> float`

Résidu du bilan d'énergie adiabatique : entrées = sortie (SI).

### `def energy_balance_dependents(self) -> list`

Variables du bilan d'énergie : débits et enthalpies des trois ports.

### `def model_pressure_func(self) -> float`

Résidu de pression du modèle : p_out - P_out_modèle (Pa).

### `def model_pressure_dependents(self) -> list`

Variables du résidu de pression : états d'entrée et p_out.

### `def model_at_solution(self) -> EjectorPoint`

Réévalue le modèle aux valeurs convergées (critère d'acceptation).

À appeler après une résolution réussie : ne retourne un point
que si le modèle répond ``ok`` à la solution ; sinon lève
``EjectorModelDomainError`` — la solution TESPy ne doit jamais
être présentée comme valide si le modèle la désavoue.
<!-- GENERATED:end -->
