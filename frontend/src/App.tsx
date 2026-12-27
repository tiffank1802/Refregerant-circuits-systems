/**
 * Point d'entrée : le Studio par défaut (pleine hauteur, barre
 * supérieure modèle/fluide/Solve/statut). Deux entrées secondaires
 * depuis la barre d'actions sur le canvas :
 * - « Legacy… » : la coque historique (`LegacyApp`) qui héberge la
 *   page Compare et les cycles sans template Studio ;
 * - « OpenFLUME WASM » : la reproduction WASM (`OpenFlumeWasm`)
 *   pilotée par le solveur tesrust compilé en WebAssembly.
 */

import { useState } from "react";

import { LegacyApp } from "./components/LegacyApp";
import { OpenFlumeWasm } from "./components/OpenFlumeWasm";
import { StudioPage } from "./components/StudioPage";
import { useAppStore } from "./state/store";
import "./styles.css";

type EntryMode = "studio" | "legacy" | "wasm";

export function App() {
  const client = useAppStore((s) => s.client);
  const [mode, setMode] = useState<EntryMode>("studio");
  return (
    <div className="lot2-entry">
      {mode === "legacy" ? (
        <LegacyApp onExitStudio={() => setMode("studio")} />
      ) : mode === "wasm" ? (
        <OpenFlumeWasm onExit={() => setMode("studio")} />
      ) : (
        <StudioPage
          client={client}
          onOpenLegacy={() => setMode("legacy")}
          onOpenWasm={() => setMode("wasm")}
        />
      )}
    </div>
  );
}
