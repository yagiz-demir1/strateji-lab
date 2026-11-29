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
  const query = (text ?? '').trim().toLocaleUpperCase('tr-TR');
  if (!query) return null;
  const upper = (value) => value.toLocaleUpperCase('tr-TR');
  const byCode = symbols.find((s) => upper(s.symbol) === query)
    ?? symbols.find((s) => upper(displayCode(s.symbol)) === query)
    ?? symbols.find((s) => upper(s.name) === query);
  return byCode ? byCode.symbol : null;
}
