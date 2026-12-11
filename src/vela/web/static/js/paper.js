// Kağıt işlem kaydı (07.12): kayıtlı stratejinin sinyali her gün kaydedilir ve aynı dönemin backtestiyle
// karşılaştırılır. İleri test sayfasının üst bölümü; kayıt ve hesap sunucuda (paper_api.py, forward/paper.py).

import {
  fetchPaper, fetchPaperDetail, addPaper, checkPaper, setPaperActive, deletePaper, fetchSavedStrategies, fetchUniverses,
} from './api.js';
import { percent, tone, isoDay, formatPrice } from './format.js';
import { $, element, confirmFirst } from './dom.js';
import { showPage } from './pages.js';
import { state } from './state.js';
import { formatMoment } from './clock.js';

const CHECK_EVERY_MS = 60 * 60 * 1000; // saatte bir; bir gün piyasa kapanınca bir kez yazılır
const view = { selected: null, openSymbol: () => {}, onChange: () => {} };

/** Takip eklendi, değişti ya da yeni gün yazıldı: liste ve (G-171) karne yenilenir. */
async function changed() {
  const data = await loadPaper();
  view.onChange();
  return data;
}

function setStatus(text, kind = 'bos') {
  const status = $('kagit-durum');
  status.textContent = text;
  status.dataset.durum = kind;
}

/** Pozisyon değişimi → işlem adı (1 uzun, 0 nakit, -1 kısa; ara değerler kısmi). */
export function tradeLabel(from, to) {
  const named = {
    '0>1': 'Al', '1>0': 'Sat', '0>-1': 'Açığa sat', '-1>0': 'Kısayı kapat', '1>-1': 'Sat ve açığa sat',
    '-1>1': 'Kısayı kapat ve al',
  };
  return named[`${from}>${to}`] ?? `Pozisyon ${from} → ${to}`;
}

function positionText(position) {
  if (position > 0) return position === 1 ? 'Uzun' : `Uzun ${percent(position)}`;
  if (position < 0) return position === -1 ? 'Kısa' : `Kısa ${percent(-position)}`;
  return 'Nakit';
}

function messageRow(text, columns) {
  const cell = element('td', 'soluk-not', text);
  cell.colSpan = columns;
  const row = element('tr');
  row.append(cell);
  return row;
}

function timeText(iso) {
  if (!iso) return '–';
  const moment = new Date(iso);
  return Number.isNaN(moment.getTime()) ? iso : formatMoment(moment, { dateStyle: 'short', timeStyle: 'short' });
}

function renderTrackings(items) {
  const body = $('kagit-takipler').querySelector('tbody');
  if (items.length === 0) {
    body.replaceChildren(messageRow('Henüz takip yok. Yukarıdan kayıtlı bir stratejiyi takibe alabilirsin.', 10));
    return;
  }
  body.replaceChildren(...items.map((item) => {
    const row = element('tr');
    row.dataset.id = String(item.id);
    row.dataset.acik = String(Boolean(item.active));
    row.classList.toggle('secili', view.selected === item.id);
    row.title = 'Ayrıntı ve backtest karşılaştırması';
    row.addEventListener('click', (event) => {
      if (event.target.closest('input, button')) return;
      openDetail(item.id);
    });
    const toggle = element('input');
    toggle.type = 'checkbox';
    toggle.checked = Boolean(item.active);
    toggle.dataset.islem = 'ac-kapa';
    toggle.setAttribute('aria-label', `${item.name} takibi açık`);
    toggle.addEventListener('change', () => {
      setPaperActive(item.id, toggle.checked).then(changed).catch((error) => setStatus(error.message, 'hata'));
    });
    const remove = element('button', 'dugme', 'Sil');
    remove.type = 'button';
    remove.dataset.islem = 'sil';
    remove.title = 'Takibi ve kayıtlarını siler';
    remove.addEventListener('click', () => {
      if (!confirmFirst(remove, 'Emin misin?')) return;
      if (view.selected === item.id) closeDetail();
      deletePaper(item.id).then(changed).catch((error) => setStatus(error.message, 'hata'));
    });
    const name = element('td', '', item.name);
    if (item.code_note) {
      name.append(element('span', 'soluk-not', ' ⚠'));
      name.title = item.code_note;
    }
    const where = item.symbols.length > 1 ? `${item.source} (${item.symbols.length})` : item.source;
    const toggleCell = element('td');
    toggleCell.append(toggle);
    const removeCell = element('td');
    removeCell.append(remove);
    row.append(
      name, element('td', 'ad', where), element('td', '', timeText(item.created_at)),
      element('td', '', String(item.days)),
      element('td', tone(item.paper_return), percent(item.paper_return, true)),
      element('td', '', `${item.in_position} / ${item.symbols.length}`), element('td', '', String(item.trades)),
      element('td', item.late_days ? 'asagi' : '', String(item.late_days)), toggleCell, removeCell,
    );
    return row;
  }));
}

