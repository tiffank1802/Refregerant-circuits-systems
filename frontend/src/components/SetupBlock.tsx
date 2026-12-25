/**
 * Bloc repliable nommé de la colonne de réglage du Studio (accordéon).
 *
 * Ouverture/fermeture animée par les jetons de mouvement partagés
 * (``--motion-duration`` / ``--motion-easing`` dans styles.css,
 * annulés sous ``prefers-reduced-motion``) ; l'état ouvert/fermé est
 * mémorisé par identifiant de bloc dans ``localStorage``. Un bloc
 * fermé peut porter un badge (erreurs ou contraintes manquantes)
 * pour signaler ce qu'il masque. En-tête bouton natif : clavier et
 * ARIA (``aria-expanded``/``aria-controls``) sans logique custom.
 */

import { useId, useState, type ReactNode } from "react";

export type SetupBadgeTone = "error" | "missing";

export interface SetupBadge {
  tone: SetupBadgeTone;
  label: string;
}

interface SetupBlockProps {
  /** Identifiant stable : clé de mémorisation locale (``studio.setupBlock.<id>``). */
  id: string;
  title: string;
  badge?: SetupBadge | null;
  defaultOpen?: boolean;
  children: ReactNode;
}

const STORAGE_PREFIX = "studio.setupBlock.";

function initialOpen(id: string, defaultOpen: boolean): boolean {
  try {
    const stored = window.localStorage.getItem(STORAGE_PREFIX + id);
    if (stored === "open") return true;
    if (stored === "closed") return false;
  } catch {
    // Stockage indisponible (navigation privée…) : défaut du bloc.
  }
  return defaultOpen;
}

export function SetupBlock({
  id,
  title,
  badge = null,
  defaultOpen = true,
  children,
}: SetupBlockProps): React.JSX.Element {
  const [open, setOpen] = useState<boolean>(() => initialOpen(id, defaultOpen));
  const headerId = useId();
  const bodyId = `${headerId}-body`;
  const toggle = (): void => {
    const next = !open;
    setOpen(next);
    try {
      window.localStorage.setItem(STORAGE_PREFIX + id, next ? "open" : "closed");
    } catch {
      // Mémorisation best-effort uniquement.
    }
  };
  return (
    <section className={open ? "studio-block is-open" : "studio-block is-closed"}>
      <button
        type="button"
        id={headerId}
        className="studio-block-head"
        aria-expanded={open}
        aria-controls={bodyId}
        onClick={toggle}
      >
        <span className={open ? "studio-block-chevron" : "studio-block-chevron is-closed"} aria-hidden="true">
          ▾
        </span>
        <span className="studio-block-title">{title}</span>
        {badge !== null ? (
          <span className={`studio-block-badge is-${badge.tone}`}>{badge.label}</span>
        ) : null}
      </button>
      <div id={bodyId} role="region" aria-labelledby={headerId} className="studio-block-body">
        <div className="studio-block-body-inner">{children}</div>
      </div>
    </section>
  );
}
