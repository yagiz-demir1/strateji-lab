// Çizimlerin geometrisi (G-096): zaman ↔ grafik sıra numarası (logical) dönüşümü ve isabet denetimi.
// Saf fonksiyonlar; grafik kütüphanesine bağlı değil, Node ile test edilir (tests/js/drawings.test.mjs).
//
// Çizim noktaları mumun zamanına (UNIX saniyesi) bağlıdır. Ekranda konum, mumların sıra numarası (logical)
// üzerinden bulunur: mumun zamanı tam sayı, mumlar arası zaman orantılı, verinin dışı tipik adımla uzatılır.
// Böylece günlük grafikte çizilen çizgi haftalık grafikte de aynı tarihlerde durur.

const DEFAULT_STEP = 86400;
const STEP_SAMPLE = 20;

/** Tipik mum aralığı: son aralıkların ortancası (hafta sonu boşlukları adımı bozmaz). */
export function barStep(times) {
  const count = times.length;
  if (count < 2) return DEFAULT_STEP;
  const gaps = [];
  for (let i = Math.max(1, count - STEP_SAMPLE); i < count; i += 1) gaps.push(times[i] - times[i - 1]);
  gaps.sort((a, b) => a - b);
  return gaps[Math.floor((gaps.length - 1) / 2)] || DEFAULT_STEP;
}

/** Son indeks: times[index] ≤ time olan en büyük indeks (times artan sıralı). */
function floorIndex(times, time) {
  let low = 0;
  let high = times.length - 1;
  while (low < high) {
    const middle = Math.ceil((low + high) / 2);
    if (times[middle] <= time) low = middle;
    else high = middle - 1;
  }
  return low;
}

/** Zamanın grafikteki sıra numarası; veri yoksa null. */
export function timeToLogical(times, time) {
  const count = times.length;
  if (count === 0) return null;
  const step = barStep(times);
  if (time <= times[0]) return (time - times[0]) / step;
  if (time >= times[count - 1]) return count - 1 + (time - times[count - 1]) / step;
  const index = floorIndex(times, time);
  return index + (time - times[index]) / (times[index + 1] - times[index]);
}

/** Sıra numarasının zamanı (timeToLogical'ın tersi); veri yoksa null. */
export function logicalToTime(times, logical) {
  const count = times.length;
  if (count === 0) return null;
  const step = barStep(times);
  if (logical <= 0) return Math.round(times[0] + logical * step);
  if (logical >= count - 1) return Math.round(times[count - 1] + (logical - (count - 1)) * step);
  const index = Math.floor(logical);
  return Math.round(times[index] + (logical - index) * (times[index + 1] - times[index]));
}

/** (px, py) noktasının [a, b] doğru parçasına uzaklığı. */
export function distanceToSegment(px, py, ax, ay, bx, by) {
  const dx = bx - ax;
  const dy = by - ay;
  const lengthSquared = dx * dx + dy * dy;
  const t = lengthSquared === 0 ? 0 : Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / lengthSquared));
  return Math.hypot(px - (ax + t * dx), py - (ay + t * dy));
}

/**
 * Ekrandaki şekillerde (x, y) noktasına isabet eden çizim: { id, part } ya da null.
 * part: uç noktası için sıra numarası (0, 1, 2), gövde için 'body'. Listede sonraki çizim üstte çizildiği için önce
 * o denetlenir; bir çizimde önce uçlar, sonra gövde. Yatay çizgi bütün genişlikte uzanır; Fibonacci'de seviye
 * çizgileri, dikdörtgen ve ölçümde içi, metinde yazı kutusu (shape.box), kanalda iki çizgi (shape.lines) gövdedir.
 */
export function hitTest(shapes, x, y, tolerance) {
  for (let i = shapes.length - 1; i >= 0; i -= 1) {
    const hit = hitShape(shapes[i], x, y, tolerance);
    if (hit !== null) return { id: shapes[i].id, part: hit };
  }
  return null;
}

