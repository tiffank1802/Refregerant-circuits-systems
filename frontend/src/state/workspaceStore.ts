/**
 * État de l'espace de travail IDE OpenFLUME (onglets, docks, sélection canvas,
 * coloration par grandeur, historique de session et palette de commandes).
 */

import { create } from "zustand";

import type { QuantityKey } from "./tokens";

export type EditorTab = "model" | "setup" | "results" | "compare" | "maps" | "studio";
export type LeftDockTab = "outline" | "cycles";
export type ResultsDockView = "ph" | "ts" | "states" | "criteria";

export interface RunHistoryEntry {
  runNumber: number;
  topologyId: string;
  label: string;
  status: string;
  cop: number | null;
  ejectorBadge: string | null;
  timestamp: string;
}

export interface WorkspaceState {
  activeTab: EditorTab;
  leftDockOpen: boolean;
  leftDockTab: LeftDockTab;
  inspectorOpen: boolean;
  resultsDockOpen: boolean;
  resultsDockHeight: number;
  resultsDockView: ResultsDockView;
  selectedNodeId: string | null;
  selectedEdgeId: string | null;
  selectedStateRole: string | null;
  colorBy: QuantityKey;
  logScale: boolean;
  showCanvasLabels: boolean;
  showGrid: boolean;
  commandPaletteOpen: boolean;
  runHistory: RunHistoryEntry[];

  setActiveTab(tab: EditorTab): void;
  setLeftDockOpen(open: boolean): void;
  setLeftDockTab(tab: LeftDockTab): void;
  setInspectorOpen(open: boolean): void;
  setResultsDockOpen(open: boolean): void;
  setResultsDockHeight(height: number): void;
  setResultsDockView(view: ResultsDockView): void;
  selectNode(nodeId: string | null): void;
  selectEdge(edgeId: string | null): void;
  selectStateRole(role: string | null): void;
  clearSelection(): void;
  setColorBy(quantity: QuantityKey): void;
  setLogScale(logScale: boolean): void;
  setShowCanvasLabels(show: boolean): void;
  setShowGrid(show: boolean): void;
  setCommandPaletteOpen(open: boolean): void;
  pushRunHistory(entry: RunHistoryEntry): void;
}

export const useWorkspaceStore = create<WorkspaceState>((set) => ({
  activeTab: "model",
  leftDockOpen: true,
  leftDockTab: "outline",
  inspectorOpen: true,
  resultsDockOpen: true,
  resultsDockHeight: 228,
  resultsDockView: "ph",
  selectedNodeId: null,
  selectedEdgeId: null,
  selectedStateRole: null,
  colorBy: "P",
  logScale: true,
  showCanvasLabels: true,
  showGrid: true,
  commandPaletteOpen: false,
  runHistory: [],

  setActiveTab: (activeTab) => set({ activeTab }),
  setLeftDockOpen: (leftDockOpen) => set({ leftDockOpen }),
  setLeftDockTab: (leftDockTab) => set({ leftDockTab, leftDockOpen: true }),
  setInspectorOpen: (inspectorOpen) => set({ inspectorOpen }),
  setResultsDockOpen: (resultsDockOpen) => set({ resultsDockOpen }),
  setResultsDockHeight: (resultsDockHeight) =>
    set({ resultsDockHeight: Math.max(140, Math.min(420, resultsDockHeight)) }),
  setResultsDockView: (resultsDockView) => set({ resultsDockView, resultsDockOpen: true }),
  selectNode: (selectedNodeId) =>
    set({ selectedNodeId, selectedEdgeId: null, selectedStateRole: null, inspectorOpen: true }),
  selectEdge: (selectedEdgeId) =>
    set({ selectedEdgeId, selectedNodeId: null, selectedStateRole: null, inspectorOpen: true }),
  selectStateRole: (selectedStateRole) => set({ selectedStateRole }),
  clearSelection: () =>
    set({ selectedNodeId: null, selectedEdgeId: null, selectedStateRole: null }),
  setColorBy: (colorBy) =>
    set({
      colorBy,
      logScale: colorBy === "P",
    }),
  setLogScale: (logScale) => set({ logScale }),
  setShowCanvasLabels: (showCanvasLabels) => set({ showCanvasLabels }),
  setShowGrid: (showGrid) => set({ showGrid }),
  setCommandPaletteOpen: (commandPaletteOpen) => set({ commandPaletteOpen }),
  pushRunHistory: (entry) =>
    set((state) => ({ runHistory: [entry, ...state.runHistory].slice(0, 6) })),
}));
