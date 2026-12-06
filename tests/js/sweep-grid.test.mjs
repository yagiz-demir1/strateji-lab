// G-112: sweep-grid.js (node --test): parametre ızgarasını metinden okuma ve koddan öneri.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseGrid, suggestGrid, comboCount } from '../../src/stratlab/web/static/js/sweep-grid.js';

test('parseGrid: virgüllü liste ve başlangıç:bitiş:adım aralığı', () => {
  assert.deepEqual(parseGrid('hizli=10,20; yavas=50:150:50'), { grid: { hizli: [10, 20], yavas: [50, 100, 150] }, error: null });
  assert.deepEqual(parseGrid(' k = 1.5, 2 , 2.5 ').grid, { k: [1.5, 2, 2.5] });
  assert.deepEqual(parseGrid('n=5:20:5\nm=1:2:0.5').grid, { n: [5, 10, 15, 20], m: [1, 1.5, 2] });
  assert.deepEqual(parseGrid('n=10,10,20').grid, { n: [10, 20] }); // tekrar eden değer bir kez
});

test('parseGrid: hatalı yazım Türkçe hata verir', () => {
  assert.equal(parseGrid('').error, 'En az bir parametre yaz: örnek hizli=10,20,30');
  assert.equal(parseGrid('hizli').error, '"hizli": "ad=değerler" biçiminde olmalı.');
  assert.equal(parseGrid('hizli=a,b').error, 'hizli: "a" bir sayı değil.');
  assert.equal(parseGrid('n=10:5:1').error, 'n: aralıkta başlangıç bitişten büyük olamaz.');
  assert.equal(parseGrid('n=1:10:0').error, 'n: adım 0\'dan büyük olmalı.');
  assert.equal(parseGrid('n=1:100:1').error, 'n: en fazla 20 değer yazılabilir (100 değer çıktı).');
  assert.equal(parseGrid('n=1,2; n=3').error, 'n iki kez yazılmış.');
  assert.equal(parseGrid('2n=1').error, '"2n" geçerli bir parametre adı değil.');
});

test('comboCount: kombinasyon sayısı', () => {
  assert.equal(comboCount({ a: [1, 2], b: [1, 2, 3] }), 6);
  assert.equal(comboCount({}), 0);
});

test('suggestGrid: koddaki parametreler sözlüğünden öneri', () => {
  const code = '@strateji(ad="K", parametreler={"hizli": 20, "yavas": 50, "k": 2.0, "tur": "sma"})\ndef k(f, g, p): pass';
  assert.equal(suggestGrid(code), 'hizli=10,20,30; yavas=25,50,75; k=1,2,3');
  assert.equal(suggestGrid('@strateji(ad="K")\ndef k(f, g, p): pass'), '');
  assert.equal(suggestGrid("@strateji(ad='K', parametreler={'n': 1})"), 'n=1,2');
});
