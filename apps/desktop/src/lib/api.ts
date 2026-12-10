/**
 * Real FastAPI client supporting both localhost per-session Bearer auth (default)
 * and opt-in remote cloud backend deployment (Vercel frontend -> Railway/Render/Fly backend).
 * Never mocks or simulates responses; surfaces honest backend/blocked errors directly.
 */

export class ApiError extends Error {
  status: number;
  code: string;
  detail: unknown;

  constructor(status: number, code: string, message: string, detail?: unknown) {
    super(message);
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

export interface SessionInitResult {
  ready: boolean;
  remoteMode: boolean;
  needsApiKey: boolean;
  backendUrl: string;
}

const STORAGE_KEY_API_URL = 'dsai_api_base_url';
const STORAGE_KEY_API_TOKEN = 'dsai_remote_api_key';

let sessionToken: string | null = null;
let sessionPromise: Promise<string> | null = null;
let remoteModeActive = false;

export function getApiBaseUrl(): string {
  const override = typeof window !== 'undefined' ? sessionStorage.getItem(STORAGE_KEY_API_URL) : null;
  const envUrl = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '';
  return (override || envUrl).trim().replace(/\/+$/, '');
}

export function setRemoteCredentials(apiBaseUrl: string, apiKey: string): void {
  const cleanedUrl = apiBaseUrl.trim().replace(/\/+$/, '');
  if (typeof window !== 'undefined') {
    if (cleanedUrl) {
      sessionStorage.setItem(STORAGE_KEY_API_URL, cleanedUrl);
    } else {
      sessionStorage.removeItem(STORAGE_KEY_API_URL);
    }
    if (apiKey.trim()) {
      sessionStorage.setItem(STORAGE_KEY_API_TOKEN, apiKey.trim());
    } else {
      sessionStorage.removeItem(STORAGE_KEY_API_TOKEN);
    }
  }
  sessionToken = apiKey.trim() || null;
}

export function clearRemoteCredentials(): void {
  if (typeof window !== 'undefined') {
    sessionStorage.removeItem(STORAGE_KEY_API_TOKEN);
  }
  sessionToken = null;
}

export function isRemoteModeActive(): boolean {
  return remoteModeActive;
}

export function buildApiUrl(path: string): string {
  const base = getApiBaseUrl();
  if (!base) return path;
  return `${base}${path.startsWith('/') ? path : `/${path}`}`;
}

export async function probeBackendSession(): Promise<SessionInitResult> {
  const base = getApiBaseUrl();
  const url = buildApiUrl('/api/v1/system/session');
  const res = await fetch(url);
  const contentType = res.headers.get('content-type') || '';
  if (!res.ok || !contentType.includes('application/json')) {
    throw new ApiError(
      res.status || 0,
      'BACKEND_UNREACHABLE',
      base
        ? `Unable to reach Documentary Studio AI backend at ${base}. Verify the container is running and DSAI_CORS_ORIGINS includes this site.`
        : 'No backend URL configured. Set VITE_API_BASE_URL in Vercel or enter your Railway/Render backend HTTPS URL below.'
    );
  }
  const data = await res.json();
  remoteModeActive = Boolean(data.remote_mode);

  if (data.remote_mode) {
    const saved = typeof window !== 'undefined' ? sessionStorage.getItem(STORAGE_KEY_API_TOKEN) : null;
    if (saved) {
      sessionToken = saved;
      // Verify saved API key is accepted
      const check = await fetch(buildApiUrl('/api/v1/overview'), {
        headers: { Authorization: `Bearer ${saved}` },
      });
      if (check.ok) {
        return { ready: true, remoteMode: true, needsApiKey: false, backendUrl: base || window.location.origin };
      }
      clearRemoteCredentials();
    }
    return { ready: false, remoteMode: true, needsApiKey: true, backendUrl: base || window.location.origin };
  }

  sessionToken = data.session_token as string;
  return { ready: true, remoteMode: false, needsApiKey: false, backendUrl: base || '127.0.0.1:8742' };
}

export async function ensureSessionToken(): Promise<string> {
  if (sessionToken) return sessionToken;
  if (!sessionPromise) {
    sessionPromise = probeBackendSession()
      .then((info) => {
        if (!info.ready || !sessionToken) {
          throw new ApiError(401, 'REMOTE_AUTH_REQUIRED', 'Remote backend API key is required.');
        }
        return sessionToken;
      })
      .finally(() => {
        sessionPromise = null;
      });
  }
  return sessionPromise;
}

export function getCachedToken(): string | null {
  return sessionToken;
}

export function buildAuthorizedFileUrl(filePath: string | null | undefined): string | null {
  if (!filePath || !sessionToken) return null;
  return buildApiUrl(`/api/v1/files/read?path=${encodeURIComponent(filePath)}&token=${encodeURIComponent(sessionToken)}`);
}

export async function apiRequest<T = any>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    isFormData?: boolean;
  } = {}
): Promise<T> {
  const token = await ensureSessionToken();
  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
  };
  let bodyPayload: BodyInit | undefined;
  if (options.body !== undefined) {
    if (options.isFormData && options.body instanceof FormData) {
      bodyPayload = options.body;
    } else {
      headers['Content-Type'] = 'application/json';
      bodyPayload = JSON.stringify(options.body);
    }
  }

  const res = await fetch(buildApiUrl(path), {
    method: options.method || 'GET',
    headers,
    body: bodyPayload,
  });

  if (!res.ok) {
    let payload: any = null;
    try {
      payload = await res.json();
    } catch {
      payload = null;
    }
    const detail = payload?.detail || payload?.error || payload;
    const code = detail?.code || `HTTP_${res.status}`;
    const message = detail?.message || (typeof detail === 'string' ? detail : res.statusText);
    throw new ApiError(res.status, code, message, detail);
  }

  return (await res.json()) as T;
}
