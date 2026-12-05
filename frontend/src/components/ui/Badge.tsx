import React from "react";

type BadgeTone = "neutral" | "info" | "success" | "warning" | "danger" | "purple";

const toneMap: Record<BadgeTone, string> = {
  neutral: "bg-slate-800/80 text-slate-300 border-slate-700/80",
  info: "bg-cyan-500/10 text-cyan-300 border-cyan-500/30",
  success: "bg-emerald-500/10 text-emerald-300 border-emerald-500/30",
  warning: "bg-amber-500/10 text-amber-300 border-amber-500/30",
  danger: "bg-rose-500/10 text-rose-300 border-rose-500/30",
  purple: "bg-violet-500/10 text-violet-300 border-violet-500/30",
};

export function Badge({
  tone = "neutral",
  children,
  className = "",
}: {
  tone?: BadgeTone;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-[11px] font-medium tracking-wide ${toneMap[tone]} ${className}`}
    >
      {children}
    </span>
  );
}
