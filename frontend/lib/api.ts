const base = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
type TokenGetter = () => Promise<string | null>;
let clerkTokenGetter: TokenGetter | null = null;

export function setClerkTokenGetter(getter: TokenGetter) {
  clerkTokenGetter = getter;
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = await clerkTokenGetter?.();
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`${base}${path}`, { ...options, credentials: "include", headers });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed (${response.status})`);
  }
  return response.status === 204 ? undefined as T : response.json();
}
export type Note = { id: string; title: string; plain_text_content: string; status: "draft"|"published"|"archived"; owner_id: string; collection_id?: string; tags: string[]; updated_at: string; next_review_at?: string };
export type Collection = { id: string; name: string; description: string; note_count: number };
