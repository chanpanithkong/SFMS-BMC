// Viewer-only API client: allows GET requests plus auth/profile self-service only.
export interface User {
  id: string;
  username: string;
  display_name: string;
  role: "admin" | "user" | "viewer";
  preferred_lang: "en" | "km";
  telegram_linked: boolean;
  quiet_hours: { start: string; end: string } | null;
  totp_enabled: boolean;
  must_change_password: boolean;
  capabilities: string[];
}

export interface Session {
  access_token: string;
  user: User;
}

export class ApiError extends Error {
  constructor(
    public code: string,
    public message_en: string,
    public message_km: string,
    public status = 0,
    public details: Record<string, string> | null = null
  ) {
    super(message_en);
  }
}

const ALLOWED_MUTATION_PATHS = new Set([
  "/auth/login",
  "/auth/refresh",
  "/auth/logout",
  "/auth/change-password",
  "/auth/ws-ticket",
  "/me",
  "/me/telegram-link",
  "/me/quiet-hours",
]);

let token = "";
let refreshing: Promise<Session> | null = null;
let onSession: (session: Session | null) => void = () => {};

export const setSessionListener = (listener: typeof onSession) => {
  onSession = listener;
};

export function startSession(session: Session | null) {
  token = session?.access_token ?? "";
  onSession(session);
}

async function request(path: string, method: string, body?: unknown): Promise<Response> {
  if (method !== "GET" && !ALLOWED_MUTATION_PATHS.has(path)) {
    throw new ApiError(
      "read_only_app",
      "This viewer app is read-only and cannot change devices or settings.",
      "កម្មវិធីមើលនេះសម្រាប់តែមើលប៉ុណ្ណោះ មិនអាចបញ្ជាឧបករណ៍ ឬកែការកំណត់បានទេ។",
      403
    );
  }
  try {
    return await fetch(`/api${path}`, {
      method,
      headers: {
        ...(body === undefined ? {} : { "Content-Type": "application/json" }),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
    });
  } catch {
    throw new ApiError("offline", "No connection to the server.", "គ្មានការតភ្ជាប់ទៅម៉ាស៊ីនបម្រើទេ។");
  }
}

async function failure(res: Response): Promise<ApiError> {
  const b = await res.json().catch(() => null);
  if (b?.code) return new ApiError(b.code, b.message_en, b.message_km, res.status, b.details);
  return new ApiError("internal_error", "Something went wrong on the server.", "មានបញ្ហានៅលើម៉ាស៊ីនបម្រើ។", res.status);
}

export function refreshSession(): Promise<Session> {
  const run = async () => {
    const res = await request("/auth/refresh", "POST");
    if (!res.ok) throw await failure(res);
    const session: Session = await res.json();
    startSession(session);
    return session;
  };
  refreshing ??= (navigator.locks ? navigator.locks.request("shf-viewer-refresh", run) : run()).finally(() => {
    refreshing = null;
  }) as Promise<Session>;
  return refreshing;
}

async function send(path: string, method: string, body?: unknown): Promise<Response> {
  let res = await request(path, method, body);
  if (res.status === 401) {
    const error = await failure(res);
    if (error.code !== "unauthenticated") throw error;
    try {
      await refreshSession();
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) startSession(null);
      throw e;
    }
    res = await request(path, method, body);
  }
  if (!res.ok) throw await failure(res);
  return res;
}

export async function api<T = unknown>(path: string, method: "GET" | "POST" | "PATCH" | "DELETE" = "GET", body?: unknown): Promise<T> {
  const res = await send(path, method, body);
  return (res.status === 204 ? undefined : await res.json()) as T;
}

export async function login(username: string, password: string, otp?: string): Promise<Session> {
  const res = await request("/auth/login", "POST", { username, password, ...(otp ? { otp } : {}) });
  if (!res.ok) throw await failure(res);
  const session: Session = await res.json();
  startSession(session);
  return session;
}
