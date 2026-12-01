// G-075, G-084: lists.js (node --test)
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { mergeLists, resolveSymbol, displayCode } from '../../src/stratlab/web/static/js/lists.js';

const SYMBOLS = [
  { symbol: 'THYAO.IS', name: 'Türk Hava Yolları', asset_class: 'hisse', indices: ['BIST30'] },
  { symbol: 'AAPL', name: 'Apple', asset_class: 'hisse', indices: ['NASDAQ100'] },
];

test('mergeLists: API verisini UI formatına çevirir', () => {
  const apiLists = [
    { name: 'BIST30', symbols: ['THYAO.IS'], builtin: true },
    { name: 'Bankalar', symbols: ['ISCTR.IS'], builtin: false },
  ];
  const merged = mergeLists(apiLists, SYMBOLS);
  assert.equal(merged.length, 2);
  assert.equal(merged[0].label, 'BIST 30');
  assert.equal(merged[0].builtin, true);
  assert.equal(merged[0].symbols[0].symbol, 'THYAO.IS');
  // Olmayan sembol elenir
  assert.equal(merged[1].symbols.length, 0);
});

test('mergeLists: sembol verisi yoksa boş döner', () => {
  const apiLists = [{ name: 'Test', symbols: ['A'], builtin: false }];
  const merged = mergeLists(apiLists, []);
  assert.equal(merged[0].symbols.length, 0);
});

test('displayCode: listede kısa kod', () => {
  assert.equal(displayCode('THYAO.IS'), 'THYAO');
  assert.equal(displayCode('AAPL'), 'AAPL');
  assert.equal(displayCode('USDTRY=X'), 'USDTRY');
});

test('resolveSymbol: arama mantığı', () => {
  assert.equal(resolveSymbol(SYMBOLS, 'thyao'), 'THYAO.IS');
  assert.equal(resolveSymbol(SYMBOLS, 'AAPL'), 'AAPL');
  assert.equal(resolveSymbol(SYMBOLS, 'türk hava'), 'THYAO.IS');
  assert.equal(resolveSymbol(SYMBOLS, 'olmayan'), null);
});
