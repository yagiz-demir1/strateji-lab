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
 * part: uç noktası için sıra numarası (0, 1), gövde için 'body'. Listede sonraki çizim üstte çizildiği için önce o
 * denetlenir; bir çizimde önce uçlar, sonra gövde. Yatay çizgi bütün genişlikte uzanır.
 */
export function hitTest(shapes, x, y, tolerance) {
  for (let i = shapes.length - 1; i >= 0; i -= 1) {
    const shape = shapes[i];
    const points = shape.points;
    if (shape.type === 'yatay') {
      if (Math.abs(y - points[0].y) <= tolerance) return { id: shape.id, part: 'body' };
      continue;
    }
    for (let p = 0; p < points.length; p += 1) {
      if (Math.hypot(x - points[p].x, y - points[p].y) <= tolerance + 2) return { id: shape.id, part: p };
    }
    const [a, b] = points;
    if (distanceToSegment(x, y, a.x, a.y, b.x, b.y) <= tolerance) return { id: shape.id, part: 'body' };
  }
  return null;
}
