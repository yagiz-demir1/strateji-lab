// Finansallar sekmesinin çubuk grafikleri (G-102): saf SVG üretimi (kütüphane yok), Node ile test edilir.
// Değerler tablonun birimine bölünür (ör. milyar ₺); eksik değerde çubuk çizilmez, "–" yazılır.

const WIDTH = 360;
const HEIGHT = 190;
const MARGIN = { top: 22, bottom: 26, left: 12, right: 12 };

const escapeText = (text) => String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
  .replace(/"/g, '&quot;');
const missing = (value) => value === null || value === undefined || Number.isNaN(value);
const round = (value) => Math.round(value * 100) / 100;

function formatValue(value, divisor) {
  return (value / divisor).toLocaleString('tr-TR', { minimumFractionDigits: 0, maximumFractionDigits: 1 });
}

/**
 * Gruplu çubuk grafik (SVG metni).
 * categories: x ekseni (yıl ya da çeyrek). series: [{ name, color, values }]. divisor: birim böleni.
 * valueLabels: çubuğun üstüne (eksi çubukta altına) değer yazılır. signColors: { positive, negative } verilirse renk
 * değerin işaretine göre seçilir.
 */
export function barChartSvg({ categories, series, divisor = 1, valueLabels = false, signColors = null,
  width = WIDTH, height = HEIGHT }) {
  const scaled = series.map((item) => item.values.map((value) => (missing(value) ? null : value / divisor)));
  const present = scaled.flat().filter((value) => value !== null);
  const high = Math.max(0, ...present);
  const low = Math.min(0, ...present);
  const span = high - low || 1;
  const plotTop = MARGIN.top;
  const plotHeight = height - MARGIN.top - MARGIN.bottom;
  const y = (value) => plotTop + ((high - value) / span) * plotHeight;
  const zero = round(y(0));
  const groupWidth = (width - MARGIN.left - MARGIN.right) / Math.max(1, categories.length);
  const barWidth = Math.min(36, (groupWidth * 0.62) / Math.max(1, series.length));

  const parts = [`<svg viewBox="0 0 ${width} ${height}" width="100%" role="img" xmlns="http://www.w3.org/2000/svg">`];
  parts.push(`<line class="sifir" x1="${MARGIN.left}" y1="${zero}" x2="${width - MARGIN.right}" y2="${zero}" stroke="#2e2e2e" stroke-width="1"/>`);
  categories.forEach((category, index) => {
    const center = MARGIN.left + groupWidth * (index + 0.5);
    const start = center - (barWidth * series.length) / 2;
    series.forEach((item, s) => {
      const value = scaled[s][index];
      const x = round(start + barWidth * s + 1);
      const labelX = round(x + (barWidth - 2) / 2);
      if (value === null) {
        if (valueLabels) parts.push(`<text class="eksik" x="${labelX}" y="${zero - 5}" text-anchor="middle" fill="#8f8f8f" font-size="11">–</text>`);
        return;
      }
      const top = round(Math.min(y(value), zero));
      const barHeight = round(Math.max(1, Math.abs(y(value) - zero)));
      const color = signColors ? (value < 0 ? signColors.negative : signColors.positive) : item.color;
      parts.push(`<rect class="cubuk" data-seri="${escapeText(item.name)}" data-kategori="${escapeText(category)}" `
        + `x="${x}" y="${top}" width="${round(barWidth - 2)}" height="${barHeight}" fill="${color}" rx="1">`
        + `<title>${escapeText(item.name)} ${escapeText(category)}: ${formatValue(value * divisor, divisor)}</title></rect>`);
      if (valueLabels) {
        const labelY = value < 0 ? round(top + barHeight + 12) : round(top - 5);
        parts.push(`<text class="deger" x="${labelX}" y="${labelY}" text-anchor="middle" fill="#d6d6d6" font-size="11">${formatValue(value * divisor, divisor)}</text>`);
      }
    });
    parts.push(`<text class="kategori" x="${round(center)}" y="${height - 8}" text-anchor="middle" fill="#8f8f8f" font-size="11">${escapeText(category)}</text>`);
  });
  parts.push('</svg>');
  return parts.join('');
}

/** Eksik dönemlerin notu (yoksa boş metin). */
export function missingNote(categories, values) {
  const gaps = categories.filter((_, index) => missing(values[index]));
  if (gaps.length === 0) return '';
  return `${gaps.join(', ')} ${gaps.length === 1 ? 'verisi' : 'verileri'} bulunamadı: çubuk yok, değer –`;
}
