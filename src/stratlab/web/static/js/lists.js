// Sağ paneldeki hazır sembol listeleri ve sembol arama (G-075).
// Düzenlenebilir izleme listeleri sonraki görevde (G-067 kaydı + web paneli) gelir.

export const LISTS = [
  { key: 'BIST30', label: 'BIST 30', match: (s) => s.indices.includes('BIST30') },
  { key: 'DAX40', label: 'DAX 40', match: (s) => s.indices.includes('DAX40') },
  { key: 'NASDAQ100', label: 'NASDAQ 100', match: (s) => s.indices.includes('NASDAQ100') },
  { key: 'emtia', label: 'Emtia', match: (s) => s.asset_class === 'emtia' },
  { key: 'doviz', label: 'Döviz', match: (s) => s.asset_class === 'doviz' },
  { key: 'endeks', label: 'Endeksler', match: (s) => s.asset_class === 'endeks' },
];

export const DEFAULT_LIST = 'BIST30';

/** Sembol listesinden hazır listeler: [{key, label, symbols}], LISTS sırasıyla. */
export function buildLists(symbols) {
  return LISTS.map((list) => ({ key: list.key, label: list.label, symbols: symbols.filter(list.match) }));
}

/** Listede gösterilen kısa kod: "THYAO.IS" → "THYAO", "USDTRY=X" → "USDTRY". */
export function displayCode(symbol) {
  return symbol.replace(/\.(IS|DE)$/, '').replace(/=X$/, '');
}

/**
 * Arama kutusuna yazılanı sembole çevirir; bulunamazsa null.
 * Sıra: tam kod, kısa kod ("thyao"), adın tamamı ("apple"). Büyük-küçük harf fark etmez.
 */
export function resolveSymbol(symbols, text) {
  const query = normalize(text ?? '');
  if (!query) return null;
  const found = symbols.find((s) => normalize(s.symbol) === query)
    ?? symbols.find((s) => normalize(displayCode(s.symbol)) === query)
    ?? symbols.find((s) => normalize(s.name) === query);
  return found ? found.symbol : null;
}

/**
 * Karşılaştırma için büyük harf. Türkçede "i" büyüyünce "İ", "ı" büyüyünce "I" olur; kodlar ASCII
 * olduğu için ikisi de "I" sayılır ("intc" → INTC, "isctr" → ISCTR). Aynı kural iki tarafa uygulanır.
 */
function normalize(value) {
  return value.trim().toLocaleUpperCase('tr-TR').replace(/İ/g, 'I');
}
