import { describe, expect, it } from "vitest";

import {
  celsiusToKelvin,
  CONNECTION_QUANTITIES,
  jPerKgToKjPerKg,
  kelvinToCelsius,
  kilopascalToPascal,
  kilowattsToWatts,
  kjPerKgToJPerKg,
  pascalToKilopascal,
  wattsToKilowatts,
} from "./units";

describe("temperature", () => {
  it("converts kelvin to celsius", () => {
    expect(kelvinToCelsius(273.15)).toBe(0);
    expect(kelvinToCelsius(373.15)).toBe(100);
    expect(kelvinToCelsius(278.15)).toBeCloseTo(5, 10);
  });

  it("converts celsius to kelvin", () => {
    expect(celsiusToKelvin(0)).toBe(273.15);
    expect(celsiusToKelvin(-40)).toBeCloseTo(233.15, 10);
  });

  it("round-trips", () => {
    for (const c of [-273.15, -40, 0, 5, 25, 100, 350]) {
      expect(kelvinToCelsius(celsiusToKelvin(c))).toBeCloseTo(c, 10);
    }
  });
});

describe("pressure", () => {
  it("converts pascal to kilopascal and back", () => {
    expect(pascalToKilopascal(9595)).toBeCloseTo(9.595, 10);
    expect(kilopascalToPascal(9.595)).toBeCloseTo(9595, 6);
    expect(kilopascalToPascal(pascalToKilopascal(872.6))).toBeCloseTo(872.6, 6);
  });
});

describe("power", () => {
  it("converts watts to kilowatts and back", () => {
    expect(wattsToKilowatts(257.5)).toBeCloseTo(0.2575, 10);
    expect(kilowattsToWatts(1.5)).toBeCloseTo(1500, 10);
    expect(wattsToKilowatts(1000)).toBe(1);
  });
});

describe("specific enthalpy", () => {
  it("converts J/kg to kJ/kg and back", () => {
    expect(jPerKgToKjPerKg(2510062)).toBeCloseTo(2510.062, 10);
    expect(kjPerKgToJPerKg(2510.062)).toBeCloseTo(2510062, 3);
  });
});

describe("connection quantities (Lot 2 derived properties)", () => {
  it("exposes entropy and the CoolProp-derived properties in display units", () => {
    expect(CONNECTION_QUANTITIES.map((q) => q.key)).toEqual([
      "p", "T", "h", "s", "x", "m", "E",
      "rho", "u", "cp", "cv", "mu", "k", "a", "Pr",
    ]);
    const byKey = Object.fromEntries(CONNECTION_QUANTITIES.map((q) => [q.key, q]));
    expect(byKey["u"]!.toDisplay(2_500_000)).toBeCloseTo(2500, 10);
    expect(byKey["u"]!.fromDisplay(2500)).toBeCloseTo(2_500_000, 3);
    expect(byKey["rho"]!.toDisplay(995.7)).toBeCloseTo(995.7, 10);
    expect(byKey["s"]!.toDisplay(1000)).toBeCloseTo(1, 10);
    expect(byKey["cp"]!.format(4179.9)).toContain("4180");
  });
});
