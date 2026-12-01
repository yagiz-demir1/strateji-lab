// Sağ paneldeki hazır sembol listeleri ve sembol arama (G-075, G-084).

export const DEFAULT_LIST = 'BIST30';

const BUILTIN_LABELS = {
  'BIST30': 'BIST 30',
  'DAX40': 'DAX 40',
  'NASDAQ100': 'NASDAQ 100',
  'Emtia': 'Emtia',
  'Döviz': 'Döviz'
};

/** 
 * API'den gelen listeleri ve sembol verisini birleştirir. 
 * [{name, symbols: [string], builtin: bool}] -> [{key, label, symbols: [object], builtin}] 
 */
export function mergeLists(apiLists, allSymbols) {
  const bySymbol = new Map(allSymbols.map((s) => [s.symbol, s]));
  return apiLists.map((list) => ({
    key: list.name,
    label: list.builtin ? (BUILTIN_LABELS[list.name] || list.name) : list.name,
    symbols: (list.symbols || []).map((s) => bySymbol.get(s)).filter(Boolean),
    builtin: list.builtin,
  }));
}

/** Listede gösterilen kısa kod: "THYAO.IS" → "THYAO", "USDTRY=X" → "USDTRY". */
export function displayCode(symbol) {
  return symbol.replace(/\.(IS|DE)$/, '').replace(/=X$/, '');
}

/**
 * Arama kutusuna yazılanı sembole çevirir; bulunamazsa null.
 */
export function resolveSymbol(symbols, text) {
  const query = normalize(text ?? '');
  if (!query) return null;
  const found = symbols.find((s) => normalize(s.symbol) === query)
    ?? symbols.find((s) => normalize(displayCode(s.symbol)) === query)
    ?? symbols.find((s) => normalize(s.name).includes(query));
  return found ? found.symbol : null;
}

function normalize(value) {
  return value.trim().toLocaleUpperCase('tr-TR').replace(/İ/g, 'I');
}
