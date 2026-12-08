// Parametre ızgarası (G-116): metinden okuma ve koddan öneri. Saf fonksiyonlar (tests/js/sweep-grid.test.mjs).
// Yazım: "hizli=10,20,30; yavas=50:200:50" (liste ya da başlangıç:bitiş:adım; parametreler ";" ya da satırla ayrılır).

const NAME = /^[A-Za-z_][A-Za-z0-9_]*$/;
const MAX_VALUES = 20; // sunucudaki sınırla aynı (sweep_api.MAX_VALUES)

function round(value) {
  return Number(value.toFixed(10)); // 0.1 + 0.2 gibi kayan nokta artıkları temizlenir
}

function parseValues(name, text) {
  if (text.includes(':')) {
    const parts = text.split(':').map((part) => part.trim());
    const numbers = parts.map(Number);
    const bad = parts.findIndex((part, i) => part === '' || !Number.isFinite(numbers[i]));
    if (parts.length < 2 || parts.length > 3 || bad !== -1) {
      return { error: `${name}: aralık "başlangıç:bitiş:adım" biçiminde olmalı.` };
    }
    const [start, stop, step = 1] = numbers;
    if (step <= 0) return { error: `${name}: adım 0'dan büyük olmalı.` };
    if (start > stop) return { error: `${name}: aralıkta başlangıç bitişten büyük olamaz.` };
    const count = Math.floor((stop - start) / step + 1e-9) + 1;
    if (count > MAX_VALUES) return { error: `${name}: en fazla ${MAX_VALUES} değer yazılabilir (${count} değer çıktı).` };
    return { values: Array.from({ length: count }, (_, i) => round(start + i * step)) };
  }
  const values = [];
  for (const token of text.split(',').map((part) => part.trim())) {
    const number = token === '' ? NaN : Number(token);
    if (!Number.isFinite(number)) return { error: `${name}: "${token}" bir sayı değil.` };
    if (!values.includes(number)) values.push(number);
  }
  if (values.length > MAX_VALUES) return { error: `${name}: en fazla ${MAX_VALUES} değer yazılabilir (${values.length} değer çıktı).` };
  return { values };
}

/** Metni ızgaraya çevirir: `{grid: {ad: [değerler]}, error: null}` ya da `{grid: null, error: "Türkçe mesaj"}`. */
export function parseGrid(text) {
  const parts = (text ?? '').split(/[;\n]/).map((part) => part.trim()).filter(Boolean);
  if (parts.length === 0) return { grid: null, error: 'En az bir parametre yaz: örnek hizli=10,20,30' };
  const grid = {};
  for (const part of parts) {
    const at = part.indexOf('=');
    if (at === -1) return { grid: null, error: `"${part}": "ad=değerler" biçiminde olmalı.` };
    const name = part.slice(0, at).trim();
    if (!NAME.test(name)) return { grid: null, error: `"${name}" geçerli bir parametre adı değil.` };
    if (Object.hasOwn(grid, name)) return { grid: null, error: `${name} iki kez yazılmış.` };
    const { values, error } = parseValues(name, part.slice(at + 1).trim());
    if (error) return { grid: null, error };
    grid[name] = values;
  }
  return { grid, error: null };
}

/** Izgaradaki kombinasyon sayısı (boş ızgara 0). */
export function comboCount(grid) {
  const lists = Object.values(grid ?? {});
  return lists.length === 0 ? 0 : lists.reduce((total, values) => total * values.length, 1);
}

/**
 * Koddaki `parametreler={...}` sözlüğünün sayılarından başlangıç ızgarası önerir: yarısı, kendisi, bir buçuk katı.
 * Tam sayılar tam sayı kalır. Sayı olmayan parametreler (ör. "sma") atlanır. Sözlük yoksa boş metin.
 */
export function suggestGrid(code) {
  const block = /parametreler\s*=\s*\{([^}]*)\}/.exec(code ?? '');
  if (!block) return '';
  const parts = [];
  for (const [, name, token] of block[1].matchAll(/["'](\w+)["']\s*:\s*(-?\d+(?:\.\d+)?)\s*(?=,|$)/g)) {
    const base = Number(token);
    const whole = !token.includes('.');
    const values = [base / 2, base, base * 1.5].map((value) => (whole ? Math.round(value) : round(value)));
    const unique = [...new Set(values)].filter((value) => value > 0 || base <= 0);
    parts.push(`${name}=${unique.join(',')}`);
  }
  return parts.join('; ');
}

/**
 * G-138: koddaki sayı parametrelerinin komşu değerleri (sağlamlık haritası için): ±%20 ve ±%40.
 * 4 ve fazla parametrede sadece ±%20 (3⁴ = 81 kombinasyon; 5⁴ sınırı aşar). Tam sayılar tam sayı kalır.
 */
export function neighborGrid(code) {
  const block = /parametreler\s*=\s*\{([^}]*)\}/.exec(code ?? '');
  if (!block) return '';
  const found = [...block[1].matchAll(/["'](\w+)["']\s*:\s*(-?\d+(?:\.\d+)?)\s*(?=,|$)/g)];
  const factors = found.length >= 4 ? [0.8, 1, 1.2] : [0.6, 0.8, 1, 1.2, 1.4];
  return found.map(([, name, token]) => {
    const base = Number(token);
    const whole = !token.includes('.');
    const values = factors.map((factor) => (whole ? Math.round(base * factor) : round(base * factor)));
    if (whole && new Set(values).size < 3) values.push(base - 1, base + 1); // küçük tam sayı (ör. 1): en az bir adım
    const unique = [...new Set(values)].sort((a, b) => a - b).filter((value) => value > 0 || base <= 0);
    return `${name}=${unique.join(',')}`;
  }).join('; ');
}

/** G-138: ısı haritası hücresinin seviyesi; en iyinin Sharpe'ını koruma oranı, skorla aynı eşikler (0,7 / 0,4). */
export function heatLevel(value, best) {
  if (value === null || value === undefined) return 'bos';
  if (value <= 0 || best <= 0) return 'h0';
  const kept = value / best;
  return kept >= 0.7 ? 'h3' : (kept >= 0.4 ? 'h2' : 'h1');
}
