"use client";

import React, { useMemo, useState } from "react";
import {
  CheckCircle2,
  GitBranch,
  Minus,
  Plus,
  RotateCcw,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { tfiFetch } from "@/lib/tfiApi";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";

export interface BranchNode {
  id: string;
  parent_branch_id: string | null;
  branch_code: string;
  title: string;
  hypothesis_text: string;
  status: string;
  evidence_score: number;
  score_explanation: string;
  supporting_evidence: string[];
  contradicting_evidence: string[];
  missing_evidence: string[];
  pruning_reason?: string;
  x: number;
  y: number;
}

function branchStatusStroke(status: string): string {
  switch (status) {
    case "supported":
    case "verified":
      return "#34D399";
    case "investigating":
    case "active":
    case "unresolved":
      return "#38BDF8";
    case "contradicted":
    case "pruned":
      return "#FB7185";
    default:
      return "#A78BFA";
  }
}

export function BranchTimelineExplorer({
  incidentId,
  projectId,
  nodes,
  edges,
  timeline,
  selectedBranch,
  onSelectBranch,
  onUpdated,
}: {
  incidentId: string;
  projectId: string;
  nodes: BranchNode[];
  edges: Array<{ source: string; target: string }>;
  timeline: Array<Record<string, any>>;
  selectedBranch: BranchNode | null;
  onSelectBranch: (b: BranchNode) => void;
  onUpdated: () => Promise<void>;
}) {
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState(false);
  const [dragOrigin, setDragOrigin] = useState({ x: 0, y: 0 });
  const [collapsedIds, setCollapsedIds] = useState<Record<string, boolean>>({});

  const [evPolarity, setEvPolarity] = useState<"supporting" | "contradicting" | "missing">(
    "supporting"
  );
  const [evDesc, setEvDesc] = useState("");
  const [evSensor, setEvSensor] = useState("");
  const [childTitle, setChildTitle] = useState("");
  const [childText, setChildText] = useState("");
  const [statusReason, setStatusReason] = useState("");
  const [compareTargetId, setCompareTargetId] = useState("");
  const [comparison, setComparison] = useState<any | null>(null);
  const [busy, setBusy] = useState(false);

  const selected = selectedBranch || nodes[0] || null;

  const hiddenIds = useMemo(() => {
    const hidden = new Set<string>();
    const childrenMap = new Map<string, string[]>();
    edges.forEach((e) => {
      const list = childrenMap.get(e.source) || [];
      list.push(e.target);
      childrenMap.set(e.source, list);
    });
    const markDescendants = (parentId: string) => {
      for (const childId of childrenMap.get(parentId) || []) {
        hidden.add(childId);
        markDescendants(childId);
      }
    };
    Object.entries(collapsedIds).forEach(([id, isCollapsed]) => {
      if (isCollapsed) markDescendants(id);
    });
    return hidden;
  }, [collapsedIds, edges]);

  const visibleNodes = useMemo(
    () => nodes.filter((n) => !hiddenIds.has(n.id)),
    [nodes, hiddenIds]
  );
  const visibleEdges = useMemo(
    () => edges.filter((e) => !hiddenIds.has(e.source) && !hiddenIds.has(e.target)),
    [edges, hiddenIds]
  );

  const handleAddEvidence = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !evDesc.trim()) return;
    setBusy(true);
    try {
      await tfiFetch(`/branches/${selected.id}/evidence`, {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          polarity: evPolarity,
          source: "engineer_observation",
          description: evDesc.trim(),
          sensor_name: evSensor.trim() || null,
          allow_prune: true,
        }),
      });
      setEvDesc("");
      setEvSensor("");
      await onUpdated();
    } finally {
      setBusy(false);
    }
  };

  const handleSpawnChild = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !childTitle.trim() || !childText.trim()) return;
    setBusy(true);
    try {
      await tfiFetch(`/incidents/${incidentId}/branches`, {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          parent_branch_id: selected.id,
          title: childTitle.trim(),
          hypothesis_text: childText.trim(),
        }),
      });
      setChildTitle("");
      setChildText("");
      await onUpdated();
    } finally {
      setBusy(false);
    }
  };

  const handleStatusChange = async (status: "investigating" | "contradicted" | "pruned") => {
    if (!selected) return;
    setBusy(true);
    try {
      await tfiFetch(`/branches/${selected.id}/status`, {
        method: "POST",
        body: JSON.stringify({
          project_id: projectId,
          status,
          reason:
            statusReason.trim() ||
            `Engineer marked branch as '${status}' during interactive review.`,
        }),
      });
      setStatusReason("");
      await onUpdated();
    } finally {
      setBusy(false);
    }
  };

  const handleCompare = async () => {
    if (!selected || !compareTargetId || compareTargetId === selected.id) return;
    setBusy(true);
    try {
      const res = await tfiFetch<any>(
        `/branches/${selected.id}/compare/${compareTargetId}?project_id=${encodeURIComponent(
          projectId
        )}`
      );
      setComparison(res);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
      {/* Interactive Pan/Zoom Branch Tree */}
      <Card className="xl:col-span-7">
        <CardHeader
          title="Temporal Failure Branch Tree"
          subtitle="Click a branch to inspect evidence. Drag canvas to pan."
          action={
            <div className="flex items-center gap-1.5">
              <Button size="sm" variant="secondary" onClick={() => setPan({ x: 0, y: 0 })}>
                <RotateCcw className="h-3.5 w-3.5" /> Reset View
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => setZoom((z) => Math.max(0.6, z - 0.15))}
                aria-label="Zoom out"
              >
                <ZoomOut className="h-3.5 w-3.5" />
              </Button>
              <span className="text-xs font-mono text-slate-400 px-1">
                {Math.round(zoom * 100)}%
              </span>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => setZoom((z) => Math.min(1.8, z + 0.15))}
                aria-label="Zoom in"
              >
                <ZoomIn className="h-3.5 w-3.5" />
              </Button>
            </div>
          }
        />
        <CardContent>
          <div
            className="overflow-hidden rounded-lg border border-slate-800 bg-navy-950/90 cursor-grab active:cursor-grabbing"
            onMouseDown={(e) => {
              setDragging(true);
              setDragOrigin({ x: e.clientX - pan.x, y: e.clientY - pan.y });
            }}
            onMouseMove={(e) => {
              if (!dragging) return;
              setPan({ x: e.clientX - dragOrigin.x, y: e.clientY - dragOrigin.y });
            }}
            onMouseUp={() => setDragging(false)}
            onMouseLeave={() => setDragging(false)}
          >
            <svg viewBox="0 0 1000 560" className="w-full h-[460px] select-none">
              <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
                {visibleEdges.map((edge) => {
                  const s = visibleNodes.find((n) => n.id === edge.source);
                  const t = visibleNodes.find((n) => n.id === edge.target);
                  if (!s || !t) return null;
                  const stroke = branchStatusStroke(t.status);
                  const mx = (s.x + t.x) / 2;
                  return (
                    <path
                      key={`${edge.source}-${edge.target}`}
                      d={`M ${s.x + 80} ${s.y} C ${mx} ${s.y}, ${mx} ${t.y}, ${t.x - 80} ${t.y}`}
                      fill="none"
                      stroke={stroke}
                      strokeWidth={2}
                      strokeDasharray={
                        t.status === "pruned" || t.status === "contradicted" ? "5 4" : undefined
                      }
                      strokeOpacity={0.78}
                    />
                  );
                })}

                {visibleNodes.map((n) => {
                  const color = branchStatusStroke(n.status);
                  const isSelected = selected?.id === n.id;
                  const hasChildren = edges.some((e) => e.source === n.id);
                  const isCollapsed = Boolean(collapsedIds[n.id]);
                  return (
                    <g
                      key={n.id}
                      transform={`translate(${n.x - 85}, ${n.y - 34})`}
                      onClick={() => onSelectBranch(n)}
                      className="cursor-pointer"
                    >
                      <rect
                        width={170}
                        height={68}
                        rx={10}
                        fill="#0F172A"
                        stroke={isSelected ? "#22D3EE" : color}
                        strokeWidth={isSelected ? 2.6 : 1.5}
                      />
                      <text x={12} y={22} fontSize={11} fontWeight="bold" fill={color}>
                        {n.branch_code} • {(n.evidence_score * 100).toFixed(0)}%
                      </text>
                      <text x={12} y={40} fontSize={11} fill="#E2E8F0">
                        {n.title.length > 21 ? `${n.title.slice(0, 21)}…` : n.title}
                      </text>
                      <text x={12} y={56} fontSize={10} fill="#94A3B8">
                        {n.status.toUpperCase()}
                      </text>
                      {hasChildren && (
                        <g
                          transform="translate(152, 8)"
                          onClick={(ev) => {
                            ev.stopPropagation();
                            setCollapsedIds((prev) => ({ ...prev, [n.id]: !prev[n.id] }));
                          }}
                        >
                          <circle r={9} fill="#1E293B" stroke="#475569" />
                          {isCollapsed ? (
                            <Plus x={-5} y={-5} width={10} height={10} color="#E2E8F0" />
                          ) : (
                            <Minus x={-5} y={-5} width={10} height={10} color="#E2E8F0" />
                          )}
                        </g>
                      )}
                    </g>
                  );
                })}
              </g>
            </svg>
          </div>
        </CardContent>
      </Card>

      {/* Right Column: Branch Evidence, Controls & Timeline */}
      <div className="xl:col-span-5 space-y-5">
        {selected && (
          <Card>
            <CardHeader
              title={`${selected.branch_code}: ${selected.title}`}
              subtitle={selected.score_explanation}
              action={<Badge tone="info">{selected.status.toUpperCase()}</Badge>}
            />
            <CardContent className="space-y-4 text-xs">
              <p className="text-slate-300">{selected.hypothesis_text}</p>
              {selected.pruning_reason && (
                <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-rose-200">
                  Downgrade / Archive Note: {selected.pruning_reason}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/5 p-2.5">
                  <div className="font-semibold text-emerald-300 mb-1">
                    Supporting ({selected.supporting_evidence.length})
                  </div>
                  <ul className="space-y-1 text-slate-300">
                    {selected.supporting_evidence.map((item, i) => (
                      <li key={i} className="flex items-start gap-1">
                        <CheckCircle2 className="h-3 w-3 text-emerald-400 shrink-0 mt-0.5" />
                        <span>{item}</span>
                      </li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-lg border border-rose-500/25 bg-rose-500/5 p-2.5">
                  <div className="font-semibold text-rose-300 mb-1">
                    Contradicting ({selected.contradicting_evidence.length})
                  </div>
                  <ul className="space-y-1 text-slate-300">
                    {selected.contradicting_evidence.map((item, i) => (
                      <li key={i}>• {item}</li>
                    ))}
                  </ul>
                </div>
                <div className="rounded-lg border border-amber-500/25 bg-amber-500/5 p-2.5">
                  <div className="font-semibold text-amber-300 mb-1">
                    Missing ({selected.missing_evidence.length})
                  </div>
                  <ul className="space-y-1 text-slate-300">
                    {selected.missing_evidence.map((item, i) => (
                      <li key={i}>• {item}</li>
                    ))}
                  </ul>
                </div>
              </div>

              {/* Branch Comparison */}
              <div className="border-t border-slate-800 pt-3 space-y-2">
                <div className="flex gap-2">
                  <select
                    value={compareTargetId}
                    onChange={(e) => setCompareTargetId(e.target.value)}
                    className="flex-1 rounded-lg border border-slate-700/80 bg-navy-950 px-2.5 py-1.5 text-slate-200"
                  >
                    <option value="">Compare with another branch...</option>
                    {nodes
                      .filter((n) => n.id !== selected.id)
                      .map((n) => (
                        <option key={n.id} value={n.id}>
                          {n.branch_code}: {n.title}
                        </option>
                      ))}
                  </select>
                  <Button size="sm" variant="secondary" disabled={!compareTargetId || busy} onClick={handleCompare}>
                    Compare
                  </Button>
                </div>
                {comparison && (
                  <div className="rounded-lg border border-slate-800 bg-navy-950/70 p-2.5 text-[11px] text-slate-300 space-y-1">
                    <div className="font-semibold text-cyan-300">
                      Score diff: {comparison.score_difference}
                    </div>
                    <div>{comparison.note}</div>
                  </div>
                )}
              </div>

              {/* Add Evidence */}
              <form onSubmit={handleAddEvidence} className="border-t border-slate-800 pt-3 space-y-2">
                <div className="font-semibold text-slate-200">Submit New Evidence</div>
                <div className="grid grid-cols-2 gap-2">
                  <select
                    value={evPolarity}
                    onChange={(e) => setEvPolarity(e.target.value as any)}
                    className="rounded-lg border border-slate-700/80 bg-navy-950 px-2.5 py-1.5 text-slate-200"
                  >
                    <option value="supporting">Supporting</option>
                    <option value="contradicting">Contradicting</option>
                    <option value="missing">Missing</option>
                  </select>
                  <input
                    type="text"
                    value={evSensor}
                    onChange={(e) => setEvSensor(e.target.value)}
                    placeholder="Sensor (optional)"
                    className="rounded-lg border border-slate-700/80 bg-navy-950 px-2.5 py-1.5 text-slate-200"
                  />
                </div>
                <input
                  type="text"
                  required
                  value={evDesc}
                  onChange={(e) => setEvDesc(e.target.value)}
                  placeholder="Observed check or measurement note..."
                  className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-2.5 py-1.5 text-slate-200"
                />
                <Button type="submit" size="sm" disabled={busy}>
                  {busy ? "Updating..." : "Add Evidence & Re-Score"}
                </Button>
              </form>

              {/* Spawn Sub-Branch */}
              <form onSubmit={handleSpawnChild} className="border-t border-slate-800 pt-3 space-y-2">
                <div className="font-semibold text-slate-200">Spawn Sub-Branch</div>
                <input
                  type="text"
                  required
                  value={childTitle}
                  onChange={(e) => setChildTitle(e.target.value)}
                  placeholder="Sub-branch title..."
                  className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-2.5 py-1.5 text-slate-200"
                />
                <input
                  type="text"
                  required
                  value={childText}
                  onChange={(e) => setChildText(e.target.value)}
                  placeholder="Hypothesis or diagnostic check..."
                  className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-2.5 py-1.5 text-slate-200"
                />
                <Button type="submit" size="sm" variant="secondary" disabled={busy}>
                  <GitBranch className="h-3.5 w-3.5" /> Create Sub-Branch
                </Button>
              </form>

              {/* Status Controls */}
              <div className="border-t border-slate-800 pt-3 space-y-2">
                <input
                  type="text"
                  value={statusReason}
                  onChange={(e) => setStatusReason(e.target.value)}
                  placeholder="Reason for downgrade, archive, or re-investigation..."
                  className="w-full rounded-lg border border-slate-700/80 bg-navy-950 px-2.5 py-1.5 text-slate-200"
                />
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" variant="secondary" disabled={busy} onClick={() => handleStatusChange("investigating")}>
                    Investigate
                  </Button>
                  <Button size="sm" variant="secondary" disabled={busy} onClick={() => handleStatusChange("contradicted")}>
                    Downgrade
                  </Button>
                  <Button size="sm" variant="secondary" disabled={busy} onClick={() => handleStatusChange("pruned")}>
                    Archive (Preserve History)
                  </Button>
                </div>
              </div>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader title="Branch Evolution Timeline" subtitle="Chronological evidence & status updates" />
          <CardContent className="max-h-56 overflow-y-auto space-y-2 text-xs">
            {timeline.length === 0 ? (
              <p className="text-slate-400">No evolution history logged yet.</p>
            ) : (
              timeline.map((t, i) => (
                <div
                  key={i}
                  className="rounded-lg border border-slate-800 bg-navy-950/70 px-3 py-2 flex justify-between gap-2"
                >
                  <div>
                    <span className="font-mono text-cyan-300">{t.new_status}</span> •{" "}
                    <span className="text-slate-200">{t.change_reason}</span>
                  </div>
                  <span className="font-mono text-slate-400 shrink-0">
                    {typeof t.new_score === "number" ? `${(t.new_score * 100).toFixed(0)}%` : ""}
                  </span>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
