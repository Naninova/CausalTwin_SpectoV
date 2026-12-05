"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { AlertTriangle, LineChart as LineChartIcon, Play, Sparkles } from "lucide-react";
import { tfiFetch } from "../hooks/useTemporalApi";

interface DatasetMeta {
  id: string;
  name: string;
  row_count: number | null;
  numeric_columns: string[];
  sensor_statistics: Record<string, { mean?: number; min?: number; max?: number }>;
  is_sample: boolean;
}

interface EvalPoint {
  index: number;
  timestamp: string;
  actual: number;
  predicted: number;
  persistence: number;
  error: number;
}

const AMETHYST = {
  deep: "#24103D",
  surface: "#4B1E7A",
  accent: "#7038A5",
  bright: "#A56DE2",
  soft: "#D6B6F5",
  text: "#F3E8FF",
};

const LIMITATION_NOTICE =
  "Scenario predictions estimate historical statistical associations and are NOT causal interventions. Changing an input feature estimates statistical co-variation and does not prove that physically modifying it causes the predicted output change.";

export function PredictiveSimulatorPanel({
  projectId,
  onNavigateWhatIf,
}: {
  projectId: string;
  onNavigateWhatIf?: () => void;
}) {
  const [datasets, setDatasets] = useState<DatasetMeta[]>([]);
  const [datasetId, setDatasetId] = useState("sample-metropt3-air-compressor");
  const [targetSensor, setTargetSensor] = useState("Oil_temperature");
  const [featureSensors, setFeatureSensors] = useState<string[]>([
    "Motor_current",
    "TP2",
    "TP3",
    "H1",
    "Oil_temperature",
  ]);
  const [horizonRows, setHorizonRows] = useState(30);
  const [gapThresholdSeconds, setGapThresholdSeconds] = useState(310);
  const [maxRows, setMaxRows] = useState(50000);
  const [scenarioInputs, setScenarioInputs] = useState<Record<string, number>>({});

  const [simResult, setSimResult] = useState<any | null>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const selectedDataset = useMemo(
    () => datasets.find((d) => d.id === datasetId) || datasets[0] || null,
    [datasets, datasetId]
  );

  const numericCols = useMemo(() => {
    const cols = selectedDataset?.numeric_columns || [];
    return cols.length > 0
      ? cols
      : ["TP2", "TP3", "H1", "DV_pressure", "Reservoirs", "Oil_temperature", "Motor_current"];
  }, [selectedDataset]);

  const loadDatasetsAndHistory = useCallback(async () => {
    try {
      const [dsList, hist] = await Promise.all([
        tfiFetch<DatasetMeta[]>("/predictive-simulator/datasets"),
        tfiFetch<any[]>("/predictive-simulator/history"),
      ]);
      setDatasets(dsList);
      setHistory(hist);
      if (dsList.length > 0) {
        const preferred =
          dsList.find((d) => d.id === "sample-metropt3-air-compressor") || dsList[0];
        setDatasetId(preferred.id);
        const defaults: Record<string, number> = {};
        for (const col of preferred.numeric_columns || []) {
          const mean = preferred.sensor_statistics?.[col]?.mean;
          if (typeof mean === "number") defaults[col] = Number(mean.toFixed(3));
        }
        setScenarioInputs((prev) => ({ ...defaults, ...prev }));
      }
      if (hist.length > 0 && !simResult) {
        setSimResult(hist[0]);
      }
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Failed to load predictive simulator datasets."
      );
    }
  }, [simResult]);

  useEffect(() => {
    loadDatasetsAndHistory();
  }, [loadDatasetsAndHistory]);

  const activeFeatures = useMemo(
    () => Array.from(new Set([...featureSensors, targetSensor])),
    [featureSensors, targetSensor]
  );

  const toggleFeature = (sensor: string) => {
    if (sensor === targetSensor) return;
    setFeatureSensors((prev) =>
      prev.includes(sensor) ? prev.filter((s) => s !== sensor) : [...prev, sensor]
    );
  };

  const handleRunSimulation = async () => {
    setBusy(true);
    setErrorMsg(null);
    try {
      const filteredScenario: Record<string, number> = {};
      for (const s of activeFeatures) {
        if (typeof scenarioInputs[s] === "number" && !Number.isNaN(scenarioInputs[s])) {
          filteredScenario[s] = scenarioInputs[s];
        }
      }
      const res = await tfiFetch<any>("/predictive-simulator/run", {
        method: "POST",
        body: JSON.stringify({
          dataset_id: datasetId,
          project_id: projectId || null,
          target_sensor: targetSensor,
          feature_sensors: activeFeatures,
          horizon_rows: horizonRows,
          gap_threshold_seconds: gapThresholdSeconds,
          n_estimators: 80,
          max_rows: maxRows,
          scenario_inputs: filteredScenario,
        }),
      });
      setSimResult(res);
      if (res?.metrics?.baseline_inputs) {
        setScenarioInputs((prev) => ({ ...res.metrics.baseline_inputs, ...prev }));
      }
      const hist = await tfiFetch<any[]>("/predictive-simulator/history");
      setHistory(hist);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? err.message : "Predictive simulation failed."
      );
    } finally {
      setBusy(false);
    }
  };

  const metrics = simResult?.metrics || null;
  const evalSeries: EvalPoint[] = metrics?.evaluation_series || [];

  return (
    <div
      className="space-y-5 rounded-2xl border p-5 shadow-2xl"
      style={{
        background: `linear-gradient(145deg, ${AMETHYST.deep} 0%, #190B2B 60%, #24103D 100%)`,
        borderColor: "rgba(165, 109, 226, 0.35)",
        color: AMETHYST.text,
      }}
    >
      {/* Header Banner */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-purple-500/25 pb-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span
              className="rounded-md px-2.5 py-0.5 text-[11px] font-mono font-semibold"
              style={{ backgroundColor: "rgba(165,109,226,0.22)", color: AMETHYST.soft }}
            >
              PREDICTIVE SENSOR SIMULATOR • RANDOM FOREST
            </span>
            <span className="rounded-md border border-purple-400/30 bg-purple-950/60 px-2.5 py-0.5 text-[11px] text-purple-200">
              Statistical Forecasting (Non-Causal)
            </span>
          </div>
          <h2 className="mt-2 text-lg font-semibold" style={{ color: AMETHYST.text }}>
            Predictive Sensor Simulator — Historical Pattern Forecasting
          </h2>
          <p className="text-xs text-purple-200/80">
            Forecasts future sensor values from historical MetroPT-3 patterns and compares against a
            persistence baseline. Separate from the causal What-if Intervention Simulator.
          </p>
        </div>

        {onNavigateWhatIf && (
          <button
            type="button"
            onClick={onNavigateWhatIf}
            className="rounded-lg border border-purple-400/40 bg-purple-900/40 px-3 py-1.5 text-xs text-purple-100 hover:bg-purple-800/50 transition-colors"
          >
            Compare with Causal What-If Simulator →
          </button>
        )}
      </div>

      {/* Scientific Limitation Notice */}
      <div
        className="rounded-xl border px-4 py-3 text-xs flex items-start gap-2.5"
        style={{
          backgroundColor: "rgba(75, 30, 122, 0.38)",
          borderColor: "rgba(214, 182, 245, 0.35)",
        }}
      >
        <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-300" />
        <div>
          <div className="font-semibold text-purple-100">Scientific Limitation Notice</div>
          <p className="mt-0.5 text-purple-100/90">{LIMITATION_NOTICE}</p>
        </div>
      </div>

      {errorMsg && (
        <div className="rounded-xl border border-red-500/40 bg-red-950/50 px-4 py-2.5 text-xs text-red-200">
          {errorMsg}
        </div>
      )}

      {/* Scenario Configuration */}
      <div
        className="rounded-xl border p-4 space-y-4 backdrop-blur-md"
        style={{
          backgroundColor: "rgba(75, 30, 122, 0.28)",
          borderColor: "rgba(165, 109, 226, 0.3)",
        }}
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold text-purple-100">Scenario Configuration</h3>
          <span className="text-[11px] text-purple-300">
            Chronological 80/20 split • Gap-filtered pairs
          </span>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3">
          <label className="text-xs space-y-1">
            <span className="text-purple-200/80">Dataset</span>
            <select
              value={datasetId}
              onChange={(e) => setDatasetId(e.target.value)}
              className="w-full rounded-lg border border-purple-400/35 bg-[#190B2B] px-2.5 py-2 text-xs text-purple-50"
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({d.row_count ? d.row_count.toLocaleString() : "?"} rows)
                </option>
              ))}
            </select>
          </label>

          <label className="text-xs space-y-1">
            <span className="text-purple-200/80">Target Sensor</span>
            <select
              value={targetSensor}
              onChange={(e) => setTargetSensor(e.target.value)}
              className="w-full rounded-lg border border-purple-400/35 bg-[#190B2B] px-2.5 py-2 text-xs text-purple-50"
            >
              {numericCols.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>

          <label className="text-xs space-y-1">
            <span className="text-purple-200/80">Forecast Horizon (rows)</span>
            <input
              type="number"
              min={1}
              max={300}
              value={horizonRows}
              onChange={(e) => setHorizonRows(Math.max(1, Math.min(300, Number(e.target.value))))}
              className="w-full rounded-lg border border-purple-400/35 bg-[#190B2B] px-2.5 py-2 text-xs text-purple-50"
            />
          </label>

          <label className="text-xs space-y-1">
            <span className="text-purple-200/80">Gap Exclusion (sec)</span>
            <input
              type="number"
              min={10}
              max={86400}
              value={gapThresholdSeconds}
              onChange={(e) =>
                setGapThresholdSeconds(Math.max(10, Math.min(86400, Number(e.target.value))))
              }
              className="w-full rounded-lg border border-purple-400/35 bg-[#190B2B] px-2.5 py-2 text-xs text-purple-50"
            />
          </label>

          <label className="text-xs space-y-1">
            <span className="text-purple-200/80">Max Evaluation Rows</span>
            <input
              type="number"
              min={50}
              max={250000}
              step={1000}
              value={maxRows}
              onChange={(e) =>
                setMaxRows(Math.max(50, Math.min(250000, Number(e.target.value))))
              }
              className="w-full rounded-lg border border-purple-400/35 bg-[#190B2B] px-2.5 py-2 text-xs text-purple-50"
            />
          </label>
        </div>

        {/* Input Sensor Selection */}
        <div className="space-y-1.5">
          <div className="text-xs text-purple-200/80">
            Input Feature Sensors (target sensor is automatically included)
          </div>
          <div className="flex flex-wrap gap-1.5">
            {numericCols.slice(0, 12).map((s) => {
              const active = activeFeatures.includes(s);
              return (
                <button
                  key={s}
                  type="button"
                  onClick={() => toggleFeature(s)}
                  className={`rounded-md border px-2.5 py-1 text-[11px] font-mono transition-colors ${
                    active
                      ? "border-purple-300/70 bg-purple-600/40 text-purple-50"
                      : "border-purple-500/25 bg-[#190B2B]/60 text-purple-300/70 hover:text-purple-100"
                  }`}
                >
                  {s}
                  {s === targetSensor ? " (target)" : ""}
                </button>
              );
            })}
          </div>
        </div>

        {/* Hypothetical Scenario Input Values */}
        <div className="space-y-2">
          <div className="text-xs text-purple-200/80">
            Hypothetical Scenario Input Values
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
            {activeFeatures.map((s) => (
              <label key={s} className="text-[11px] space-y-1">
                <span className="block truncate font-mono text-purple-200">{s}</span>
                <input
                  type="number"
                  step="0.01"
                  value={scenarioInputs[s] ?? 0}
                  onChange={(e) =>
                    setScenarioInputs((prev) => ({
                      ...prev,
                      [s]: Number(e.target.value),
                    }))
                  }
                  className="w-full rounded-lg border border-purple-400/30 bg-[#190B2B] px-2 py-1.5 text-xs text-purple-50"
                />
              </label>
            ))}
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <button
            type="button"
            disabled={busy}
            onClick={handleRunSimulation}
            className="inline-flex items-center gap-2 rounded-lg border border-purple-300/60 px-4 py-2 text-xs font-semibold text-white shadow-lg transition-all hover:brightness-110 disabled:opacity-50"
            style={{
              background: `linear-gradient(135deg, ${AMETHYST.accent} 0%, ${AMETHYST.bright} 100%)`,
            }}
          >
            <Play className="h-3.5 w-3.5" />
            {busy ? "Running Random Forest Simulation..." : "Run Predictive Simulation"}
          </button>

          {metrics?.subset_note && (
            <span className="text-[11px] text-purple-200/80">{metrics.subset_note}</span>
          )}
        </div>
      </div>

      {/* 7 Required Result Cards */}
      {simResult && metrics && (
        <>
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-3">
            {[
              {
                label: "Baseline Prediction",
                value: `${simResult.baseline_prediction}`,
                sub: simResult.target_sensor,
              },
              {
                label: "Scenario Prediction",
                value: `${simResult.scenario_prediction}`,
                sub: `Horizon +${simResult.horizon_rows} rows`,
              },
              {
                label: "Scenario Delta",
                value: `${metrics.prediction_difference >= 0 ? "+" : ""}${metrics.prediction_difference}`,
                sub: "Scenario - Baseline",
              },
              {
                label: "Random Forest MAE",
                value: `${metrics.mae}`,
                sub: `${metrics.mae_improvement_percent ?? 0}% vs persistence`,
              },
              {
                label: "Random Forest RMSE",
                value: `${metrics.rmse}`,
                sub: `R² = ${metrics.r2}`,
              },
              {
                label: "Persistence Baseline MAE",
                value: `${metrics.persistence_mae}`,
                sub: "Naive y(t+h)=y(t)",
              },
              {
                label: "Evaluated Gap Points",
                value: `${metrics.evaluated_pairs}`,
                sub: `${metrics.excluded_gap_pairs} excluded (> ${metrics.gap_threshold_seconds}s)`,
              },
            ].map((card) => (
              <div
                key={card.label}
                className="rounded-xl border p-3 backdrop-blur-md shadow-md"
                style={{
                  background:
                    "linear-gradient(160deg, rgba(112,56,165,0.28) 0%, rgba(36,16,61,0.75) 100%)",
                  borderColor: "rgba(214, 182, 245, 0.25)",
                }}
              >
                <div className="text-[11px] text-purple-200/80">{card.label}</div>
                <div className="mt-1 text-lg font-bold font-mono text-purple-50">
                  {card.value}
                </div>
                <div className="mt-0.5 text-[10px] text-purple-300/80 truncate">{card.sub}</div>
              </div>
            ))}
          </div>

          {/* Two Responsive Chart Panels */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <ActualVsPredictedChart
              series={evalSeries}
              targetSensor={simResult.target_sensor}
            />
            <PredictionErrorChart series={evalSeries} mae={metrics.mae} />
          </div>
        </>
      )}

      {/* Model Explanation & Methodology */}
      <div
        className="rounded-xl border p-4 space-y-2 text-xs backdrop-blur-md"
        style={{
          backgroundColor: "rgba(36, 16, 61, 0.72)",
          borderColor: "rgba(165, 109, 226, 0.25)",
        }}
      >
        <div className="flex items-center gap-2 font-semibold text-purple-100">
          <Sparkles className="h-4 w-4 text-purple-300" />
          Model Methodology &amp; Evaluation Explanation
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 text-purple-200/85">
          <div>
            <span className="font-semibold text-purple-100">Chronological Train/Test Split:</span>{" "}
            Uses an unshuffled 80% historical training / 20% test split so future observations never
            leak into training.
          </div>
          <div>
            <span className="font-semibold text-purple-100">Gap Exclusion:</span>{" "}
            Excludes `(t, t+horizon)` pairs whose elapsed timestamp exceeds the gap threshold
            (`{gapThresholdSeconds}s`) instead of interpolating across missing telemetry.
          </div>
          <div>
            <span className="font-semibold text-purple-100">Random Forest &amp; Persistence:</span>{" "}
            Compares `RandomForestRegressor` against a persistence baseline (`y(t+h) = y(t)`) using
            MAE and RMSE on the held-out test window.
          </div>
        </div>
      </div>

      {/* Recent Predictive Simulation Runs */}
      {history.length > 0 && (
        <div
          className="rounded-xl border p-4 space-y-2"
          style={{
            backgroundColor: "rgba(36, 16, 61, 0.65)",
            borderColor: "rgba(165, 109, 226, 0.22)",
          }}
        >
          <div className="text-xs font-semibold text-purple-100">
            Recent Predictive Simulation Runs ({history.length})
          </div>
          <div className="space-y-1.5 max-h-40 overflow-y-auto">
            {history.slice(0, 8).map((h) => (
              <button
                key={h.id}
                type="button"
                onClick={() => setSimResult(h)}
                className="w-full text-left rounded-lg border border-purple-500/20 bg-[#190B2B]/70 px-3 py-1.5 text-[11px] flex flex-wrap justify-between gap-2 hover:border-purple-400/50 transition-colors"
              >
                <span className="font-mono text-purple-100">
                  {h.target_sensor} (+{h.horizon_rows} rows) • Base {h.baseline_prediction} →
                  Scenario {h.scenario_prediction}
                </span>
                <span className="text-purple-300">
                  MAE {h.metrics?.mae} | RMSE {h.metrics?.rmse} | Pers MAE{" "}
                  {h.metrics?.persistence_mae}
                </span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function ActualVsPredictedChart({
  series,
  targetSensor,
}: {
  series: EvalPoint[];
  targetSensor: string;
}) {
  if (series.length === 0) {
    return (
      <div className="rounded-xl border border-purple-500/25 bg-[#190B2B]/70 p-4 text-xs text-purple-300">
        Run a simulation to view Actual vs Predicted vs Persistence Baseline.
      </div>
    );
  }

  const W = 560;
  const H = 230;
  const padL = 52;
  const padR = 16;
  const padT = 16;
  const padB = 34;

  const allVals = series.flatMap((p) => [p.actual, p.predicted, p.persistence]);
  const minY = Math.min(...allVals);
  const maxY = Math.max(...allVals);
  const spanY = maxY - minY || 1;

  const xPos = (i: number) =>
    padL + (i / Math.max(1, series.length - 1)) * (W - padL - padR);
  const yPos = (v: number) =>
    padT + (1 - (v - minY) / spanY) * (H - padT - padB);

  const toPath = (pick: (p: EvalPoint) => number) =>
    series
      .map((p, i) => `${i === 0 ? "M" : "L"}${xPos(i).toFixed(1)},${yPos(pick(p)).toFixed(1)}`)
      .join(" ");

  return (
    <div
      className="rounded-xl border p-4 space-y-2 backdrop-blur-md"
      style={{
        backgroundColor: "rgba(36, 16, 61, 0.78)",
        borderColor: "rgba(165, 109, 226, 0.3)",
      }}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-purple-100">
          <LineChartIcon className="h-3.5 w-3.5 text-purple-300" />
          Actual vs Predicted vs Persistence ({targetSensor})
        </div>
        <div className="flex items-center gap-3 text-[10px]">
          <span className="flex items-center gap-1 text-purple-100">
            <span className="inline-block h-2 w-2 rounded-full bg-[#F3E8FF]" /> Actual
          </span>
          <span className="flex items-center gap-1 text-purple-300">
            <span className="inline-block h-2 w-2 rounded-full bg-[#A56DE2]" /> RF Predicted
          </span>
          <span className="flex items-center gap-1 text-amber-300">
            <span className="inline-block h-2 w-2 rounded-full bg-[#F59E0B]" /> Persistence
          </span>
        </div>
      </div>

      <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-56">
        {[0, 0.5, 1].map((t) => {
          const val = minY + (1 - t) * spanY;
          const y = padT + t * (H - padT - padB);
          return (
            <g key={t}>
              <line
                x1={padL}
                y1={y}
                x2={W - padR}
                y2={y}
                stroke="rgba(214,182,245,0.14)"
                strokeDasharray="3 3"
              />
              <text
                x={padL - 6}
                y={y + 3}
                textAnchor="end"
                fontSize="9"
                fill="#D6B6F5"
              >
                {val.toFixed(2)}
              </text>
            </g>
          );
        })}
        <path
          d={toPath((p) => p.persistence)}
          fill="none"
          stroke="#F59E0B"
          strokeWidth="1.4"
          strokeDasharray="4 3"
        />
        <path d={toPath((p) => p.actual)} fill="none" stroke="#F3E8FF" strokeWidth="1.8" />
        <path d={toPath((p) => p.predicted)} fill="none" stroke="#A56DE2" strokeWidth="2.0" />
        <text x={W / 2} y={H - 6} textAnchor="middle" fontSize="9" fill="#D6B6F5">
          Chronological Test Window ({series.length} sampled points)
        </text>
      </svg>
    </div>
  );
}

function PredictionErrorChart({ series, mae }: { series: EvalPoint[]; mae: number }) {
  if (series.length === 0) {
    return (
      <div className="rounded-xl border border-purple-500/25 bg-[#190B2B]/70 p-4 text-xs text-purple-300">
        Run a simulation to view Chronological Prediction Error.
      </div>
    );
  }

  const W = 560;
  const H = 230;
  const padL = 52;
  const padR = 16;
  const padT = 16;
  const padB = 34;

  const errs = series.map((p) => p.error);
  const minE = Math.min(0, ...errs);
  const maxE = Math.max(0, ...errs);
  const spanE = maxE - minE || 1;
  const spikeThreshold = Math.max(mae * 2, 1e-6);
  const spikes = series.filter((p) => Math.abs(p.error) > spikeThreshold);

  const xPos = (i: number) =>
    padL + (i / Math.max(1, series.length - 1)) * (W - padL - padR);
  const yPos = (v: number) =>
    padT + (1 - (v - minE) / spanE) * (H - padT - padB);

  const path = series
    .map((p, i) => `${i === 0 ? "M" : "L"}${xPos(i).toFixed(1)},${yPos(p.error).toFixed(1)}`)
    .join(" ");

  return (
    <div
      className="rounded-xl border p-4 space-y-2 backdrop-blur-md"
      style={{
        backgroundColor: "rgba(36, 16, 61, 0.78)",
        borderColor: "rgba(165, 109, 226, 0.3)",
      }}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-xs font-semibold text-purple-100">
          Chronological Prediction Error (Predicted - Actual)
        </div>
        <div className="flex items-center gap-3 text-[10px]">
          <span className="flex items-center gap-1 text-purple-300">
            <span className="inline-block h-2 w-2 rounded-full bg-[#A56DE2]" /> Error
          </span>
          <span className="flex items-center gap-1 text-rose-300">
            <span className="inline-block h-2 w-2 rounded-full bg-[#FB7185]" /> Spikes (&gt;2×MAE:{" "}
            {spikes.length})
          </span>
        </div>
      </div>

      <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-56">
        <line
          x1={padL}
          y1={yPos(0)}
          x2={W - padR}
          y2={yPos(0)}
          stroke="rgba(214,182,245,0.35)"
          strokeDasharray="4 3"
        />
        {[minE, 0, maxE].map((val, idx) => (
          <text
            key={idx}
            x={padL - 6}
            y={yPos(val) + 3}
            textAnchor="end"
            fontSize="9"
            fill="#D6B6F5"
          >
            {val.toFixed(2)}
          </text>
        ))}
        <path d={path} fill="none" stroke="#A56DE2" strokeWidth="1.8" />
        {series.map((p, i) =>
          Math.abs(p.error) > spikeThreshold ? (
            <circle
              key={p.index}
              cx={xPos(i)}
              cy={yPos(p.error)}
              r={4}
              fill="#FB7185"
              stroke="#F3E8FF"
              strokeWidth="1"
            />
          ) : null
        )}
        <text x={W / 2} y={H - 6} textAnchor="middle" fontSize="9" fill="#D6B6F5">
          Historical Test Period (Error Spikes Highlighted)
        </text>
      </svg>
    </div>
  );
}
