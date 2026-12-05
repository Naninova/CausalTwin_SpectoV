const TFI_API_BASE =
  process.env.NEXT_PUBLIC_TFI_API_BASE_URL ||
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
  if (!res.ok) {
    const text = await res.text();
    let msg = `TFI API error (${res.status})`;
    try {
      const parsed = JSON.parse(text);
      msg = parsed.detail || parsed.message || msg;
    } catch {
      if (text) msg = text;
    }
    throw new Error(msg);
  }
  return (await res.json()) as T;
}

export { TFI_API_BASE };
