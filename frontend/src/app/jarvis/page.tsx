"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useActiveProject } from "@/hooks/useActiveProject";
import { tfiFetch } from "@/lib/tfiApi";
import { Badge } from "@/components/ui/Badge";
import { JarvisAssistantPanel } from "@/components/tfi/JarvisAssistantPanel";

export default function JarvisPage() {
  const { activeProjectId } = useActiveProject();
  const projectScope = activeProjectId || "demo-apu-project";
  const [incidentId, setIncidentId] = useState<string | null>(null);
  const [openAlerts, setOpenAlerts] = useState(0);

  const loadContext = useCallback(async () => {
    try {
      const [incs, als] = await Promise.all([
        tfiFetch<any[]>(`/incidents?project_id=${encodeURIComponent(projectScope)}`),
        tfiFetch<any[]>(`/alerts?project_id=${encodeURIComponent(projectScope)}`),
      ]);
      setIncidentId(incs[0]?.id || null);
      setOpenAlerts(als.filter((a) => !a.acknowledged).length);
    } catch {
      // Handled inside panel
    }
  }, [projectScope]);

  useEffect(() => {
    loadContext();
  }, [loadContext]);

  return (
    <div className="space-y-6">
      <div>
        <div className="flex items-center gap-2">
          <Badge tone="purple">PROACTIVE INDUSTRIAL AI</Badge>
          <Badge tone="info">Project: {projectScope}</Badge>
        </div>
        <h1 className="mt-2 text-2xl font-semibold text-slate-100 tracking-tight">
          JARVIS Industrial Intelligence Assistant
        </h1>
        <p className="mt-1 text-sm text-slate-400">
          Evidence-grounded conversational assistant explaining sensor anomalies, failure branches, causal graphs, and minimal interventions.
        </p>
      </div>

      <JarvisAssistantPanel
        projectId={projectScope}
        incidentId={incidentId}
        openAlertsCount={openAlerts}
      />
    </div>
  );
}
