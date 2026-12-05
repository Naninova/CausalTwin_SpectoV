"use client";

import React, { useRef, useState } from "react";
import { GitBranch, GitCompare, Minus, Plus, PlusCircle, ZoomIn, ZoomOut } from "lucide-react";
import { branchStatusColor, TEMPORAL_PALETTE } from "../styles/theme";
import { tfiFetch } from "../hooks/useTemporalApi";

export interface BranchNode {
  id: string;
  project_id?: string;
  parent_branch_id: string | null;
  branch_code: string;
  depth: number;
  title: string;
  hypothesis_text: string;
  evidence_score: number;
  score_explanation: string;
  status: string;
  pruning_reason: string;
  supporting_evidence: string[];
  contradicting_evidence: string[];
  missing_evidence: string[];
  suggested_next_investigation: string;
  x: number;
  y: number;
}

export function BranchTimelineExplorer({
  incidentId,
  projectId,
  nodes,
  edges,
  timeline,
  selectedBranchId,
  onSelectBranch,
  onUpdated,
}: {
  incidentId: string;
  projectId: string;
  nodes: BranchNode[];
  edges: Array<{ source: string; target: string }>;
  timeline: Array<Record<string, any>>;
  selectedBranchId: string | null;
  onSelectBranch: (b: BranchNode) => void;
  onUpdated: () => Promise<void> | void;
}) {
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const draggingRef = useRef<{ active: boolean; startX: number; startY: number }>({
    active: false,
    startX: 0,
    startY: 0,
  });
  const [collapsedIds, setCollapsedIds] = useState<Record<string, boolean>>({});

  // Evidence form state
  const [evPolarity, setEvPolarity] = useState<"supporting" | "contradicting" | "missing">("supporting");
  const [evDesc, setEvDesc] = useState("");
  const [evSensor, setEvSensor] = useState("");
  const [submittingEv, setSubmittingEv] = useState(false);

  // Child branch form state
  const [childTitle, setChildTitle] = useState("");
  const [childText, setChildText] = useState("");
  const [submittingChild, setSubmittingChild] = useState(false);

  // Branch comparison state
  const [compareTargetId, setCompareTargetId] = useState("");
  const [comparison, setComparison] = useState<any | null>(null);
  const [statusReason, setStatusReason] = useState("");
  const [updatingStatus, setUpdatingStatus] = useState(false);

  const hiddenIds = new Set<string>();
  const markHidden = (parentId: string) => {
    for (const n of nodes) {
      if (n.parent_branch_id === parentId) {
        hiddenIds.add(n.id);
        markHidden(n.id);
      }
    }
  };
  Object.entries(collapsedIds).forEach(([id, isCollapsed]) => {
    if (isCollapsed) markHidden(id);
  });

  const visibleNodes = nodes.filter((n) => !hiddenIds.has(n.id));
  const nodeMap = new Map(visibleNodes.map((n) => [n.id, n]));
  const selected = nodes.find((n) => n.id === selectedBranchId) || visibleNodes[0] || null;

  const handleAddEvidence = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !evDesc.trim()) return;
    setSubmittingEv(true);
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
      setSubmittingEv(false);
    }
  };

  const handleSpawnChild = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !childTitle.trim() || !childText.trim()) return;
    setSubmittingChild(true);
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
      setSubmittingChild(false);
    }
  };

  const handleCompare = async () => {
    if (!selected || !compareTargetId) return;
    const res = await tfiFetch<any>(
      `/branches/${selected.id}/compare/${compareTargetId}?project_id=${encodeURIComponent(projectId)}`
    );
    setComparison(res);
  };

  const handleStatusChange = async (newStatus: "investigating" | "contradicted" | "pruned") => {
    if (!selected) return;
    const reason =
      statusReason.trim() ||
      (newStatus === "pruned"
        ? "Archived by investigator as unsupported."
        : newStatus === "contradicted"
        ? "Downgraded by investigator after evidence review."
        : "Re-opened for active investigation.");
    setUpdatingStatus(true);
    try {
      await tfiFetch(`/branches/${selected.id}/status`, {
        method: "POST",
        body: JSON.stringify({ project_id: projectId, status: newStatus, reason }),
      });
      setStatusReason("");
      await onUpdated();
    } finally {
      setUpdatingStatus(false);
    }
  };

  return (
    <div className="space-y-4">
      <div
        className="rounded-xl border p-4"
        style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
      >
        <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
          <div className="flex items-center gap-2">
            <GitBranch className="h-4 w-4" style={{ color: TEMPORAL_PALETTE.gold }} />
            <h3 className="text-sm font-semibold text-slate-100">
              Temporal Failure Branch Timeline (Drag to Pan • Zoom • Collapse)
            </h3>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setPan({ x: 0, y: 0 })}
              className="rounded border border-slate-700 px-2 py-1 text-[11px] text-slate-300"
            >
              Reset View
            </button>
            <button
              type="button"
              onClick={() => setZoom((z) => Math.max(0.6, z - 0.15))}
              className="rounded border border-slate-700 px-2 py-1 text-xs text-slate-200"
              aria-label="Zoom out"
            >
              <ZoomOut className="h-3.5 w-3.5" />
            </button>
            <span className="text-xs font-mono text-slate-400">{Math.round(zoom * 100)}%</span>
            <button
              type="button"
              onClick={() => setZoom((z) => Math.min(1.8, z + 0.15))}
              className="rounded border border-slate-700 px-2 py-1 text-xs text-slate-200"
              aria-label="Zoom in"
            >
              <ZoomIn className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>

        <div
          className="overflow-hidden rounded-lg border border-slate-800 cursor-grab active:cursor-grabbing"
          style={{ backgroundColor: TEMPORAL_PALETTE.background }}
          onMouseDown={(e) => {
            draggingRef.current = { active: true, startX: e.clientX - pan.x, startY: e.clientY - pan.y };
          }}
          onMouseMove={(e) => {
            if (!draggingRef.current.active) return;
            setPan({
              x: e.clientX - draggingRef.current.startX,
              y: e.clientY - draggingRef.current.startY,
            });
          }}
          onMouseUp={() => {
            draggingRef.current.active = false;
          }}
          onMouseLeave={() => {
            draggingRef.current.active = false;
          }}
        >
          <svg
            viewBox="0 0 1000 580"
            className="w-full h-[400px] select-none"
          >
            <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
              {edges.map((e) => {
                const s = nodeMap.get(e.source);
                const t = nodeMap.get(e.target);
                if (!s || !t) return null;
                const col = branchStatusColor(t.status);
                const midY = (s.y + t.y) / 2;
                return (
                  <path
                    key={`${e.source}-${e.target}`}
                    d={`M ${s.x} ${s.y} C ${s.x} ${midY}, ${t.x} ${midY}, ${t.x} ${t.y}`}
                    fill="none"
                    stroke={col}
                    strokeWidth={t.status === "pruned" ? 1.5 : 2.5}
                    strokeDasharray={t.status === "pruned" || t.status === "contradicted" ? "5 4" : undefined}
                    strokeOpacity={0.85}
                  />
                );
              })}

              {visibleNodes.map((n) => {
                const col = branchStatusColor(n.status);
                const isSelected = selected?.id === n.id;
                const hasChildren = nodes.some((c) => c.parent_branch_id === n.id);
                return (
                  <g key={n.id} onClick={() => onSelectBranch(n)} className="cursor-pointer">
                    <rect
                      x={n.x - 74}
                      y={n.y - 26}
                      width="148"
                      height="52"
                      rx="8"
                      fill={TEMPORAL_PALETTE.panel}
                      stroke={isSelected ? TEMPORAL_PALETTE.cyan : col}
                      strokeWidth={isSelected ? 2.5 : 1.5}
                    />
                    <text
                      x={n.x}
                      y={n.y - 6}
                      textAnchor="middle"
                      fill="#F8FAFC"
                      fontSize="11"
                      fontWeight="600"
                      fontFamily="monospace"
                    >
                      {n.branch_code} • {n.evidence_score.toFixed(2)}
                    </text>
                    <text x={n.x} y={n.y + 12} textAnchor="middle" fill={col} fontSize="10">
                      {n.title.length > 20 ? `${n.title.slice(0, 18)}..` : n.title}
                    </text>
                    {hasChildren && (
                      <g
                        onClick={(ev) => {
                          ev.stopPropagation();
                          setCollapsedIds((prev) => ({ ...prev, [n.id]: !prev[n.id] }));
                        }}
                      >
                        <circle cx={n.x + 68} cy={n.y - 20} r="8" fill="#1E293B" stroke={col} />
                        {collapsedIds[n.id] ? (
                          <Plus x={n.x + 63} y={n.y - 25} width={10} height={10} color="#E2E8F0" />
                        ) : (
                          <Minus x={n.x + 63} y={n.y - 25} width={10} height={10} color="#E2E8F0" />
                        )}
                      </g>
                    )}
                  </g>
                );
              })}
            </g>
          </svg>
        </div>
      </div>

      {selected && (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
          {/* Selected Branch Details & Evidence */}
          <div
            className="xl:col-span-7 rounded-xl border p-4 space-y-3 text-xs"
            style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-mono font-semibold text-slate-100">
                Branch {selected.branch_code}: {selected.title}
              </span>
              <span
                className="rounded px-2 py-0.5 font-mono uppercase text-[11px]"
                style={{
                  color: branchStatusColor(selected.status),
                  border: `1px solid ${branchStatusColor(selected.status)}`,
                }}
              >
                {selected.status}
              </span>
            </div>
            <p className="text-slate-300">{selected.hypothesis_text}</p>
            <p className="text-slate-400 font-mono">{selected.score_explanation}</p>
            {selected.pruning_reason && (
              <p className="text-rose-300">Pruning / Contradiction Reason: {selected.pruning_reason}</p>
            )}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-1">
              <div>
                <p className="font-semibold text-emerald-400 mb-1">Supporting ({selected.supporting_evidence.length})</p>
                <ul className="space-y-1 text-slate-300">
                  {selected.supporting_evidence.map((s, i) => (
                    <li key={i}>• {s}</li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="font-semibold text-rose-400 mb-1">Contradicting ({selected.contradicting_evidence.length})</p>
                <ul className="space-y-1 text-slate-300">
                  {selected.contradicting_evidence.map((c, i) => (
                    <li key={i}>• {c}</li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="font-semibold text-amber-400 mb-1">Missing ({selected.missing_evidence.length})</p>
                <ul className="space-y-1 text-slate-300">
                  {selected.missing_evidence.map((m, i) => (
                    <li key={i}>• {m}</li>
                  ))}
                </ul>
              </div>
            </div>

            {/* Branch Comparison Controls */}
            <div className="pt-3 border-t border-slate-800 flex flex-wrap items-center gap-2">
              <GitCompare className="h-3.5 w-3.5 text-cyan-400" />
              <select
                value={compareTargetId}
                onChange={(e) => setCompareTargetId(e.target.value)}
                className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-200"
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
              <button
                type="button"
                onClick={handleCompare}
                disabled={!compareTargetId}
                className="rounded border border-cyan-500/40 bg-cyan-500/10 px-2.5 py-1 text-xs text-cyan-200 disabled:opacity-40"
              >
                Compare
              </button>
            </div>

            {comparison && (
              <div className="rounded-lg border border-cyan-500/30 bg-slate-950/70 p-3 space-y-1.5">
                <p className="font-semibold text-cyan-300">
                  {comparison.left_branch.branch_code} ({comparison.left_branch.evidence_score}) vs{" "}
                  {comparison.right_branch.branch_code} ({comparison.right_branch.evidence_score}) — Δ{" "}
                  {comparison.score_difference}
                </p>
                <p className="text-slate-400">
                  Left-only supporting: {comparison.left_only_supporting.length} • Right-only supporting:{" "}
                  {comparison.right_only_supporting.length}
                </p>
                <p className="text-[11px] text-amber-300">{comparison.note}</p>
              </div>
            )}
          </div>

          {/* Add Evidence & Spawn Child Branch */}
          <div
            className="xl:col-span-5 rounded-xl border p-4 space-y-4 text-xs"
            style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
          >
            <form onSubmit={handleAddEvidence} className="space-y-2.5">
              <p className="font-semibold text-slate-200">Submit New Evidence to Branch {selected.branch_code}</p>
              <div className="flex gap-2">
                <select
                  value={evPolarity}
                  onChange={(e) => setEvPolarity(e.target.value as any)}
                  className="rounded border border-slate-700 bg-slate-950 px-2 py-1.5 text-slate-100"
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
                  className="w-36 rounded border border-slate-700 bg-slate-950 px-2 py-1.5 text-slate-100"
                />
              </div>
              <input
                type="text"
                value={evDesc}
                onChange={(e) => setEvDesc(e.target.value)}
                placeholder="Observed check or measurement note..."
                className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-100"
                required
              />
              <button
                type="submit"
                disabled={submittingEv}
                className="rounded bg-cyan-500 px-3 py-1.5 font-semibold text-slate-950"
              >
                {submittingEv ? "Updating..." : "Add Evidence & Re-Score"}
              </button>
            </form>

            <form onSubmit={handleSpawnChild} className="space-y-2.5 pt-3 border-t border-slate-800">
              <p className="font-semibold text-slate-200 flex items-center gap-1.5">
                <PlusCircle className="h-3.5 w-3.5 text-amber-400" />
                Spawn Sub-Branch under {selected.branch_code}
              </p>
              <input
                type="text"
                value={childTitle}
                onChange={(e) => setChildTitle(e.target.value)}
                placeholder="Sub-branch title..."
                className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-100"
                required
              />
              <input
                type="text"
                value={childText}
                onChange={(e) => setChildText(e.target.value)}
                placeholder="Hypothesis or diagnostic check..."
                className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-100"
                required
              />
              <button
                type="submit"
                disabled={submittingChild}
                className="rounded border border-amber-500/40 bg-amber-500/15 px-3 py-1.5 font-semibold text-amber-200"
              >
                {submittingChild ? "Creating..." : "Create Sub-Branch"}
              </button>
            </form>

            <div className="pt-3 border-t border-slate-800 space-y-2">
              <p className="font-semibold text-slate-200">
                Investigator Decision on Branch {selected.branch_code}
              </p>
              <input
                type="text"
                value={statusReason}
                onChange={(e) => setStatusReason(e.target.value)}
                placeholder="Reason for downgrade, archive, or re-investigation..."
                className="w-full rounded border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-slate-100"
              />
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={updatingStatus}
                  onClick={() => handleStatusChange("investigating")}
                  className="rounded border border-amber-500/40 px-2.5 py-1 text-amber-300"
                >
                  Investigate
                </button>
                <button
                  type="button"
                  disabled={updatingStatus}
                  onClick={() => handleStatusChange("contradicted")}
                  className="rounded border border-rose-500/40 px-2.5 py-1 text-rose-300"
                >
                  Downgrade
                </button>
                <button
                  type="button"
                  disabled={updatingStatus}
                  onClick={() => handleStatusChange("pruned")}
                  className="rounded border border-slate-600 px-2.5 py-1 text-slate-300"
                >
                  Archive (Preserve History)
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {timeline.length > 0 && (
        <div
          className="rounded-xl border p-4 space-y-2 text-xs"
          style={{ backgroundColor: TEMPORAL_PALETTE.panel, borderColor: "#1E293B" }}
        >
          <h4 className="font-semibold text-slate-200">Branch Evolution Timeline</h4>
          <div className="space-y-1.5 max-h-44 overflow-y-auto">
            {timeline.map((ev) => (
              <div key={ev.id} className="flex justify-between gap-2 text-slate-300 border-b border-slate-800 pb-1">
                <span>
                  <strong className="text-cyan-300">{ev.new_status}</strong> ({ev.new_score}) — {ev.change_reason}
                </span>
                <span className="font-mono text-[10px] text-slate-500 shrink-0">{ev.created_at}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
