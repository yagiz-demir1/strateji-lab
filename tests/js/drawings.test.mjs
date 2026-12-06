// G-096: çizimlerin zaman ↔ grafik konumu dönüşümü ve isabet denetimi (saf fonksiyonlar).
import test from 'node:test';
import assert from 'node:assert';
import {
  barStep, timeToLogical, logicalToTime, distanceToSegment, hitTest, extendSegment,
} from '../../src/stratlab/web/static/js/drawing-geometry.js';

const DAY = 86400;
// Pazartesi–cuma, iki hafta: hafta sonu boşluğu var.
const MON = 1704067200; // 2024-01-01 (pazartesi) UTC
const TIMES = [0, 1, 2, 3, 4, 7, 8, 9, 10, 11].map((d) => MON + d * DAY);

test('barStep: son aralıkların ortancası (hafta sonu boşluğu adımı bozmaz)', () => {
  assert.strictEqual(barStep(TIMES), DAY);
  assert.strictEqual(barStep([MON]), DAY); // tek mum: varsayılan bir gün
  assert.strictEqual(barStep([]), DAY);
});

test('timeToLogical: mumun zamanı tam sıra numarası verir', () => {
  assert.strictEqual(timeToLogical(TIMES, TIMES[0]), 0);
  assert.strictEqual(timeToLogical(TIMES, TIMES[5]), 5);
  assert.strictEqual(timeToLogical(TIMES, TIMES[9]), 9);
});

test('timeToLogical: mumlar arasındaki zaman orantılı, verinin dışı adımla uzatılır', () => {
  // Cuma (4) ile pazartesi (5) arası 3 gün: cumartesi 4 + 1/3.
  assert.ok(Math.abs(timeToLogical(TIMES, TIMES[4] + DAY) - (4 + 1 / 3)) < 1e-12);
  assert.strictEqual(timeToLogical(TIMES, TIMES[9] + 3 * DAY), 12); // gelecekte 3 adım
  assert.strictEqual(timeToLogical(TIMES, TIMES[0] - 2 * DAY), -2); // geçmişte 2 adım
  assert.strictEqual(timeToLogical([], MON), null);
});

test('logicalToTime: timeToLogical\'ın tersi; tam sayıda mumun zamanı', () => {
  for (let i = 0; i < TIMES.length; i += 1) assert.strictEqual(logicalToTime(TIMES, i), TIMES[i]);
  assert.strictEqual(logicalToTime(TIMES, 12), TIMES[9] + 3 * DAY);
  assert.strictEqual(logicalToTime(TIMES, -1), TIMES[0] - DAY);
  assert.strictEqual(logicalToTime(TIMES, 4 + 1 / 3), TIMES[4] + DAY);
  assert.strictEqual(logicalToTime([], 3), null);
});

test('başka zaman diliminde (haftalık) günlük çizim noktası iki haftanın arasına düşer', () => {
  const weekly = [0, 7, 14].map((d) => MON + d * DAY);
  const wednesday = MON + 2 * DAY;
  assert.ok(Math.abs(timeToLogical(weekly, wednesday) - 2 / 7) < 1e-12);
});

test('distanceToSegment', () => {
  assert.strictEqual(distanceToSegment(5, 3, 0, 0, 10, 0), 3); // dik uzaklık
  assert.strictEqual(distanceToSegment(-4, 3, 0, 0, 10, 0), 5); // uçtan uzaklık
  assert.strictEqual(distanceToSegment(1, 1, 2, 2, 2, 2), Math.SQRT2); // nokta segment
});

test('hitTest: önce uçlar, sonra gövde; yatay çizgi bütün genişlikte; en üstteki çizim önce', () => {
  const shapes = [
    { id: 'y', type: 'yatay', points: [{ x: 50, y: 100 }] },
    { id: 't', type: 'trend', points: [{ x: 100, y: 100 }, { x: 300, y: 200 }] },
  ];
  assert.deepStrictEqual(hitTest(shapes, 102, 99, 6), { id: 't', part: 0 }); // trendin ilk ucu (üstte)
  assert.deepStrictEqual(hitTest(shapes, 300, 203, 6), { id: 't', part: 1 });
  assert.deepStrictEqual(hitTest(shapes, 200, 151, 6), { id: 't', part: 'body' });
  assert.deepStrictEqual(hitTest(shapes, 600, 104, 6), { id: 'y', part: 'body' }); // yatay: her x
  assert.strictEqual(hitTest(shapes, 600, 140, 6), null);
  assert.strictEqual(hitTest([], 1, 1, 6), null);
});

// --- G-100 ---------------------------------------------------------------------------------------
import { fibLevels, measure, channelLines, snapToBar } from '../../src/stratlab/web/static/js/drawing-geometry.js';

test('fibLevels: 0 ikinci noktanın, 1 ilk noktanın fiyatı', () => {
  const levels = fibLevels(279.07, 301.44); // dipten tepeye çizilmiş
  assert.deepStrictEqual(levels.map((l) => l.ratio), [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1]);
  assert.strictEqual(levels[0].price, 301.44);
  assert.strictEqual(levels[6].price, 279.07);
  assert.ok(Math.abs(levels[4].price - (301.44 - 0.618 * (301.44 - 279.07))) < 1e-9); // 287,62
});

