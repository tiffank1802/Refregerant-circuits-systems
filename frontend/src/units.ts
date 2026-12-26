/**
 * Toutes les conversions d'unités du frontend vivent exclusivement ici
 * (AGENTS.md règle 15).
 *
 * L'API parle SI (K, Pa, W, J/kg, J/(kg·K), kg/s, m3/s) ; l'interface affiche
 * °C, kPa, kW, kJ/kg, kJ/(kg·K). Les composants importent ces aides et
 * n'effectuent jamais de conversion en ligne.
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

/** Entropie J/(kg K) -> kJ/(kg K) (même facteur que l'enthalpie). */
export function jPerKgKToKjPerKgK(jPerKgK: number): number {
  return jPerKgK / 1000;
}

export function kjPerKgKToJPerKgK(kjPerKgK: number): number {
  return kjPerKgK * 1000;
}

/** Débit volumique m3/s -> L/s. */
export function m3sToLps(m3s: number): number {
  return m3s * 1000;
}

/** Eau évaporée de refroidissement (WUE) en L/kWh depuis Q_cond [W] et Q_evap [kW]. */
export function wueLitersPerKwh(qCondW: number, qEvapKw: number): number {
  return ((qCondW / 2.4e6) * 3600) / qEvapKw;
}

export function formatSig(value: number | null | undefined, digits = 3): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "–";
  return Number(value.toPrecision(digits)).toString();
}

export function fmtTempC(kelvin: number | null | undefined, digits = 1): string {
  if (kelvin === null || kelvin === undefined || !Number.isFinite(kelvin)) return "–";
  return `${kelvinToCelsius(kelvin).toFixed(digits)} °C`;
}

export function fmtPressureKPa(pascal: number | null | undefined, digits = 2): string {
  if (pascal === null || pascal === undefined || !Number.isFinite(pascal)) return "–";
  return `${pascalToKilopascal(pascal).toFixed(digits)} kPa`;
}

export function fmtPowerKW(watts: number | null | undefined, digits = 3): string {
  if (watts === null || watts === undefined || !Number.isFinite(watts)) return "–";
  return `${Number(wattsToKilowatts(watts).toPrecision(digits))} kW`;
}

export function fmtEnthalpyKjPerKg(jPerKg: number | null | undefined, digits = 1): string {
  if (jPerKg === null || jPerKg === undefined || !Number.isFinite(jPerKg)) return "–";
  return `${jPerKgToKjPerKg(jPerKg).toFixed(digits)} kJ/kg`;
}

export function fmtEntropyKjPerKgK(jPerKgK: number | null | undefined, digits = 3): string {
  if (jPerKgK === null || jPerKgK === undefined || !Number.isFinite(jPerKgK)) return "–";
  return `${jPerKgKToKjPerKgK(jPerKgK).toFixed(digits)} kJ/(kg·K)`;
}

export function fmtMassFlowKgPerS(kgPerS: number | null | undefined, digits = 4): string {
  if (kgPerS === null || kgPerS === undefined || !Number.isFinite(kgPerS)) return "–";
  return `${Number(kgPerS.toPrecision(digits))} kg/s`;
}

export function fmtDensity(rho: number | null | undefined, digits = 3): string {
  if (rho === null || rho === undefined || !Number.isFinite(rho)) return "–";
  return `${Number(rho.toPrecision(digits))} kg/m³`;
}

export function fmtDimensionless(value: number | null | undefined, digits = 3): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "–";
  return Number(value.toPrecision(digits)).toString();
}

export function fmtInternalEnergyKjPerKg(jPerKg: number | null | undefined, digits = 1): string {
  if (jPerKg === null || jPerKg === undefined || !Number.isFinite(jPerKg)) return "–";
  return `${jPerKgToKjPerKg(jPerKg).toFixed(digits)} kJ/kg`;
}

export function fmtSpecificHeat(jPerKgK: number | null | undefined, digits = 3): string {
  if (jPerKgK === null || jPerKgK === undefined || !Number.isFinite(jPerKgK)) return "–";
  return `${Number(jPerKgK.toPrecision(digits))} J/(kg·K)`;
}

export function fmtViscosity(paS: number | null | undefined, digits = 3): string {
  if (paS === null || paS === undefined || !Number.isFinite(paS)) return "–";
  return `${Number(paS.toPrecision(digits))} Pa·s`;
}

