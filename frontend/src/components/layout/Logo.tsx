import React from "react";

export function CausalTwinLogo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="relative flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-cyan-400/30 bg-gradient-to-br from-cyan-500/20 via-blue-500/15 to-violet-500/20 shadow-inner">
        <svg
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          aria-hidden="true"
          className="text-cyan-400"
        >
          <circle cx="6" cy="7" r="2.2" stroke="currentColor" strokeWidth="1.8" />
          <circle cx="18" cy="7" r="2.2" stroke="#60A5FA" strokeWidth="1.8" />
          <circle cx="12" cy="17.5" r="2.4" stroke="#A78BFA" strokeWidth="1.8" />
          <path
            d="M7.9 8.2L10.8 15.3M16.1 8.2L13.2 15.3M8.2 7H15.8"
            stroke="currentColor"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeOpacity="0.85"
          />
        </svg>
      </div>
      {!compact && (
        <div className="min-w-0">
          <div className="flex items-center gap-1.5">
            <span className="text-sm font-semibold tracking-tight text-slate-100">
              CausalTwin
            </span>
            <span className="rounded bg-cyan-500/10 px-1.5 py-0.5 text-[10px] font-mono text-cyan-300 border border-cyan-500/20">
              AI
            </span>
          </div>
          <p className="truncate text-[11px] text-slate-400">
            Failure Investigation Platform
          </p>
        </div>
      )}
    </div>
  );
}
