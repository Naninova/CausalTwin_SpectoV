export const TEMPORAL_PALETTE = {
  background: "#0B1020",
  panel: "#111B2E",
  cyan: "#22D3EE",
  gold: "#EAB308",
  green: "#22C55E",
  amber: "#F59E0B",
  red: "#EF4444",
} as const;

export function branchStatusColor(status: string): string {
  switch (status) {
    case "supported":
    case "verified":
      return TEMPORAL_PALETTE.green;
    case "investigating":
    case "active":
    case "unresolved":
      return TEMPORAL_PALETTE.amber;
    case "contradicted":
    case "pruned":
      return TEMPORAL_PALETTE.red;
    default:
      return TEMPORAL_PALETTE.gold;
  }
}
