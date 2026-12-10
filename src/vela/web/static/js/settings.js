// Ayarlar (10.12, Yağız): üst çubuğun sağındaki dişli düğmesi bu pencereyi açar.
// Çıkış: sadece masaüstü uygulamasında (Vela.exe penceresi, pywebview) görünür; tarayıcıda program kapatılamaz.
import { $ } from './dom.js';
import { checkForUpdate, fetchVersion } from './api.js';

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

export function setupSettings() {
  $('ayarlar').addEventListener('click', () => {
    showExit();
    $('ayarlar-penceresi').showModal();
    fetchVersion().then((info) => { $('ayarlar-surum').textContent = versionText(info); })
      .catch(() => { $('ayarlar-surum').textContent = 'Vela · sürüm bilinmiyor'; });
  });
  window.addEventListener('pywebviewready', showExit);
  showExit();
  $('ayarlar-cikis').addEventListener('click', () => {
    if (exitAvailable()) window.pywebview.api.cikis();
  });
  $('ayarlar-guncelleme').addEventListener('click', runUpdateCheck);
}
