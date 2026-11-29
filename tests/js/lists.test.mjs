// G-075: lists.js (node --test): sağ paneldeki hazır listeler ve sembol arama.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { buildLists, DEFAULT_LIST, resolveSymbol, displayCode } from '../../src/stratlab/web/static/js/lists.js';

const SYMBOLS = [
  { symbol: 'THYAO.IS', name: 'Türk Hava Yolları', asset_class: 'hisse', indices: ['BIST30', 'BIST100'] },
  { symbol: 'ISCTR.IS', name: 'Türkiye İş Bankası (C)', asset_class: 'hisse', indices: ['BIST30', 'BIST100'] },
  { symbol: 'INTC', name: 'Intel', asset_class: 'hisse', indices: ['NASDAQ100'] },
  { symbol: 'SAP.DE', name: 'SAP', asset_class: 'hisse', indices: ['DAX40'] },
  { symbol: 'AAPL', name: 'Apple', asset_class: 'hisse', indices: ['NASDAQ100'] },
  { symbol: 'GC=F', name: 'Altın (vadeli)', asset_class: 'emtia', indices: [] },
  { symbol: 'USDTRY=X', name: 'USD/TRY', asset_class: 'doviz', indices: [] },
  { symbol: 'XU100.IS', name: 'BIST 100 endeksi', asset_class: 'endeks', indices: [] },
];

test('hazır listeler: sıra, adlar ve üyeler', () => {
  const lists = buildLists(SYMBOLS);
  assert.deepEqual(lists.map((l) => l.label), ['BIST 30', 'DAX 40', 'NASDAQ 100', 'Emtia', 'Döviz', 'Endeksler']);
  assert.deepEqual(lists.map((l) => l.symbols.map((s) => s.symbol)),
    [['THYAO.IS', 'ISCTR.IS'], ['SAP.DE'], ['INTC', 'AAPL'], ['GC=F'], ['USDTRY=X'], ['XU100.IS']]);
  assert.equal(DEFAULT_LIST, 'BIST30');
});

test('resolveSymbol: tam kod, soneksiz kod, büyük-küçük harf, ad', () => {
  assert.equal(resolveSymbol(SYMBOLS, 'THYAO.IS'), 'THYAO.IS');
  assert.equal(resolveSymbol(SYMBOLS, 'thyao'), 'THYAO.IS');
  assert.equal(resolveSymbol(SYMBOLS, '  usdtry '), 'USDTRY=X');
  assert.equal(resolveSymbol(SYMBOLS, 'apple'), 'AAPL');
  assert.equal(resolveSymbol(SYMBOLS, 'yok böyle'), null);
  assert.equal(resolveSymbol(SYMBOLS, ''), null);
});

test('resolveSymbol: Türkçe i/İ/ı kodları bozmaz', () => {
  // tr-TR'de "i" büyüyünce "İ" olur; "intc" ve "isctr" bulunamıyordu (29.11 kontrolü).
  assert.equal(resolveSymbol(SYMBOLS, 'intc'), 'INTC');
  assert.equal(resolveSymbol(SYMBOLS, 'isctr'), 'ISCTR.IS');
  assert.equal(resolveSymbol(SYMBOLS, 'İSCTR'), 'ISCTR.IS');
  assert.equal(resolveSymbol(SYMBOLS, 'ıntc'), 'INTC');
  assert.equal(resolveSymbol(SYMBOLS, 'türkiye iş bankası (c)'), 'ISCTR.IS');
  assert.equal(resolveSymbol(SYMBOLS, 'intel'), 'INTC');
});

test('displayCode: listede kısa kod', () => {
  assert.equal(displayCode('THYAO.IS'), 'THYAO');
  assert.equal(displayCode('SAP.DE'), 'SAP');
  assert.equal(displayCode('USDTRY=X'), 'USDTRY');
  assert.equal(displayCode('GC=F'), 'GC=F');
  assert.equal(displayCode('AAPL'), 'AAPL');
});
