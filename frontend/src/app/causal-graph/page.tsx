"use client";

import React, { useCallback, useEffect, useState } from "react";
import { GitBranch, Info, RefreshCw, ShieldAlert } from "lucide-react";
import { api } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import { useToast } from "@/hooks/useToast";
import { useActiveProject } from "@/hooks/useActiveProject";
import type { Dataset, GraphEdge, GraphNode, RelationshipGraph } from "@/types/api";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { DataTable } from "@/components/ui/Table";
import { ErrorState, LoadingState } from "@/components/ui/States";
import { CausalDiscoveryPanel } from "@/components/tfi/CausalDiscoveryPanel";

export default function CausalGraphPage() {
  const { pushToast } = useToast();
  const { projects, activeProjectId } = useActiveProject();
  const activeProject = projects.find((p) => p.id === activeProjectId) || null;

  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selectedDatasetId, setSelectedDatasetId] = useState("");
  const [threshold, setThreshold] = useState(0.4);
  const [method, setMethod] = useState<"pearson" | "spearman">("pearson");
  const [sensorFilter, setSensorFilter] = useState<string>("");

  const [graph, setGraph] = useState<RelationshipGraph | null>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null);
  const [graphMode, setGraphMode] = useState<"causal" | "correlation">("causal");
  const [loading, setLoading] = useState(true);
  const [building, setBuilding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadGraph = useCallback(
    async (dsId: string, thr: number, m: "pearson" | "spearman", refresh = false) => {
      if (!dsId) return;
      setBuilding(true);
      setError(null);
      try {
        const g = await api.getCausalGraph(dsId, {
          threshold: thr,
          method: m,
          project_id: activeProjectId,
          refresh,
        });
        setGraph(g);
        setSelectedEdge(g.edges[0] || null);
        setSelectedNode(null);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Failed to compute relationship graph.");
      } finally {
        setBuilding(false);
      }
    },
    [activeProjectId]
  );

  useEffect(() => {
    let mounted = true;
    const init = async () => {
      setLoading(true);
      try {
        const dsList = await api.listDatasets();
        if (!mounted) return;
        setDatasets(dsList);
        const targetId = activeProject?.dataset_id || dsList[0]?.id || "";
        setSelectedDatasetId(targetId);
        if (targetId) {
          await loadGraph(targetId, threshold, method, false);
        }
      } catch (err) {
        if (mounted) {
          setError(err instanceof Error ? err.message : "Failed to load datasets.");
        }
      } finally {
        if (mounted) setLoading(false);
      }
    };
    init();
    return () => {
      mounted = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleRebuild = async () => {
    if (!selectedDatasetId) return;
    await loadGraph(selectedDatasetId, threshold, method, true);
    pushToast({
      title: "NetworkX graph updated",
      description: `Computed ${method} relationships with |r| >= ${threshold.toFixed(2)}.`,
      variant: "success",
    });
  };

  if (loading && !graph) return <LoadingState message="Building NetworkX sensor relationship graph..." />;
  if (error && !graph) return <ErrorState message={error} onRetry={handleRebuild} />;

  const nodeMap = new Map<string, GraphNode>((graph?.nodes || []).map((n) => [n.id, n]));
  const visibleEdges = (graph?.edges || []).filter(
    (e) =>
      !sensorFilter ||
      e.source.toLowerCase().includes(sensorFilter.toLowerCase()) ||
      e.target.toLowerCase().includes(sensorFilter.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Badge tone="purple">UNDERSTAND</Badge>
            <Badge tone="info">Causal Discovery &amp; Statistical Relationships</Badge>
          </div>
          <h1 className="mt-2 text-2xl font-semibold text-slate-100 tracking-tight">
            Causal Graph &amp; Discovery Engine
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Discover lagged candidate causal relationships or inspect undirected statistical correlations.
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            size="sm"
            variant={graphMode === "causal" ? "primary" : "secondary"}
            onClick={() => setGraphMode("causal")}
          >
            Causal Discovery Engine
          </Button>
          <Button
            size="sm"
            variant={graphMode === "correlation" ? "primary" : "secondary"}
            onClick={() => setGraphMode("correlation")}
          >
            Statistical Correlation Graph
          </Button>
        </div>
      </div>

      {graphMode === "causal" ? (
        <CausalDiscoveryPanel projectId={activeProjectId || "demo-apu-project"} />
      ) : (
        <>

      {/* Explicit Scientific Guardrail */}
      <div className="flex items-start gap-2.5 rounded-lg border border-amber-500/25 bg-amber-500/5 px-4 py-3 text-xs text-amber-200/90">
        <ShieldAlert className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
        <span>
          <strong>Exploratory Analysis Only:</strong> Edges represent undirected{" "}
          <strong>statistical correlations / candidate hypotheses</strong> computed via NetworkX.
          Causal discovery is <strong>not</strong> claimed as independently validated, and no
          causal direction is fabricated.
        </span>
      </div>

      {/* Controls */}
      <Card>
        <CardContent className="p-4 grid grid-cols-1 md:grid-cols-12 gap-4 items-end">
          <div className="md:col-span-4">
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Dataset</label>
            <select
              value={selectedDatasetId}
              onChange={(e) => {
                setSelectedDatasetId(e.target.value);
                loadGraph(e.target.value, threshold, method, false);
              }}
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-slate-100"
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name} ({formatNumber(d.row_count)} rows)
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Method</label>
            <select
              value={method}
              onChange={(e) => setMethod(e.target.value as "pearson" | "spearman")}
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-slate-100"
            >
              <option value="pearson">Pearson r</option>
              <option value="spearman">Spearman ρ</option>
            </select>
          </div>

          <div className="md:col-span-2">
            <label className="block text-xs font-medium text-slate-300 mb-1.5">
              Threshold |r|: <span className="font-mono text-cyan-300">{threshold.toFixed(2)}</span>
            </label>
            <input
              type="range"
              min="0.1"
              max="0.95"
              step="0.05"
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
              className="w-full accent-cyan-400"
            />
          </div>

          <div className="md:col-span-2">
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Filter Sensor</label>
            <input
              type="text"
              value={sensorFilter}
              onChange={(e) => setSensorFilter(e.target.value)}
              placeholder="e.g. Motor_current"
              className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-xs text-slate-100"
            />
          </div>

          <div className="md:col-span-2">
            <Button onClick={handleRebuild} loading={building} className="w-full">
              <RefreshCw className="h-3.5 w-3.5" />
              Rebuild Graph
            </Button>
          </div>
        </CardContent>
      </Card>

      {graph && (
        <>
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
            {/* Interactive SVG NetworkX Graph */}
            <Card className="xl:col-span-8">
              <CardHeader
                title="Interactive Sensor Relationship Graph (Undirected)"
                subtitle={graph.evidence_notes}
                action={
                  <div className="flex items-center gap-3 text-[11px]">
                    <span className="flex items-center gap-1 text-cyan-300">
                      <span className="h-2 w-4 rounded bg-cyan-400 inline-block" /> Positive
                    </span>
                    <span className="flex items-center gap-1 text-amber-300">
                      <span className="h-2 w-4 rounded bg-amber-400 inline-block" /> Negative
                    </span>
                  </div>
                }
              />
              <CardContent>
                <div className="rounded-xl border border-slate-800 bg-navy-950/90 p-2 overflow-hidden">
                  <svg viewBox="0 0 1000 600" className="w-full h-[420px] select-none">
                    {/* Edges */}
                    {visibleEdges.map((edge) => {
                      const src = nodeMap.get(edge.source);
                      const tgt = nodeMap.get(edge.target);
                      if (!src || !tgt) return null;
                      const isSelected = selectedEdge?.id === edge.id;
                      const isConnected =
                        selectedNode &&
                        (edge.source === selectedNode.id || edge.target === selectedNode.id);
                      const dimmed = selectedNode && !isConnected;
                      const mx = (src.x + tgt.x) / 2;
                      const my = (src.y + tgt.y) / 2;

                      return (
                        <g
                          key={edge.id}
                          onClick={() => {
                            setSelectedEdge(edge);
                            setSelectedNode(null);
                          }}
                          className="cursor-pointer"
                          opacity={dimmed ? 0.18 : 1}
                        >
                          <line
                            x1={src.x}
                            y1={src.y}
                            x2={tgt.x}
                            y2={tgt.y}
                            stroke={edge.polarity === "positive" ? "#22D3EE" : "#F59E0B"}
                            strokeWidth={
                              (isSelected ? 4.5 : 1.5) + edge.abs_weight * 3.5
                            }
                            strokeOpacity={isSelected ? 1 : 0.65}
                          />
                          <rect
                            x={mx - 26}
                            y={my - 10}
                            width="52"
                            height="20"
                            rx="4"
                            fill="#0A101E"
                            stroke={isSelected ? "#22D3EE" : "#334155"}
                          />
                          <text
                            x={mx}
                            y={my + 4}
                            textAnchor="middle"
                            fill="#E2E8F0"
                            fontSize="11"
                            fontFamily="monospace"
                          >
                            {edge.correlation >= 0 ? "+" : ""}
                            {edge.correlation.toFixed(2)}
                          </text>
                        </g>
                      );
                    })}

                    {/* Nodes */}
                    {graph.nodes.map((node) => {
                      const active = selectedNode?.id === node.id;
                      const filteredMatch =
                        !sensorFilter ||
                        node.label.toLowerCase().includes(sensorFilter.toLowerCase());
                      return (
                        <g
                          key={node.id}
                          onClick={() => setSelectedNode(node)}
                          className="cursor-pointer"
                          opacity={filteredMatch ? 1 : 0.35}
                        >
                          <circle
                            cx={node.x}
                            cy={node.y}
                            r={active ? 28 : 22 + Math.min(8, node.degree * 1.5)}
                            fill="#0F172A"
                            stroke={active ? "#22D3EE" : "#3B82F6"}
                            strokeWidth={active ? 3 : 2}
                          />
                          <text
                            x={node.x}
                            y={node.y + 4}
                            textAnchor="middle"
                            fill="#F1F5F9"
                            fontSize="11"
                            fontWeight="600"
                            fontFamily="monospace"
                          >
                            {node.label.length > 13
                              ? `${node.label.slice(0, 11)}..`
                              : node.label}
                          </text>
                        </g>
                      );
                    })}
                  </svg>
                </div>
              </CardContent>
            </Card>

            {/* Supporting Evidence & Details Panel */}
            <Card className="xl:col-span-4">
              <CardHeader
                title="Supporting Evidence Inspector"
                subtitle="Click a node or edge to inspect statistics and caveats"
                action={<GitBranch className="h-4 w-4 text-violet-400" />}
              />
              <CardContent className="space-y-4">
                {selectedEdge ? (
                  <div className="space-y-3 rounded-lg border border-slate-800 bg-navy-950/70 p-4 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-semibold text-slate-100">
                        {selectedEdge.source} ↔ {selectedEdge.target}
                      </span>
                      <Badge tone={selectedEdge.polarity === "positive" ? "info" : "warning"}>
                        {selectedEdge.strength.replace("_", " ")}
                      </Badge>
                    </div>
                    <div className="grid grid-cols-2 gap-2 pt-1">
                      <div>
                        <span className="text-slate-500 block">Pearson r</span>
                        <span className="font-mono text-cyan-300">
                          {selectedEdge.pearson_r?.toFixed(4) ?? "—"}
                        </span>
                      </div>
                      <div>
                        <span className="text-slate-500 block">Spearman ρ</span>
                        <span className="font-mono text-blue-300">
                          {selectedEdge.spearman_r?.toFixed(4) ?? "—"}
                        </span>
                      </div>
                    </div>
                    <p className="text-slate-300 leading-relaxed">{selectedEdge.hypothesis_note}</p>
                    <Badge tone="purple">Candidate Hypothesis (Undirected)</Badge>
                  </div>
                ) : selectedNode ? (
                  <div className="space-y-2 rounded-lg border border-slate-800 bg-navy-950/70 p-4 text-xs">
                    <p className="font-mono font-semibold text-cyan-300">{selectedNode.label}</p>
                    <p className="text-slate-400">
                      Connected edges: <strong className="text-slate-200">{selectedNode.degree}</strong>
                    </p>
                    <p className="text-slate-400">
                      Weighted degree: <strong className="text-slate-200">{selectedNode.weighted_degree}</strong>
                    </p>
                    <p className="text-slate-400">
                      Mean / Std:{" "}
                      <strong className="text-slate-200">
                        {selectedNode.mean ?? "—"} / {selectedNode.std ?? "—"}
                      </strong>
                    </p>
                  </div>
                ) : (
                  <p className="text-xs text-slate-400">
                    No edge or node selected. Click any sensor node or relationship line in the graph.
                  </p>
                )}

                <div className="rounded-lg border border-slate-800 bg-navy-950/60 p-4 space-y-2 text-xs">
                  <div className="flex items-center gap-1.5 text-slate-200 font-semibold">
                    <Info className="h-3.5 w-3.5 text-cyan-400" />
                    <span>Evidence Limitations</span>
                  </div>
                  <ul className="space-y-1.5 text-slate-400 list-disc pl-4">
                    {(graph.limitations || []).map((lim) => (
                      <li key={lim}>{lim}</li>
                    ))}
                  </ul>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Relationship Table */}
          <Card>
            <CardHeader
              title={`Statistical Relationship Pairs (${visibleEdges.length})`}
              subtitle="Undirected co-variation pairs meeting threshold"
            />
            <DataTable
              headers={["Sensor A", "Sensor B", "Correlation", "Type", "Hypothesis Note"]}
            >
              {visibleEdges.map((e) => (
                <tr
                  key={e.id}
                  onClick={() => setSelectedEdge(e)}
                  className="cursor-pointer hover:bg-navy-850/50"
                >
                  <td className="px-4 py-2.5 font-mono text-slate-100">{e.source}</td>
                  <td className="px-4 py-2.5 font-mono text-slate-100">{e.target}</td>
                  <td className="px-4 py-2.5 font-mono text-cyan-300">
                    {e.correlation >= 0 ? "+" : ""}
                    {e.correlation.toFixed(4)}
                  </td>
                  <td className="px-4 py-2.5">
                    <Badge tone="neutral">Statistical Correlation</Badge>
                  </td>
                  <td className="px-4 py-2.5 text-slate-400 max-w-md truncate">
                    {e.hypothesis_note}
                  </td>
                </tr>
              ))}
            </DataTable>
          </Card>
        </>
      )}
        </>
      )}
    </div>
  );
}
