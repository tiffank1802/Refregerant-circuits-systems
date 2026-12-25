# Interface type OpenFLUME — correspondance et écarts assumés

Ce document cartographie l'éditeur d'[OpenFLUME](https://github.com/OpenFLUME/OpenFLUME)
(cloné hors dépôt en lecture seule, licence MIT, commit consulté) vers notre
frontend React/TypeScript connecté au backend FastAPI/TESPy, conformément aux
directives de [`PROJETS_OPEN_SOURCE.md`](PROJETS_OPEN_SOURCE.md) et
[`RECOMMANDATION_TESPY.md`](RECOMMANDATION_TESPY.md).

L'application Rust/WebAssembly d'OpenFLUME n'est pas greffée et son solveur
n'est pas utilisé pour nos COP : nous reprenons fidèlement sa **structure**, ses
**tokens visuels sombres** et son **workflow d'interface** (`Model`, `Setup`,
`Results`, inspecteur, dock de résultats, barre d'outils et barre de statut),
réimplémentés dans `frontend/src/`.

## 1. Tableau de correspondance « motif OpenFLUME → composant React/TypeScript »

| Motif OpenFLUME (`crates/app/src/ui/`) | Composant chez nous (`frontend/src/`) | Écart assumé (justification en une ligne) |
|---|---|---|
| Design system sombre iOS sur structure Carbon (`ui/tokens.rs`, `ui/theme.rs`, `docs/dev/design-system.md`) | `styles/openflumeTokens.css` | Copie des rôles de couleur (élévations `#000000`/`#1c1c1e`/`#2c2c2e`/`#3a3a3c`, accent `#197cb4`, typographie 13 px, contrôles 24/32 px) avec mention MIT d'OpenFLUME ; thème sombre unique. |
| Barre d'outils supérieure 32 px + nom de modèle + `▶ Run` (`ui/app.rs::toolbar`, `run_controls`) | `components/openflume/TopToolbar.tsx` | `▶ Run` déclenche `POST /api/v1/simulate` côté FastAPI/TESPy au lieu du solveur WASM local ; actions Nouveau/Charger/Sauvegarder JSON préservées. |
| Dock gauche `Parts / Outline` (`ui/app.rs::left_dock`, `ui/outline.rs`) | `components/openflume/LeftOutlineDock.tsx` | Mode `Outline` liste le circuit servi par le backend (conditions, composants dont l'éjecteur, points d'état, arêtes, runs sauvegardés) et le mode `Circuit` liste les topologies du registre `TOPOLOGIES` (phase A, règle n°13). |
| Onglets d'espace de travail `Model / Setup / Sweep / Results` (`state/workspace.rs`, `ui/app.rs::tabs`) | `components/openflume/WorkspaceTabs.tsx` | Onglets `Model`, `Setup`, `Results`, `Compare`, `Maps` : nos cartes hors ligne de sélection (`GET /maps`) et la comparaison multi-cycles (`POST /compare`) restent accessibles dans la même coquille. |
| En-tête de canvas : `Fluid`, `Mode`, sélecteur `Couleur: …` + légende dégradé (`ui/canvas/header.rs`, `result_panels.rs`) | `components/openflume/CanvasHeader.tsx` | `Fluid` est fixé à `Water (R718)` (fluide unique du projet) ; `Couleur` colore le graphe backend par Pression (échelle log), Température, Enthalpie, Entropie, Titre ou Débit massique avec dégradés viridis / cool-warm / magma. |
| Canvas quadrillé noir avec symboles et coloration par grandeur (`ui/canvas/`) | `components/GraphCanvas.tsx` + `state/colormap.ts` | Rend uniquement le graphe renvoyé par l'API (`GraphOut`, règle n°13) via `@xyflow/react` ; aucune géométrie de circuit n'est codée en dur. |
| Dock `Results` repliable sous le canvas (`ui/results/dock.rs`) | `components/openflume/ResultsDock.tsx` | Affiche sous le canvas soit le profil le long des points d'état (P log, T, h, s, x, ṁ) soit les diagrammes thermodynamiques `p-h` et `T-s`, sans jamais afficher de nombre si `status != "ok"` (règle n°14). |
| Inspecteur droit (`Node · Tank`, `Branch · Orifice`, `ui/inspector/`) | `components/openflume/RightInspector.tsx` | Adapte les sections `Identity`, `Parameters` (avec unité à droite et badge `illustrative`), `Results` et `Ejector details` pour le composant sélectionné ou le point d'état sélectionné ; respecte la règle n°14. |
| Vue `Setup` à sous-onglets horizontaux (`ui/setup/mod.rs`, `ui/form.rs`) | `components/openflume/SetupView.tsx` | Sous-onglets `Conditions`, `Components` (dont sélecteur `ejector_model` TESPy/Elbel0D/HEM), `Solver` (mode/sélecteur), `Units` (conversions centralisées dans `src/units.ts`, règle n°15), `Criteria`. |
| Vue `Results` complète (`ui/results/mod.rs`, `plots.rs`, `tables.rs`, `history.rs`) | `components/openflume/ResultsView.tsx` | Profils le long du circuit (axe 1..N, règle n°11) superposables, tableau des points d'état, puissances/débits par composant, COP avec sa base (`cop_basis`, jamais classé entre bases différentes, règle n°12), détails éjecteur (`w`, `p_d`) et historique de runs comparables. |
| Barre de statut inférieure 24 px (`ui/app.rs::status_bar`) | `components/openflume/StatusBar.tsx` | Affiche le statut physique (`ok`, `not_converged`, `infeasible`, `out_of_domain`) avec sa raison au survol, le nombre d'avertissements, le fluide et le modèle d'éjecteur actif à gauche, l'état de sauvegarde et les unités SI/d'affichage à droite. |

## 2. Composant éjecteur branché dans l'interface OpenFLUME

Deux intégrations backend et interface sont branchées dans cette version.
Convention unifiée, identique dans tous les cycles (y compris le défaut) :
`ejector_model = 0` désigne `hem_constant_pressure` (HEM 1D à mélange à
pression constante, défaut partout) et `ejector_model = 1` désigne `elbel_0d`
(Elbel 0D TESPy) :

1. **Cycle de détente à éjecteur (`ejector_expansion`) avec choix du composant éjecteur** :
   - `ejector_model = 0` : `HEM 1D à mélange à pression constante` (comportement historique inchangé, verrouillé par les goldens).
   - `ejector_model = 1` : `Elbel 0D TESPy (Elbel0DEjector)` — corrélation 0D d'Elbel en forme produit avec garde de seconde loi, paramétrée par `eta_elbel`.
2. **Cycle C1 précompression TESPy V2 (`c1_return_pump_tespy`)** :
   - Enregistré dans `TOPOLOGIES` et servi avec son graphe complet (éjecteur à deux entrées primaire/secondaire, séparateur, compresseur, pompe motrice, pompe de retour, condenseur, détendeur, évaporateur).
   - Sélecteur d'éjecteur TESPy branché sur `TESPY_EJECTOR_COMPONENTS` :
     - `ejector_model = 0` : `HEM 1D à mélange à pression constante (TESPy)` (`eta_nozzle`, `eta_mix`, `eta_diffuser`) ;
     - `ejector_model = 1` : `Elbel 0D TESPy (Elbel0DEjector)` (rendement `eta_elbel`).
   - Les profils pression/température/enthalpie/entropie/titre/débit le long du circuit rendent immédiatement lisibles la détente dans l'éjecteur, la remontée de pression dans le diffuseur, la séparation et la compression.

## 3. Tokens visuels repris d'OpenFLUME (MIT)

Les valeurs de couleurs et de dimensions suivantes sont reprises du système de
design d'OpenFLUME (`docs/dev/design-system.md`, licence MIT) et adaptées en
variables CSS dans `frontend/src/styles/openflumeTokens.css` :

- **Élévations sombres iOS** : `background` `#000000` (canvas, zones centrales),
  `layer-01` `#1c1c1e` (barre d'outils, docks, barre de statut),
  `layer-02` `#2c2c2e` (contrôles flottants, cartes),
  `layer-03` `#3a3a3c` (menus, infobulles), champs `rgba(118, 118, 128, 0.24)`.
- **Accent principal** : `#197cb4` (bouton primaire), `#006aa1` (survol),
  `#005884` (ligne sélectionnée), `#59b1ed` (halo de sélection sur canvas),
  `#c3e5ff` (focus clavier).
- **Textes** : principal `#ffffff`, secondaire `rgba(235, 235, 245, 0.60)`,
  auxiliaire `rgba(235, 235, 245, 0.30)`, séparateurs `rgba(84, 84, 88, 0.60)`.
- **Statuts iOS** : succès `#30d158`, avertissement `#ffd600`, attention
  `#ff9230`, erreur `#ff4245` / `#ff6165`.
- **Typographie et densité** : police système 13 px (chiffres tabulaires),
  libellés 12 px, hauteurs de barres et contrôles strictement fixées à 24 px
  et 32 px, rayons 4 px (contrôles) et 6 px (surfaces).
- **Palettes de couleurs (CVD-friendly)** :
  - Magnitude (pression en échelle log, débit) : `viridis` sur `[0.15, 1.0]` ;
  - Température : `cool-warm` lissé (Moreland) ;
  - Titre vapeur : `magma` sur `[0.25, 0.98]`.
