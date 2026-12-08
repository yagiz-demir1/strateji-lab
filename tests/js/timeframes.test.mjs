// G-075, G-082: timeframes.js (node --test).
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { TIMEFRAMES, DEFAULT_TIMEFRAME, timeframeByCode, isIntraday } from '../../src/vela/web/static/js/timeframes.js';

test('taslaktaki altı zaman dilimi sırayla', () => {
  assert.deepEqual(TIMEFRAMES.map((t) => t.label), ['1s', '2s', '4s', '1G', '1H', '1A']);
  assert.deepEqual(TIMEFRAMES.map((t) => t.code), ['1h', '2h', '4h', '1d', '1w', '1mo']);
});

test('tüm zaman dilimleri (saatlikler dahil) artık hazır', () => {
  assert.deepEqual(TIMEFRAMES.filter((t) => t.ready).map((t) => t.code), ['1h', '2h', '4h', '1d', '1w', '1mo']);
  assert.equal(DEFAULT_TIMEFRAME, '1d');
});

test('timeframeByCode ve isIntraday', () => {
  assert.equal(timeframeByCode('1w').label, '1H');
  assert.equal(timeframeByCode('5m'), undefined);
  assert.equal(isIntraday('4h'), true);
  assert.equal(isIntraday('1d'), false);
});

// 08.12 çoklu zaman dilimi: göstergenin kaynağı grafikten büyükse kullanılır.
import { isHigherTimeframe, SOURCE_TIMEFRAMES } from '../../src/vela/web/static/js/timeframes.js';

test('isHigherTimeframe: sadece grafikten büyük kaynak', () => {
  assert.equal(isHigherTimeframe('1w', '1d'), true);
  assert.equal(isHigherTimeframe('1mo', '1w'), true);
  assert.equal(isHigherTimeframe('1w', '4h'), true);
  assert.equal(isHigherTimeframe('1w', '1w'), false);
  assert.equal(isHigherTimeframe('1w', '1mo'), false);
  assert.equal(isHigherTimeframe('', '1d'), false);
  assert.equal(isHigherTimeframe(undefined, '1d'), false);
  assert.deepEqual(SOURCE_TIMEFRAMES.map((t) => t.code), ['', '1w', '1mo']);
});
