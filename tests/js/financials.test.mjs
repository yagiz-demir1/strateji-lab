/**
 * Finansal sayı biçimlendirme birim testleri (G-089).
 */
import test from 'node:test';
import assert from 'node:assert/strict';
import { formatAmount, formatRatio, tableUnit, formatInUnit } from '../../src/stratlab/web/static/js/financials.js';

test('formatAmount: büyüklüğe göre kısaltma ve para simgesi', () => {
  assert.strictEqual(formatAmount(404e9, 'TRY'), '404 mr ₺');
  assert.strictEqual(formatAmount(1.234e6, 'USD'), '1,23 mn $');
  assert.strictEqual(formatAmount(-5e9, 'EUR'), '-5 mr €');
  assert.strictEqual(formatAmount(12.5e9, 'GBP'), '12,5 mr GBP');
  assert.strictEqual(formatAmount(1234, 'TRY'), '1,23 bin ₺');
  assert.strictEqual(formatAmount(500, 'TRY'), '500 ₺');
  // Yuvarlama bir üst birime taşarsa (999,95 mr → 1000 mr) üst birim yazılır (Claude incelemesi).
  assert.strictEqual(formatAmount(999.95e9, 'TRY'), '1 tn ₺');
  assert.strictEqual(formatAmount(-999.96e6, 'USD'), '-1 mr $');
});

test('formatAmount: boş değerler', () => {
  assert.strictEqual(formatAmount(null, 'TRY'), '–');
  assert.strictEqual(formatAmount(undefined, 'TRY'), '–');
  assert.strictEqual(formatAmount(NaN, 'TRY'), '–');
});

test('formatRatio: yüzde ve kat biçimleri', () => {
  assert.strictEqual(formatRatio(0.142, 'yuzde'), '%14,2');
  assert.strictEqual(formatRatio(0.05, 'yuzde'), '%5,0');
  assert.strictEqual(formatRatio(4.1, 'kat'), '4,1');
  assert.strictEqual(formatRatio(0.8234, 'kat'), '0,82');
  assert.strictEqual(formatRatio(1.2, 'kat'), '1,2');
});

test('formatRatio: boş değerler', () => {
  assert.strictEqual(formatRatio(null, 'yuzde'), '–');
  assert.strictEqual(formatRatio(undefined, 'kat'), '–');
});

test('tableUnit: ortak birim ve bölen', () => {
  const rows = [
    { key: 'revenue', values: [260e9, 690e9] },
    { key: 'gross_profit', values: [70e9, 180e9] },
    { key: 'eps', values: [164.5] } // eps hariç tutulmalı
  ];
  const unit = tableUnit(rows, 'TRY');
  assert.strictEqual(unit.divisor, 1e9);
  assert.strictEqual(unit.label, 'milyar ₺');

  assert.strictEqual(tableUnit([{key: 'assets', values: [5000]}], 'USD').divisor, 1000);
  assert.strictEqual(tableUnit([{key: 'assets', values: [5000]}], 'USD').label, 'bin $');
  
  assert.strictEqual(tableUnit([], 'EUR').divisor, 1);
  assert.strictEqual(tableUnit([], 'EUR').label, '€');
});

test('formatInUnit: binlik nokta ve ondalık kısıtlaması', () => {
  assert.strictEqual(formatInUnit(1250e9, 1e9), '1.250');
  assert.strictEqual(formatInUnit(-70e9, 1e9), '-70');
  assert.strictEqual(formatInUnit(12.34e9, 1e9), '12,3');
  assert.strictEqual(formatInUnit(12.0e9, 1e9), '12');
  assert.strictEqual(formatInUnit(null, 1e9), '–');
});
