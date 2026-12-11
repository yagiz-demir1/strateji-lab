// Ayarlar (10.12, Yağız): üst çubuğun sağındaki dişli düğmesi bu pencereyi açar.
// Çıkış: sadece masaüstü uygulamasında (Vela.exe penceresi, pywebview) görünür; tarayıcıda program kapatılamaz.
import { $ } from './dom.js';
import {
  checkForUpdate, clearErrorLog, fetchDataRefresh, fetchErrorLog, fetchErrorText, fetchVersion, openErrorFolder,
  startDataRefresh,
} from './api.js';
import { ZONES, clockSettings, formatMoment, setClockSettings } from './clock.js';
import { THEMES, setTheme, themeChoice } from './theme.js';
import { LANGUAGES, languageChoice, setLanguage } from './i18n.js';

export function versionText(info) {
  if (!info?.sha) return 'Vela · sürüm bilinmiyor';
  const date = info.date ? info.date.split('-').reverse().join('.') : '';
  return `Vela · sürüm ${date} (${info.sha})`.replace(' ()', '');
}

const UPDATE_TEXT = {
  guncel: () => 'Vela güncel.',
  ulasilamadi: () => 'GitHub\'a ulaşılamadı; internet bağlantısını kontrol et.',
  kaynak: () => 'Kaynak koddan çalışıyor: güncelleme başlatıcıyla (baslat.ps1) yapılır.',
  yeni: (answer) => `Yeni sürüm var (${answer.surum}). Vela'yı kapatıp yeniden açınca kendiliğinden kurulur.`,
};

function exitAvailable() {
  return typeof window.pywebview?.api?.cikis === 'function';
}

function showExit() {
  $('ayarlar-cikis').hidden = !exitAvailable();
}

async function runUpdateCheck() {
  const button = $('ayarlar-guncelleme');
  const status = $('ayarlar-guncelleme-durum');
  button.disabled = true;
  status.textContent = 'Denetleniyor…';
  try {
    const answer = await checkForUpdate();
    status.textContent = (UPDATE_TEXT[answer.durum] || UPDATE_TEXT.ulasilamadi)(answer);
  } catch {
    status.textContent = UPDATE_TEXT.ulasilamadi();
  } finally {
    button.disabled = false;
  }
}

const DATE_TIME = { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' };
const moment = (ms) => formatMoment(new Date(ms), DATE_TIME);
let dataTimer = null;

function showDataState(state) {
  $('ayarlar-veri-durum').textContent = state.son_guncelleme
    ? `Son güncelleme: ${moment(state.son_guncelleme)} · ${state.sembol_sayisi} sembol kayıtlı`
    : 'Henüz kayıtlı fiyat verisi yok.';
  const job = state.is;
  const errors = Object.keys(job.hatalar || {});
  const errorText = errors.length ? `, ${errors.length} hata (${errors.slice(0, 5).join(', ')}${errors.length > 5 ? '…' : ''})` : '';
  if (job.calisiyor) $('ayarlar-veri-is').textContent = `Güncelleniyor: ${job.biten}/${job.toplam}`;
  else if (job.bitti) $('ayarlar-veri-is').textContent = `Bitti: ${job.biten}/${job.toplam} sembol${errorText}.`;
  else $('ayarlar-veri-is').textContent = '';
  $('ayarlar-veri-guncelle').disabled = job.calisiyor;
  clearTimeout(dataTimer);
  if (job.calisiyor && $('ayarlar-penceresi').open) dataTimer = setTimeout(refreshDataState, 1000);
}

function refreshDataState() {
  return fetchDataRefresh().then(showDataState)
    .catch(() => { $('ayarlar-veri-durum').textContent = 'Veri durumu okunamadı.'; });
}

function startRefresh() {
  $('ayarlar-veri-guncelle').disabled = true;
  startDataRefresh().then(showDataState).catch((error) => {
    $('ayarlar-veri-is').textContent = `Başlatılamadı: ${error.message}`;
    $('ayarlar-veri-guncelle').disabled = false;
  });
}

// G-185: Ayarlar → Hata kaydı (bu bilgisayardaki kayıt; dışarı gönderilmez).
export function errorCountText(total) {
  return total ? `${total} kayıt` : 'Kayıt yok';
}

function showErrorCount() {
  fetchErrorLog().then((answer) => { $('ayarlar-deger-hatalar').textContent = errorCountText(answer.toplam); })
    .catch(() => { $('ayarlar-deger-hatalar').textContent = ''; });
}

async function refreshErrors() {
  const status = $('ayarlar-hata-durum');
  const text = $('ayarlar-hata-metin');
  try {
    const [answer, body] = await Promise.all([fetchErrorLog(), fetchErrorText()]);
    status.textContent = answer.toplam
      ? `${errorCountText(answer.toplam)} · en yeni üstte. Dosya: ${answer.dosya}`
      : 'Hata kaydı boş: beklenmeyen bir hata olmadı.';
    text.textContent = body;
    text.hidden = !answer.toplam;
    $('ayarlar-hata-kopyala').disabled = !answer.toplam;
    $('ayarlar-hata-temizle').disabled = !answer.toplam;
  } catch (error) {
    status.textContent = `Hata kaydı okunamadı: ${error.message}`;
  }
}

function setupErrorLog() {
  $('ayarlar-hata-kopyala').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText($('ayarlar-hata-metin').textContent);
      $('ayarlar-hata-durum').textContent = 'Kayıt panoya kopyalandı.';
    } catch {
      // Pano izni yoksa metni seçili bırak: Ctrl+C ile kopyalanır.
      const range = document.createRange();
      range.selectNodeContents($('ayarlar-hata-metin'));
      window.getSelection().removeAllRanges();
      window.getSelection().addRange(range);
      $('ayarlar-hata-durum').textContent = 'Panoya yazılamadı; metin seçildi, Ctrl+C ile kopyala.';
    }
  });
  $('ayarlar-hata-klasor').addEventListener('click', () => {
    openErrorFolder().then((answer) => { $('ayarlar-hata-durum').textContent = `Klasör açıldı: ${answer.klasor}`; })
      .catch((error) => { $('ayarlar-hata-durum').textContent = error.message; });
  });
  $('ayarlar-hata-temizle').addEventListener('click', () => {
    clearErrorLog().then(refreshErrors)
      .catch((error) => { $('ayarlar-hata-durum').textContent = `Temizlenemedi: ${error.message}`; });
  });
}

