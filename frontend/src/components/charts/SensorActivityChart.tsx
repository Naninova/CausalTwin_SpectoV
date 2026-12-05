"use client";

import React from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const COLORS = ["#22D3EE", "#3B82F6", "#A78BFA", "#10B981", "#F59E0B"];

export function SensorActivityChart({
  data,
}: {
  data: Array<Record<string, string | number | null>>;
}) {
  if (!data || data.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-xs text-slate-500">
        No telemetry series available for the selected project.
      </div>
    );
  }

  const keys = Object.keys(data[0]).filter((k) => k !== "index" && k !== "timestamp");

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
          <CartesianGrid stroke="#1E293B" strokeDasharray="3 3" />
          <XAxis
            dataKey="index"
            stroke="#64748B"
            tick={{ fontSize: 11, fill: "#94A3B8" }}
          />
          <YAxis stroke="#64748B" tick={{ fontSize: 11, fill: "#94A3B8" }} />
          <Tooltip
            contentStyle={{
              backgroundColor: "#0A101E",
              borderColor: "#334155",
              borderRadius: "8px",
              fontSize: "12px",
              color: "#E2E8F0",
            }}
          />
          <Legend wrapperStyle={{ fontSize: "11px" }} />
          {keys.map((key, idx) => (
            <Line
              key={key}
              type="monotone"
              dataKey={key}
              stroke={COLORS[idx % COLORS.length]}
              strokeWidth={1.75}
              dot={false}
              isAnimationActive={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
