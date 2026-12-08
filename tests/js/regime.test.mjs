// 07.12: grafikteki piyasa rejimi bölgeleri (regime.js, node --test).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { placeRegimes } from '../../src/vela/web/static/js/regime.js';

const day = (text) => Date.parse(`${text}T00:00:00Z`) / 1000;
const segments = [
  { regime: 'yukselis', start: '2024-05-08', end: '2024-05-10' },
  { regime: 'dusus', start: '2024-05-13', end: '2024-05-14' },
  { regime: 'yatay', start: '2024-05-15', end: '2024-05-15' },
];

test('placeRegimes: günlük mumlar kendi gününün rejimini alır; ilk bölgeden öncesi rejimsiz', () => {
  const bars = ['2024-05-07', '2024-05-08', '2024-05-09', '2024-05-10', '2024-05-13', '2024-05-14', '2024-05-15']
    .map((d) => ({ time: day(d) }));
  assert.deepEqual(placeRegimes(segments, bars), [
    { regime: 'yukselis', from: 1, to: 3 },
    { regime: 'dusus', from: 4, to: 5 },
    { regime: 'yatay', from: 6, to: 6 },
  ]);
});

test('placeRegimes: saatlik mumlar günün rejimini alır', () => {
  const bars = [day('2024-05-10') + 10 * 3600, day('2024-05-10') + 14 * 3600, day('2024-05-13') + 10 * 3600]
    .map((time) => ({ time }));
  assert.deepEqual(placeRegimes(segments, bars), [
    { regime: 'yukselis', from: 0, to: 1 },
    { regime: 'dusus', from: 2, to: 2 },
  ]);
});

test('placeRegimes: haftalık mum (tarihi hafta sonu) dönem sonunun rejimini alır; aynı rejim birleşir', () => {
  const bars = ['2024-05-10', '2024-05-17', '2024-05-24'].map((d) => ({ time: day(d) }));
  assert.deepEqual(placeRegimes(segments, bars), [
    { regime: 'yukselis', from: 0, to: 0 },
    { regime: 'yatay', from: 1, to: 2 },
  ]);
});

test('placeRegimes: bölge ya da mum yoksa boş', () => {
  assert.deepEqual(placeRegimes([], [{ time: day('2024-05-10') }]), []);
  assert.deepEqual(placeRegimes(segments, []), []);
});