/** Bir şekle isabet: uç noktası sıra numarası, 'body' ya da null. */
function hitShape(shape, x, y, tolerance) {
  const points = shape.points;
  if (shape.type === 'yatay') return Math.abs(y - points[0].y) <= tolerance ? 'body' : null;
  if (shape.type === 'dikey') return Math.abs(x - points[0].x) <= tolerance ? 'body' : null;
  if (shape.type === 'metin') {
    const box = shape.box;
    const inside = box && x >= box.x - tolerance && x <= box.x + box.width + tolerance
      && y >= box.y - tolerance && y <= box.y + box.height + tolerance;
    return inside ? 'body' : null;
  }
  for (let p = 0; p < points.length; p += 1) {
    if (Math.hypot(x - points[p].x, y - points[p].y) <= tolerance + 2) return p;
  }
  const [a, b] = points;
  if (shape.type === 'trend') return distanceToSegment(x, y, a.x, a.y, b.x, b.y) <= tolerance ? 'body' : null;
  if (shape.type === 'yatay-isin') return Math.abs(y - a.y) <= tolerance && x >= a.x - tolerance ? 'body' : null;
  if (shape.type === 'isin' || shape.type === 'uzatilmis') {
    const [c, d] = shape.segment;
    return distanceToSegment(x, y, c.x, c.y, d.x, d.y) <= tolerance ? 'body' : null;
  }
  if (shape.type === 'kanal') {
    const lines = shape.lines;
    const onLine = [lines.base, lines.parallel].some(([c, d]) => distanceToSegment(x, y, c.x, c.y, d.x, d.y) <= tolerance);
    return onLine ? 'body' : null;
  }
  const left = Math.min(a.x, b.x);
  const right = Math.max(a.x, b.x);
  if (shape.type === 'fib') {
    const onLevel = shape.levels.some((level) => distanceToSegment(x, y, left, level.y, right, level.y) <= tolerance);
    return onLevel ? 'body' : null;
  }
  // dikdortgen, olcum: içi de gövde sayılır
  const top = Math.min(a.y, b.y);
  const bottom = Math.max(a.y, b.y);
  const inside = x >= left - tolerance && x <= right + tolerance && y >= top - tolerance && y <= bottom + tolerance;
  return inside ? 'body' : null;
}

// --- G-100: Fibonacci, ölçüm, kanal, mıknatıs --------------------------------------------------

export const FIB_RATIOS = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];

/** Fibonacci düzeltme seviyeleri: oran 0 ikinci noktanın, 1 ilk noktanın fiyatı. */
export function fibLevels(price0, price1) {
  return FIB_RATIOS.map((ratio) => ({ ratio, price: ratio === 0 ? price1 : ratio === 1 ? price0 : price1 + (price0 - price1) * ratio }));
}

/** Ölçüm: fiyat farkı, ilk fiyata göre yüzde, mum sayısı (pozitif). */
export function measure(point0, point1, bars) {
  const diff = point1.price - point0.price;
  return { diff, percent: point0.price !== 0 ? diff / point0.price : 0, bars: Math.abs(Math.round(bars)) };
}

/** Kanal: taban [a, b] ve c'den geçen paralel çizgi (ekran koordinatları). */
export function channelLines(a, b, c) {
  const baseY = a.x === b.x ? a.y : a.y + ((c.x - a.x) * (b.y - a.y)) / (b.x - a.x);
  const offset = c.y - baseY;
  return { base: [a, b], parallel: [{ x: a.x, y: a.y + offset }, { x: b.x, y: b.y + offset }] };
}

/** Mıknatıs: fiyat, mumun açılış, yüksek, düşük ve kapanışından en yakınına oturur (mum yoksa aynen). */
export function snapToBar(price, bar) {
  if (!bar) return price;
  return [bar.open, bar.high, bar.low, bar.close].reduce((best, value) =>
    (Math.abs(value - price) < Math.abs(best - price) ? value : best));
}

// --- 06.12: ışın ve uzatılmış çizgi ---------------------------------------------------------------

/**
 * a → b doğrusunu uzatır: forward b'nin ötesine, back a'nın gerisine. Dönen [başlangıç, bitiş] ekran dışına taşar;
 * tuval fazlasını kırpar. a ile b aynı noktaysa uzatılmaz.
 */
export function extendSegment(a, b, { back = false, forward = true, length = 100000 } = {}) {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const size = Math.hypot(dx, dy);
  if (size === 0) return [{ ...a }, { ...b }];
  const k = length / size;
  const start = back ? { x: a.x - dx * k, y: a.y - dy * k } : { x: a.x, y: a.y };
  const end = forward ? { x: b.x + dx * k, y: b.y + dy * k } : { x: b.x, y: b.y };
  return [start, end];
}
