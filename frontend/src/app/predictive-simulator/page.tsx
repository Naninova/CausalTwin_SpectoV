"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { AlertTriangle, LineChart as LineChartIcon, Play, Sparkles } from "lucide-react";
import { useActiveProject } from "@/hooks/useActiveProject";
import { tfiFetch } from "@/lib/tfiApi";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";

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

const LIMITATION_NOTICE =
  "Scenario predictions estimate historical statistical associations and are NOT causal interventions. Changing an input feature estimates statistical co-variation and does not prove that physically modifying it causes the predicted output change.";

export default function PredictiveSimulatorPage() {
  const { activeProjectId } = useActiveProject();
  const projectScope = activeProjectId || "demo-apu-project";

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
          project_id: activeProjectId || null,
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
      setErrorMsg(err instanceof Error ? err.message : "Predictive simulation failed.");
    } finally {
      setBusy(false);
    }
  };

  const metrics = simResult?.metrics || null;
  const evalSeries: EvalPoint[] = metrics?.evaluation_series || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="purple">STATISTICAL FORECASTING</Badge>
            <Badge tone="info">Random Forest Horizon Predictor</Badge>
          </div>
          <h1 className="mt-2 text-2xl font-semibold text-slate-100 tracking-tight">
            Predictive Sensor Simulator
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Forecasts future sensor values from historical MetroPT-3 patterns against a persistence
            baseline. Separate from the causal What-if Intervention Simulator and the baseline
            Scenario Simulator ({projectScope}).
          </p>
        </div>

        <Link href="/what-if">
          <Button variant="secondary" size="sm">
            Compare with Causal What-If Simulator →
          </Button>
        </Link>
      </div>

      {/* Scientific Limitation Notice */}
      <div className="flex items-start gap-2.5 rounded-lg border border-amber-500/25 bg-amber-500/5 px-4 py-3 text-xs text-amber-200/90">
        <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold">Scientific Limitation Notice: </span>
          {LIMITATION_NOTICE}
        </div>
      </div>

      {errorMsg && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs text-rose-200">
          {errorMsg}
        </div>
      )}

      {/* Scenario Configuration */}
      <Card>
        <CardHeader
          title="Scenario Configuration"
          subtitle="Chronological 80% train / 20% test split with timestamp-gap exclusion"
        />
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3 text-xs">
            <div>
              <label className="block text-slate-300 mb-1">Dataset</label>
              <select
                value={datasetId}
                onChange={(e) => setDatasetId(e.target.value)}
                className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-2.5 py-2 text-slate-100"
              >
                {datasets.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name} ({d.row_count ? d.row_count.toLocaleString() : "?"} rows)
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-slate-300 mb-1">Target Sensor</label>
              <select
                value={targetSensor}
                onChange={(e) => setTargetSensor(e.target.value)}
                className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-2.5 py-2 text-slate-100"
              >
                {numericCols.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-slate-300 mb-1">Forecast Horizon (rows)</label>
              <input
                type="number"
                min={1}
                max={300}
                value={horizonRows}
                onChange={(e) => setHorizonRows(Math.max(1, Math.min(300, Number(e.target.value))))}
                className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-2.5 py-2 text-slate-100"
              />
            </div>
            <div>
              <label className="block text-slate-300 mb-1">Gap Exclusion (sec)</label>
              <input
                type="number"
                min={10}
                max={86400}
                value={gapThresholdSeconds}
                onChange={(e) =>
                  setGapThresholdSeconds(Math.max(10, Math.min(86400, Number(e.target.value))))
                }
                className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-2.5 py-2 text-slate-100"
              />
            </div>
            <div>
              <label className="block text-slate-300 mb-1">Max Evaluation Rows</label>
              <input
                type="number"
                min={50}
                max={250000}
                step={1000}
                value={maxRows}
                onChange={(e) =>
                  setMaxRows(Math.max(50, Math.min(250000, Number(e.target.value))))
                }
                className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-2.5 py-2 text-slate-100"
              />
            </div>
          </div>

          <div className="space-y-1.5">
            <div className="text-xs text-slate-300">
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
                        ? "border-cyan-500/50 bg-cyan-500/15 text-cyan-200"
                        : "border-slate-800 bg-navy-950 text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    {s}
                    {s === targetSensor ? " (target)" : ""}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="space-y-2">
            <div className="text-xs text-slate-300">Hypothetical Scenario Input Values</div>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5">
              {activeFeatures.map((s) => (
                <label key={s} className="text-[11px] space-y-1">
                  <span className="block truncate font-mono text-slate-300">{s}</span>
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
                    className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-2 py-1.5 text-xs text-slate-100"
                  />
                </label>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <Button disabled={busy} onClick={handleRunSimulation}>
              <Play className="h-4 w-4" />
              {busy ? "Running Random Forest Simulation..." : "Run Predictive Simulation"}
            </Button>
            {metrics?.subset_note && (
              <span className="text-xs text-slate-400">{metrics.subset_note}</span>
            )}
          </div>
        </CardContent>
      </Card>

      {/* 7 Result Cards */}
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
              <Card key={card.label}>
                <CardContent className="p-3.5">
                  <div className="text-[11px] text-slate-400">{card.label}</div>
                  <div className="mt-1 text-lg font-bold font-mono text-cyan-300">
                    {card.value}
                  </div>
                  <div className="mt-0.5 text-[10px] text-slate-400 truncate">{card.sub}</div>
                </CardContent>
              </Card>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <ActualVsPredictedChart
              series={evalSeries}
              targetSensor={simResult.target_sensor}
            />
            <PredictionErrorChart series={evalSeries} mae={metrics.mae} />
          </div>
        </>
      )}

      {/* Methodology Explanation */}
      <Card>
        <CardHeader
          title="Model Methodology & Evaluation Explanation"
          action={<Sparkles className="h-4 w-4 text-violet-400" />}
        />
        <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs text-slate-300">
          <div>
            <span className="font-semibold text-slate-100">Chronological Train/Test Split:</span>{" "}
            Uses an unshuffled 80% historical training / 20% test split so future observations never
            leak into training.
          </div>
          <div>
            <span className="font-semibold text-slate-100">Gap Exclusion:</span> Excludes{" "}
            <code>(t, t+horizon)</code> pairs whose elapsed timestamp exceeds{" "}
            <code>{gapThresholdSeconds}s</code> instead of interpolating across missing telemetry.
          </div>
          <div>
            <span className="font-semibold text-slate-100">Random Forest &amp; Persistence:</span>{" "}
            Compares <code>RandomForestRegressor</code> against a persistence baseline (
            <code>y(t+h) = y(t)</code>) using MAE and RMSE.
          </div>
        </CardContent>
      </Card>

      {history.length > 0 && (
        <Card>
          <CardHeader title={`Recent Predictive Simulation Runs (${history.length})`} />
          <CardContent className="space-y-2 max-h-48 overflow-y-auto">
            {history.slice(0, 8).map((h) => (
              <button
                key={h.id}
                type="button"
                onClick={() => setSimResult(h)}
                className="w-full text-left rounded-lg border border-slate-800 bg-navy-950/75 px-3 py-2 text-xs flex flex-wrap justify-between gap-2 hover:border-cyan-500/40 transition-colors"
              >
                <span className="font-mono text-slate-100">
                  {h.target_sensor} (+{h.horizon_rows} rows) • Base {h.baseline_prediction} →
                  Scenario {h.scenario_prediction}
                </span>
                <span className="text-cyan-300 font-mono">
                  MAE {h.metrics?.mae} | RMSE {h.metrics?.rmse} | Pers MAE{" "}
                  {h.metrics?.persistence_mae}
                </span>
              </button>
            ))}
          </CardContent>
        </Card>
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
  if (series.length === 0) return null;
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
    <Card>
      <CardHeader
        title={`Actual vs Predicted vs Persistence (${targetSensor})`}
        action={
          <div className="flex items-center gap-3 text-[11px]">
            <span className="flex items-center gap-1 text-slate-200">
              <span className="h-2 w-2 rounded-full bg-cyan-400" /> Actual
            </span>
            <span className="flex items-center gap-1 text-violet-300">
              <span className="h-2 w-2 rounded-full bg-violet-400" /> RF Predicted
            </span>
            <span className="flex items-center gap-1 text-amber-300">
              <span className="h-2 w-2 rounded-full bg-amber-400" /> Persistence
            </span>
          </div>
        }
      />
      <CardContent>
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-56 rounded-lg bg-navy-950/70">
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
                  stroke="rgba(148,163,184,0.16)"
                  strokeDasharray="3 3"
                />
                <text x={padL - 6} y={y + 3} textAnchor="end" fontSize="9" fill="#94A3B8">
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
          <path d={toPath((p) => p.actual)} fill="none" stroke="#22D3EE" strokeWidth="1.8" />
          <path d={toPath((p) => p.predicted)} fill="none" stroke="#A78BFA" strokeWidth="2.0" />
          <text x={W / 2} y={H - 6} textAnchor="middle" fontSize="9" fill="#94A3B8">
            Chronological Test Window ({series.length} sampled points)
          </text>
        </svg>
      </CardContent>
    </Card>
  );
}

function PredictionErrorChart({ series, mae }: { series: EvalPoint[]; mae: number }) {
  if (series.length === 0) return null;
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
    <Card>
      <CardHeader
        title="Chronological Prediction Error (Predicted - Actual)"
        action={
          <div className="flex items-center gap-3 text-[11px]">
            <span className="flex items-center gap-1 text-azure-400">
              <LineChartIcon className="h-3 w-3" /> Error
            </span>
            <span className="text-rose-300">
              Spikes (&gt;2×MAE): {spikes.length}
            </span>
          </div>
        }
      />
      <CardContent>
        <svg viewBox={`0 0 ${W} ${H}`} className="w-full h-56 rounded-lg bg-navy-950/70">
          <line
            x1={padL}
            y1={yPos(0)}
            x2={W - padR}
            y2={yPos(0)}
            stroke="rgba(148,163,184,0.35)"
            strokeDasharray="4 3"
          />
          {[minE, 0, maxE].map((val, idx) => (
            <text key={idx} x={padL - 6} y={yPos(val) + 3} textAnchor="end" fontSize="9" fill="#94A3B8">
              {val.toFixed(2)}
            </text>
          ))}
          <path d={path} fill="none" stroke="#60A5FA" strokeWidth="1.8" />
          {series.map((p, i) =>
            Math.abs(p.error) > spikeThreshold ? (
              <circle
                key={p.index}
                cx={xPos(i)}
                cy={yPos(p.error)}
                r={4}
                fill="#FB7185"
                stroke="#F8FAFC"
                strokeWidth="1"
              />
            ) : null
          )}
          <text x={W / 2} y={H - 6} textAnchor="middle" fontSize="9" fill="#94A3B8">
            Historical Test Period (Error Spikes Highlighted)
          </text>
        </svg>
      </CardContent>
    </Card>
  );
}
