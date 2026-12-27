# OpenFLUME en WASM (tesrust) — slice WASM-1

Reproduction de l'interface OpenFLUME dans le navigateur, pilotée par
**tesrust** (port Rust de TESPy, <https://github.com/tiffank1802/tesrust>)
compilé en WebAssembly (`wasm32-unknown-unknown`, zéro dépendance JS).
Aucun appel au backend Python : la résolution tourne dans la page.

## Pièces

| Pièce | Rôle |
|---|---|
| `scripts/build-tesrust-wasm.sh` | Clone tesrust épinglé (`011e105`, v0.3.0), `cargo build --target wasm32-unknown-unknown --release` (défauts purs-Rust, backend **IF97** eau), copie le `.wasm` dans `frontend/public/tesrust.wasm` (non commité). |
| `frontend/src/wasm/tesrust.ts` | Chargeur : instancie le module, parle le protocole mémoire `wasm_in_ptr` / `wasm_solve_json` / `wasm_out_ptr` / `wasm_out_len` de `tesrust::wasm`. |
| `frontend/src/wasm/simpleStage.ts` | Adaptateur : conditions (T_evap, T_cond, Q_evap, eta_is) → JSON réseau tesrust, transcription du réseau de référence backend `simple_stage_ref.py` ; interprétation par l'échelle linéaire de capacité (backend) depuis le débit de référence 1 kg/s. |
| `frontend/src/components/OpenFlumeWasm.tsx` | Coque OpenFLUME : barre d'outils + Run, dock cycles, onglets Model (SVG circuit tesrust) / Setup / Results (points 1–4, COP, puissances). Entrée « OpenFLUME WASM » dans la barre d'actions du Studio. |

## Limites du slice

- **Un seul cycle** : `simple_stage` (eau), backend IF97 pur-Rust de
  tesrust. Les 13 autres topologies restent sur le backend Python
  (Studio / Legacy).
- `wasm_solve_json` ne rapporte que `(m, p, h)` par connexion (pas de
  T, pas de puissances) : COP/puissances sont reconstruits par bilan
  d'énergie + échelle linéaire, comme le backend TESPy.
- Le `.wasm` n'est pas construit dans l'environnement CI/sandbox de
  ce dépôt (pas de toolchain Rust ni de cible wasm32 std) : la page
  affiche alors l'instruction de build au lieu de nombres inventés.
  L'adaptateur et le protocole mémoire sont couverts par tests
  unitaires (`frontend/src/wasm/*.test.ts`).
