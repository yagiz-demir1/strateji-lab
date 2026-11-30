import test from 'node:test';
import assert from 'node:assert';
import { indicatorLabel, paneLayout } from '../../src/stratlab/web/static/js/indicators.js';

test('indicatorLabel formatting', () => {
  const def = { title: 'RSI', param_specs: { window: { default: 14 } } };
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
