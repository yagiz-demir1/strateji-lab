// İleri test günlüğü sayfası (06.12): stratejilerin her iş günü kaydedilen sinyallerinin gerçek zamanlı sonucu.
// Günlük GitHub'da tutulur (G-053); sunucu indirir ve özetler (forward_api.py).

import { fetchForward } from './api.js';
import { percent, tone, isoDay, formatPrice } from './format.js';
import { $, element } from './dom.js';
import { bindPageButton, showPage } from './pages.js';
import { setupPaper, openPaperSection } from './paper.js';
import { loadScorecard } from './scorecard.js';

const SVG = 'http://www.w3.org/2000/svg';
const UP = '#26a69a';
const DOWN = '#ef5350';
const page = { data: null, strategy: null };
let openSymbol = () => {};

function setStatus(text, kind = 'bos') {
  const status = $('ileri-durum');
  status.textContent = text;
  status.dataset.durum = kind;
}

/** Pozisyon sayısı → metin ve renk sınıfı. */
export function positionLabel(position) {
  if (position === null || position === undefined) return ['–', ''];
  if (position > 0) return ['Uzun', 'yukari'];
  if (position < 0) return ['Kısa', 'asagi'];
  return ['Nakit', ''];
}

function messageRow(text, columns) {
  const cell = element('td', 'soluk-not', text);
  cell.colSpan = columns;
  const row = element('tr');
  row.append(cell);
  return row;
}

/** Strateji (düz çizgi) ve al-tut (kesikli) eğrileri aynı ölçekte. */
function curve(points) {
  const svg = document.createElementNS(SVG, 'svg');
  svg.setAttribute('class', 'kivilcim');
  svg.setAttribute('viewBox', '0 0 110 26');
  svg.setAttribute('aria-hidden', 'true');
  if (points.length < 2) return svg;
  const strat = points.map((point) => point.strat);
  const bench = points.map((point) => point.bench);
  // İki eğri aynı ölçekte çizilir (ortak en küçük ve en büyük değer).
  const low = Math.min(...strat, ...bench);
  const span = Math.max(...strat, ...bench) - low || 1;
  const scaled = (values) => values.map((value, i) => {
    const x = 2 + (i * 106) / (values.length - 1);
    const y = 2 + 22 * (1 - (value - low) / span);
    return `${x.toFixed(1)},${y.toFixed(1)}`;
  }).join(' ');
  for (const [values, className, color] of [[bench, 'kiyas', null], [strat, '', strat.at(-1) >= 1 ? UP : DOWN]]) {
    const line = document.createElementNS(SVG, 'polyline');
    line.setAttribute('points', scaled(values));
    if (className) line.setAttribute('class', className);
    if (color) line.setAttribute('stroke', color);
    svg.append(line);
  }
  return svg;
}

function renderRows() {
  const body = $('ileri-satirlar').querySelector('tbody');
  const rows = (page.data?.rows ?? []).filter((row) => !page.strategy || row.strategy === page.strategy);
  const chosen = page.data?.strategies.find((item) => item.strategy === page.strategy);
  $('ileri-liste-basligi').textContent = chosen ? `${chosen.title}: ${rows.length} varlık` : 'Bütün kayıtlar';
  rows.sort((a, b) => (b.strat_return ?? -Infinity) - (a.strat_return ?? -Infinity));
  body.replaceChildren(...rows.map((item) => {
    const row = element('tr');
    row.dataset.sembol = item.ticker;
    row.title = `${item.ticker} grafiğini aç`;
    row.addEventListener('click', () => {
      showPage(null);
      openSymbol(item.ticker);
    });
    const [label, labelClass] = positionLabel(item.position);
    row.append(
      element('td', '', item.ticker), element('td', 'ad', item.name), element('td', 'ad', item.title),
      element('td', labelClass, label),
      element('td', tone(item.strat_return), percent(item.strat_return, true)),
      element('td', tone(item.bench_return), percent(item.bench_return, true)),
      element('td', '', formatPrice(item.close, item.close < 10 ? 4 : 2)), element('td', 'ad', String(item.days)),
    );
    return row;
  }));
}

function renderStrategies() {
  const body = $('ileri-stratejiler').querySelector('tbody');
  const items = page.data?.strategies ?? [];
  if (items.length === 0) {
    body.replaceChildren(messageRow('Günlükte henüz kayıt yok.', 6));
    return;
  }
  body.replaceChildren(...items.map((item) => {
    const row = element('tr');
    row.dataset.strateji = item.strategy;
    row.classList.toggle('secili', page.strategy === item.strategy);
    row.addEventListener('click', () => {
      page.strategy = page.strategy === item.strategy ? null : item.strategy;
      renderStrategies();
      renderRows();
    });
    const diff = item.strat_return === null || item.bench_return === null ? null : item.strat_return - item.bench_return;
    const chart = element('td');
    chart.append(curve(item.curve));
    row.append(
      element('td', '', item.title),
      element('td', tone(item.strat_return), percent(item.strat_return, true)),
      element('td', tone(item.bench_return), percent(item.bench_return, true)),
      element('td', tone(diff), percent(diff, true)),
      element('td', '', `${item.in_position} / ${item.count}`), chart,
    );
    return row;
  }));
}

async function load(refresh = false) {
  setStatus(refresh ? 'Günlük GitHub\'dan alınıyor…' : 'Yükleniyor…', 'calisiyor');
  try {
    page.data = await fetchForward(refresh);
  } catch (error) {
    setStatus(error.message, 'hata');
    return;
  }
  const data = page.data;
  $('ileri-ozet').textContent = data.available
    ? `${isoDay(data.first)} – ${isoDay(data.last)} · ${data.days} işlem günü · ${data.rows.length} kayıt` : '';
  renderStrategies();
  renderRows();
  setStatus(data.warning ?? '', data.warning ? 'hata' : 'tamam');
}

export function setupForwardPage({ onOpenSymbol } = {}) {
  openSymbol = onOpenSymbol ?? (() => {});
  $('ileri-geri').addEventListener('click', () => showPage(null));
  // G-171: karne günlük indirildikten sonra hesaplanır (aynı dosyayı okur)
  $('ileri-yenile').addEventListener('click', () => load(true).then(loadScorecard));
  setupPaper({ onOpenSymbol: openSymbol, onChange: loadScorecard }); // 07.12: kağıt işlem kaydı; G-171: karne yenilenir
  bindPageButton('ileri', () => {
    openPaperSection();
    return load(false).then(loadScorecard);
  });
}
