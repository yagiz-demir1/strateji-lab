// Sayı ve fiyat biçimleri (G-075). Arayüzde sayılar Türkçe yazılır: 1.234,50 ve %0,41.

const formatters = new Map();

function numberFormat(decimals) {
  if (!formatters.has(decimals)) {
    formatters.set(decimals, new Intl.NumberFormat('tr-TR', {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    }));
  }
  return formatters.get(decimals);
}

function isNumber(value) {
  return typeof value === 'number' && Number.isFinite(value);
}

/** Dövizde 4, diğer varlıklarda 2 ondalık hane. */
export function priceDecimals(assetClass) {
  return assetClass === 'doviz' ? 4 : 2;
}

/** 1234.5 → "1.234,50". Sayı değilse "–". */
export function formatPrice(value, decimals = 2) {
  return isNumber(value) ? numberFormat(decimals).format(value) : '–';
}

/** Önceki kapanıştan bu kapanışa değişim: "+1,20 (+%0,41)". Hesaplanamıyorsa boş metin. */
export function formatChange(prevClose, close, decimals = 2) {
  if (!isNumber(prevClose) || !isNumber(close) || prevClose === 0) return '';
  const diff = close - prevClose;
  const sign = diff < 0 ? '-' : '+';
  const pct = Math.abs(diff / prevClose) * 100;
  return `${sign}${formatPrice(Math.abs(diff), decimals)} (${sign}%${formatPrice(pct, 2)})`;
}

/** Hacim kısa yazılır: 12.400 → "12,4 B", 12.400.000 → "12,4 Mn", 3,2 milyar → "3,2 Mr". */
export function formatVolume(value) {
  if (!isNumber(value)) return '–';
  const units = [[1e9, 'Mr'], [1e6, 'Mn'], [1e3, 'B']];
  for (const [size, unit] of units) {
    if (Math.abs(value) >= size) return `${numberFormat(1).format(value / size)} ${unit}`;
  }
  return numberFormat(0).format(value);
}

/**
 * Sol üstteki mum bilgisi için metinler.
 * Değişim önceki kapanışa göredir; önceki mum yoksa (ilk mum) açılışa göre.
 */
export function legendParts(bar, prevClose, decimals = 2) {
  const reference = isNumber(prevClose) ? prevClose : bar.open;
  return {
    open: formatPrice(bar.open, decimals),
    high: formatPrice(bar.high, decimals),
    low: formatPrice(bar.low, decimals),
    close: formatPrice(bar.close, decimals),
    change: formatChange(reference, bar.close, decimals),
    up: bar.close >= reference,
    volume: formatVolume(bar.volume),
  };
}
