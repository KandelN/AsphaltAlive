const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

function withBase(path) {
  return `${API_BASE}${path}`;
}

async function parseJson(response) {
  if (!response.ok) {
    let message = 'Request failed';
    try {
      const payload = await response.json();
      message = payload.detail || payload.message || message;
    } catch {
      // ignore
    }
    throw new Error(message);
  }
  return response.json();
}

export async function resolveContext(payload) {
  const response = await fetch(withBase('/api/context/resolve'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return parseJson(response);
}

export async function generateDemoDataset(payload) {
  const response = await fetch(withBase('/api/mock-sensor/generate'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return parseJson(response);
}

export async function runAnalysis(payload) {
  const response = await fetch(withBase('/api/analysis/run'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return parseJson(response);
}
