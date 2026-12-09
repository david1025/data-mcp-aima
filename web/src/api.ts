export type Profile = {
  username: string;
  display_name: string;
  role: 'administrator' | 'auditor';
  must_change_password: boolean;
  csrf_token: string;
};

let csrf = '';

export function setCsrf(token: string) {
  csrf = token;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (csrf && init.method && init.method !== 'GET') headers.set('x-csrf-token', csrf);
  if (init.body && !(init.body instanceof FormData) && !headers.has('content-type')) {
    headers.set('content-type', 'application/json');
  }
  const response = await fetch(path, { ...init, headers, credentials: 'include' });
  if (response.status === 401) {
    setCsrf('');
    if (!path.endsWith('/session')) window.location.hash = '#/login';
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const message = payload.message || payload.detail || response.statusText;
    throw new ApiError(response.status, typeof message === 'string' ? message : '请求失败');
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}
