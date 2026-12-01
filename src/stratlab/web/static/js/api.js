// Sunucuya istekler (G-074 API'si). Hata durumunda sunucunun Türkçe mesajıyla Error atılır.

async function getJson(url) {
  const response = await fetch(url);
  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  if (!response.ok) {
    throw new Error(body?.detail ?? `Sunucu hatası (${response.status})`);
  }
  return body;
}

export function fetchSymbols() {
  return getJson('/api/symbols');
}

export function fetchCandles(symbol, timeframe) {
  const query = new URLSearchParams({ symbol, timeframe });
  return getJson(`/api/candles?${query}`);
}

export function fetchIndicators() {
  return getJson('/api/indicators');
}

export function fetchIndicatorData(name, symbol, timeframe, params = {}) {
  // API her parametreyi ayrı sorgu alanı olarak bekler (G-078): ?name=rsi&window=14
  const query = new URLSearchParams({ symbol, timeframe, name });
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null) query.set(key, String(value));
  }
  return getJson(`/api/indicator?${query}`);
}

export function fetchFinancials(symbol, period = 'annual') {
  const query = new URLSearchParams({ symbol, period });
  return getJson(`/api/financials?${query}`);
}
