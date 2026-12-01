// Sunucuya istekler (G-074, G-087 API'si).

async function getJson(url) {
  const response = await fetch(url);
  let body = null;
  try { body = await response.json(); } catch { body = null; }
  if (!response.ok) throw new Error(body?.detail ?? `Sunucu hatası (${response.status})`);
  return body;
}

export function fetchSymbols() { return getJson('/api/symbols'); }
export function fetchCandles(symbol, timeframe) { return getJson(`/api/candles?symbol=${symbol}&timeframe=${timeframe}`); }
export function fetchIndicators() { return getJson('/api/indicators'); }
export function fetchIndicatorData(name, symbol, timeframe, params = {}) {
  const query = new URLSearchParams({ symbol, timeframe, name });
  Object.entries(params).forEach(([k, v]) => { if (v != null) query.set(k, String(v)); });
  return getJson(`/api/indicator?${query}`);
}
export function fetchFinancials(symbol, period = 'annual') {
  return getJson(`/api/financials?symbol=${symbol}&period=${period}`);
}