test('measure: fiyat farkı, yüzde, mum sayısı', () => {
  const result = measure({ price: 100 }, { price: 103.87 }, 14);
  assert.ok(Math.abs(result.diff - 3.87) < 1e-12);
  assert.ok(Math.abs(result.percent - 0.0387) < 1e-12);
  assert.strictEqual(result.bars, 14);
  assert.strictEqual(measure({ price: 50 }, { price: 45 }, -3).bars, 3); // sola çizilse de mum sayısı pozitif
});

test('channelLines: üçüncü noktadan geçen paralel çizgi', () => {
  const lines = channelLines({ x: 0, y: 100 }, { x: 100, y: 50 }, { x: 50, y: 95 });
  // Taban çizgisi x=50'de y=75; üçüncü nokta 20 piksel aşağıda.
  assert.deepStrictEqual(lines.parallel, [{ x: 0, y: 120 }, { x: 100, y: 70 }]);
  assert.deepStrictEqual(lines.base, [{ x: 0, y: 100 }, { x: 100, y: 50 }]);
});

test('snapToBar: en yakın açılış, yüksek, düşük ya da kapanış', () => {
  const bar = { open: 10, high: 12, low: 9, close: 11 };
  assert.strictEqual(snapToBar(11.9, bar), 12);
  assert.strictEqual(snapToBar(9.2, bar), 9);
  assert.strictEqual(snapToBar(10.4, bar), 10);
  assert.strictEqual(snapToBar(10.4, undefined), 10.4); // mum yoksa (gelecek) fiyat aynen
});

test('hitTest: yeni türler', () => {
  const shapes = [
    { id: 'f', type: 'fib', points: [{ x: 100, y: 300 }, { x: 300, y: 100 }], levels: [{ y: 100 }, { y: 200 }, { y: 300 }] },
    { id: 'd', type: 'dikdortgen', points: [{ x: 400, y: 100 }, { x: 500, y: 200 }] },
    { id: 'm', type: 'metin', points: [{ x: 600, y: 100 }], box: { x: 600, y: 86, width: 80, height: 18 } },
    { id: 'k', type: 'kanal', points: [{ x: 700, y: 300 }, { x: 900, y: 200 }, { x: 800, y: 290 }],
      lines: channelLines({ x: 700, y: 300 }, { x: 900, y: 200 }, { x: 800, y: 290 }) },
  ];
  assert.deepStrictEqual(hitTest(shapes, 200, 201, 6), { id: 'f', part: 'body' }); // fib seviyesi
  assert.strictEqual(hitTest(shapes, 200, 150, 6), null); // seviyeler arası boş
  assert.deepStrictEqual(hitTest(shapes, 300, 101, 6), { id: 'f', part: 1 }); // fib ucu
  assert.deepStrictEqual(hitTest(shapes, 450, 150, 6), { id: 'd', part: 'body' }); // dikdörtgenin içi
  assert.deepStrictEqual(hitTest(shapes, 500, 200, 6), { id: 'd', part: 1 }); // köşe
  assert.deepStrictEqual(hitTest(shapes, 640, 95, 6), { id: 'm', part: 'body' }); // metin kutusu
  assert.deepStrictEqual(hitTest(shapes, 800, 290, 6), { id: 'k', part: 2 }); // kanalın üçüncü noktası
  assert.deepStrictEqual(hitTest(shapes, 750, 315, 6), { id: 'k', part: 'body' }); // paralel çizgi (y=315)
  assert.strictEqual(hitTest(shapes, 750, 300, 6), null); // iki çizginin arası
});

test('extendSegment: ışın ileri, uzatılmış çizgi iki yöne uzar; aynı nokta uzamaz (06.12)', () => {
  const a = { x: 0, y: 0 };
  const b = { x: 10, y: 5 };
  const [s0, s1] = extendSegment(a, b, { length: 100 });
  assert.deepStrictEqual(s0, a);
  assert.ok(s1.x > 10 && Math.abs(s1.y - s1.x / 2) < 1e-9); // aynı doğru üzerinde, b'nin ötesinde
  const [t0, t1] = extendSegment(a, b, { back: true, length: 100 });
  assert.ok(t0.x < 0 && Math.abs(t0.y - t0.x / 2) < 1e-9 && t1.x > 10);
  assert.deepStrictEqual(extendSegment(a, { ...a }), [a, a]);
});

test('hitTest: ışın devamından, yatay ışın sağından, dikey çizgi her yükseklikten tutulur (06.12)', () => {
  const a = { x: 100, y: 100 };
  const b = { x: 200, y: 50 };
  const ray = { id: 'r', type: 'isin', points: [a, b], segment: extendSegment(a, b) };
  assert.deepStrictEqual(hitTest([ray], 300, 0, 6), { id: 'r', part: 'body' });
  assert.strictEqual(hitTest([ray], 0, 150, 6), null); // ışın geriye uzanmaz
  const hray = { id: 'h', type: 'yatay-isin', points: [a] };
  assert.deepStrictEqual(hitTest([hray], 400, 102, 6), { id: 'h', part: 'body' });
  assert.strictEqual(hitTest([hray], 50, 100, 6), null);
  const vline = { id: 'v', type: 'dikey', points: [a] };
  assert.deepStrictEqual(hitTest([vline], 103, 500, 6), { id: 'v', part: 'body' });
  assert.strictEqual(hitTest([vline], 120, 100, 6), null);
});
