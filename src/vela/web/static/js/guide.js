// İlk açılış rehberi (G-201): yeni kullanıcıya 4 adımda Vela'nın ne olduğu, veri, ilk strateji ve ilk test.
// Bir kez görünür (localStorage "vela.rehber"); her adımda "Geç" ya da Escape ile kapanır; Ayarlar → Rehber yeniden açar.
// Kart sayfayı kilitlemez: kullanıcı vurgulanan öğeyi kart açıkken deneyebilir.
import { $ } from './dom.js';

const KEY = 'vela.rehber';

const STEPS = [
  {
    title: 'Vela\'ya hoş geldin',
    text: 'Vela bir strateji araştırma aracıdır: fikrini geçmiş veride, işlem maliyetleri dahil test eder ve '
      + 'al-tut ile karşılaştırır. İşlem yapmaz, aracı kuruma bağlanmaz. Sonuçlar geçmişi ölçer; yatırım tavsiyesi değildir.',
    target: null,
  },
  {
    title: 'Veri: bir sembol seç',
    text: 'Sağdaki listeden ya da üstteki "Sembol ara" kutusundan bir hisse, endeks, emtia ya da döviz seç. '
      + 'Fiyatlar ilk seçimde indirilir ve bilgisayarına kaydedilir; Ayarlar → Veri\'den güncellenir.',
    target: () => document.querySelector('.izleme'),
  },
  {
    title: 'İlk strateji',
    text: '"Hazır stratejiler" menüsünden bir strateji seç (ör. ortalama kesişimi). Kural editöre yazılır. '
      + 'Kod yazmak istemezsen "Kural kurucu" ile göstergelerden kural kur.',
    target: () => $('hazir-stratejiler'),
    before: () => { if ($('sekme-kod')?.getAttribute('aria-selected') !== 'true') $('sekme-kod')?.click(); },
  },
  {
    title: 'İlk test',
    text: '"Test et"e bas: strateji seçili sembolün geliştirme döneminde test edilir. Sonuç sekmesinde getiri, '
      + 'en büyük düşüş ve al-tut farkı görünür. "Final" dönemi ayrılmış veridir; en sonda bir kez bak.',
    target: () => $('strateji-test-et'),
  },
];

let index = 0;

function clearHighlight() {
  for (const node of document.querySelectorAll('.rehber-vurgu')) node.classList.remove('rehber-vurgu');
}

function render() {
  const step = STEPS[index];
  step.before?.();
  clearHighlight();
  step.target?.()?.classList.add('rehber-vurgu');
  $('rehber-adim').textContent = `${index + 1} / ${STEPS.length}`;
  $('rehber-baslik').textContent = step.title;
  $('rehber-metin').textContent = step.text;
  $('rehber-geri').disabled = index === 0;
  $('rehber-ileri').textContent = index === STEPS.length - 1 ? 'Bitir' : 'İleri ›';
}

function markSeen() {
  try { localStorage.setItem(KEY, 'goruldu'); } catch { /* saklama kapalı: sonraki açılışta yine görünür */ }
}

function close() {
  $('rehber').hidden = true;
  clearHighlight();
  markSeen();
}

/** Rehberi ilk adımdan açar (ilk açılışta ve Ayarlar → Rehber'de). */
export function openGuide() {
  index = 0;
  $('rehber').hidden = false;
  render();
  $('rehber-ileri').focus();
}

function seen() {
  try { return localStorage.getItem(KEY) === 'goruldu'; } catch { return false; }
}

export function setupGuide() {
  $('rehber-ileri').addEventListener('click', () => {
    if (index === STEPS.length - 1) close();
    else { index += 1; render(); }
  });
  $('rehber-geri').addEventListener('click', () => {
    if (index > 0) { index -= 1; render(); }
  });
  $('rehber-gec').addEventListener('click', close);
  window.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && !$('rehber').hidden) close();
  });
  $('ayarlar-rehber').addEventListener('click', () => {
    $('ayarlar-penceresi').close();
    openGuide();
  });
  if (!seen()) openGuide();
}
