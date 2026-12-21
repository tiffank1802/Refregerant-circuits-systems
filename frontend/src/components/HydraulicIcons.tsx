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
      // Bloc ballon séparateur diphasique (vapeur en haut, liquide en bas)
      return (
        <svg viewBox="0 0 68 74" width={68} height={74} aria-hidden="true">
          <rect x="4" y="4" width="60" height="66" rx="4" fill={bg} stroke={INK} strokeWidth={1.2} />
          <rect x="16" y="10" width="36" height="54" rx="12" fill="#f8fafc" stroke={color} strokeWidth={STROKE} />
          <path d="M 17 42 Q 25 38 34 42 T 51 42 L 51 52 A 11 11 0 0 1 40 63 L 28 63 A 11 11 0 0 1 17 52 Z" fill="#0284c733" />
          <path d="M 17 42 Q 25 38 34 42 T 51 42" fill="none" stroke="#0284c7" strokeWidth={1.5} />
          <text x="34" y="28" textAnchor="middle" fontSize="9.5" fontWeight="700" fill="#64748b" fontFamily="monospace">V</text>
          <text x="34" y="56" textAnchor="middle" fontSize="9.5" fontWeight="700" fill="#0369a1" fontFamily="monospace">L</text>
          <line x1="34" y1="4" x2="34" y2="10" stroke={color} strokeWidth={STROKE} />
          <line x1="34" y1="64" x2="34" y2="70" stroke="#0284c7" strokeWidth={STROKE} />
          <line x1="4" y1="37" x2="16" y2="37" stroke={color} strokeWidth={STROKE} />
        </svg>
      );

    case "evaporator":
      // Bloc évaporateur diphasique : zone liquide en bas (L) -> ébullition -> zone vapeur en haut (V)
      return (
        <svg viewBox="0 0 76 68" width={76} height={68} aria-hidden="true">
          <rect x="4" y="4" width="68" height="60" rx="4" fill={bg} stroke={INK} strokeWidth={1.2} />
          <rect x="14" y="10" width="48" height="48" rx="8" fill="#f0f9ff" stroke={color} strokeWidth={STROKE} />
          <path d="M 15 36 Q 26 32 38 36 T 61 36 L 61 50 A 7 7 0 0 1 54 57 L 22 57 A 7 7 0 0 1 15 50 Z" fill="#0284c738" />
          <path d="M 15 36 Q 26 32 38 36 T 61 36" fill="none" stroke="#0284c7" strokeWidth={1.5} />
          <path d="M 27 29 Q 29 24 27 20 M 38 29 Q 40 24 38 20 M 49 29 Q 51 24 49 20" fill="none" stroke={color} strokeWidth={1.3} strokeLinecap="round" />
          <text x="23" y="22" fontSize="8.5" fontWeight="700" fill="#0e7490" fontFamily="monospace">V</text>
          <text x="23" y="51" fontSize="8.5" fontWeight="700" fill="#0369a1" fontFamily="monospace">L</text>
          <line x1="38" y1="4" x2="38" y2="10" stroke={color} strokeWidth={STROKE} />
          <line x1="38" y1="58" x2="38" y2="64" stroke="#0284c7" strokeWidth={STROKE} />
        </svg>
      );

    case "condenser":
      // Bloc condenseur diphasique : zone vapeur en haut (V) -> condensation -> condensat liquide en bas (L)
      return (
        <svg viewBox="0 0 76 68" width={76} height={68} aria-hidden="true">
          <rect x="4" y="4" width="68" height="60" rx="4" fill={bg} stroke={INK} strokeWidth={1.2} />
          <rect x="14" y="10" width="48" height="48" rx="8" fill="#fef2f2" stroke={color} strokeWidth={STROKE} />
          <path d="M 15 38 Q 26 35 38 38 T 61 38 L 61 50 A 7 7 0 0 1 54 57 L 22 57 A 7 7 0 0 1 15 50 Z" fill="#0284c738" />
          <path d="M 15 38 Q 26 35 38 38 T 61 38" fill="none" stroke="#0284c7" strokeWidth={1.5} />
          <path d="M 29 22 L 29 30 M 38 20 L 38 31 M 47 22 L 47 30" fill="none" stroke={color} strokeWidth={1.3} strokeLinecap="round" strokeDasharray="2 2" />
          <text x="23" y="22" fontSize="8.5" fontWeight="700" fill="#b91c1c" fontFamily="monospace">V</text>
          <text x="23" y="51" fontSize="8.5" fontWeight="700" fill="#0369a1" fontFamily="monospace">L</text>
          <line x1="38" y1="4" x2="38" y2="10" stroke={color} strokeWidth={STROKE} />
          <line x1="38" y1="58" x2="38" y2="64" stroke="#0284c7" strokeWidth={STROKE} />
        </svg>
      );

    case "intercooler":
      // Bloc échangeur intermédiaire (Modelica.Fluid / Simscape Heat Exchanger)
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
