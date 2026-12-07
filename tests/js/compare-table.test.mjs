// Tek sembol karşılaştırma tablosu (07.12, compare-table.js; node --test): satırlar, al-tut'un yeri, sonuç metinleri.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { comparisonTable, VERDICT_TEXT, strategyLabel } from '../../src/vela/web/static/js/compare-table.js';

const result = {
  benchmark: { total_return: 0.3, real_total_return: 0.1, sharpe: 0.5, max_drawdown: -0.25 },
  rows: [
    { name: 'A', params: { n: 20 }, verdict: 'gecti', metrics: { total_return: 0.5, real_total_return: 0.2, sharpe: 0.9, max_drawdown: -0.1, trades: 12 }, sharpe_test: { diff: 0.4, p_value: 0.03 } },
    { name: 'B', params: {}, verdict: 'elendi', metrics: { total_return: 0.1, real_total_return: null, sharpe: 0.2, max_drawdown: -0.3, trades: 40 }, sharpe_test: null },
    { name: 'Strateji 3', params: {}, verdict: 'hata', error: 'NameError: x' },
  ],
};

test('comparisonTable: al-tut Sharpe sırasında araya girer, hücreler Türkçe biçimde', () => {
  const table = comparisonTable(result);
  assert.deepEqual(table.columns, ['Strateji', 'Sonuç', 'Getiri', 'Sharpe', 'Düşüş', 'İşlem', 'Reel', 'p']);
  assert.deepEqual(table.rows.map((row) => row.kind), ['strateji', 'altut', 'strateji', 'hata']);
  const [a, bench, b, broken] = table.rows;
  assert.deepEqual(a.cells, ['A (n=20)', '✓ Geçti', '+%50,0', '0,90', '-%10,0', '12', '+%20,0', '0,03']);
  assert.deepEqual(bench.cells, ['Al-tut', 'Ölçüt', '+%30,0', '0,50', '-%25,0', '–', '+%10,0', '–']);
  assert.equal(b.cells[6], '–');
  assert.equal(b.cells[1], '✗ Elendi');
  assert.equal(broken.cells[0], 'Strateji 3');
  assert.equal(broken.cells[1], 'Hata');
  assert.equal(broken.title, 'NameError: x');
});

test('comparisonTable: bütün stratejiler al-tut altındaysa al-tut en üstte', () => {
  const rows = result.rows.filter((row) => row.verdict === 'elendi');
  assert.deepEqual(comparisonTable({ ...result, rows }).rows.map((row) => row.kind), ['altut', 'strateji']);
});

test('strategyLabel ve sonuç metinleri', () => {
  assert.equal(strategyLabel({ name: 'K', params: { hizli: 10, yavas: 50 } }), 'K (hizli=10, yavas=50)');
  assert.equal(strategyLabel({ name: 'K', params: {} }), 'K');
  assert.equal(VERDICT_TEXT.gecersiz, 'Geçersiz: geleceğe bakıyor');
  assert.equal(VERDICT_TEXT.belirsiz, 'Belirsiz');
});
