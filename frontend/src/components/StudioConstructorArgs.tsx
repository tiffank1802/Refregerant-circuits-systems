/**
 * Contrôles des arguments de construction compteurs de ports
 * (num_in/num_out des Merge/Splitter/PowerBus) dans l'inspecteur de
 * composant du Studio. La liste des contrôles est générée depuis les
 * ``constructor_arguments`` du catalogue ; chaque frappe valide est
 * tentée via ``onCommit`` qui retourne null (appliqué) ou la raison du
 * refus — affichée sous le champ, jamais avalée en silence. Réduire le
 * compte sous un port connecté est refusé par l'action d'édition, qui
 * nomme la connexion bloquante.
 */

import { useState } from "react";

import type { CatalogComponentEntry } from "../state/modeler";

export type ConstructorArgName = "num_in" | "num_out";

export interface ConstructorArgSpec {
  name: ConstructorArgName;
  value: number;
  min: number;
}

/**
 * Spécifications des contrôles pour un composant : un contrôle par
 * argument compteur présent au catalogue, valeur courante depuis le
 * modèle (arguments de construction), repli sur les défauts catalogue
 * puis TESPy (Merge num_in=2, Splitter num_out=2, PowerBus 0).
 */
export function constructorArgSpecs(
  entry: CatalogComponentEntry,
  values: Record<string, number>,
): ConstructorArgSpec[] {
  const specs: ConstructorArgSpec[] = [];
  for (const arg of entry.constructor_arguments) {
    if (arg.name !== "num_in" && arg.name !== "num_out") continue;
    const name: ConstructorArgName = arg.name;
    const min = entry.name === "PowerBus" ? 0 : 1;
    const tespyDefault =
      (entry.name === "Merge" && name === "num_in") ||
      (entry.name === "Splitter" && name === "num_out")
        ? 2
        : 0;
    specs.push({
      name,
      value: values[name] ?? entry.port_count_defaults?.[name] ?? tespyDefault,
      min,
    });
  }
  return specs;
}

interface ConstructorArgsEditorProps {
  componentId: string;
  args: ConstructorArgSpec[];
  /** Applique la valeur ; retourne null si elle est en place, sinon la raison du refus. */
  onCommit(name: ConstructorArgName, value: number): string | null;
}

export function ConstructorArgsEditor({
  componentId,
  args,
  onCommit,
}: ConstructorArgsEditorProps): React.JSX.Element {
  const [refusals, setRefusals] = useState<Record<string, string>>({});
  return (
    <>
      {args.map((spec) => (
        <div key={spec.name}>
          <div className="studio-field-row">
            <label
              className="studio-field-name"
              htmlFor={`studio-ctor-${componentId}-${spec.name}`}
            >
              {spec.name}
            </label>
            <div className="of-field">
              <input
                id={`studio-ctor-${componentId}-${spec.name}`}
                type="number"
                step={1}
                min={spec.min}
                value={spec.value}
                onChange={(event) => {
                  if (event.target.value.trim() === "") return;
                  const value = Number(event.target.value);
                  if (!Number.isInteger(value)) return;
                  const reason = onCommit(spec.name, value);
                  setRefusals((previous) => {
                    const next = { ...previous };
                    if (reason === null) delete next[spec.name];
                    else next[spec.name] = reason;
                    return next;
                  });
                }}
              />
            </div>
            <span className="studio-field-bounds">
              {spec.min === 0 ? "≥ 0 ports" : "≥ 1 ports"}
            </span>
            <span />
          </div>
          {refusals[spec.name] !== undefined ? (
            <p className="studio-field-refusal" role="alert">
              {refusals[spec.name]}
            </p>
          ) : null}
        </div>
      ))}
    </>
  );
}
