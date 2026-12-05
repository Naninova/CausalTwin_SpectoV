"use client";

import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export function SensorHealthChart({
  sensors,
}: {
  sensors: Array<{
    sensor: string;
    mean: number | null;
    std: number | null;
    min: number | null;
    max: number | null;
  }>;
}) {
  if (!sensors || sensors.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center text-xs text-slate-500">
        Associate a validated dataset to view sensor operating ranges.
      </div>
    );
  }

  const chartData = sensors.map((s) => ({
    sensor: s.sensor,
    mean: s.mean ?? 0,
    spread: s.std ?? 0,
  }));

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
          <CartesianGrid stroke="#1E293B" strokeDasharray="3 3" />
          <XAxis
            dataKey="sensor"
            stroke="#64748B"
            tick={{ fontSize: 10, fill: "#94A3B8" }}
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
          <Bar dataKey="mean" name="Mean Value" fill="#3B82F6" radius={[4, 4, 0, 0]} isAnimationActive={false} />
          <Bar dataKey="spread" name="Std Dev" fill="#22D3EE" radius={[4, 4, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
