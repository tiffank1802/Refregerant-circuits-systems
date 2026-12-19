import { describe, expect, it } from "vitest";

import {
  celsiusToKelvin,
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
