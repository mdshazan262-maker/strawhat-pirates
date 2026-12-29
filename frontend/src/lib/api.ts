import type { FieldError } from "./types";

export class ApiError extends Error {
  status: number;
  errors: FieldError[];
  constructor(status: number, detail: string, errors: FieldError[] = []) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.errors = errors;
  }
  fieldError(field: string): string {
    return this.errors.find((e) => e.field === field)?.message || "";
  }
}

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message;
  if (err instanceof TypeError) return "Unable to reach the server. Check your connection and try again.";
  if (err instanceof Error) return err.message;
  return "Something went wrong. Please try again.";
}

let accessToken: string | null = null;
let onSessionLost: (() => void) | null = null;
let sessionStarted = false;

export function setAccessToken(token: string | null) {
  accessToken = token;
  if (token) {
    sessionStarted = true;
    try {
      document.cookie = "sp_session=1; path=/";
    } catch {
      // document.cookie can throw in sandboxed iframes; non-fatal.
    }
  } else if (typeof document !== "undefined") {
    try {
      document.cookie = "sp_session=; path=/; max-age=0";
    } catch {
      // non-fatal
    }
  }
}

export function hasSessionStarted(): boolean {
  return sessionStarted;
}

export function getAccessToken(): string | null {
  return accessToken;
}

export function setSessionLostHandler(handler: (() => void) | null) {
  onSessionLost = handler;
}

interface RequestOptions {
  method?: string;
  body?: unknown;
  auth?: boolean;
  signal?: AbortSignal;
  retry?: boolean;
}

async function parseError(res: Response): Promise<ApiError> {
  let detail = `Request failed (${res.status}).`;
  let errors: FieldError[] = [];
  try {
    const data = await res.json();
    if (data && typeof data.detail === "string") detail = data.detail;
    if (data && Array.isArray(data.errors)) errors = data.errors;
  } catch {
    if (res.status === 429) detail = "Too many requests. Please wait a moment and try again.";
    if (res.status === 413) detail = "That file is too large to upload.";
  }
  return new ApiError(res.status, detail, errors);
}

