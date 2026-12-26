/**
 * Point d'entrée : le Studio par défaut (pleine hauteur, barre
 * supérieure modèle/fluide/Solve/statut). L'entrée « Legacy… » de la
 * barre d'actions sur le canvas ouvre la coque historique
 * (`LegacyApp`) qui héberge la page Compare et les cycles sans
 * template Studio, en attendant leur portage.
 */

import { useState } from "react";

import { LegacyApp } from "./components/LegacyApp";
import { StudioPage } from "./components/StudioPage";
import { useAppStore } from "./state/store";
import "./styles.css";

export function App() {
  const client = useAppStore((s) => s.client);
  const [legacy, setLegacy] = useState(false);
  return (
    <div className="lot2-entry">
      {legacy ? (
        <LegacyApp onExitStudio={() => setLegacy(false)} />
      ) : (
        <StudioPage client={client} onOpenLegacy={() => setLegacy(true)} />
      )}
    </div>
  );
}
