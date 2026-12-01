/* Finansal formatlama yardımcılarının birim testleri (G-088). */
import assert from 'node:assert';
import { formatAmount, formatRatio, tableUnit } from '../../src/stratlab/web/static/js/financials.js';

const test = (name, fn) => { try { fn(); } catch (e) { console.error(`FAIL: ${name}`); throw e; } };

test('formatAmount bin, mn, mr, tn ve para simgelerini doğru basmalı', () => {
  assert.strictEqual(formatAmount(404e9, 'TRY'), '404 mr ₺');
  assert.strictEqual(formatAmount(1.234e6, 'USD'), '1,23 mn $');
  assert.strictEqual(formatAmount(5000, 'EUR'), '5 bin €');
  assert.strictEqual(formatAmount(1.5e12, 'TRY'), '1,5 tn ₺');
  assert.strictEqual(formatAmount(123.45, 'TRY'), '123,45 ₺');
  assert.strictEqual(formatAmount(-1000, 'USD'), '-1 bin $');
  assert.strictEqual(formatAmount(null, 'TRY'), '–');
});

test('formatRatio yüzde ve kat biçimlerini doğru basmalı', () => {
  assert.strictEqual(formatRatio(0.142, 'yuzde'), '%14,2');
  assert.strictEqual(formatRatio(-0.05, 'yuzde'), '-%5,0');
  assert.strictEqual(formatRatio(4.1, 'kat'), '4,1');
  assert.strictEqual(formatRatio(null, 'kat'), '–');
});

test('tableUnit tablodaki en büyük değere göre birim seçmeli', () => {
  const rows = [
    { values: [1e9, 2e9] },
    { values: [-5e9, 0] }
  ];
  assert.strictEqual(tableUnit(rows, 'TRY'), 'milyar ₺');
  assert.strictEqual(tableUnit([{ values: [1e6] }], 'USD'), 'milyon $');
  assert.strictEqual(tableUnit([], 'TRY'), '₺');
});
