// Sayfa geçişi (G-101): grafik (ana ekran), yapay zeka araştırması ve tarayıcı; aynı anda biri açıktır.
// Sayfa adı <body data-sayfa> üzerinde durur; CSS ana ekranı ona göre gizler.

const PAGES = {
  arastirma: { section: 'arastirma', button: 'sayfa-arastirma' },
  tarayici: { section: 'tarayici', button: 'sayfa-tarayici' },
};
const listeners = [];

/** Açık sayfa: 'arastirma', 'tarayici' ya da null (grafik). */
export function currentPage() {
  return document.body.dataset.sayfa || null;
}

/** Sayfayı açar (null: grafiğe döner) ve dinleyicilere bildirir. */
export function showPage(name) {
  const previous = currentPage();
  document.body.dataset.sayfa = name ?? '';
  for (const [key, page] of Object.entries(PAGES)) {
    const section = document.getElementById(page.section);
    const button = document.getElementById(page.button);
    if (section) section.hidden = key !== name;
    if (button) button.setAttribute('aria-pressed', String(key === name));
  }
  if (previous !== (name ?? null)) for (const listener of listeners) listener(name ?? null, previous);
}

/** Sayfa değişince çağrılır: listener(yeni, önceki). */
export function onPageChange(listener) {
  listeners.push(listener);
}

/** Düğme sayfayı açar; o sayfa açıkken basılırsa grafiğe döner. */
export function bindPageButton(name, onOpen) {
  document.getElementById(PAGES[name].button).addEventListener('click', () => {
    if (currentPage() === name) showPage(null);
    else {
      showPage(name);
      onOpen?.();
    }
  });
}
