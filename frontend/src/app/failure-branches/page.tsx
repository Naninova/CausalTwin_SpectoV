"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Sliders, Workflow } from "lucide-react";
import { useActiveProject } from "@/hooks/useActiveProject";
import { tfiFetch } from "@/lib/tfiApi";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent } from "@/components/ui/Card";
import { ErrorState, LoadingState } from "@/components/ui/States";
import {
  BranchNode,
  BranchTimelineExplorer,
} from "@/components/tfi/BranchTimelineExplorer";

export default function FailureBranchesPage() {
  const router = useRouter();
  const { activeProjectId } = useActiveProject();
  const projectScope = activeProjectId || "demo-apu-project";

  const [incidents, setIncidents] = useState<any[]>([]);
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);
  const [graph, setGraph] = useState<{
    nodes: BranchNode[];
    edges: Array<{ source: string; target: string }>;
    timeline: Array<Record<string, any>>;
  } | null>(null);
  const [selectedBranch, setSelectedBranch] = useState<BranchNode | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadBranches = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const incs = await tfiFetch<any[]>(
        `/incidents?project_id=${encodeURIComponent(projectScope)}`
      );
      setIncidents(incs);
      const targetId =
        selectedIncidentId && incs.some((i) => i.id === selectedIncidentId)
          ? selectedIncidentId
          : incs[0]?.id || null;
      setSelectedIncidentId(targetId);

      if (targetId) {
        const g = await tfiFetch<any>(
          `/incidents/${targetId}/graph?project_id=${encodeURIComponent(projectScope)}`
        );
        setGraph(g);
      } else {
        setGraph(null);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load failure branches.");
    } finally {
      setLoading(false);
    }
  }, [projectScope, selectedIncidentId]);

  useEffect(() => {
    loadBranches();
  }, [loadBranches]);

  if (loading && incidents.length === 0) {
    return <LoadingState message="Loading Temporal Failure Branch Explorer..." />;
  }
  if (error && incidents.length === 0) {
    return <ErrorState title="Failure Branch Explorer Unavailable" message={error} onRetry={loadBranches} />;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Badge tone="purple">TEMPORAL FAILURE BRANCH INTELLIGENCE</Badge>
            <Badge tone="info">Project: {projectScope}</Badge>
          </div>
          <h1 className="mt-2 text-2xl font-semibold text-slate-100 tracking-tight">
            Failure Branch Explorer
          </h1>
          <p className="mt-1 text-sm text-slate-400">
            Explore competing failure hypotheses, submit engineer evidence, spawn sub-branches, and compare branch scores.
          </p>
        </div>

        <Button
          variant="secondary"
          onClick={() => router.push("/what-if")}
        >
          <Sliders className="h-4 w-4 text-cyan-400" />
          Test What-If Intervention on Selected Hypothesis
        </Button>
      </div>

      <Card>
        <CardContent className="p-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-[280px] flex-1">
            <Workflow className="h-4 w-4 text-cyan-400 shrink-0" />
            <select
              value={selectedIncidentId || ""}
              onChange={(e) => setSelectedIncidentId(e.target.value || null)}
              className="w-full max-w-xl rounded-lg border border-slate-700/80 bg-navy-950 px-3 py-2 text-xs text-slate-100"
            >
              {incidents.length === 0 && (
                <option value="">No incidents in project — launch one from Dashboard</option>
              )}
              {incidents.map((inc) => (
                <option key={inc.id} value={inc.id}>
                  {inc.title} ({inc.timestamp})
                </option>
              ))}
            </select>
          </div>
          <Button size="sm" variant="secondary" onClick={loadBranches}>
            Refresh Graph
          </Button>
        </CardContent>
      </Card>

      {selectedIncidentId && graph ? (
        <BranchTimelineExplorer
          incidentId={selectedIncidentId}
          projectId={projectScope}
          nodes={graph.nodes || []}
          edges={graph.edges || []}
          timeline={graph.timeline || []}
          selectedBranch={selectedBranch}
          onSelectBranch={setSelectedBranch}
          onUpdated={loadBranches}
        />
      ) : (
        <Card>
          <CardContent className="p-6 text-sm text-slate-400">
            No failure investigation selected. Open a MetroPT-3 Historical Failure Window from the{" "}
            <button
              type="button"
              onClick={() => router.push("/")}
              className="text-cyan-300 underline"
            >
              Dashboard
            </button>{" "}
            to generate competing temporal branches.
          </CardContent>
        </Card>
      )}
    </div>
  );
}
