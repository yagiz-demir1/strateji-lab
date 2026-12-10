// Ayarlar (10.12, Yağız): üst çubuğun sağındaki dişli düğmesi bu pencereyi açar.
// Çıkış: sadece masaüstü uygulamasında (Vela.exe penceresi, pywebview) görünür; tarayıcıda program kapatılamaz.
import { $ } from './dom.js';
import { checkForUpdate, fetchDataRefresh, fetchVersion, startDataRefresh } from './api.js';
import { ZONES, clockSettings, formatMoment, setClockSettings } from './clock.js';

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
  $('ayarlar-cikis-satiri').hidden = !exitAvailable();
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

export function setupSettings() {
  setupClock();
  $('ayarlar').addEventListener('click', () => {
    showExit();
    $('ayarlar-penceresi').showModal();
    fetchVersion().then((info) => { $('ayarlar-surum').textContent = versionText(info); })
      .catch(() => { $('ayarlar-surum').textContent = 'Vela · sürüm bilinmiyor'; });
    refreshDataState();
  });
  $('ayarlar-veri-guncelle').addEventListener('click', startRefresh);
  window.addEventListener('pywebviewready', showExit);
  showExit();
  $('ayarlar-cikis').addEventListener('click', () => {
    if (exitAvailable()) window.pywebview.api.cikis();
  });
  $('ayarlar-guncelleme').addEventListener('click', runUpdateCheck);
}
