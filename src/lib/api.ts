const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

export function mediaUrl(path?: string | null): string | null {
  if (!path) return null;
  if (path.startsWith("https://")) return path;
  if (path.startsWith("/") && !path.startsWith("//")) return `${API_BASE}${path}`;
  return null;
}

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const method = options.method?.toUpperCase() || "GET";
  const headers = new Headers(options.headers);
  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    headers.set("X-Detective-Request", "1");
  }
  if (typeof options.body === "string" && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: "include",
    cache: "no-store",
  });

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    const error = await response.json().catch(() => null);
    if (typeof error?.detail === "string") {
      message = error.detail;
    } else if (Array.isArray(error?.detail)) {
      message = error.detail.map((issue: { loc: string[]; msg: string }) => {
        const field = issue.loc.slice(1).join(" ").replaceAll("_", " ");
        return `${field ? field + " · " : ""}${issue.msg}`;
      }).join(". ");
    }
    throw new ApiError(message, response.status);
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}
