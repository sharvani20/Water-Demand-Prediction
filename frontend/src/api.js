const BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

async function handleResponse(res) {
  if (res.status === 204) return null;
  const contentType = res.headers.get('content-type') || '';
  const data = contentType.includes('application/json') ? await res.json() : await res.text();
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    if (typeof data === 'string' && data) {
      msg = data;
    } else if (data?.detail) {
      msg = typeof data.detail === 'string' ? data.detail : data.detail.message || JSON.stringify(data.detail);
    }
    const err = new Error(msg);
    err.payload = data;
    err.status = res.status;
    throw err;
  }
  return data;
}

export const api = {
  get: (path) => fetch(`${BASE_URL}${path}`).then(handleResponse),
  post: (path, body) =>
    fetch(`${BASE_URL}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }).then(handleResponse),
  put: (path, body) =>
    fetch(`${BASE_URL}${path}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }).then(handleResponse),
  patch: (path, body) =>
    fetch(`${BASE_URL}${path}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }).then(handleResponse),
  del: (path) =>
    fetch(`${BASE_URL}${path}`, {
      method: 'DELETE',
    }).then(handleResponse),
  upload: (path, formData) =>
    fetch(`${BASE_URL}${path}`, {
      method: 'POST',
      body: formData,
    }).then(handleResponse),
  downloadUrl: (path) => `${BASE_URL}${path}`,
};

export function formatLiters(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '—';
  const num = Number(val);
  return `${Math.round(num).toLocaleString()} L`;
}

export function formatCompactLiters(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return '0';
  const num = Number(val);
  if (Math.abs(num) >= 1_000_000) return `${(num / 1_000_000).toFixed(2)}M L`;
  if (Math.abs(num) >= 1_000) return `${(num / 1_000).toFixed(1)}k L`;
  return `${Math.round(num)} L`;
}
