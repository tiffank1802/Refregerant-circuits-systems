/**
 * Table résultat du Studio dans l'esprit d'Apple Numbers : ligne
 * d'en-tête ombrée, bordures fines, nombres alignés à droite avec
 * unités dans les en-têtes, chiffres significatifs constants (6) et
 * séparateur décimal de la locale du navigateur. Sélection de
 * cellules au pointeur ou au clavier (flèches + Maj), copie TSV
 * (Ctrl/Cmd+C ou bouton). Valeur absente : « — ». Les valeurs ne
 * sont rendues que pour une résolution ``ok`` (décidé par l'appelant).
 */

import { useMemo, useRef, useState } from "react";

export interface StudioColumn {
  key: string;
  header: string;
  unit?: string;
  numeric: boolean;
}

export interface StudioRow {
  id: string;
  label: string;
  values: Record<string, number | string | null>;
}

interface Selection {
  anchorRow: number;
  anchorCol: number;
  focusRow: number;
  focusCol: number;
}

const MAX_SIGNIFICANT = 6;

function locale(): string {
  return typeof navigator !== "undefined" && navigator.language ? navigator.language : "fr-FR";
}

/** Nombre formaté pour l'affichage (locale, 6 chiffres significatifs). */
export function formatStudioNumber(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "—";
  return new Intl.NumberFormat(locale(), {
    maximumSignificantDigits: MAX_SIGNIFICANT,
    minimumSignificantDigits: 1,
  }).format(value);
}

/** Nombre formaté pour la copie (même décimale, sans séparateur de milliers). */
function formatForCopy(value: number | string | null): string {
  if (typeof value === "number") {
    if (!Number.isFinite(value)) return "—";
    return new Intl.NumberFormat(locale(), {
      maximumSignificantDigits: MAX_SIGNIFICANT,
      minimumSignificantDigits: 1,
      useGrouping: false,
    }).format(value);
  }
  return value ?? "—";
}

function cellText(row: StudioRow, key: string): string {
  return formatForCopy(row.values[key] ?? null);
}

interface StudioTableProps {
  caption: string;
  firstColumnHeader: string;
  columns: StudioColumn[];
  rows: StudioRow[];
}

