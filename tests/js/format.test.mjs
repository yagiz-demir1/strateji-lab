// G-075: format.js (node --test). Python'daki tests/test_web_frontend.py bu dosyaları çalıştırır.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { formatPrice, formatChange, formatVolume, legendParts, priceDecimals } from '../../src/stratlab/web/static/js/format.js';

test('formatPrice: Türkçe ondalık ve binlik ayırıcı', () => {
  assert.equal(formatPrice(1234.5), '1.234,50');
  assert.equal(formatPrice(293), '293,00');
  assert.equal(formatPrice(1.16, 4), '1,1600');
  assert.equal(formatPrice(null), '–');
  assert.equal(formatPrice(Number.NaN), '–');
});

test('formatChange: işaret, fark ve yüzde', () => {
  assert.equal(formatChange(292.0, 293.2), '+1,20 (+%0,41)');
  assert.equal(formatChange(100, 95), '-5,00 (-%5,00)');
  assert.equal(formatChange(100, 100), '+0,00 (+%0,00)');
  assert.equal(formatChange(undefined, 100), '');
  assert.equal(formatChange(0, 100), '');
});

test('formatVolume: kısa Türkçe birimler', () => {
  assert.equal(formatVolume(950), '950');
  assert.equal(formatVolume(12_400), '12,4 B');
  assert.equal(formatVolume(12_400_000), '12,4 Mn');
  assert.equal(formatVolume(3_200_000_000), '3,2 Mr');
  assert.equal(formatVolume(undefined), '–');
});

test('legendParts: önceki kapanışa göre değişim ve yön', () => {
  const bar = { open: 291, high: 294, low: 290.1, close: 293.2, volume: 12_400_000 };
  assert.deepEqual(legendParts(bar, 292.0), {
    open: '291,00', high: '294,00', low: '290,10', close: '293,20',
    change: '+1,20 (+%0,41)', up: true, volume: '12,4 Mn',
  });
  // Önceki kapanış yoksa (ilk mum) açılışa göre.
  const first = legendParts({ open: 10, high: 11, low: 9, close: 9.5, volume: 0 });
  assert.equal(first.change, '-0,50 (-%5,00)');
  assert.equal(first.up, false);
});

test('priceDecimals: dövizde 4, diğerlerinde 2 hane', () => {
  assert.equal(priceDecimals('doviz'), 4);
  assert.equal(priceDecimals('hisse'), 2);
  assert.equal(priceDecimals(undefined), 2);
});
