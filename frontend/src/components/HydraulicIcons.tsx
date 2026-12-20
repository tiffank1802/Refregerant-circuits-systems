/**
 * Symboles techniques de blocs style OpenModelica (Modelica.Fluid / Thermal)
 * et Simulink (Simscape Fluids) pour chaque type de nœud du contrat JSON.
 */

export interface HydraulicSymbolProps {
  nodeType: string;
  color: string;
}

const INK = "#1e293b";
const STROKE = 1.8;

export function HydraulicSymbol({ nodeType, color }: HydraulicSymbolProps): React.JSX.Element {
  const bg = "#ffffff";
  const tint = `${color}16`;

  switch (nodeType) {
    case "compressor":
      // Bloc Modelica.Fluid / Simscape : compresseur centrifuge à tangentes convergentes
      return (
        <svg viewBox="0 0 72 56" width={72} height={56} aria-hidden="true">
          <rect x="4" y="4" width="64" height="48" rx="4" fill={bg} stroke={INK} strokeWidth={1.2} />
          <circle cx="36" cy="28" r="18" fill={tint} stroke={color} strokeWidth={STROKE} />
          <path d="M 21 17 L 52 22 M 21 39 L 52 34" stroke={color} strokeWidth={STROKE} strokeLinecap="round" />
          <line x1="4" y1="28" x2="18" y2="28" stroke={color} strokeWidth={STROKE} />
          <line x1="54" y1="28" x2="68" y2="28" stroke={color} strokeWidth={STROKE} />
        </svg>
      );

    case "pump":
      // Bloc pompe hydraulique ISO / Modelica.Fluid
      return (
        <svg viewBox="0 0 72 56" width={72} height={56} aria-hidden="true">
          <rect x="4" y="4" width="64" height="48" rx="4" fill={bg} stroke={INK} strokeWidth={1.2} />
          <circle cx="36" cy="28" r="17" fill={tint} stroke={color} strokeWidth={STROKE} />
          <polygon points="28,18 49,28 28,38" fill={color} fillOpacity={0.25} stroke={color} strokeWidth={STROKE} strokeLinejoin="round" />
          <line x1="4" y1="28" x2="19" y2="28" stroke={color} strokeWidth={STROKE} />
          <line x1="53" y1="28" x2="68" y2="28" stroke={color} strokeWidth={STROKE} />
        </svg>
      );

    case "expansion_valve":
      // Bloc vanne d'étranglement (Simscape / Modelica.Fluid.Valves)
      return (
        <svg viewBox="0 0 72 56" width={72} height={56} aria-hidden="true">
          <rect x="4" y="4" width="64" height="48" rx="4" fill={bg} stroke={INK} strokeWidth={1.2} />
          <polygon points="15,20 36,31 15,42" fill={tint} stroke={color} strokeWidth={STROKE} strokeLinejoin="round" />
          <polygon points="57,20 36,31 57,42" fill={tint} stroke={color} strokeWidth={STROKE} strokeLinejoin="round" />
          <line x1="36" y1="31" x2="36" y2="14" stroke={color} strokeWidth={STROKE} />
          <path d="M 27 14 A 9 6 0 0 1 45 14 Z" fill={tint} stroke={color} strokeWidth={STROKE} />
          <line x1="4" y1="31" x2="15" y2="31" stroke={color} strokeWidth={STROKE} />
          <line x1="57" y1="31" x2="68" y2="31" stroke={color} strokeWidth={STROKE} />
        </svg>
      );

    case "ejector":
      // Bloc éjecteur 1D : tuyère primaire + convergent-col-diffuseur
      return (
        <svg viewBox="0 0 84 56" width={84} height={56} aria-hidden="true">
          <rect x="4" y="4" width="76" height="48" rx="4" fill={bg} stroke={INK} strokeWidth={1.2} />
          <path
            d="M 12 13 L 36 22 L 50 22 L 72 13 L 72 43 L 50 34 L 36 34 L 12 43 Z"
            fill={tint}
            stroke={color}
            strokeWidth={STROKE}
            strokeLinejoin="round"
          />
          <polygon points="12,22 32,26 32,30 12,34" fill={color} fillOpacity={0.25} stroke={color} strokeWidth={1.5} strokeLinejoin="round" />
          <line x1="4" y1="28" x2="12" y2="28" stroke={color} strokeWidth={STROKE} />
          <line x1="72" y1="28" x2="80" y2="28" stroke={color} strokeWidth={STROKE} />
        </svg>
      );

    case "flash_tank":
    case "separator":
      // Bloc ballon séparateur diphasique (Modelica.Fluid.Vessels)
      return (
        <svg viewBox="0 0 64 68" width={64} height={68} aria-hidden="true">
          <rect x="4" y="4" width="56" height="60" rx="4" fill={bg} stroke={INK} strokeWidth={1.2} />
          <rect x="16" y="10" width="32" height="48" rx="12" fill={bg} stroke={color} strokeWidth={STROKE} />
          <path d="M 17 39 Q 24 35 32 39 T 47 39 L 47 46 A 11 11 0 0 1 36 57 L 28 57 A 11 11 0 0 1 17 46 Z" fill={tint} />
          <path d="M 17 39 Q 24 35 32 39 T 47 39" fill="none" stroke={color} strokeWidth={1.5} />
          <line x1="4" y1="34" x2="16" y2="34" stroke={color} strokeWidth={STROKE} />
          <line x1="48" y1="22" x2="60" y2="22" stroke={color} strokeWidth={STROKE} />
          <line x1="48" y1="48" x2="60" y2="48" stroke={color} strokeWidth={STROKE} />
        </svg>
      );

    case "evaporator":
    case "condenser":
    case "intercooler":
      // Bloc échangeur thermique (Modelica.Fluid / Simscape Heat Exchanger)
      return (
        <svg viewBox="0 0 74 56" width={74} height={56} aria-hidden="true">
          <rect x="4" y="4" width="66" height="48" rx="4" fill={bg} stroke={INK} strokeWidth={1.2} />
          <rect x="12" y="12" width="50" height="32" rx="6" fill={tint} stroke={color} strokeWidth={STROKE} />
          <path
            d="M 4 28 L 19 28 L 24 18 L 32 38 L 41 18 L 49 38 L 55 28 L 70 28"
            fill="none"
            stroke={color}
            strokeWidth={STROKE}
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </svg>
      );

    case "generator":
      // Bloc générateur / bouilleur thermique
      return (
        <svg viewBox="0 0 74 56" width={74} height={56} aria-hidden="true">
          <rect x="4" y="4" width="66" height="48" rx="4" fill={bg} stroke={INK} strokeWidth={1.2} />
          <rect x="12" y="10" width="50" height="36" rx="10" fill={tint} stroke={color} strokeWidth={STROKE} />
          <path d="M 19 36 Q 25 28 31 36 T 43 36 T 55 36" fill="none" stroke={color} strokeWidth={STROKE} strokeLinecap="round" />
          <path d="M 27 21 Q 29 16 31 21 M 37 21 Q 39 16 41 21 M 47 21 Q 49 16 51 21" fill="none" stroke={color} strokeWidth={1.5} strokeLinecap="round" />
          <line x1="4" y1="28" x2="12" y2="28" stroke={color} strokeWidth={STROKE} />
          <line x1="62" y1="28" x2="70" y2="28" stroke={color} strokeWidth={STROKE} />
        </svg>
      );

    case "power_source":
      // Bloc source de puissance (Simulink / Modelica Electrical)
      return (
        <svg viewBox="0 0 56 48" width={56} height={48} aria-hidden="true">
          <rect x="4" y="4" width="48" height="40" rx="4" fill={bg} stroke={color} strokeWidth={1.4} strokeDasharray="4 2" />
          <polygon points="30,10 19,25 27,25 25,38 37,23 29,23" fill={tint} stroke={color} strokeWidth={1.6} strokeLinejoin="round" />
        </svg>
      );

    case "load":
    case "heat_sink":
    case "heat_source":
      // Bloc frontière thermique (Modelica.Thermal.HeatTransfer.Sources)
      return (
        <svg viewBox="0 0 56 48" width={56} height={48} aria-hidden="true">
          <rect x="4" y="4" width="48" height="40" rx="4" fill={bg} stroke={color} strokeWidth={1.4} strokeDasharray="4 2" />
          <path
            d="M 19 33 Q 22 28 19 23 T 19 15 M 28 33 Q 31 28 28 23 T 28 15 M 37 33 Q 40 28 37 23 T 37 15"
            fill="none"
            stroke={color}
            strokeWidth={1.7}
            strokeLinecap="round"
          />
        </svg>
      );

    default:
      return (
        <svg viewBox="0 0 60 52" width={60} height={52} aria-hidden="true">
          <rect x="4" y="4" width="52" height="44" rx="4" fill={bg} stroke={INK} strokeWidth={1.2} />
          <circle cx="30" cy="26" r="14" fill={tint} stroke={color} strokeWidth={STROKE} />
        </svg>
      );
  }
}
