"use client";

import React from "react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";

export function BenchmarkAnomalyChart({
  anomalies,
  total,
}: {
  anomalies: number;
  total: number;
}) {
  const normal = Math.max(0, total - anomalies);
  const data = [
    { name: "Normal Behaviour", value: normal, color: "#1E3A5F" },
    { name: "Flagged Unusual (Isolation Forest)", value: anomalies, color: "#22D3EE" },
  ];

  return (
    <div className="h-52 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            dataKey="value"
            nameKey="name"
            cx="50%"
            cy="50%"
            innerRadius={48}
            outerRadius={72}
            paddingAngle={2}
            isAnimationActive={false}
          >
            {data.map((entry) => (
              <Cell key={entry.name} fill={entry.color} stroke="#0A101E" />
            ))}
          </Pie>
          <Tooltip
            contentStyle={{
              backgroundColor: "#0A101E",
              borderColor: "#334155",
              borderRadius: "8px",
              fontSize: "12px",
              color: "#E2E8F0",
            }}
          />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
