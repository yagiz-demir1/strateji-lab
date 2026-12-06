// Test varsayımları penceresi (G-111): strateji testinin geçmişte varsaydığı alım satımın nasıl hesaplanacağı.
// Gerçek emir gönderilmez; bunlar sadece hesap seçenekleridir. Seçim tarayıcıda saklanır; "Test et" ve
// "Toplu test et" aynı seçimi kullanır.

import { $ } from './dom.js';

const KEY = 'stratlab.varsayimlar';
// Ekranın varsayılanı aynı gün kapanışı (Yağız, 06.12): eski BIST verisinde açılış fiyatı çoğu gün eksik.
// Ertesi gün açılışı daha gerçekçidir (sinyal kapanışta görülür) ve seçilebilir.
// Boştaki nakit faiz kazanır ve Sharpe faize göre ölçülür (G-122): faiz yüksekken (TRY) faizsiz hesap yanıltır.
const DEFAULTS = { execution: 'close', borrow_bps: 0, currency: 'local', cash: 'rate' };
const CASH = ['rate', 'none'];
const EXECUTIONS = { next_open: 'ertesi gün açılışı', close: 'aynı gün kapanışı' };
const SHORT_EXECUTIONS = { next_open: 'açılış', close: 'kapanış' };
const MAX_BORROW = 5000;

let current = { ...DEFAULTS };

function valid(value) {
  return value && typeof value === 'object'
    && Object.hasOwn(EXECUTIONS, value.execution)
    && (value.currency === 'local' || value.currency === 'USD')
    && (value.cash === undefined || CASH.includes(value.cash)) // eski kayıtta yok: varsayılan
    && Number.isFinite(value.borrow_bps) && value.borrow_bps >= 0 && value.borrow_bps <= MAX_BORROW;
}

/** Şu anki varsayımlar (API'ye aynen gönderilir). */
export function getAssumptions() {
  return { ...current };
}

/** Özet başlığında görünen açıklama: "ertesi gün açılışı · USD · ödünç 250 bps · nakit faizli". */
export function assumptionsLabel(value = current) {
  const parts = [EXECUTIONS[value.execution]];
  if (value.currency === 'USD') parts.push('USD');
  if (value.borrow_bps > 0) parts.push(`ödünç ${value.borrow_bps} bps`);
  if (value.cash === 'rate') parts.push('nakit faizli'); // eski kayıtlarda alan yok: faizsiz hesaplanmıştı
  return parts.join(' · ');
}

function renderButton() {
  const parts = [SHORT_EXECUTIONS[current.execution], current.currency === 'USD' ? 'USD' : 'yerel'];
  if (current.borrow_bps > 0) parts.push(`ödünç ${current.borrow_bps}`);
  if (current.cash === 'none') parts.push('faizsiz'); // varsayılan (faizli) yazılmaz: araç çubuğu dar
  $('varsayimlar').textContent = `⚙ ${parts.join(' · ')}`; // kısa: araç çubuğu dar; tam ad düğmenin ipucunda
  // Başka sayfalardaki özetler (ör. araştırma ayarları, G-123): seçimin tam adı.
  for (const summary of document.querySelectorAll('[data-varsayim-ozeti]')) summary.textContent = assumptionsLabel();
}

function openDialog() {
  fillForm(); // her açılışta kayıtlı seçim: iptal edilen değişiklik geri alınmış olur
  $('varsayim-penceresi').showModal();
}

function fillForm() {
  $('varsayim-islem').value = current.execution;
  $('varsayim-para').value = current.currency;
  $('varsayim-odunc').value = String(current.borrow_bps);
  $('varsayim-nakit').value = current.cash;
  $('varsayim-hata').textContent = '';
}

function apply() {
  const borrow = Number($('varsayim-odunc').value.trim() === '' ? NaN : $('varsayim-odunc').value);
  if (!Number.isFinite(borrow) || borrow < 0 || borrow > MAX_BORROW) {
    $('varsayim-hata').textContent = `Ödünç maliyeti 0 ile ${MAX_BORROW} arasında olmalı.`;
    return;
  }
  current = { execution: $('varsayim-islem').value, borrow_bps: borrow, currency: $('varsayim-para').value,
    cash: $('varsayim-nakit').value };
  try { localStorage.setItem(KEY, JSON.stringify(current)); } catch { /* saklama kapalı: seçim bu oturumda geçerli */ }
  renderButton();
  $('varsayim-penceresi').close();
}

export function setupAssumptions() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY));
    if (valid(saved)) {
      current = { execution: saved.execution, borrow_bps: saved.borrow_bps, currency: saved.currency,
        cash: saved.cash ?? DEFAULTS.cash };
    }
  } catch { /* bozuk kayıt: varsayılanlar */ }
  renderButton();
  $('varsayimlar').addEventListener('click', openDialog);
  // Aynı pencereyi açan başka düğmeler (araştırma sayfasındaki "Varsayımlar", G-123).
  for (const button of document.querySelectorAll('[data-varsayim-ac]')) button.addEventListener('click', openDialog);
  $('varsayim-formu').addEventListener('submit', (event) => {
    event.preventDefault();
    apply();
  });
  $('varsayim-iptal').addEventListener('click', () => $('varsayim-penceresi').close());
}
