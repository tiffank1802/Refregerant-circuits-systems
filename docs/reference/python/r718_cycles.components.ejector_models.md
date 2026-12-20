# r718_cycles.components.ejector_models

Module : `backend/r718_cycles/components/ejector_models.py`

<!-- GENERATED:begin -->
## `class EjectorModel(Protocol)`

Interface minimale d'un modèle d'éjecteur 1D au point de conception.

### `def validate_params(self, params: Mapping[str, float]) -> str | None`

Retourne une raison d'infaisabilité si un paramètre actif est invalide.

### `def evaluate_point(self, backend: PropertyBackend, h_motive_J_per_kg: float, P_motive_Pa: float, h_suction_J_per_kg: float, P_suction_Pa: float, w: float, params: Mapping[str, float]) -> EjectorPoint`

Calcule le point de fonctionnement 1D pour un taux d'entraînement ``w``.

### `def size_sections(self, backend: PropertyBackend, point: EjectorPoint, m_motive_kg_per_s: float, params: Mapping[str, float]) -> EjectorSections`

Dimensionne les aires de sections pour le point calculé.

## `class EjectorModelSpec`

Enregistrement d'un modèle d'éjecteur dans le registre.

## `class HemConstantPressureEjector`

Modèle par défaut : éjecteur 1D HEM à mélange à pression constante (E1)-(E16).

### `def validate_params(self, params: Mapping[str, float]) -> str | None`

Vérifie la présence et les bornes (0, 1] des trois rendements éjecteur.

### `def evaluate_point(self, backend: PropertyBackend, h_motive_J_per_kg: float, P_motive_Pa: float, h_suction_J_per_kg: float, P_suction_Pa: float, w: float, params: Mapping[str, float]) -> EjectorPoint`

Délègue à ``components.ejector.ejector_point`` sans modifier (E1)-(E12).

### `def size_sections(self, backend: PropertyBackend, point: EjectorPoint, m_motive_kg_per_s: float, params: Mapping[str, float]) -> EjectorSections`

Délègue à ``components.ejector.ejector_sections`` sans modifier (E13)-(E16).

## `def resolve_ejector_model(params: Mapping[str, object]) -> tuple[EjectorModelSpec | None, str | None]`

Résout le modèle d'éjecteur depuis ``params['ejector_model']``.

En l'absence de ``ejector_model`` (ou si ``None``), renvoie le modèle par
défaut (index 0). Un entier hors plage ou non entier renvoie
``(None, raison)`` pour produire un statut ``infeasible``.

## `def ejector_selector_spec() -> ParameterSpec`

Construit la ``ParameterSpec`` du sélecteur entier ``ejector_model``.

## `def ejector_model_parameters() -> tuple[ParameterSpec, ...]`

Retourne le sélecteur ``ejector_model`` suivi des paramètres des modèles.
<!-- GENERATED:end -->
