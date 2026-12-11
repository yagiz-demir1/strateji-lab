// "Failed to fetch" (11.12): sunucuya hiç ulaşılamazsa tarayıcının İngilizce hatası yerine açık bir Türkçe mesaj.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fetchSymbols, postStrategyTest, CONNECTION_LOST } from '../../src/vela/web/static/js/api.js';

test('sunucuya ulaşılamazsa "Failed to fetch" yerine açık mesaj', async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => { throw new TypeError('Failed to fetch'); };
  try {
    await assert.rejects(fetchSymbols(), (error) => error.message === CONNECTION_LOST && error.connectionLost === true);
    await assert.rejects(postStrategyTest({}), (error) => error.message === CONNECTION_LOST);
  } finally {
    globalThis.fetch = original;
  }
  assert.match(CONNECTION_LOST, /ulaşılamadı/);
  assert.doesNotMatch(CONNECTION_LOST, /Failed to fetch/);
});

test('sunucunun kendi hata mesajı aynen kalır', async () => {
  const original = globalThis.fetch;
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: 'Bilinmeyen sembol: X' }), { status: 404 });
  try {
    await assert.rejects(fetchSymbols(), /Bilinmeyen sembol: X/);
  } finally {
    globalThis.fetch = original;
  }
});
