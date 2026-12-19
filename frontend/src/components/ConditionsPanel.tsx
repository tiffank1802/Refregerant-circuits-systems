import { useAppStore, type ConditionsDisplay } from "../state/store";

interface RowSpec {
  key: keyof ConditionsDisplay;
  label: string;
  unit: string;
  min: number;
  max: number;
  step: number;
}

const ROWS: RowSpec[] = [
  { key: "T_evap_C", label: "Evaporating temperature", unit: "°C", min: 1, max: 30, step: 0.5 },
  { key: "T_cond_C", label: "Condensing temperature", unit: "°C", min: 20, max: 80, step: 0.5 },
  { key: "Q_evap_kW", label: "Cooling duty", unit: "kW", min: 0.1, max: 10, step: 0.1 },
];

export function ConditionsPanel(): React.JSX.Element {
  const conditions = useAppStore((s) => s.conditions);
  const setCondition = useAppStore((s) => s.setCondition);
  const simulate = useAppStore((s) => s.simulate);

  const update = (key: keyof ConditionsDisplay, value: number): void => {
    if (Number.isNaN(value)) return;
    setCondition({ [key]: value });
    void simulate();
  };

  return (
    <section className="panel">
      <h2>Conditions</h2>
      {ROWS.map((row) => {
        const value = conditions[row.key];
        return (
          <div className="row" key={row.key}>
            <label htmlFor={`cond-${row.key}`}>{row.label}</label>
            <input
              id={`cond-${row.key}-slider`}
              type="range"
              min={row.min}
              max={row.max}
              step={row.step}
              value={value}
              onChange={(event) => update(row.key, Number(event.target.value))}
            />
            <span className="value">
              <input
                id={`cond-${row.key}`}
                type="number"
                step={row.step}
                value={value}
                onChange={(event) => update(row.key, Number(event.target.value))}
              />{" "}
              {row.unit}
            </span>
          </div>
        );
      })}
    </section>
  );
}
