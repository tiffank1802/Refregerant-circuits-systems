/**
 * Point d'entrée unique : le Studio (modélisateur TESPy générique),
 * pleine hauteur, barre supérieure modèle/fluide/Solve/statut.
 *
 * Les vues historiques OpenFLUME (onglets Model/Setup/Results/
 * Compare/Maps, docks latéraux, palette de commandes, barre de
 * statut) restent dans le dépôt mais ne sont plus rendues :
 * masquées, pas supprimées — leur code et leurs tests sont intacts.
 */

import { StudioPage } from "./components/StudioPage";
import { useAppStore } from "./state/store";
import "./styles.css";

export function App() {
  const client = useAppStore((s) => s.client);
  return (
    <div className="lot2-entry">
      <StudioPage client={client} />
    </div>
  );
}
