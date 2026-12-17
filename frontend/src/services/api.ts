import type { ChatProgress, ChatResponse, Document, IndexStatus, Product } from "../types/api";

export interface Account { username: string }
export const sessionExpired = new EventTarget();

export class ApiError extends Error {
  constructor(message: string, public readonly status: number, public readonly field?: string) {
    super(message);
  }
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new Error("Impossible de joindre le backend.");
  }
  if (!response.ok) {
    const error = await response.json().catch(() => null);
    if (response.status === 401 && url.startsWith("/api/") && !url.startsWith("/api/auth/")) {
      sessionExpired.dispatchEvent(new Event("expired"));
    }
    const detail = error?.detail;
    const message = typeof detail === "string" ? detail : detail?.message;
    throw new ApiError(
      typeof message === "string" ? message : "La requête a échoué.",
      response.status,
      typeof detail?.field === "string" ? detail.field : undefined,
    );
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export function loadSession(signal?: AbortSignal): Promise<Account> {
  return request("/api/auth/session", { signal });
}

export function login(username: string, password: string): Promise<Account> {
  return request("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
}

export function register(username: string, password: string): Promise<Account> {
  return request("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
}

export function loadAuthOptions(signal: AbortSignal): Promise<{ registration_enabled: boolean }> {
  return request("/api/auth/options", { signal });
}

export function logout(): Promise<void> {
  return request("/api/auth/logout", { method: "POST" });
}

export async function streamQuestion(
  question: string,
  onProgress: (progress: ChatProgress) => void,
  signal: AbortSignal,
): Promise<ChatResponse> {
  const response = await fetch("/api/chat/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify({ question }),
    signal,
  });
  if (!response.ok) {
    if (response.status === 401) sessionExpired.dispatchEvent(new Event("expired"));
    const error = await response.json().catch(() => null);
    throw new ApiError(
      typeof error?.detail === "string" ? error.detail : "Le flux de réponse est indisponible.",
      response.status,
    );
  }
  if (!response.body) throw new Error("Le navigateur n’a pas reçu le flux de réponse.");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let pending = "";
  try {
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      pending += decoder.decode(chunk.value, { stream: true });
      let boundary = pending.indexOf("\n\n");
      while (boundary >= 0) {
        const lines = pending.slice(0, boundary).split("\n");
        pending = pending.slice(boundary + 2);
        boundary = pending.indexOf("\n\n");
        const event = lines.find((line) => line.startsWith("event: "))?.slice(7);
        const payload = lines.find((line) => line.startsWith("data: "))?.slice(6);
        if (!event || payload === undefined) continue;
        const data = JSON.parse(payload);
        if (event === "complete") return data as ChatResponse;
        if (event === "error") throw new Error(data.message);
        if (event === "stage" || event === "delta" || event === "tool_started" || event === "tool_completed") {
          onProgress({ event, data } as ChatProgress);
        }
      }
    }
    throw new Error("Le flux a été interrompu avant la réponse complète.");
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}

export function loadProducts(signal?: AbortSignal): Promise<Product[]> {
  return request("/api/products", { signal });
}

export function loadDocuments(signal?: AbortSignal): Promise<Document[]> {
  return request("/api/documents", { signal });
}

export function loadDocumentIndex(signal?: AbortSignal): Promise<IndexStatus> {
  return request("/api/documents/index", { signal });
}

export function rebuildDocumentIndex(): Promise<IndexStatus> {
  return request("/api/documents/index", { method: "POST" });
}

export interface IndexProgress { running: boolean; percent: number; message: string }
export function loadIndexProgress(): Promise<IndexProgress> {
  return request("/api/documents/index/progress");
}

export interface ImportPreview {
  document_id: string; filename: string; token: string; errors: string[];
  columns: Record<string, Record<string, string>>;
  rows: { product: Product; before: Product | null; source: string }[];
}
export function previewInventoryImport(id: string): Promise<ImportPreview> {
  return request(`/api/products/import/${encodeURIComponent(id)}`);
}
export function confirmInventoryImport(preview: ImportPreview): Promise<{ updated: number }> {
  return request(`/api/products/import/${encodeURIComponent(preview.document_id)}`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token: preview.token }),
  });
}

export function importDocument(file: File): Promise<Document> {
  const query = new URLSearchParams({ filename: file.name });
  return request(`/api/documents/import?${query}`, {
    method: "POST",
    headers: { "Content-Type": "application/octet-stream" },
    body: file,
  });
}

export function deleteDocument(id: string): Promise<void> {
  return request(`/api/documents/${encodeURIComponent(id)}`, { method: "DELETE" });
}

