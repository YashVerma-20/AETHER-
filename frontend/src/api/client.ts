import { env } from '../config/env';
import { ENDPOINTS, type EndpointKey } from './endpoints';

export class ApiError extends Error {
  constructor(message: string, public status: number | null, public body: unknown = null) {
    super(message);
    this.name = 'ApiError';
  }
}

/** Thrown when a screen needs an endpoint the backend does not provide and demo mode is off. */
export class EndpointUnavailableError extends Error {
  constructor(public endpoint: EndpointKey) {
    super(`${ENDPOINTS[endpoint].method} ${ENDPOINTS[endpoint].path} is not available in the backend yet.`);
    this.name = 'EndpointUnavailableError';
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST';
  body?: unknown;
  signal?: AbortSignal;
  timeoutMs?: number;
}

export function buildPath(endpoint: EndpointKey, params: Record<string, string> = {}): string {
  return Object.entries(params).reduce<string>(
    (p, [k, v]) => p.replace(`{${k}}`, encodeURIComponent(v)),
    ENDPOINTS[endpoint].path,
  );
}

export async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), opts.timeoutMs ?? 30_000);
  opts.signal?.addEventListener('abort', () => controller.abort());

  let res: Response;
  try {
    res = await fetch(`${env.apiBaseUrl}${path}`, {
      method: opts.method ?? 'GET',
      headers: opts.body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
      signal: controller.signal,
    });
  } catch (err) {
    throw new ApiError(
      err instanceof DOMException && err.name === 'AbortError'
        ? 'The request timed out.'
        : 'Cannot reach the AETHER backend. Check that it is running and VITE_API_BASE_URL is correct.',
      null,
    );
  } finally {
    window.clearTimeout(timeout);
  }

  const text = await res.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = text;
    }
  }
  if (!res.ok) {
    const detail =
      body && typeof body === 'object' && 'detail' in body ? String((body as { detail: unknown }).detail) : res.statusText;
    throw new ApiError(`Request failed (${res.status}): ${detail}`, res.status, body);
  }
  return body as T;
}
