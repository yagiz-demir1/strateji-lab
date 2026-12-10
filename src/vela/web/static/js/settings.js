// Ayarlar (10.12, Yağız): üst çubuğun sağındaki dişli düğmesi bu pencereyi açar.
// Çıkış: sadece masaüstü uygulamasında (Vela.exe penceresi, pywebview) görünür; tarayıcıda program kapatılamaz.
import { $ } from './dom.js';

function exitAvailable() {
  return typeof window.pywebview?.api?.cikis === 'function';
}

function showExit() {
  $('ayarlar-cikis-satiri').hidden = !exitAvailable();
}

export function setupSettings() {
  $('ayarlar').addEventListener('click', () => {
    showExit();
    $('ayarlar-penceresi').showModal();
  });
  window.addEventListener('pywebviewready', showExit);
  showExit();
  $('ayarlar-cikis').addEventListener('click', () => {
    if (exitAvailable()) window.pywebview.api.cikis();
  });
}