export function fmtConductivity(wPerMk: number | null | undefined, digits = 3): string {
  if (wPerMk === null || wPerMk === undefined || !Number.isFinite(wPerMk)) return "–";
  return `${Number(wPerMk.toPrecision(digits))} W/(m·K)`;
}

export function fmtSoundSpeed(mPerS: number | null | undefined, digits = 3): string {
  if (mPerS === null || mPerS === undefined || !Number.isFinite(mPerS)) return "–";
  return `${Number(mPerS.toPrecision(digits))} m/s`;
}

/** Descripteur d'une grandeur lue sur une connexion (résultats Studio). */
export interface ConnectionQuantity {
  /** Clé dans les valeurs de connexion renvoyées par le solveur. */
  key: string;
  label: string;
  /** Unité d'affichage. */
  unit: string;
  /** Valeur SI -> valeur affichée. */
  toDisplay: (siValue: number) => number;
  /** Valeur affichée -> valeur SI (inverse exact de ``toDisplay``). */
  fromDisplay: (displayValue: number) => number;
  /** Valeur SI -> texte formaté (jamais de conversion à la main). */
  format: (siValue: number | null | undefined) => string;
}

/**
 * Grandeurs de connexion traçables dans les profils du Studio, dans
 * l'ordre p, T, h, s, x, m (+ E pour les connexions de puissance, et
 * les propriétés CoolProp dérivées rho, u, cp, cv, mu, k, a, Pr —
 * ``null`` côté backend quand indéfinies, jamais tracées alors).
 */
export const CONNECTION_QUANTITIES: ConnectionQuantity[] = [
  { key: "p", label: "Pressure p", unit: "kPa", toDisplay: pascalToKilopascal, fromDisplay: kilopascalToPascal, format: fmtPressureKPa },
  { key: "T", label: "Temperature T", unit: "°C", toDisplay: kelvinToCelsius, fromDisplay: celsiusToKelvin, format: fmtTempC },
  { key: "h", label: "Enthalpy h", unit: "kJ/kg", toDisplay: jPerKgToKjPerKg, fromDisplay: kjPerKgToJPerKg, format: fmtEnthalpyKjPerKg },
  { key: "s", label: "Entropy s", unit: "kJ/(kg·K)", toDisplay: jPerKgKToKjPerKgK, fromDisplay: kjPerKgKToJPerKgK, format: fmtEntropyKjPerKgK },
  { key: "x", label: "Vapour quality x", unit: "—", toDisplay: (v) => v, fromDisplay: (v) => v, format: fmtDimensionless },
  { key: "m", label: "Mass flow m", unit: "kg/s", toDisplay: (v) => v, fromDisplay: (v) => v, format: fmtMassFlowKgPerS },
  { key: "E", label: "Power E", unit: "kW", toDisplay: wattsToKilowatts, fromDisplay: kilowattsToWatts, format: fmtPowerKW },
  { key: "rho", label: "Density ρ", unit: "kg/m³", toDisplay: (v) => v, fromDisplay: (v) => v, format: fmtDensity },
  { key: "u", label: "Internal energy u", unit: "kJ/kg", toDisplay: jPerKgToKjPerKg, fromDisplay: kjPerKgToJPerKg, format: fmtInternalEnergyKjPerKg },
  { key: "cp", label: "Specific heat cp", unit: "J/(kg·K)", toDisplay: (v) => v, fromDisplay: (v) => v, format: fmtSpecificHeat },
  { key: "cv", label: "Specific heat cv", unit: "J/(kg·K)", toDisplay: (v) => v, fromDisplay: (v) => v, format: fmtSpecificHeat },
  { key: "mu", label: "Dynamic viscosity μ", unit: "Pa·s", toDisplay: (v) => v, fromDisplay: (v) => v, format: fmtViscosity },
  { key: "k", label: "Thermal conductivity λ", unit: "W/(m·K)", toDisplay: (v) => v, fromDisplay: (v) => v, format: fmtConductivity },
  { key: "a", label: "Sound speed a", unit: "m/s", toDisplay: (v) => v, fromDisplay: (v) => v, format: fmtSoundSpeed },
  { key: "Pr", label: "Prandtl number", unit: "—", toDisplay: (v) => v, fromDisplay: (v) => v, format: fmtDimensionless },
];