export function StudioTable({
  caption,
  firstColumnHeader,
  columns,
  rows,
}: StudioTableProps): React.JSX.Element {
  const [selection, setSelection] = useState<Selection | null>(null);
  const draggingRef = useRef(false);
  const skippingFocusRef = useRef(false);
  const tableRef = useRef<HTMLTableElement | null>(null);

  const rect = useMemo(() => {
    if (selection === null) return null;
    return {
      r0: Math.min(selection.anchorRow, selection.focusRow),
      r1: Math.max(selection.anchorRow, selection.focusRow),
      c0: Math.min(selection.anchorCol, selection.focusCol),
      c1: Math.max(selection.anchorCol, selection.focusCol),
    };
  }, [selection]);

  const selectedCount =
    rect === null ? 0 : (rect.r1 - rect.r0 + 1) * (rect.c1 - rect.c0 + 1);

  const copySelection = (): void => {
    if (rect === null) return;
    const keys = columns.map((column) => column.key);
    const lines: string[] = [];
    for (let r = rect.r0; r <= rect.r1; r += 1) {
      const row = rows[r];
      if (row === undefined) continue;
      const cells: string[] = [];
      for (let c = rect.c0; c <= rect.c1; c += 1) {
        cells.push(c === 0 ? row.label : cellText(row, keys[c - 1] as string));
      }
      lines.push(cells.join("\t"));
    }
    const text = lines.join("\n");
    if (typeof navigator !== "undefined" && navigator.clipboard) {
      void navigator.clipboard.writeText(text).catch(() => undefined);
    }
  };

  const focusCell = (rowIndex: number, colIndex: number): void => {
    const cell = tableRef.current?.querySelector<HTMLElement>(
      `[data-row="${rowIndex}"][data-col="${colIndex}"]`,
    );
    cell?.focus();
  };

  const onCellPointerDown = (rowIndex: number, colIndex: number): void => {
    draggingRef.current = true;
    setSelection({ anchorRow: rowIndex, anchorCol: colIndex, focusRow: rowIndex, focusCol: colIndex });
  };

  const onCellFocus = (rowIndex: number, colIndex: number): void => {
    if (skippingFocusRef.current) {
      skippingFocusRef.current = false;
      return;
    }
    if (!draggingRef.current) {
      setSelection({ anchorRow: rowIndex, anchorCol: colIndex, focusRow: rowIndex, focusCol: colIndex });
    }
  };

  const onCellPointerEnter = (rowIndex: number, colIndex: number): void => {
    if (!draggingRef.current) return;
    setSelection((previous) =>
      previous === null
        ? previous
        : { ...previous, focusRow: rowIndex, focusCol: colIndex },
    );
  };

  const onKeyDown = (event: React.KeyboardEvent): void => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "c") {
      event.preventDefault();
      copySelection();
      return;
    }
    if (selection === null) return;
    const totalCols = columns.length + 1;
    let { focusRow, focusCol } = selection;
    let handled = true;
    if (event.key === "ArrowDown") focusRow += 1;
    else if (event.key === "ArrowUp") focusRow -= 1;
    else if (event.key === "ArrowRight") focusCol += 1;
    else if (event.key === "ArrowLeft") focusCol -= 1;
    else handled = false;
    if (!handled) return;
    event.preventDefault();
    focusRow = Math.min(Math.max(focusRow, 0), rows.length - 1);
    focusCol = Math.min(Math.max(focusCol, 0), totalCols - 1);
    if (!event.shiftKey) {
      setSelection({ anchorRow: focusRow, anchorCol: focusCol, focusRow, focusCol });
    } else {
      setSelection({ ...selection, focusRow, focusCol });
    }
    skippingFocusRef.current = true;
    focusCell(focusRow, focusCol);
  };

  const isSelected = (rowIndex: number, colIndex: number): boolean =>
    rect !== null &&
    rowIndex >= rect.r0 &&
    rowIndex <= rect.r1 &&
    colIndex >= rect.c0 &&
    colIndex <= rect.c1;

  return (
    <div className="studio-table-block">
      <div className="studio-table-bar">
        <span className="studio-sub-title">{caption}</span>
        <span className="studio-muted">
          {selectedCount > 0
            ? `${selectedCount} cell${selectedCount > 1 ? "s" : ""} selected — Ctrl+C to copy`
            : "Click a cell to select"}
        </span>
        <button
          type="button"
          className="of-btn-secondary"
          disabled={rect === null}
          onClick={copySelection}
        >
          Copy
        </button>
      </div>
      <div className="studio-table-wrap">
        <table
          ref={tableRef}
          className="studio-table"
          onKeyDown={onKeyDown}
          onPointerUp={() => {
            draggingRef.current = false;
          }}
        >
          <thead>
            <tr>
              <th className="studio-table-label-head">{firstColumnHeader}</th>
              {columns.map((column) => (
                <th key={column.key} className={column.numeric ? "num" : undefined}>
                  {column.header}
                  {column.unit ? ` [${column.unit}]` : ""}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, rowIndex) => (
              <tr key={row.id}>
                <td
                  className={`studio-mono studio-table-label${isSelected(rowIndex, 0) ? " is-selected" : ""}`}
                  data-row={rowIndex}
                  data-col={0}
                  tabIndex={selection?.focusRow === rowIndex && selection.focusCol === 0 ? 0 : -1}
                  onPointerDown={() => onCellPointerDown(rowIndex, 0)}
                  onPointerEnter={() => onCellPointerEnter(rowIndex, 0)}
                  onFocus={() => onCellFocus(rowIndex, 0)}
                >
                  {row.label}
                </td>
                {columns.map((column, columnIndex) => {
                  const colIndex = columnIndex + 1;
                  const value = row.values[column.key];
                  return (
                    <td
                      key={column.key}
                      className={[
                        column.numeric ? "num" : "",
                        isSelected(rowIndex, colIndex) ? "is-selected" : "",
                      ]
                        .filter((name) => name !== "")
                        .join(" ")}
                      data-row={rowIndex}
                      data-col={colIndex}
                      tabIndex={
                        selection?.focusRow === rowIndex && selection.focusCol === colIndex ? 0 : -1
                      }
                      onPointerDown={() => onCellPointerDown(rowIndex, colIndex)}
                      onPointerEnter={() => onCellPointerEnter(rowIndex, colIndex)}
                      onFocus={() => onCellFocus(rowIndex, colIndex)}
                    >
                      {typeof value === "number" ? formatStudioNumber(value) : (value ?? "—")}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
