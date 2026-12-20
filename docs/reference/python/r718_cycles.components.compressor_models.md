# r718_cycles.components.compressor_models

Module : `backend/r718_cycles/components/compressor_models.py`

<!-- GENERATED:begin -->
## `class CompressorModel(Protocol)`

Interface minimale d'un modèle de compression adiabatique d'étage.

### `def validate_params(self, params: Mapping[str, float]) -> str | None`

Retourne une raison d'infaisabilité si un paramètre actif est invalide.

### `def compress(self, backend: PropertyBackend, suction: FluidState, discharge_pressure_Pa: float, params: Mapping[str, float]) -> FluidState`

Calcule l'état de refoulement à ``discharge_pressure_Pa``.

## `class CompressorModelSpec`

Enregistrement d'un modèle de compresseur dans le registre.

## `class ConstantIsentropicCompressor`

Modèle par défaut : rendement isentropique constant ``eta_is``.

### `def validate_params(self, params: Mapping[str, float]) -> str | None`

Vérifie la présence et les bornes (0, 1] de ``eta_is``.

### `def compress(self, backend: PropertyBackend, suction: FluidState, discharge_pressure_Pa: float, params: Mapping[str, float]) -> FluidState`

Délègue à ``components.compressor.compress`` sans modifier les équations.

## `def resolve_compressor_model(params: Mapping[str, object]) -> tuple[CompressorModelSpec | None, str | None]`

Résout le modèle de compresseur depuis ``params['compressor_model']``.

En l'absence de ``compressor_model`` (ou si ``None``), renvoie le modèle
par défaut (index 0). Un entier hors plage ou non entier renvoie
``(None, raison)`` pour produire un statut ``infeasible``.

## `def compressor_selector_spec() -> ParameterSpec`

Construit la ``ParameterSpec`` du sélecteur entier ``compressor_model``.

## `def compressor_model_parameters() -> tuple[ParameterSpec, ...]`

Retourne le sélecteur ``compressor_model`` suivi des paramètres des modèles.
<!-- GENERATED:end -->
