// Sayfa geçişi (G-101): grafik (ana ekran), yapay zeka araştırması ve tarayıcı; aynı anda biri açıktır.
// Sayfa adı <body data-sayfa> üzerinde durur; CSS ana ekranı ona göre gizler.

// Strateji atölyesi (Yağız, 06.12): geçmiş, ileri test ve araştırma tek başlık altında; alt başlıkları sayfanın
// üstündeki şeritte durur. Üstteki "Strateji atölyesi" düğmesi son açılan alt sayfayı açar.
const WORKSHOP = { button: 'sayfa-atolye', nav: 'atolye-sekmeleri', first: 'gecmis', key: 'vela.atolye.sayfa' };
const PAGES = {
  arastirma: { section: 'arastirma', button: 'sayfa-arastirma', workshop: true },
  tarayici: { section: 'tarayici', button: 'sayfa-tarayici' },
  gecmis: { section: 'gecmis', button: 'sayfa-gecmis', workshop: true }, // G-117: sonuç geçmişi
  alarmlar: { section: 'alarmlar', button: 'sayfa-alarmlar' }, // 06.12: alarmlar
  piyasa: { section: 'piyasa', button: 'sayfa-piyasa' }, // 06.12: piyasa özeti
  ileri: { section: 'ileri', button: 'sayfa-ileri', workshop: true }, // 06.12: ileri test günlüğü
};
const listeners = [];

/** Açık sayfa: 'arastirma', 'tarayici' ya da null (grafik). */
export function currentPage() {
  return document.body.dataset.sayfa || null;
}

/** Sayfayı açar (null: grafiğe döner), dinleyicilere bildirir ve açılan sayfanın açılış işini çalıştırır. */
export function showPage(name) {
  // G-106: ad artık tarayıcı geçmişinden de gelir (history.state); bilinmeyen ad boş ekran bırakmasın, grafik açılsın.
  if (!Object.hasOwn(PAGES, name ?? '')) name = null;
  const previous = currentPage();
  document.body.dataset.sayfa = name ?? '';
  for (const [key, page] of Object.entries(PAGES)) {
    const section = document.getElementById(page.section);
    const button = document.getElementById(page.button);
    if (section) section.hidden = key !== name;
    if (button) button.setAttribute('aria-pressed', String(key === name));
  }
  // Atölye: alt başlık şeridi sadece atölye sayfalarında görünür; son açılan alt sayfa hatırlanır.
  const inWorkshop = Boolean(name && PAGES[name].workshop);
  const nav = document.getElementById(WORKSHOP.nav);
  if (nav) nav.hidden = !inWorkshop;
  document.getElementById(WORKSHOP.button)?.setAttribute('aria-pressed', String(inWorkshop));
  if (inWorkshop) {
    try { localStorage.setItem(WORKSHOP.key, name); } catch { /* saklama kapalı */ }
  }
  if (previous === name) return;
  for (const listener of listeners) listener(name, previous);
  // G-106: açılış işi (ör. araştırmada anahtar ve oturum okuma) sayfa nasıl açılırsa açılsın çalışır:
  // düğmeyle de, tarayıcının geri/ileri tuşuyla da. Sıra eskisi gibi: önce dinleyiciler, sonra açılış işi.
  if (name) PAGES[name].onOpen?.();
}

/** Sayfa değişince çağrılır: listener(yeni, önceki). */
export function onPageChange(listener) {
  listeners.push(listener);
}

/** Düğme sayfayı açar; o sayfa açıkken basılırsa grafiğe döner. `onOpen`: sayfa her açıldığında çalışır. */
export function bindPageButton(name, onOpen) {
  PAGES[name].onOpen = onOpen; // G-106: showPage çağırır; burada ayrıca çağrılmaz (tek basışta iki kez çalışmasın)
  document.getElementById(PAGES[name].button).addEventListener('click', () => {
    showPage(currentPage() === name ? null : name);
  });
}

/** "Strateji atölyesi" düğmesi: son açılan alt sayfayı açar; atölye açıkken basılırsa grafiğe döner. */
export function bindWorkshopButton() {
  document.getElementById(WORKSHOP.button).addEventListener('click', () => {
    const current = currentPage();
    if (current && PAGES[current].workshop) {
      showPage(null);
      return;
    }
    let last = null;
    try { last = localStorage.getItem(WORKSHOP.key); } catch { /* saklama kapalı */ }
    showPage(Object.hasOwn(PAGES, last ?? '') && PAGES[last].workshop ? last : WORKSHOP.first);
  });
}
