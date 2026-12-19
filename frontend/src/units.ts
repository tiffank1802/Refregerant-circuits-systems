/**
 * ALL unit conversions of the frontend live here (AGENTS.md Rule 13).
 *
 * The API speaks SI (K, Pa, W, J/kg, kg/s, m3/s); the UI displays °C, kPa,
 * kW, kJ/kg. Components must import these helpers and never convert inline.
 */

export const KELVIN_OFFSET = 273.15;

export function kelvinToCelsius(kelvin: number): number {
  return kelvin - KELVIN_OFFSET;
}

export function celsiusToKelvin(celsius: number): number {
  return celsius + KELVIN_OFFSET;
}

export function pascalToKilopascal(pascal: number): number {
  return pascal / 1000;
}

export function kilopascalToPascal(kilopascal: number): number {
  return kilopascal * 1000;
}

export function wattsToKilowatts(watts: number): number {
  return watts / 1000;
}

export function kilowattsToWatts(kilowatts: number): number {
  return kilowatts * 1000;
}

export function jPerKgToKjPerKg(jPerKg: number): number {
  return jPerKg / 1000;
}

export function kjPerKgToJPerKg(kjPerKg: number): number {
  return kjPerKg * 1000;
}

/** Entropy J/(kg K) -> kJ/(kg K) (same factor as enthalpy, named explicitly). */
export function jPerKgKToKjPerKgK(jPerKgK: number): number {
  return jPerKgK / 1000;
}