function diff(a, b) {
  return a === null || a === undefined || b === null || b === undefined ? null : a - b;
}

function renderDetail(detail) {
  $('kagit-ayrinti').hidden = false;
  $('kagit-ayrinti-baslik').textContent = `${detail.name} · ${detail.source}`
    + (detail.first ? ` · ${isoDay(detail.first)} – ${isoDay(detail.last)}` : '');
  const summary = $('kagit-ayrinti-ozet');
  if (!detail.days) {
    summary.textContent = 'Henüz kayıt yok: ilk gün, piyasa takipten sonra kapanınca yazılır.';
  } else {
    const paper = detail.paper_return_compared ?? detail.paper_return;
    const parts = [
      ['Kağıt', paper], ['Backtest', detail.backtest_return], ['Fark', diff(paper, detail.backtest_return)],
      ['Al-tut', detail.bench_return],
    ];
    summary.replaceChildren(...parts.flatMap(([label, value]) => [
      element('span', 'soluk-not', `${label} `), element('strong', tone(value), percent(value, true)), ' · ',
    ]), element('span', detail.mismatch_days ? 'asagi' : 'yukari', `Uyuşmayan gün: ${detail.mismatch_days}`));
  }
  const notes = [detail.code_note, ...Object.entries(detail.errors ?? {}).map(([s, text]) => `${s}: ${text}`)];
  if (detail.mismatch_days) {
    notes.push('Uyuşmayan gün: kayıt anındaki sinyal ile bugünkü veriyle hesaplanan sinyal farklı. Strateji geleceğe '
      + 'bakıyor ya da veri sonradan düzeltilmiş olabilir; backtest sonucuna güvenme.');
  }
  $('kagit-ayrinti-not').textContent = notes.filter(Boolean).join(' ');

  $('kagit-semboller').querySelector('tbody').replaceChildren(...detail.symbols_detail.map((item) => {
    const row = element('tr');
    row.dataset.sembol = item.symbol;
    row.title = `${item.symbol} grafiğini aç`;
    row.addEventListener('click', () => {
      showPage(null);
      view.openSymbol(item.symbol);
    });
    const gap = diff(item.paper_return, item.backtest_return);
    row.append(
      element('td', '', item.symbol), element('td', 'ad', item.name), element('td', '', positionText(item.position)),
      element('td', tone(item.paper_return), percent(item.paper_return, true)),
      element('td', tone(item.backtest_return), percent(item.backtest_return, true)),
      element('td', tone(gap), percent(gap, true)),
      element('td', tone(item.bench_return), percent(item.bench_return, true)),
      element('td', item.mismatch_days ? 'asagi' : '', item.mismatch_days ?? '–'),
    );
    return row;
  }));

  const trades = detail.trades ?? [];
  $('kagit-islemler').querySelector('tbody').replaceChildren(...(trades.length === 0
    ? [messageRow('Henüz işlem yok (pozisyon değişmedi).', 5)]
    : trades.slice(0, 300).map((trade) => {
      const row = element('tr');
      row.dataset.sembol = trade.symbol;
      const recorded = element('td', trade.late ? 'asagi' : '', timeText(trade.recorded_at) + (trade.late ? ' (geç)' : ''));
      if (trade.late) recorded.title = 'Kapanıştan bir günden fazla sonra yazıldı (uygulama kapalıydı); o anda bu sinyalle işlem yapılamazdı.';
      row.append(
        element('td', '', isoDay(trade.date)), element('td', '', trade.symbol),
        element('td', trade.to > trade.from ? 'yukari' : 'asagi', tradeLabel(trade.from, trade.to)),
        element('td', '', formatPrice(trade.price, trade.price < 10 ? 4 : 2)), recorded,
      );
      return row;
    })));

  const mismatches = detail.mismatches ?? [];
  $('kagit-uyusmayan-kutu').hidden = mismatches.length === 0;
  $('kagit-uyusmayan').querySelector('tbody').replaceChildren(...mismatches.map((item) => {
    const row = element('tr');
    row.append(element('td', '', isoDay(item.date)), element('td', '', item.symbol),
      element('td', '', positionText(item.paper)), element('td', '', positionText(item.backtest)));
    return row;
  }));
}

function closeDetail() {
  view.selected = null;
  $('kagit-ayrinti').hidden = true;
}

