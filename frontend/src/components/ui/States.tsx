import React from "react";
import Link from "next/link";
import { AlertTriangle, Clock, Database, Loader2, RefreshCw } from "lucide-react";
import { Card, CardContent } from "./Card";
import { Button } from "./Button";
import { Badge } from "./Badge";

export function LoadingState({ message = "Loading telemetry data..." }: { message?: string }) {
  return (
    <Card>
      <CardContent className="flex flex-col items-center justify-center py-14 text-center">
        <Loader2 className="h-7 w-7 animate-spin text-cyan-400" />
        <p className="mt-3 text-sm font-medium text-slate-200">{message}</p>
        <p className="mt-1 text-xs text-slate-500">Synchronizing with CausalTwin FastAPI backend</p>
      </CardContent>
    </Card>
  );
}

export function ErrorState({
  title = "Unable to load data",
  message,
  onRetry,
}: {
  title?: string;
  message: string;
  onRetry?: () => void;
}) {
  return (
    <Card className="border-rose-500/30">
      <CardContent className="flex flex-col items-center justify-center py-12 text-center">
        <div className="rounded-full bg-rose-500/10 p-3 text-rose-400">
          <AlertTriangle className="h-6 w-6" />
        </div>
        <h3 className="mt-3 text-sm font-semibold text-slate-100">{title}</h3>
        <p className="mt-1 max-w-md text-xs text-slate-400 leading-relaxed">{message}</p>
        {onRetry && (
          <Button variant="secondary" size="sm" className="mt-4" onClick={onRetry}>
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

export function EmptyState({
  title,
  description,
  actionLabel,
  actionHref,
  onAction,
}: {
  title: string;
  description: string;
  actionLabel?: string;
  actionHref?: string;
  onAction?: () => void;
}) {
  return (
    <Card>
      <CardContent className="flex flex-col items-center justify-center py-12 text-center">
        <div className="rounded-full bg-cyan-500/10 p-3 text-cyan-400 border border-cyan-500/20">
          <Database className="h-6 w-6" />
        </div>
        <h3 className="mt-3 text-sm font-semibold text-slate-100">{title}</h3>
        <p className="mt-1 max-w-md text-xs text-slate-400 leading-relaxed">{description}</p>
        {actionLabel && actionHref && (
          <Link href={actionHref} className="mt-4">
            <Button size="sm">{actionLabel}</Button>
          </Link>
        )}
        {actionLabel && onAction && !actionHref && (
          <Button size="sm" className="mt-4" onClick={onAction}>
            {actionLabel}
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

export function PlannedScreen({
  stage,
  title,
  milestone,
  description,
  scientificNote,
  capabilities,
}: {
  stage: string;
  title: string;
  milestone: string;
  description: string;
  scientificNote: string;
  capabilities: string[];
}) {
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <Badge tone="purple">{stage}</Badge>
            <Badge tone="info">{milestone}</Badge>
          </div>
          <h1 className="mt-2 text-2xl font-semibold text-slate-100 tracking-tight">{title}</h1>
          <p className="mt-1 text-sm text-slate-400">{description}</p>
        </div>
        <Link href="/datasets">
          <Button variant="secondary" size="sm">
            Prepare Datasets First
          </Button>
        </Link>
      </div>

      <Card>
        <CardContent className="p-6 space-y-5">
          <div className="flex items-start gap-3 rounded-lg border border-slate-800 bg-navy-950/70 p-4">
            <Clock className="h-5 w-5 text-cyan-400 shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-medium text-slate-100">
                Module Scheduled for Upcoming Milestone
              </p>
              <p className="mt-1 text-xs text-slate-400 leading-relaxed">
                Milestones 1–4 (Backend foundation, Design system, Dashboard & Projects, Dataset
                upload/validation/mapping) are active now. This analytical module connects once its
                dedicated pipeline is activated.
              </p>
            </div>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Planned Capabilities
            </h4>
            <ul className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {capabilities.map((cap) => (
                <li
                  key={cap}
                  className="rounded-lg border border-slate-800/80 bg-navy-950/50 px-3.5 py-2.5 text-xs text-slate-300"
                >
                  {cap}
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-amber-500/20 bg-amber-500/5 px-4 py-3 text-xs text-amber-200/90">
            <span className="font-semibold">Scientific Safeguard: </span>
            {scientificNote}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
