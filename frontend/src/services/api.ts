import type {
  GenerateRequestPayload,
  GenerateRunResponse,
  PatternCatalogItem,
} from "../types/ecg";

async function parseJsonOrThrow<T>(resp: Response): Promise<T> {
  const text = await resp.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }
  if (!resp.ok) {
    const detail =
      data && typeof data === "object" && "detail" in data
        ? String((data as { detail: unknown }).detail)
        : text || `Request failed with HTTP ${resp.status}`;
    throw new Error(detail);
  }
  return data as T;
}

export const cardioApi = {
  async listPatterns(signal?: AbortSignal): Promise<PatternCatalogItem[]> {
    const resp = await fetch("/api/patterns", { signal });
    const data = await parseJsonOrThrow<{ patterns: PatternCatalogItem[] }>(resp);
    return data.patterns;
  },

  async generate(
    payload: GenerateRequestPayload,
    signal?: AbortSignal,
  ): Promise<GenerateRunResponse> {
    const resp = await fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal,
    });
    return parseJsonOrThrow<GenerateRunResponse>(resp);
  },
};

export async function triggerFileDownload(url: string, fallbackFilename: string): Promise<void> {
  const resp = await fetch(url);
  if (!resp.ok) {
    throw new Error(`Download failed (HTTP ${resp.status})`);
  }
  const blob = await resp.blob();
  const disp = resp.headers.get("Content-Disposition") ?? "";
  const match = disp.match(/filename="?([^"]+)"?/i);
  const filename = match?.[1] ?? fallbackFilename;
  const objUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(objUrl), 1500);
}
