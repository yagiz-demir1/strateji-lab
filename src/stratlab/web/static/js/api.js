// Sunucuya istekler (G-074, G-083, G-084).

async function request(url, options = {}) {
  const response = await fetch(url, options);
  let body = null;
  try { body = await response.json(); } catch { body = null; }
  if (!response.ok) throw new Error(body?.detail ?? `Sunucu hatası (${response.status})`);
  return body;
}

export function fetchSymbols() { return request('/api/symbols'); }
export function fetchCandles(symbol, timeframe) { return request(`/api/candles?symbol=${symbol}&timeframe=${timeframe}`); }
export function fetchIndicators() { return request('/api/indicators'); }
export function fetchIndicatorData(name, symbol, timeframe, params = {}) {
  const q = new URLSearchParams({ symbol, timeframe, name });
  for (const [k, v] of Object.entries(params)) if (v != null) q.set(k, String(v));
  return request(`/api/indicator?${q}`);
}
export function fetchFinancials(symbol, period = 'annual') { return request(`/api/financials?symbol=${symbol}&period=${period}`); }
export function fetchWatchlists() { return request('/api/watchlists'); }
export function saveWatchlist(name, symbols) {
  return request(`/api/watchlists/${encodeURIComponent(name)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ symbols }),
  });
}
export function deleteWatchlist(name) {
  return request(`/api/watchlists/${encodeURIComponent(name)}`, { method: 'DELETE' });
}
