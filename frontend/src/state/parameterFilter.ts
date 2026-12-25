/**
 * Filtrage pur des paramètres dépendants (depends_on / active_values) et
 * correspondance des sélecteurs entiers vers leurs libellés (choices).
 */

import type { ParameterSpec } from "../api/client";

export interface ChoiceOption {
  value: number;
  label: string;
}

/**
 * Résout la valeur numérique d'un sélecteur depuis ``params`` ou depuis son
 * ``default`` déclaré dans ``parameters``.
 */
export function resolveSelectorValue(
  parameters: readonly ParameterSpec[],
  params: Readonly<Record<string, number>>,
  selectorName: string,
): number | null {
  const provided = params[selectorName];
  if (provided !== undefined && Number.isFinite(provided)) {
    return provided;
  }
  const spec = parameters.find((p) => p.name === selectorName);
  if (spec !== undefined && spec.default !== undefined && spec.default !== null) {
    return spec.default;
  }
  return null;
}

/**
 * Indique si un paramètre est actif compte tenu des valeurs courantes des
 * sélecteurs.
 */
export function isParameterActive(
  parameter: ParameterSpec,
  parameters: readonly ParameterSpec[],
  params: Readonly<Record<string, number>>,
): boolean {
  const dependsOn = parameter.depends_on ?? null;
  const activeValues = parameter.active_values ?? null;
  if (dependsOn === null || activeValues === null) {
    return true;
  }
  const current = resolveSelectorValue(parameters, params, dependsOn);
  if (current === null) {
    return false;
  }
  return activeValues.includes(current);
}

/**
 * Filtre la liste des paramètres d'une topologie pour ne garder que les
 * paramètres actifs, dans leur ordre d'origine.
 */
export function filterActiveParameters(
  parameters: readonly ParameterSpec[],
  params: Readonly<Record<string, number>>,
): ParameterSpec[] {
  return parameters.filter((parameter) =>
    isParameterActive(parameter, parameters, params),
  );
}

/**
 * Mappe ``choices`` d'un paramètre sélecteur entier vers des options
 * ``{ value, label }`` (index 0..choices.length - 1).
 */
export function choiceOptionsFor(
  parameter: ParameterSpec,
): ChoiceOption[] | null {
  const choices = parameter.choices ?? null;
  if (choices === null || choices.length === 0) {
    return null;
  }
  return choices.map((label, value) => ({ value, label }));
}

/**
 * Retourne le libellé d'un choix pour une valeur entière donnée, ou ``null``.
 */
export function choiceLabelFor(
  parameter: ParameterSpec,
  value: number,
): string | null {
  const choices = parameter.choices ?? null;
  if (choices === null || !Number.isInteger(value)) {
    return null;
  }
  return choices[value] ?? null;
}

/**
 * Supprime d'un dictionnaire de paramètres toute entrée inactive pour l'état
 * courant des sélecteurs (utilisé notamment au chargement d'une configuration).
 */
export function stripInactiveParams(
  parameters: readonly ParameterSpec[],
  params: Readonly<Record<string, number>>,
): Record<string, number> {
  const byName = new Map(parameters.map((p) => [p.name, p]));
  const cleaned: Record<string, number> = {};
  for (const [name, value] of Object.entries(params)) {
    const spec = byName.get(name);
    if (spec === undefined || isParameterActive(spec, parameters, params)) {
      cleaned[name] = value;
    }
  }
  return cleaned;
}

/**
 * Retourne le pas d'incrément (attribut HTML d'incrément) d'un champ numérique :
 * 0.1 pour les rendements (``eta_*``), 1 pour les entiers, ``"any"`` sinon.
 */
export function stepForParameter(parameter: ParameterSpec): number | "any" {
  if (parameter.name.startsWith("eta_")) {
    return 0.1;
  }
  if (parameter.kind === "int") {
    return 1;
  }
  return "any";
}
