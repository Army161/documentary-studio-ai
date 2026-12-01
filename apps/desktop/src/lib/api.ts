/**
 * Real localhost FastAPI client with per-session Bearer token authentication.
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

let sessionToken: string | null = null;
let sessionPromise: Promise<string> | null = null;

export async function ensureSessionToken(): Promise<string> {
  if (sessionToken) return sessionToken;
  if (!sessionPromise) {
    sessionPromise = fetch('/api/v1/system/session')
      .then(async (res) => {
        if (!res.ok) {
          throw new ApiError(res.status, 'SESSION_INIT_FAILED', 'Unable to connect to local Documentary Studio AI backend.');
        }
        const data = await res.json();
        sessionToken = data.session_token as string;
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
  return `/api/v1/files/read?path=${encodeURIComponent(filePath)}&token=${encodeURIComponent(sessionToken)}`;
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

  const res = await fetch(path, {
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
