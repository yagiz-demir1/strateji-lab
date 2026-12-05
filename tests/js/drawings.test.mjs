// G-096: çizimlerin zaman ↔ grafik konumu dönüşümü ve isabet denetimi (saf fonksiyonlar).
import test from 'node:test';
import assert from 'node:assert';
import {
  barStep, timeToLogical, logicalToTime, distanceToSegment, hitTest,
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
