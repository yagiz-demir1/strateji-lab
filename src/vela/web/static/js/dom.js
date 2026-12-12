// Ortak DOM yardımcıları (G-110): bütün sayfa modülleri aynı küçük fonksiyonları buradan alır.

export const $ = (id) => document.getElementById(id);

/** Yeni öğe: sınıfı ve metni isteğe bağlı. Metin `textContent` ile yazılır (HTML olarak yorumlanmaz). */
export function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

export function span(className, text) {
  return element('span', className, text);
}

/** Özet kartı: küçük etiket ve büyük değer (strateji testi, toplu test). */
export function card(label, value, className = '') {
  const node = element('div', 'kart');
  node.append(element('span', 'etiket', label), element('span', `deger ${className}`.trim(), value));
  return node;
}

/** Grafiğin altındaki durum satırı (#durum). Hata olmayan mesaj 4 saniye sonra kendiliğinden silinir. */
export function setStatus(text, isError = false) {
  const box = $('durum');
  if (!box) return;
  box.textContent = text ?? '';
  box.classList.toggle('hata', Boolean(isError));
  // G-160: İngilizcede metin çevrildiği için yazı değil sıra numarası karşılaştırılır.
  const turn = String(Number(box.dataset.sira || 0) + 1);
  box.dataset.sira = turn;
  if (text && !isError) setTimeout(() => { if (box.dataset.sira === turn) box.textContent = ''; }, 4000);
}

/**
 * Bir sayfanın kendi durum satırı (ör. #alarm-durum): metin ve `data-durum` (bos, calisiyor, bilgi, tamam, uyari,
 * hata; renk app.css'te). G-440: 18 sayfadaki aynı kopya buraya taşındı.
 */
export function setBoxStatus(id, text, kind = 'bos') {
  const box = $(id);
  box.textContent = text;
  box.dataset.durum = kind;
}

/** Tablonun bütün sütunlarını kaplayan tek bilgi satırı (boş liste, yükleniyor, hata). */
export function messageRow(text, columns) {
  const cell = element('td', 'soluk-not', text);
  cell.colSpan = columns;
  const row = element('tr');
  row.append(cell);
  return row;
}

/** Formda sadece seçili türün alanları (`data-alan`) görünür (alarm ve kağıt işlem formları). */
export function showFieldsOf(formId, selectId) {
  const kind = $(selectId).value;
  for (const label of $(formId).querySelectorAll('[data-alan]')) label.hidden = label.dataset.alan !== kind;
}

const CONFIRM_MS = 3500;

/**
 * İki basışlı onay (silme, üstüne yazma): ilk basış düğmeyi kırmızı yapar ve metnini değiştirir, false döner;
 * süre dolmadan ikinci basış true döner. `prompt`/`confirm` kullanılmaz (tarayıcı testlerini kilitler).
 */
export function confirmFirst(button, text) {
  if (button.dataset.onay === 'bekliyor') {
    clearTimeout(Number(button.dataset.zamanlayici));
    delete button.dataset.onay;
    button.textContent = button.dataset.eskiMetin;
    return true;
  }
  button.dataset.eskiMetin = button.textContent;
  button.dataset.onay = 'bekliyor';
  button.textContent = text;
  button.dataset.zamanlayici = String(setTimeout(() => {
    delete button.dataset.onay;
    button.textContent = button.dataset.eskiMetin;
  }, CONFIRM_MS));
  return false;
}

/** Kartların altında tek dar satır (reel getiri satırı, G-118): [etiket, değer, sınıf] üçlülerinden. */
export function statRow(items) {
  const row = element('div', 'kart reel-satiri');
  for (const [label, value, className = ''] of items) {
    const box = span('reel-oge');
    box.append(span('etiket', label), span(`deger ${className}`.trim(), value));
    row.append(box);
  }
  return row;
}
