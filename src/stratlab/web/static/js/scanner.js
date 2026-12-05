// Tarayıcı sayfası (G-101): formül koşuluyla bir evrendeki bütün sembolleri tarar (G-065 formül dili, G-068).
// Satıra tıklayınca o sembolün grafiği açılır.

import { fetchUniverses, runScan } from './api.js';
import { bindPageButton, showPage } from './pages.js';

const EXAMPLES = [
  ['200 günlük ortalamanın üstünde', 'close > sma(close, 200)'],
  ['RSI 30\'un altında', 'rsi(close, 14) < 30'],
  ['Altın kesişim bugün', 'crosses_above(sma(close, 50), sma(close, 200))'],
  ['Trendde ama geri çekilmiş', 'close > sma(close, 200) and rsi(close, 14) < 40'],
  ['Hacim ortalamanın 2 katı', 'volume > 2 * sma(volume, 20)'],
  ['20 günün zirvesi', 'close >= highest(high, 20)'],
];

const $ = (id) => document.getElementById(id);
const priceFormat = new Intl.NumberFormat('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const percentFormat = new Intl.NumberFormat('tr-TR', { style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 1 });
const decimalFormat = new Intl.NumberFormat('tr-TR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const dateFormat = new Intl.DateTimeFormat('tr-TR', { day: '2-digit', month: '2-digit', year: 'numeric', timeZone: 'UTC' });

const missing = (value) => value === null || value === undefined;
const percent = (value) => (missing(value) ? '–' : `${value > 0 ? '+' : ''}${percentFormat.format(value)}`);
const tone = (value) => (missing(value) || value === 0 ? '' : value > 0 ? 'yukari' : 'asagi');

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

let openSymbol = () => {};
let universesLoaded = false;

function setStatus(text, state) {
  const status = $('tarama-durum');
  status.textContent = text;
  status.dataset.durum = state;
}

async function loadUniverses() {
  if (universesLoaded) return;
  const select = $('tarama-evren');
  const universes = await fetchUniverses().catch(() => []);
  for (const universe of universes) {
    const option = element('option', '', `${universe.name} (${universe.count})`);
    option.value = universe.name;
    select.append(option);
  }
  if (universes.some((u) => u.name === 'BIST30')) select.value = 'BIST30';
  universesLoaded = universes.length > 0;
}

function renderResults(data) {
  const body = $('tarama-sonuclari').querySelector('tbody');
  const rows = data.results.map((result) => {
    const row = element('tr');
    row.dataset.sembol = result.symbol;
    row.title = `${result.symbol} grafiğini aç`;
    row.append(
      element('td', 'sembol-hucresi', result.symbol),
      element('td', 'ad-hucresi', result.name),
      element('td', '', result.date ? dateFormat.format(new Date(`${result.date}T00:00:00Z`)) : '–'),
      element('td', '', missing(result.close) ? '–' : priceFormat.format(result.close)),
      element('td', tone(result.degisim), percent(result.degisim)),
      element('td', '', missing(result.rsi14) ? '–' : decimalFormat.format(result.rsi14)),
      element('td', tone(result.sma200_uzaklik), percent(result.sma200_uzaklik)),
    );
    row.addEventListener('click', () => {
      showPage(null);
      openSymbol(result.symbol);
    });
    return row;
  });
  if (rows.length === 0) {
    const row = element('tr');
    const cell = element('td', 'soluk-not', 'Koşulu sağlayan sembol yok.');
    cell.colSpan = 7;
    row.append(cell);
    rows.push(row);
  }
  body.replaceChildren(...rows);
}

async function run() {
  const condition = $('tarama-kosulu').value.trim();
  if (!condition) {
    setStatus('Önce bir koşul yaz (ör. close > sma(close, 200)).', 'hata');
    return;
  }
  const universe = $('tarama-evren').value;
  const button = $('tarama-baslat');
  button.disabled = true;
  setStatus(`${universe} taranıyor… (ilk taramada eksik veriler indirilir)`, 'calisiyor');
  try {
    const data = await runScan(condition, universe);
    renderResults(data);
    const failed = Object.keys(data.errors).length;
    const note = failed ? ` · ${failed} sembolde veri ya da hesap hatası (${Object.keys(data.errors).join(', ')})` : '';
    setStatus(`${data.universe}: koşulu son mumda sağlayan ${data.count} / ${data.total} sembol${note}`, 'tamam');
  } catch (error) {
    setStatus(error.message, 'hata');
  } finally {
    button.disabled = false;
  }
}

function renderExamples() {
  const box = $('tarama-ornekleri');
  for (const [label, formula] of EXAMPLES) {
    const button = element('button', 'ornek', label);
    button.type = 'button';
    button.dataset.formul = formula;
    button.title = formula;
    button.addEventListener('click', () => {
      $('tarama-kosulu').value = formula;
      $('tarama-kosulu').focus();
    });
    box.append(button);
  }
}

export function setupScannerPage({ onOpenSymbol } = {}) {
  openSymbol = onOpenSymbol ?? (() => {});
  bindPageButton('tarayici', loadUniverses);
  $('tarama-geri').addEventListener('click', () => showPage(null));
  $('tarama-baslat').addEventListener('click', run);
  $('tarama-kosulu').addEventListener('keydown', (event) => {
    if (event.key === 'Enter') run();
  });
  renderExamples();
}