async function openDetail(id) {
  view.selected = id;
  for (const row of $('kagit-takipler').querySelectorAll('tbody tr[data-id]')) {
    row.classList.toggle('secili', row.dataset.id === String(id));
  }
  setStatus('Backtestle karşılaştırılıyor…', 'calisiyor');
  try {
    const detail = await fetchPaperDetail(id);
    if (view.selected !== id) return;
    renderDetail(detail);
    setStatus('', 'tamam');
  } catch (error) {
    setStatus(error.message, 'hata');
  }
}

async function fillChoices() {
  // Varsayılan sembol cevaplar beklenmeden yazılır: sonradan yazılırsa o an kutuya yazılan sembolün önüne eklenebilir.
  if (!$('kagit-sembol').value) $('kagit-sembol').value = state.symbol ?? '';
  const strategies = $('kagit-strateji');
  try {
    const saved = await fetchSavedStrategies();
    strategies.replaceChildren(...saved.map((item) => new Option(item.name, item.file)));
    if (saved.length === 0) strategies.replaceChildren(new Option('Kayıtlı strateji yok', ''));
  } catch {
    strategies.replaceChildren(new Option('Stratejiler okunamadı', ''));
  }
  try {
    const universes = await fetchUniverses();
    $('kagit-liste').replaceChildren(...universes.filter((item) => item.count > 0)
      .map((item) => new Option(`${item.name} (${item.count})`, item.name)));
  } catch {
    $('kagit-liste').replaceChildren(new Option('Listeler okunamadı', ''));
  }
}

function showFields() {
  const kind = $('kagit-tur').value;
  for (const label of $('kagit-formu').querySelectorAll('[data-alan]')) label.hidden = label.dataset.alan !== kind;
}

export async function loadPaper() {
  try {
    const data = await fetchPaper();
    renderTrackings(data.trackings);
    if (view.selected !== null) {
      if (data.trackings.some((item) => item.id === view.selected)) await openDetail(view.selected);
      else closeDetail();
    }
    return data;
  } catch (error) {
    setStatus(error.message, 'hata');
    return null;
  }
}

async function runCheck(manual = false) {
  if (manual) setStatus('Kesinleşmiş yeni günler kaydediliyor…', 'calisiyor');
  try {
    const result = await checkPaper();
    const failed = Object.values(result.errors ?? {}).flatMap((errors) => Object.entries(errors));
    if (manual) {
      const parts = [`${result.recorded} yeni kayıt.`];
      if (result.remaining) parts.push(`${result.remaining} gün sırada (bir sonraki kontrolde).`);
      if (failed.length) parts.push(`Hata: ${failed.slice(0, 5).map(([s, text]) => `${s} (${text})`).join(', ')}`);
      setStatus(parts.join(' '), failed.length ? 'hata' : 'tamam');
    }
    if (manual || (result.recorded && !$('ileri').hidden)) await changed();
  } catch (error) {
    if (manual) setStatus(error.message, 'hata');
  }
}

export function setupPaper({ onOpenSymbol, onChange } = {}) {
  view.openSymbol = onOpenSymbol ?? (() => {});
  view.onChange = onChange ?? (() => {});
  showFields();
  $('kagit-tur').addEventListener('change', showFields);
  $('kagit-kontrol').addEventListener('click', () => runCheck(true));
  $('kagit-formu').addEventListener('submit', async (event) => {
    event.preventDefault();
    const spec = { strategy: $('kagit-strateji').value };
    if (!spec.strategy) {
      setStatus('Önce strateji panelinde bir strateji kaydet.', 'hata');
      return;
    }
    if ($('kagit-tur').value === 'liste') spec.universe = $('kagit-liste').value;
    else spec.symbol = $('kagit-sembol').value.trim().toUpperCase();
    if (!spec.universe && !spec.symbol) {
      setStatus('Sembol ya da liste seç.', 'hata');
      return;
    }
    try {
      const tracking = await addPaper(spec);
      setStatus(`Takibe alındı: ${tracking.name} · ${tracking.source}. İlk kayıt piyasa kapandıktan sonra.`, 'tamam');
      await changed();
    } catch (error) {
      setStatus(error.message, 'hata');
    }
  });
  // Açılışta ve saatte bir: açık takip varsa kesinleşmiş yeni günler yazılır (sayfa kapalıyken de).
  fetchPaper().then((data) => {
    if (data.trackings.some((item) => item.active)) runCheck();
  }).catch(() => {});
  setInterval(() => runCheck(), CHECK_EVERY_MS);
}

export function openPaperSection() {
  fillChoices();
  return loadPaper();
}
