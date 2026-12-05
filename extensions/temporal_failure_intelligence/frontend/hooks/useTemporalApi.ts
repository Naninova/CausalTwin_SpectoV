export const TFI_API_BASE =
  (typeof process !== "undefined" && process.env?.NEXT_PUBLIC_TFI_API_BASE_URL) ||
  "http://127.0.0.1:8001/api/temporal-intelligence";

export async function tfiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${TFI_API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new Error(data?.detail || `Temporal Intelligence API error (${res.status})`);
  }
  return data as T;
}
