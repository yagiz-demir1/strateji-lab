// Hata kaydı (G-185, 11.12): sayfadaki yakalanmamış JavaScript hataları ve reddedilen sözler bu bilgisayardaki
// hata kaydına yazılır (POST /api/hatalar). Dışarı gönderilmez; Ayarlar → Hata kaydı'nda görünür.
// Aynı hata bir kez, sayfa başına en çok MAX_REPORTS kayıt gönderilir (döngüdeki hata kaydı doldurmasın).

const MAX_REPORTS = 20;
const seen = new Set();
let sent = 0;

export function describeError(error) {
  if (error instanceof Error) return { mesaj: `${error.name}: ${error.message}`, ayrinti: error.stack || '' };
  if (typeof error === 'string') return { mesaj: error, ayrinti: '' };
  try {
    return { mesaj: JSON.stringify(error) ?? String(error), ayrinti: '' };
  } catch {
    return { mesaj: String(error), ayrinti: '' };
  }
}

export function reportError(mesaj, ayrinti = '', yer = '') {
  const key = `${mesaj}|${yer}`;
  if (!mesaj || seen.has(key) || sent >= MAX_REPORTS) return false;
  seen.add(key);
  sent += 1;
  fetch('/api/hatalar', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mesaj: String(mesaj).slice(0, 2000), ayrinti: String(ayrinti).slice(0, 8000), yer }),
  }).catch(() => {}); // kayıt yazılamazsa sessiz: hata bildirimi yeni hata doğurmasın
  return true;
}

function place(file, line, column) {
  if (!file) return '';
  const name = String(file).split('/').pop();
  return line ? `${name}:${line}${column ? `:${column}` : ''}` : name;
}

export function setupErrorReporting(target = window) {
  target.addEventListener('error', (event) => {
    if (event.target && event.target !== target) return; // resim/betik yüklenemedi: sayfa hatası değil
    const described = event.error ? describeError(event.error) : { mesaj: event.message || 'Bilinmeyen hata', ayrinti: '' };
    reportError(described.mesaj, described.ayrinti, place(event.filename, event.lineno, event.colno));
  });
  target.addEventListener('unhandledrejection', (event) => {
    const described = describeError(event.reason);
    reportError(`Yakalanmamış söz: ${described.mesaj}`, described.ayrinti, '');
  });
}
