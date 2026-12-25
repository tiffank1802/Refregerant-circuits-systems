/**
 * Jeu d'icônes vectorielles 16 px (trait 1.5 px) cohérent avec OpenFLUME.
 */

export interface IconProps {
  name:
    | "play"
    | "model"
    | "setup"
    | "results"
    | "compare"
    | "maps"
    | "studio"
    | "save"
    | "load"
    | "reset"
    | "sidebar"
    | "inspector"
    | "command"
    | "search"
    | "zoomIn"
    | "zoomOut"
    | "fit"
    | "grid"
    | "label"
    | "chevronDown"
    | "chevronRight"
    | "close"
    | "expand"
    | "refresh"
    | "ejector"
    | "info"
    | "warning"
    | "error"
    | "check";
  size?: number;
}

export function Icon({ name, size = 15 }: IconProps): React.JSX.Element {
  const common = {
    width: size,
    height: size,
    viewBox: "0 0 16 16",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.4,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
  };

  switch (name) {
    case "play":
      return (
        <svg width={size} height={size} viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
          <path d="M4.25 2.6a.6.6 0 0 1 .92-.5l7.5 5.4a.6.6 0 0 1 0 1l-7.5 5.4a.6.6 0 0 1-.92-.5V2.6Z" />
        </svg>
      );
    case "model":
      return (
        <svg {...common}>
          <circle cx="4" cy="8" r="2" />
          <circle cx="12" cy="4.5" r="1.7" />
          <circle cx="12" cy="11.5" r="1.7" />
          <path d="M6 7.6 10.3 4.8M6 8.4l4.3 2.8" />
        </svg>
      );
    case "setup":
      return (
        <svg {...common}>
          <path d="M2.5 4h11M2.5 8h11M2.5 12h11" />
          <circle cx="5.5" cy="4" r="1.4" fill="currentColor" stroke="none" />
          <circle cx="10.5" cy="8" r="1.4" fill="currentColor" stroke="none" />
          <circle cx="6.5" cy="12" r="1.4" fill="currentColor" stroke="none" />
        </svg>
      );
    case "results":
      return (
        <svg {...common}>
          <path d="M2.5 13.5h11" />
          <path d="M3.5 11.5l3-3.5 2.5 2 3.5-5" />
        </svg>
      );
    case "compare":
      return (
        <svg {...common}>
          <rect x="2.2" y="3" width="4.5" height="10" rx="1" />
          <rect x="9.3" y="3" width="4.5" height="10" rx="1" />
        </svg>
      );
    case "studio":
      return (
        <svg {...common}>
          <rect x="2.2" y="2.2" width="4.4" height="4.4" rx="1" />
          <rect x="9.4" y="9.4" width="4.4" height="4.4" rx="1" />
          <path d="M6.6 4.4h3.4v5" />
        </svg>
      );
    case "maps":
      return (
        <svg {...common}>
          <rect x="2.2" y="2.2" width="11.6" height="11.6" rx="1.5" />
          <path d="M2.2 6.5h11.6M2.2 10.2h11.6M6.2 2.2v11.6M10 2.2v11.6" />
        </svg>
      );
    case "save":
      return (
        <svg {...common}>
          <path d="M3 2.5h8.2L13.5 5v8.5a.5.5 0 0 1-.5.5H3a.5.5 0 0 1-.5-.5V3a.5.5 0 0 1 .5-.5Z" />
          <path d="M5 2.5v3.2h5V2.5M5 13.5V9h6v4.5" />
        </svg>
      );
    case "load":
      return (
        <svg {...common}>
          <path d="M2 12.5V4a1 1 0 0 1 1-1h3.2l1.4 1.5H13a1 1 0 0 1 1 1v7a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1Z" />
        </svg>
      );
    case "reset":
      return (
        <svg {...common}>
          <path d="M3.2 6.2A5 5 0 1 1 3.5 11" />
          <path d="M2.5 3.5v3h3" />
        </svg>
      );
    case "sidebar":
      return (
        <svg {...common}>
          <rect x="2" y="2.8" width="12" height="10.4" rx="1.4" />
          <path d="M6 2.8v10.4" />
        </svg>
      );
    case "inspector":
      return (
        <svg {...common}>
          <rect x="2" y="2.8" width="12" height="10.4" rx="1.4" />
          <path d="M10 2.8v10.4" />
        </svg>
      );
    case "command":
      return (
        <svg {...common}>
          <path d="M5.5 2.5a1.5 1.5 0 1 0 0 3h5a1.5 1.5 0 1 0 0-3v8a1.5 1.5 0 1 0 0-3h-5a1.5 1.5 0 1 0 0 3v-8Z" />
        </svg>
      );
    case "search":
      return (
        <svg {...common}>
          <circle cx="7" cy="7" r="4.2" />
          <path d="M10.2 10.2 13.5 13.5" />
        </svg>
      );
    case "zoomIn":
      return (
        <svg {...common}>
          <circle cx="7" cy="7" r="4.2" />
          <path d="M7 5.2v3.6M5.2 7h3.6M10.2 10.2 13.5 13.5" />
        </svg>
      );
    case "zoomOut":
      return (
        <svg {...common}>
          <circle cx="7" cy="7" r="4.2" />
          <path d="M5.2 7h3.6M10.2 10.2 13.5 13.5" />
        </svg>
      );
    case "fit":
      return (
        <svg {...common}>
          <path d="M2.5 5.5V2.5h3M10.5 2.5h3v3M13.5 10.5v3h-3M5.5 13.5h-3v-3" />
        </svg>
      );
    case "grid":
      return (
        <svg {...common}>
          <rect x="2.2" y="2.2" width="11.6" height="11.6" rx="1.2" />
          <path d="M2.2 8h11.6M8 2.2v11.6" />
        </svg>
      );
    case "label":
      return (
        <svg {...common}>
          <path d="M3 12.5 7.5 3l4.5 9.5M4.6 9.5h5.8" />
        </svg>
      );
    case "chevronDown":
      return (
        <svg {...common}>
          <path d="M4 6.2 8 10.2l4-4" />
        </svg>
      );
    case "chevronRight":
      return (
        <svg {...common}>
          <path d="M6.2 4l4 4-4 4" />
        </svg>
      );
    case "close":
      return (
        <svg {...common}>
          <path d="M4 4l8 8M12 4l-8 8" />
        </svg>
      );
    case "expand":
      return (
        <svg {...common}>
          <path d="M9.5 2.5h4v4M13.5 2.5l-4.2 4.2M6.5 13.5h-4v-4M2.5 13.5l4.2-4.2" />
        </svg>
      );
    case "refresh":
      return (
        <svg {...common}>
          <path d="M13 8a5 5 0 1 1-1.4-3.5" />
          <path d="M13.2 2.5v3h-3" />
        </svg>
      );
    case "ejector":
      return (
        <svg {...common}>
          <path d="M2 4.5 7 6.8h2L14 4.5v7L9 9.2H7L2 11.5Z" />
        </svg>
      );
    case "info":
      return (
        <svg {...common}>
          <circle cx="8" cy="8" r="5.8" />
          <path d="M8 7.2v3.6M8 5.2h.01" />
        </svg>
      );
    case "warning":
      return (
        <svg {...common}>
          <path d="M8 2.4 14 13H2L8 2.4Z" />
          <path d="M8 6.5v2.8M8 11.2h.01" />
        </svg>
      );
    case "error":
      return (
        <svg {...common}>
          <circle cx="8" cy="8" r="5.8" />
          <path d="M8 5.2v3.4M8 10.8h.01" />
        </svg>
      );
    case "check":
      return (
        <svg {...common}>
          <circle cx="8" cy="8" r="5.8" />
          <path d="M5.5 8.2l1.8 1.8 3.4-3.8" />
        </svg>
      );
  }
}
