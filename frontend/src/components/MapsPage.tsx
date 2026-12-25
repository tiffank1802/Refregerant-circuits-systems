/**
 * Page Cartes de sélection en thème sombre OpenFLUME (fond #000000, cartes
 * LAYER_01). Découpée avec mapHelpers.ts pour respecter <300 lignes/fichier.
 */

import { useEffect, useState } from "react";

import type { CycleClient, MapIndexOut } from "../api/client";
import { asMatrix, asRecord, extractNumericRange, provenanceRows, winnerHue } from "./mapHelpers";

export interface MapsPageProps {
  client: CycleClient;
}

export function MapsPage({ client }: MapsPageProps): React.JSX.Element {
  const [mapsIndex, setMapsIndex] = useState<MapIndexOut | null>(null);
  const [selectedMapName, setSelectedMapName] = useState<string | null>(null);
  const [selectedMatrixKey, setSelectedMatrixKey] = useState<string>("winner");
  const [rawRecord, setRawRecord] = useState<Record<string, unknown> | null>(null);
  const [loadingMap, setLoadingMap] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setError(null);
    client
      .getMaps()
      .then((index) => {
        if (!active) return;
        setMapsIndex(index);
        if (index.maps_dir_exists && index.maps.length > 0 && index.maps[0]) {
          setSelectedMapName(index.maps[0].name);
        }
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load maps");
      });
    return () => { active = false; };
  }, [client]);

  useEffect(() => {
    if (selectedMapName === null) return;
    let active = true;
    setLoadingMap(true);
    setError(null);
    client
      .getMap(selectedMapName)
      .then((raw) => {
        if (!active) return;
        const rec = asRecord(raw);
        if (!rec) { setError("Map JSON has no recognizable structure"); return; }
        setRawRecord(rec);
        for (const k of ["winner", "parsimonious_winner", "margin", "value", "n_compression_stages"]) {
          if (k in rec) { setSelectedMatrixKey(k); break; }
        }
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Failed to load map");
      })
      .finally(() => { if (active) setLoadingMap(false); });
    return () => { active = false; };
  }, [client, selectedMapName]);

  const matrixKeys = rawRecord
    ? ["winner", "parsimonious_winner", "margin", "value", "n_compression_stages"].filter((k) => k in rawRecord)
    : [];
  const evapTemps = rawRecord && Array.isArray(rawRecord["T_evap_C"])
    ? rawRecord["T_evap_C"].filter((v): v is number => typeof v === "number")
    : [];
  const condTemps = rawRecord && Array.isArray(rawRecord["T_cond_C"])
    ? rawRecord["T_cond_C"].filter((v): v is number => typeof v === "number")
    : [];
  const matrix = rawRecord ? asMatrix(rawRecord[selectedMatrixKey]) : null;
  const { minVal, maxVal } = extractNumericRange(matrix);
  const provenance = rawRecord?.["provenance"] ? asRecord(rawRecord["provenance"]) : null;
  const provRows = provenanceRows(provenance);

  return (
    <div className="of-page-scroll">
      <div className="of-results-page">
        <h1 className="of-page-title">Selection Maps</h1>

        <section className="of-card">
          {mapsIndex && !mapsIndex.maps_dir_exists ? (
            <div className="of-notice tone-warn">
              <strong>No selection maps generated yet</strong>
              <p>Generate them with <code>python scripts/build_maps.py</code> to explore optimal cycles over (T_evap, T_cond).</p>
            </div>
          ) : null}
          {error !== null ? <div className="of-notice tone-error">{error}</div> : null}

          {mapsIndex && mapsIndex.maps_dir_exists && mapsIndex.maps.length > 0 ? (
            <div className="of-compare-conds">
              <div className="of-prop-row">
                <label className="of-prop-label" htmlFor="map-selector">Map</label>
                <div className="of-field of-field-select">
                  <select id="map-selector" value={selectedMapName ?? ""} onChange={(e) => setSelectedMapName(e.target.value)}>
                    {mapsIndex.maps.map((m) => (
                      <option key={m.name} value={m.name}>
                        {[m.name, m.criterion, m.scenario, m.constraint_set].filter(Boolean).join(" · ")}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              {matrixKeys.length > 0 ? (
                <div className="of-segmented">
                  {matrixKeys.map((k) => (
                    <button key={k} type="button" className={selectedMatrixKey === k ? "of-seg-btn active" : "of-seg-btn"} onClick={() => setSelectedMatrixKey(k)}>
                      {k}
                    </button>
                  ))}
                </div>
              ) : null}
            </div>
          ) : null}
          {loadingMap ? <p className="of-muted">Loading map…</p> : null}
        </section>

        {rawRecord !== null && matrix !== null && evapTemps.length > 0 && condTemps.length > 0 ? (
          <section className="of-card">
            {provenance?.["illustrative"] === true ? (
              <div className="of-notice tone-warn">Illustrative inputs — not verified literature values</div>
            ) : null}
            <div className="of-table-wrap">
              <table className="of-table">
                <thead>
                  <tr>
                    <th>T_evap \ T_cond</th>
                    {condTemps.map((t) => <th key={t}>{t} °C</th>)}
                  </tr>
                </thead>
                <tbody>
                  {evapTemps.map((evapT, rIdx) => (
                    <tr key={evapT}>
                      <td className="num">{evapT} °C</td>
                      {condTemps.map((condT, cIdx) => {
                        const cell = matrix[rIdx]?.[cIdx] ?? null;
                        let bg = "transparent";
                        let color = "#ffffff";
                        if (typeof cell === "string") {
                          const hue = winnerHue(cell);
                          bg = `hsla(${hue}, 55%, 35%, 0.55)`;
                        } else if (typeof cell === "number" && minVal !== null && maxVal !== null) {
                          const ratio = maxVal > minVal ? (cell - minVal) / (maxVal - minVal) : 0.5;
                          bg = `rgba(25, 124, 180, ${(0.15 + ratio * 0.55).toFixed(2)})`;
                        }
                        return (
                          <td key={condT} style={{ background: bg, color }}>
                            {cell === null ? "–" : String(cell)}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {provRows.length > 0 ? (
              <div className="of-prop-list" style={{ marginTop: 12 }}>
                {provRows.map((row) => (
                  <div className="of-prop-row" key={row.key}>
                    <span className="of-prop-label">{row.key}</span>
                    <span className="of-prop-value"><span className="of-prop-num">{row.value}</span></span>
                  </div>
                ))}
              </div>
            ) : null}
          </section>
        ) : null}
      </div>
    </div>
  );
}
