// API client. The access token stays in memory; the refresh token is an HttpOnly cookie (FR-AUTH-03).
export interface User {
  id: string;
  username: string;
  display_name: string;
  role: "admin" | "user" | "viewer";
  preferred_lang: "en" | "km";
  telegram_linked: boolean;
  facebook_linked: boolean;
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
  try {
    return await fetch(`/api${path}`, {
      method,
      headers: { ...(body === undefined ? {} : { "Content-Type": body instanceof Blob ? "application/octet-stream" : "application/json" }), ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body === undefined || body instanceof Blob ? body : JSON.stringify(body),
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

/** One refresh at a time, also between browser tabs: each refresh token works only once (FR-AUTH-04). */
export function refreshSession(): Promise<Session> {
  const run = async () => {
    const res = await request("/auth/refresh", "POST");
    if (!res.ok) throw await failure(res);
    const session: Session = await res.json();
    startSession(session);
    return session;
  };
  refreshing ??= (navigator.locks ? navigator.locks.request("shf-refresh", run) : run()).finally(() => {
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

/** A picture behind the sign-in, such as a photo from a camera. */
export async function picture(path: string): Promise<Blob> {
  return (await send(path, "GET")).blob();
}

export async function download(path: string) {
  const res = await send(path, "GET");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(await res.blob());
  link.download = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") ?? "")?.[1] ?? "export.csv";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