function setupTheme() {
  const select = $('ayarlar-tema');
  select.replaceChildren(...THEMES.map(([code, name]) => new Option(name, code)));
  select.value = themeChoice();
  select.addEventListener('change', () => setTheme(select.value));
}

// G-160: dil değişince sayfa yeniden yüklenir (bütün yazılar baştan, seçilen dilde).
function setupLanguage() {
  const select = $('ayarlar-dil');
  select.replaceChildren(...LANGUAGES.map(([code, name]) => new Option(name, code)));
  select.value = languageChoice();
  select.addEventListener('change', () => setLanguage(select.value));
}

function setupClock() {
  const zone = $('ayarlar-saat-dilimi');
  zone.replaceChildren(...ZONES.map(([code, name]) => new Option(name, code)));
  const show = () => {
    const value = clockSettings();
    zone.value = value.zone;
    $('ayarlar-saat-bicimi').value = value.hour12 ? '12' : '24';
  };
  const save = () => setClockSettings({ zone: zone.value, hour12: $('ayarlar-saat-bicimi').value === '12' });
  zone.addEventListener('change', save);
  $('ayarlar-saat-bicimi').addEventListener('change', save);
  show();
}

// Satır değerleri: listede seçili olan görünür (ör. "Tema   Koyu ›").
function showRowValues() {
  const option = (id) => $(id).selectedOptions[0]?.textContent ?? '';
  $('ayarlar-deger-tema').textContent = option('ayarlar-tema');
  $('ayarlar-deger-dil').textContent = option('ayarlar-dil');
  const hours = $('ayarlar-saat-bicimi').value === '12' ? '12 saat' : '24 saat';
  $('ayarlar-deger-saat').textContent = `${option('ayarlar-saat-dilimi')} · ${hours}`;
}

// Listeyle bölüm arasında geçiş; section adı yoksa liste.
function showSection(name) {
  const dialog = $('ayarlar-penceresi');
  const section = name ? dialog.querySelector(`.ayar-icerik[data-bolum="${name}"]`) : null;
  for (const item of dialog.querySelectorAll('.ayar-icerik')) item.hidden = item !== section;
  $('ayarlar-liste').hidden = Boolean(section);
  $('ayarlar-geri').hidden = !section;
  $('ayarlar-baslik').textContent = section ? section.dataset.baslik : 'Ayarlar';
  if (!section) {
    showRowValues();
    showErrorCount();
  }
  if (name === 'veri') refreshDataState();
  if (name === 'hatalar') refreshErrors();
  if (name === 'hakkinda') {
    fetchVersion().then((info) => { $('ayarlar-surum').textContent = versionText(info); })
      .catch(() => { $('ayarlar-surum').textContent = 'Vela · sürüm bilinmiyor'; });
  }
}

export function setupSettings() {
  setupTheme();
  setupLanguage();
  setupClock();
  setupErrorLog();
  $('ayarlar').addEventListener('click', () => {
    showExit();
    showSection(null);
    $('ayarlar-penceresi').showModal();
  });
  for (const row of document.querySelectorAll('#ayarlar-liste .ayar-oge[data-bolum]')) {
    row.addEventListener('click', () => showSection(row.dataset.bolum));
  }
  $('ayarlar-geri').addEventListener('click', () => showSection(null));
  $('ayarlar-veri-guncelle').addEventListener('click', startRefresh);
  window.addEventListener('pywebviewready', showExit);
  showExit();
  $('ayarlar-cikis').addEventListener('click', () => {
    if (exitAvailable()) window.pywebview.api.cikis();
  });
  $('ayarlar-guncelleme').addEventListener('click', runUpdateCheck);
}
