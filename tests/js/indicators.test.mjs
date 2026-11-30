import test from 'node:test';
import assert from 'node:assert';
import { alignToBars, indicatorLabel, paneLayout } from '../../src/stratlab/web/static/js/indicators.js';

test('indicatorLabel formatting', () => {
  const def = { title: 'RSI', params: { window: { default: 14 } } };
  assert.strictEqual(indicatorLabel(def, { window: 14 }), 'RSI (14)');
  assert.strictEqual(indicatorLabel({ title: 'SMA' }, {}), 'SMA');
});

test('paneLayout calculation', () => {
  const indicators = [
    { id: '1', def: { display: 'fiyat' } },
    { id: '2', def: { display: 'panel' } },
    { id: '3', def: { display: 'fiyat' } },
    { id: '4', def: { display: 'panel' } },
  ];
  const { layout, totalPanes } = paneLayout(indicators);
  assert.strictEqual(layout.get('1'), 0);
  assert.strictEqual(layout.get('2'), 1);
  assert.strictEqual(layout.get('3'), 0);
  assert.strictEqual(layout.get('4'), 2);
  assert.strictEqual(totalPanes, 3);
});

test('alignToBars: API çıktısı mumlarla hizalanır, eksik değer satırda yok', () => {
  const series = [
    { output: 'macd', points: [{ time: 2, value: 0.5 }, { time: 3, value: 0.7 }] },
    { output: 'signal', points: [{ time: 3, value: 0.6 }, { time: 99, value: 1 }] },
  ];
  assert.deepEqual(alignToBars(series, [1, 2, 3]), [
    { time: 1 }, { time: 2, macd: 0.5 }, { time: 3, macd: 0.7, signal: 0.6 },
  ]);
  assert.deepEqual(alignToBars(undefined, [1]), [{ time: 1 }]);
});
