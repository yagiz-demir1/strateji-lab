// Zaman dilimleri (G-075, G-082). `code` sunucunun (`/api/candles`) kullandığı kod, `label` düğmedeki yazı.

export const TIMEFRAMES = [
  { code: '1h', label: '1s', title: '1 saat', ready: true },
  { code: '2h', label: '2s', title: '2 saat', ready: true },
  { code: '4h', label: '4s', title: '4 saat', ready: true },
  { code: '1d', label: '1G', title: 'Günlük', ready: true },
  { code: '1w', label: '1H', title: 'Haftalık', ready: true },
  { code: '1mo', label: '1A', title: 'Aylık', ready: true },
];

export const DEFAULT_TIMEFRAME = '1d';

export function timeframeByCode(code) {
  return TIMEFRAMES.find((t) => t.code === code);
}

export function isIntraday(code) {
  return ['1h', '2h', '4h'].includes(code);
}
