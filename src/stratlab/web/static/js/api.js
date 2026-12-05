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

function errorMessage(body, status) {
  // FastAPI doğrulama hataları (422) liste döndürür; diğerleri metin.
  const detail = body?.detail;
  if (Array.isArray(detail)) return detail.map((item) => item.msg ?? String(item)).join('; ');
  return detail ?? `Sunucu hatası (${status})`;
}

export async function postStrategyTest(payload) {
  // G-095: kod çalıştıran istek JSON olmalı (G-094 güvenlik kuralı); hata mesajı sunucunun Türkçe metnidir.
  const response = await fetch('/api/strategy/test', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  if (!response.ok) throw new Error(errorMessage(body, response.status));
  return body;
}

export function fetchDrawings(symbol) {
  // G-096: sembolün grafikteki çizimleri.
  return getJson(`/api/drawings?${new URLSearchParams({ symbol })}`);
}

export async function saveDrawings(symbol, drawings) {
  // G-096: sembolün bütün çizimleri yazılır (sunucu biçimi denetler).
  const response = await fetch(`/api/drawings?${new URLSearchParams({ symbol })}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ drawings }),
  });
  let body = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  if (!response.ok) throw new Error(errorMessage(body, response.status));
  return body;
}

