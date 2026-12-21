import { describe, expect, it } from "vitest";

import type { ParameterSpec } from "../api/client";
import {
  choiceLabelFor,
  choiceOptionsFor,
  filterActiveParameters,
  isParameterActive,
  stepForParameter,
  stripInactiveParams,
} from "./parameterFilter";

const BASE_SPEC: ParameterSpec[] = [
  {
    name: "compressor_model",
    label: "Compressor model",
    unit: "count",
    kind: "int",
    required: false,
    default: 0,
    min: 0,
    max: 1,
    description: "selector",
    illustrative: false,
    source: null,
    group: "compressor",
    depends_on: null,
    active_values: null,
    choices: ["Rendement isentropique constant", "Rendement polytropique constant"],
  },
  {
    name: "eta_is",
    label: "Isentropic efficiency",
    unit: "dimensionless",
    kind: "float",
    required: true,
    default: null,
    min: 0,
    max: 1,
    description: "eta_is",
    illustrative: true,
    source: null,
    group: "compressor",
    depends_on: "compressor_model",
    active_values: [0],
    choices: null,
  },
  {
    name: "eta_poly",
    label: "Polytropic efficiency",
    unit: "dimensionless",
    kind: "float",
    required: true,
    default: null,
    min: 0,
    max: 1,
    description: "eta_poly",
    illustrative: true,
    source: null,
    group: "compressor",
    depends_on: "compressor_model",
    active_values: [1],
    choices: null,
  },
  {
    name: "P_int_Pa",
    label: "Intermediate pressure",
    unit: "Pa",
    kind: "float",
    required: true,
    default: null,
    min: null,
    max: null,
    description: "P_int",
    illustrative: false,
    source: null,
    group: "cycle",
    depends_on: null,
    active_values: null,
    choices: null,
  },
];

describe("parameterFilter", () => {
  it("filtre selon le défaut du sélecteur quand absent de params", () => {
    const active = filterActiveParameters(BASE_SPEC, {});
    expect(active.map((p) => p.name)).toEqual([
      "compressor_model",
      "eta_is",
      "P_int_Pa",
    ]);
  });

  it("filtre selon la valeur explicite du sélecteur", () => {
    const active = filterActiveParameters(BASE_SPEC, { compressor_model: 1 });
    expect(active.map((p) => p.name)).toEqual([
      "compressor_model",
      "eta_poly",
      "P_int_Pa",
    ]);
    expect(isParameterActive(BASE_SPEC[1]!, BASE_SPEC, { compressor_model: 1 })).toBe(false);
    expect(isParameterActive(BASE_SPEC[2]!, BASE_SPEC, { compressor_model: 1 })).toBe(true);
  });

  it("mappe choices vers des options et libellés", () => {
    expect(choiceOptionsFor(BASE_SPEC[0]!)).toEqual([
      { value: 0, label: "Rendement isentropique constant" },
      { value: 1, label: "Rendement polytropique constant" },
    ]);
    expect(choiceOptionsFor(BASE_SPEC[1]!)).toBeNull();
    expect(choiceLabelFor(BASE_SPEC[0]!, 0)).toBe("Rendement isentropique constant");
    expect(choiceLabelFor(BASE_SPEC[0]!, 9)).toBeNull();
  });

  it("ignore les paramètres inactifs lors du nettoyage de configuration", () => {
    const cleaned = stripInactiveParams(BASE_SPEC, {
      compressor_model: 0,
      eta_is: 0.7,
      eta_poly: 0.8,
      P_int_Pa: 3.0,
    });
    expect(cleaned).toEqual({
      compressor_model: 0,
      eta_is: 0.7,
      P_int_Pa: 3.0,
    });
  });

  it("retourne un pas de 0.1 pour les rendements, 1 pour les entiers, any sinon", () => {
    expect(stepForParameter(BASE_SPEC[1]!)).toBe(0.1);
    expect(stepForParameter(BASE_SPEC[0]!)).toBe(1);
    expect(stepForParameter(BASE_SPEC[3]!)).toBe("any");
  });
});
