/**
 * Éditeur des indicateurs de performance du modèle (Studio) : ratios
 * structurés — numérateur et termes de dénominateur désignant des
 * paramètres résolus de composants (``Q``, ``P``… du catalogue) avec
 * un signe optionnel — jamais d'expression libre ni d'évaluation.
 * Exemple livré avec les modèles de référence : COP = chaleur utile
 * de l'évaporateur / (puissance du compresseur [+ pompe]). Toute
 * édition émet une nouvelle liste d'indicateurs au rappel du Studio,
 * qui reconstruit le modèle de façon immuable.
 */

import type {
  ModelCatalog,
  ModelJson,
  PerformanceIndicator,
  PerformanceTerm,
} from "../state/modeler";

export interface StudioPerformanceEditorProps {
  model: ModelJson;
  catalog: ModelCatalog | null;
  onChange: (indicators: PerformanceIndicator[]) => void;
}

function componentLabel(model: ModelJson, componentId: string): string {
  const component = model.components.find((c) => c.id === componentId);
  return component?.label ? `${component.label} (${component.id})` : componentId;
}

/** Paramètres résolus proposables pour un composant (catalogue, triés). */
function quantityOptions(
  model: ModelJson,
  catalog: ModelCatalog | null,
  componentId: string,
): string[] {
  const component = model.components.find((c) => c.id === componentId);
  if (component === undefined || catalog === null) return [];
  return Object.keys(catalog.components[component.type]?.parameters ?? {}).sort();
}

/** Terme normalisé : le signe n'est écrit que s'il vaut -1. */
function normalizeTerm(term: PerformanceTerm): PerformanceTerm {
  return term.sign === -1
    ? { component: term.component, quantity: term.quantity, sign: -1 }
    : { component: term.component, quantity: term.quantity };
}

/** Nouveau terme sur un autre composant ; quantité réinitialisée si inconnue. */
function retargetTerm(
  model: ModelJson,
  catalog: ModelCatalog | null,
  term: PerformanceTerm,
  componentId: string,
): PerformanceTerm {
  const options = quantityOptions(model, catalog, componentId);
  const quantity = options.includes(term.quantity) ? term.quantity : (options[0] ?? term.quantity);
  return normalizeTerm({ component: componentId, quantity, sign: term.sign ?? 1 });
}

interface TermEditorProps {
  term: PerformanceTerm;
  model: ModelJson;
  catalog: ModelCatalog | null;
  onChange: (term: PerformanceTerm) => void;
  onRemove?: (() => void) | undefined;
}

function TermEditor({ term, model, catalog, onChange, onRemove }: TermEditorProps): React.JSX.Element {
  const quantities = quantityOptions(model, catalog, term.component);
  return (
    <div className="studio-perf-term">
      <select
        aria-label="Component"
        value={term.component}
        onChange={(e) => onChange(retargetTerm(model, catalog, term, e.target.value))}
      >
        {model.components.map((component) => (
          <option key={component.id} value={component.id}>
            {componentLabel(model, component.id)}
          </option>
        ))}
      </select>
      <select
        aria-label="Quantity"
        value={term.quantity}
        disabled={quantities.length === 0}
        onChange={(e) => onChange(normalizeTerm({ ...term, quantity: e.target.value }))}
      >
        {(quantities.length > 0 ? quantities : [term.quantity]).map((quantity) => (
          <option key={quantity} value={quantity}>
            {quantity}
          </option>
        ))}
      </select>
      <select
        aria-label="Sign"
        value={String(term.sign ?? 1)}
        onChange={(e) =>
          onChange(normalizeTerm({ ...term, sign: e.target.value === "-1" ? -1 : 1 }))
        }
      >
        <option value="1">+</option>
        <option value="-1">−</option>
      </select>
      {onRemove !== undefined ? (
        <button type="button" className="of-ghost-btn-xs" title="Remove term" onClick={onRemove}>
          ×
        </button>
      ) : null}
    </div>
  );
}

export function StudioPerformanceEditor({
  model,
  catalog,
  onChange,
}: StudioPerformanceEditorProps): React.JSX.Element {
  const indicators = model.performance ?? [];
  const firstComponentId = model.components[0]?.id ?? "";

  const patchIndicator = (index: number, next: PerformanceIndicator): void => {
    onChange(indicators.map((indicator, i) => (i === index ? next : indicator)));
  };
  const defaultTerm = (componentId: string, preferred: string): PerformanceTerm => {
    const options = quantityOptions(model, catalog, componentId);
    const quantity = options.includes(preferred) ? preferred : (options[0] ?? preferred);
    return { component: componentId, quantity };
  };
  const addIndicator = (): void => {
    const taken = new Set(indicators.map((i) => i.id));
    let id = "COP";
    for (let n = 2; taken.has(id); n += 1) id = `COP_${n}`;
    onChange([
      ...indicators,
      {
        id,
        numerator: defaultTerm(firstComponentId, "Q"),
        denominator: [defaultTerm(firstComponentId, "P")],
      },
    ]);
  };

  if (model.components.length === 0) {
    return <p className="studio-muted">No component to reference.</p>;
  }
  return (
    <div className="studio-performance-editor">
      {indicators.length === 0 ? (
        <p className="studio-muted">
          No indicator yet — add one (e.g. COP = useful heat / power inputs).
        </p>
      ) : null}
      {indicators.map((indicator, index) => (
        <div key={`${indicator.id}-${index}`} className="studio-perf-indicator">
          <div className="studio-perf-head">
            <input
              type="text"
              aria-label="Indicator id"
              value={indicator.id}
              onChange={(e) => patchIndicator(index, { ...indicator, id: e.target.value })}
            />
            <button
              type="button"
              className="of-ghost-btn-xs"
              title="Remove indicator"
              onClick={() => onChange(indicators.filter((_, i) => i !== index))}
            >
              ×
            </button>
          </div>
          <span className="studio-perf-role">Useful heat (numerator)</span>
          <TermEditor
            term={indicator.numerator}
            model={model}
            catalog={catalog}
            onChange={(term) => patchIndicator(index, { ...indicator, numerator: term })}
          />
          <span className="studio-perf-role">Power inputs (denominator)</span>
          {indicator.denominator.map((term, termIndex) => (
            <TermEditor
              key={termIndex}
              term={term}
              model={model}
              catalog={catalog}
              onChange={(next) =>
                patchIndicator(index, {
                  ...indicator,
                  denominator: indicator.denominator.map((t, i) => (i === termIndex ? next : t)),
                })
              }
              onRemove={
                indicator.denominator.length > 1
                  ? () =>
                      patchIndicator(index, {
                        ...indicator,
                        denominator: indicator.denominator.filter((_, i) => i !== termIndex),
                      })
                  : undefined
              }
            />
          ))}
          <button
            type="button"
            className="of-ghost-btn-xs"
            onClick={() =>
              patchIndicator(index, {
                ...indicator,
                denominator: [...indicator.denominator, defaultTerm(firstComponentId, "P")],
              })
            }
          >
            + power input
          </button>
        </div>
      ))}
      <button
        type="button"
        className="of-btn-secondary studio-perf-add"
        onClick={addIndicator}
      >
        + indicator
      </button>
    </div>
  );
}
