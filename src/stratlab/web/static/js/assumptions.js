// Test varsayımları penceresi (G-111): strateji testinin geçmişte varsaydığı alım satımın nasıl hesaplanacağı.
// Gerçek emir gönderilmez; bunlar sadece hesap seçenekleridir. Seçim tarayıcıda saklanır; "Test et" ve
// "Toplu test et" aynı seçimi kullanır.

import { $ } from './dom.js';

const KEY = 'stratlab.varsayimlar';
// Ekranın varsayılanı ertesi gün açılışı: sinyal kapanışta görülür, en erken ertesi gün açılışta işlem yapılabilir.
const DEFAULTS = { execution: 'next_open', borrow_bps: 0, currency: 'local' };
const EXECUTIONS = { next_open: 'ertesi gün açılışı', close: 'aynı gün kapanışı' };
const SHORT_EXECUTIONS = { next_open: 'açılış', close: 'kapanış' };
const MAX_BORROW = 5000;

let current = { ...DEFAULTS };

function valid(value) {
  return value && typeof value === 'object'
    && Object.hasOwn(EXECUTIONS, value.execution)
    && (value.currency === 'local' || value.currency === 'USD')
    && Number.isFinite(value.borrow_bps) && value.borrow_bps >= 0 && value.borrow_bps <= MAX_BORROW;
}

/** Şu anki varsayımlar (API'ye aynen gönderilir). */
export function getAssumptions() {
  return { ...current };
}

/** Özet başlığında görünen açıklama: "ertesi gün açılışı · USD · ödünç 250 bps". */
export function assumptionsLabel(value = current) {
  const parts = [EXECUTIONS[value.execution]];
  if (value.currency === 'USD') parts.push('USD');
  if (value.borrow_bps > 0) parts.push(`ödünç ${value.borrow_bps} bps`);
  return parts.join(' · ');
}

function renderButton() {
  const parts = [SHORT_EXECUTIONS[current.execution], current.currency === 'USD' ? 'USD' : 'yerel'];
  if (current.borrow_bps > 0) parts.push(`ödünç ${current.borrow_bps}`);
  $('varsayimlar').textContent = `⚙ ${parts.join(' · ')}`; // kısa: araç çubuğu dar; tam ad düğmenin ipucunda
}

function fillForm() {
  $('varsayim-islem').value = current.execution;
  $('varsayim-para').value = current.currency;
  $('varsayim-odunc').value = String(current.borrow_bps);
  $('varsayim-hata').textContent = '';
}

function apply() {
  const borrow = Number($('varsayim-odunc').value.trim() === '' ? NaN : $('varsayim-odunc').value);
  if (!Number.isFinite(borrow) || borrow < 0 || borrow > MAX_BORROW) {
    $('varsayim-hata').textContent = `Ödünç maliyeti 0 ile ${MAX_BORROW} arasında olmalı.`;
    return;
  }
  current = { execution: $('varsayim-islem').value, borrow_bps: borrow, currency: $('varsayim-para').value };
  try { localStorage.setItem(KEY, JSON.stringify(current)); } catch { /* saklama kapalı: seçim bu oturumda geçerli */ }
  renderButton();
  $('varsayim-penceresi').close();
}

export function setupAssumptions() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY));
    if (valid(saved)) current = { execution: saved.execution, borrow_bps: saved.borrow_bps, currency: saved.currency };
  } catch { /* bozuk kayıt: varsayılanlar */ }
  renderButton();
  $('varsayimlar').addEventListener('click', () => {
    fillForm(); // her açılışta kayıtlı seçim: iptal edilen değişiklik geri alınmış olur
    $('varsayim-penceresi').showModal();
  });
  $('varsayim-formu').addEventListener('submit', (event) => {
    event.preventDefault();
    apply();
  });
  $('varsayim-iptal').addEventListener('click', () => $('varsayim-penceresi').close());
}