async function rawRequest(path: string, options: RequestOptions = {}): Promise<Response> {
  const { method = "GET", body, auth = false, signal } = options;
  const headers: Record<string, string> = { Accept: "application/json" };
  if (auth && accessToken) headers.Authorization = `Bearer ${accessToken}`;
  let payload: BodyInit | undefined;
  if (body instanceof FormData) {
    payload = body;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  return fetch(path, { method, headers, body: payload, credentials: "same-origin", signal });
}

let refreshInFlight: Promise<boolean> | null = null;

export async function refreshSession(): Promise<boolean> {
  if (refreshInFlight) return refreshInFlight;
  refreshInFlight = (async () => {
    try {
      const res = await fetch("/api/v1/auth/refresh", { method: "POST", credentials: "same-origin" });
      if (!res.ok) {
        if (!accessToken) return false;
        accessToken = null;
        return false;
      }
      const data = await res.json();
      accessToken = data.access_token;
      return true;
    } catch {
      return false;
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { auth = false, retry = true } = options;
  let res: Response;
  try {
    res = await rawRequest(path, options);
  } catch (err) {
    if ((err as Error).name === "AbortError") throw err;
    throw new ApiError(0, "Unable to reach the server. Check your connection and try again.");
  }
  if (res.status === 401 && auth && retry && !path.startsWith("/api/v1/auth/login")) {
    const refreshed = accessToken ? await refreshSession() : false;
    if (refreshed) {
      try {
        const retried = await rawRequest(path, { ...options, retry: false });
        if (retried.ok) return (await retried.json()) as T;
        throw await parseError(retried);
      } catch (err) {
        if (err instanceof ApiError) throw err;
        throw new ApiError(0, "Unable to reach the server.");
      }
    }
    if (accessToken) {
      accessToken = null;
      onSessionLost?.();
    }
    throw await parseError(res);
  }
  if (!res.ok) throw await parseError(res);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

const PUBLIC_CACHE_TTL = 25_000;
const publicCache = new Map<string, { at: number; promise: Promise<unknown> }>();

export function invalidatePublicCache(): void {
  publicCache.clear();
}

function withAbort<T>(promise: Promise<T>, signal?: AbortSignal): Promise<T> {
  if (!signal) return promise;
  if (signal.aborted) return Promise.reject(new DOMException("Aborted", "AbortError"));
  return new Promise<T>((resolve, reject) => {
    const onAbort = () => reject(new DOMException("Aborted", "AbortError"));
    signal.addEventListener("abort", onAbort, { once: true });
    promise.then(
      (value) => {
        signal.removeEventListener("abort", onAbort);
        resolve(value);
      },
      (err) => {
        signal.removeEventListener("abort", onAbort);
        reject(err);
      },
    );
  });
}

function cachedPublicGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  const key = `/api/v1/public${path}`;
  const now = Date.now();
  const hit = publicCache.get(key);
  if (hit && now - hit.at < PUBLIC_CACHE_TTL) {
    return withAbort(hit.promise as Promise<T>, signal);
  }
  const promise = request<T>(key).catch((err) => {
    if (publicCache.get(key)?.promise === promise) publicCache.delete(key);
    throw err;
  });
  publicCache.set(key, { at: now, promise });
  return withAbort(promise, signal);
}

export const publicApi = {
  get<T>(path: string, signal?: AbortSignal): Promise<T> {
    return cachedPublicGet<T>(path, signal);
  },
  post<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
    return request<T>(`/api/v1/public${path}`, { method: "POST", body, signal });
  },
};

export const authApi = {
  login<T>(email: string, password: string): Promise<T> {
    return request<T>("/api/v1/auth/login", { method: "POST", body: { email, password } });
  },
  refresh<T>(): Promise<T> {
    return request<T>("/api/v1/auth/refresh", { method: "POST" });
  },
  logout(): Promise<unknown> {
    return request("/api/v1/auth/logout", { method: "POST", auth: true });
  },
  me<T>(): Promise<T> {
    return request<T>("/api/v1/auth/me", { auth: true });
  },
  updateMe<T>(body: unknown): Promise<T> {
    return request<T>("/api/v1/auth/me", { method: "PATCH", body, auth: true });
  },
  changePassword<T>(body: unknown): Promise<T> {
    return request<T>("/api/v1/auth/change-password", { method: "POST", body, auth: true });
  },
  googleExchange<T>(ticket: string): Promise<T> {
    return request<T>("/api/v1/auth/google/exchange", { method: "POST", body: { ticket } });
  },
  googleComplete<T>(ticket: string, password: string): Promise<T> {
    return request<T>("/api/v1/auth/google/complete", { method: "POST", body: { ticket, password } });
  },
};

export const adminApi = {
  get<T>(path: string, signal?: AbortSignal): Promise<T> {
    return request<T>(`/api/v1/admin${path}`, { auth: true, signal });
  },
  async post<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
    const result = await request<T>(`/api/v1/admin${path}`, { method: "POST", body, auth: true, signal });
    invalidatePublicCache();
    return result;
  },
  async put<T>(path: string, body?: unknown): Promise<T> {
    const result = await request<T>(`/api/v1/admin${path}`, { method: "PUT", body, auth: true });
    invalidatePublicCache();
    return result;
  },
  async patch<T>(path: string, body?: unknown): Promise<T> {
    const result = await request<T>(`/api/v1/admin${path}`, { method: "PATCH", body, auth: true });
    invalidatePublicCache();
    return result;
  },
  async delete<T>(path: string): Promise<T> {
    const result = await request<T>(`/api/v1/admin${path}`, { method: "DELETE", auth: true });
    invalidatePublicCache();
    return result;
  },
  async download(path: string): Promise<Blob> {
    let res: Response;
    try {
      res = await rawRequest(`/api/v1/admin${path}`, { auth: true });
      if (res.status === 401) {
        const refreshed = await refreshSession();
        if (refreshed) res = await rawRequest(`/api/v1/admin${path}`, { auth: true });
      }
    } catch {
      throw new ApiError(0, "Unable to reach the server.");
    }
    if (!res.ok) throw await parseError(res);
    return res.blob();
  },
};

export function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === null || value === undefined || value === "") continue;
    search.set(key, String(value));
  }
  const str = search.toString();
  return str ? `?${str}` : "";
}
