/**
 * Palette de commandes OpenFLUME (560 px, niveau modal LAYER_02 sur voile 60 %).
 * Recherche instantanée sur toutes les topologies (y compris C1 TESPy V2 et
 * Ejector expansion), changement de modèle d'éjecteur, onglets et coloration.
 */

import { useEffect, useMemo, useRef, useState } from "react";

import { groupTopologies, isTespyEjectorCycle } from "../../state/cyclesCatalog";
import { useAppStore } from "../../state/store";
import { QUANTITY_LABELS } from "../../state/canvasColor";
import type { QuantityKey } from "../../state/tokens";
import { useWorkspaceStore, type EditorTab } from "../../state/workspaceStore";
import { Icon } from "./Icons";

interface CommandItem {
  id: string;
  label: string;
  category: string;
  hint: string;
  run(): void;
}

export function CommandPalette(): React.JSX.Element | null {
  const open = useWorkspaceStore((s) => s.commandPaletteOpen);
  const setOpen = useWorkspaceStore((s) => s.setCommandPaletteOpen);
  const setActiveTab = useWorkspaceStore((s) => s.setActiveTab);
  const setColorBy = useWorkspaceStore((s) => s.setColorBy);
  const clearSelection = useWorkspaceStore((s) => s.clearSelection);

  const topologies = useAppStore((s) => s.topologies);
  const selectedTopologyId = useAppStore((s) => s.selectedTopologyId);
  const selectTopology = useAppStore((s) => s.selectTopology);
  const setParam = useAppStore((s) => s.setParam);
  const simulateNow = useAppStore((s) => s.simulateNow);
  const resetParams = useAppStore((s) => s.resetParams);

  const [query, setQuery] = useState("");
  const [activeIdx, setActiveIdx] = useState(0);
  const inputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (open) {
      setQuery("");
      setActiveIdx(0);
      window.setTimeout(() => inputRef.current?.focus(), 10);
    }
  }, [open]);

  const commands = useMemo<CommandItem[]>(() => {
    const items: CommandItem[] = [];
    if (selectedTopologyId !== null) {
      items.push({
        id: "cmd-run",
        label: "Run simulation",
        category: "Action",
        hint: "Ctrl+Enter",
        run: () => void simulateNow(),
      });
      items.push({
        id: "cmd-ej-0",
        label: "Switch ejector model → HEM 1D",
        category: "Ejector",
        hint: "ejector_model = 0",
        run: () => {
          setParam("ejector_model", 0);
          void simulateNow();
        },
      });
      items.push({
        id: "cmd-ej-1",
        label: "Switch ejector model → Elbel 0D TESPy (Elbel0DEjector)",
        category: "Ejector",
        hint: "ejector_model = 1",
        run: () => {
          setParam("ejector_model", 1);
          void simulateNow();
        },
      });
      items.push({
        id: "cmd-reset",
        label: "Reset parameters & conditions",
        category: "Action",
        hint: "defaults",
        run: () => {
          resetParams();
          void simulateNow();
        },
      });
    }

    const tabs: { id: EditorTab; label: string }[] = [
      { id: "model", label: "Go to Model canvas" },
      { id: "setup", label: "Go to Setup form" },
      { id: "results", label: "Go to Results dashboard" },
      { id: "compare", label: "Go to Compare cycles" },
      { id: "maps", label: "Go to Selection maps" },
    ];
    for (const t of tabs) {
      items.push({
        id: `tab-${t.id}`,
        label: t.label,
        category: "View",
        hint: t.id,
        run: () => setActiveTab(t.id),
      });
    }

    const quantities: QuantityKey[] = ["P", "T", "m", "x", "none"];
    for (const q of quantities) {
      items.push({
        id: `color-${q}`,
        label: `Colour canvas by: ${QUANTITY_LABELS[q]}`,
        category: "Canvas",
        hint: q,
        run: () => {
          setActiveTab("model");
          setColorBy(q);
        },
      });
    }

    for (const group of groupTopologies(topologies)) {
      for (const spec of group.items) {
        items.push({
          id: `topo-${spec.id}`,
          label: `${spec.id} — ${spec.label}`,
          category: isTespyEjectorCycle(spec.id) ? "TESPy Ejector" : group.label,
          hint: spec.family,
          run: () => {
            clearSelection();
            selectTopology(spec.id);
            setActiveTab("model");
            void simulateNow();
          },
        });
      }
    }
    return items;
  }, [topologies, selectedTopologyId, selectTopology, setParam, simulateNow, resetParams, setActiveTab, setColorBy, clearSelection]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (q === "") return commands;
    return commands.filter(
      (c) =>
        c.label.toLowerCase().includes(q) ||
        c.category.toLowerCase().includes(q) ||
        c.hint.toLowerCase().includes(q),
    );
  }, [commands, query]);

  if (!open) return null;

  const execute = (idx: number): void => {
    const cmd = filtered[idx];
    if (cmd !== undefined) {
      cmd.run();
      setOpen(false);
    }
  };

  return (
    <div className="of-modal-scrim" role="dialog" aria-modal="true" aria-label="Command palette" onClick={() => setOpen(false)}>
      <div className="of-palette" onClick={(e) => e.stopPropagation()}>
        <div className="of-palette-search">
          <Icon name="search" size={15} />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setActiveIdx(0);
            }}
            onKeyDown={(e) => {
              if (e.key === "Escape") setOpen(false);
              else if (e.key === "ArrowDown") {
                e.preventDefault();
                setActiveIdx((i) => Math.min(i + 1, Math.max(0, filtered.length - 1)));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setActiveIdx((i) => Math.max(i - 1, 0));
              } else if (e.key === "Enter") {
                e.preventDefault();
                execute(activeIdx);
              }
            }}
            placeholder="Type a command, cycle name, or ejector model…"
          />
        </div>
        <div className="of-palette-list">
          {filtered.length === 0 ? (
            <div className="of-palette-empty">No matching commands</div>
          ) : (
            filtered.map((cmd, idx) => (
              <button
                key={cmd.id}
                type="button"
                className={idx === activeIdx ? "of-palette-row selected" : "of-palette-row"}
                onMouseEnter={() => setActiveIdx(idx)}
                onClick={() => execute(idx)}
              >
                <span className="of-palette-label">{cmd.label}</span>
                <span className="of-palette-hint">{cmd.category} · {cmd.hint}</span>
              </button>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
