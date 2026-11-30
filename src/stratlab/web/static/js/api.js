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
  const query = new URLSearchParams({ symbol, timeframe, name, params: JSON.stringify(params) });
  return getJson(`/api/indicator?${query}`);
}
