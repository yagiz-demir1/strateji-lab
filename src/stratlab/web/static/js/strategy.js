// Strateji testi paneli (G-095): Python kodu, "Test et", özet kartları, notlar, metrik tablosu, sermaye eğrileri
// ve işlem listesi. Grafikte al/sat işareti yok (Yağız, 29.11); işlemler "İşlem listesi" sekmesinde.
// Test sabit final sınırına uyar (G-045): varsayılan geliştirme dönemi; final uyarıyla seçilir.
// G-103: Kaydet ve "Kayıtlı stratejilerim" sekmesi (aç, sil).
// G-108: "Toplu test" sekmesi ayrı modülde (strategy-batch.js); buradan sadece bağlanır.

import { createChart, LineSeries, ColorType } from '../vendor/lightweight-charts.standalone.production.mjs';
import {
  postStrategyTest, fetchSavedStrategies, fetchSavedStrategy, saveStrategy, deleteSavedStrategy,
} from './api.js';
import { setupBatchTest, showBatchTab } from './strategy-batch.js';

const CODE_KEY = 'stratlab.strateji.kod';
const INDENT = '    ';
const STRATEGY_COLOR = '#2962ff';
const BENCHMARK_COLOR = '#8f8f8f';
const PERIOD_NAMES = { gelistirme: 'Geliştirme', final: 'Final' };

export const EXAMPLE_CODE = `# Örnek: hızlı ortalama yavaş ortalamanın üstüne çıkınca al, altına inince sat.
# f: fiyatlar (f.close, f.open, f.high, f.low, f.volume)
# g: göstergeler (g.sma(20), g.ema(50) …)
# p: parametreler (aşağıdaki sözlükten: p.hizli, p.yavas)
# Fonksiyon (giriş, çıkış) döndürür: ikisi de her gün için True ya da False.

@strateji(ad="Ortalama kesişimi", parametreler={"hizli": 20, "yavas": 50})
def kesisim(f, g, p):
    hizli = g.sma(p.hizli)
    yavas = g.sma(p.yavas)
    return hizli > yavas, hizli < yavas
`;

const $ = (id) => document.getElementById(id);
const percentFormat = new Intl.NumberFormat('tr-TR', { style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 1 });
const decimalFormat = new Intl.NumberFormat('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const priceFormat = new Intl.NumberFormat('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const smallPriceFormat = new Intl.NumberFormat('tr-TR', { minimumFractionDigits: 4, maximumFractionDigits: 4 });
const dateFormat = new Intl.DateTimeFormat('tr-TR', { day: '2-digit', month: '2-digit', year: 'numeric', timeZone: 'UTC' });

const panel = { result: null, equityChart: null, equitySeries: null, benchmarkSeries: null, getSymbol: () => '' };

// --- Biçimlendirme -------------------------------------------------------------

function isMissing(value) {
  return value === null || value === undefined || Number.isNaN(value);
}

function percent(value, signed = false) {
  if (isMissing(value)) return '–';
  const text = percentFormat.format(value);
  return signed && value > 0 ? `+${text}` : text;
}

function decimal(value, signed = false) {
  if (isMissing(value)) return '–';
  const text = decimalFormat.format(value);
  return signed && value > 0 ? `+${text}` : text;
}

function price(value) {
  if (isMissing(value)) return '–';
  return (Math.abs(value) >= 10 ? priceFormat : smallPriceFormat).format(value);
}

function whole(value) {
  return isMissing(value) ? '–' : String(value);
}

function tone(value) {
  if (isMissing(value) || value === 0) return '';
  return value > 0 ? 'yukari' : 'asagi';
}

function day(unixSeconds) {
  return dateFormat.format(new Date(unixSeconds * 1000));
}

function isoDay(text) {
  return text ? dateFormat.format(new Date(`${text}T00:00:00Z`)) : '';
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

// --- Kod alanı -----------------------------------------------------------------

function loadCode() {
  try {
    return localStorage.getItem(CODE_KEY) ?? EXAMPLE_CODE;
  } catch {
    return EXAMPLE_CODE;
  }
}

function saveCode(code) {
  try {
    localStorage.setItem(CODE_KEY, code);
  } catch {
    // Tarayıcı saklamaya izin vermiyorsa kod sadece bu oturumda kalır.
  }
}

function setupEditor() {
  const editor = $('strateji-kodu');
  editor.value = loadCode();
  editor.addEventListener('input', () => saveCode(editor.value));
  editor.addEventListener('keydown', (event) => {
    // Tab dört boşluk ekler (Python girintisi); Shift+Tab odaktan çıkar.
    if (event.key !== 'Tab' || event.shiftKey || event.ctrlKey || event.altKey || event.metaKey) return;
    event.preventDefault();
    editor.setRangeText(INDENT, editor.selectionStart, editor.selectionEnd, 'end');
    saveCode(editor.value);
  });
}

// --- Sekmeler ------------------------------------------------------------------

const TABS = { kod: 'alt-kod', sonuc: 'alt-sonuc', islemler: 'alt-islemler', kayitli: 'alt-kayitli', toplu: 'alt-toplu' };

function showTab(name) {
  for (const button of document.querySelectorAll('[data-alt-sekme]')) {
    const selected = button.dataset.altSekme === name;
    button.classList.toggle('secili', selected);
    button.setAttribute('aria-selected', String(selected));
  }
  for (const [key, id] of Object.entries(TABS)) $(id).hidden = key !== name;
  if (name === 'sonuc') renderEquityChart();
  if (name === 'kayitli') loadSaved();
  if (name === 'toplu') showBatchTab();
}

function setupTabs() {
  for (const button of document.querySelectorAll('[data-alt-sekme]')) {
    button.addEventListener('click', () => showTab(button.dataset.altSekme));
  }
}

// --- Sonuçlar ------------------------------------------------------------------

function card(label, value, className = '') {
  const node = element('div', 'kart');
  node.append(element('span', 'etiket', label), element('span', `deger ${className}`.trim(), value));
  return node;
}

function renderSummary(result, request) {
  const summary = $('strateji-ozet');
  summary.replaceChildren();
  const first = result.equity[0]?.time;
  const last = result.equity.at(-1)?.time;
  const range = first !== undefined ? ` ${day(first)} – ${day(last)}` : '';
  const header = `${result.name} · ${request.symbol} · ${PERIOD_NAMES[result.period]} dönemi${range} · ${request.cost_bps} bps · günlük`;
  summary.append(element('div', 'baslik', header));

  const { metrics, benchmark } = result;
  const diff = result.sharpe_test?.diff;
  const cards = element('div', 'kartlar');
  cards.append(
    card('Toplam getiri', percent(metrics.total_return, true), tone(metrics.total_return)),
    card('Al-tut', percent(benchmark.total_return, true), tone(benchmark.total_return)),
    card('Sharpe', decimal(metrics.sharpe)),
    card('Sharpe farkı (al-tut\'a göre)', decimal(diff, true), tone(diff)),
    card('En büyük düşüş', percent(metrics.max_drawdown), metrics.max_drawdown < 0 ? 'asagi' : ''),
    card('İşlem', whole(metrics.trades)),
  );
  summary.append(cards);
}

function note(text, className = 'not') {
  return element('p', className, text);
}

function renderNotes(result) {
  const notes = $('strateji-notlar');
  notes.replaceChildren();

  if (result.lookahead.length > 0) {
    const firstDay = isoDay(result.lookahead[0]);
    notes.append(note(`Geleceğe bakma: strateji ${result.lookahead.length} günde ileriki veriyi kullanıyor `
      + `(ilk: ${firstDay}). Bu sonuç gerçekte elde edilemez; kodda shift(-1) gibi ileri kaydırma olup olmadığına bak.`,
    'uyari-kutusu ciddi'));
  }

  const test = result.sharpe_test;
  if (test) {
    const meaning = test.p_value < 0.05
      ? 'fark istatistiksel olarak anlamlı (p < 0,05).'
      : 'fark şanstan ayırt edilemiyor.';
    notes.append(note(`Al-tut'a göre Sharpe farkı ${decimal(test.diff, true)} (p = ${decimal(test.p_value)}): ${meaning}`));
  } else {
    notes.append(note('Sharpe farkı testi yapılmadı: dönemde 30 günden az veri var.'));
  }

  const period = PERIOD_NAMES[result.period].toLocaleLowerCase('tr-TR');
  notes.append(note(`Bu ${period} döneminde ekrandan ${result.trials} deneme yapıldı. Ne kadar çok deneme yapılırsa `
    + 'en iyi görünen sonucun şans olma ihtimali o kadar artar; sonucu başka varlıklarda da dene.', 'uyari-kutusu'));

  if (result.cutoff && result.period === 'gelistirme') {
    notes.append(note(`Final dönemi (${isoDay(result.cutoff)} ve sonrası) bu teste dahil değil.`));
  }
  if (result.warning) notes.append(note(result.warning));
}

const METRIC_ROWS = [
  ['Toplam getiri', 'total_return', (v) => percent(v, true)],
  ['Yıllık getiri', 'annual_return', (v) => percent(v, true)],
  ['Yıllık oynaklık', 'annual_volatility', (v) => percent(v)],
  ['Sharpe', 'sharpe', (v) => decimal(v)],
  ['En büyük düşüş', 'max_drawdown', (v) => percent(v)],
  ['İşlem sayısı', 'trades', whole],
  ['İsabet oranı', 'hit_rate', (v) => percent(v)],
];

function renderMetricsTable(result) {
  const table = $('strateji-metrikler');
  const head = element('thead');
  const headRow = element('tr');
  headRow.append(element('th', '', 'Metrik'), element('th', '', 'Strateji'), element('th', '', 'Al-tut'));
  head.append(headRow);
  const body = element('tbody');
  for (const [label, key, format] of METRIC_ROWS) {
    const row = element('tr');
    const benchmark = key in result.benchmark ? format(result.benchmark[key]) : '–';
    row.append(element('td', '', label), element('td', '', format(result.metrics[key])), element('td', '', benchmark));
    body.append(row);
  }
  table.replaceChildren(head, body);
}

const TRADE_COLUMNS = [
  ['#', (trade, number) => String(number)],
  ['Yön', (trade) => (trade.yon === 'kisa' ? 'Kısa' : 'Uzun')],
  ['Giriş', (trade) => isoDay(trade.giris_tarihi)],
  ['Giriş fiyatı', (trade) => price(trade.giris_fiyati)],
  ['Çıkış', (trade) => (trade.cikis_tarihi ? isoDay(trade.cikis_tarihi) : 'açık')],
  ['Çıkış fiyatı', (trade) => price(trade.cikis_fiyati)],
  ['Getiri', (trade) => percent(trade.getiri, true)],
  ['Gün', (trade) => whole(trade.gun)],
];

function renderTrades(result) {
  const table = $('islem-tablosu');
  const head = element('thead');
  const headRow = element('tr');
  for (const [label] of TRADE_COLUMNS) headRow.append(element('th', '', label));
  head.append(headRow);
  const body = element('tbody');
  if (result.trades.length === 0) {
    const row = element('tr');
    const cell = element('td', 'soluk-not', 'Bu dönemde işlem yok.');
    cell.colSpan = TRADE_COLUMNS.length;
    row.append(cell);
    body.append(row);
  }
  // En yeni işlem üstte (TradingView'deki gibi); numara açılış sırasıdır.
  result.trades.map((trade, index) => [trade, index + 1]).reverse().forEach(([trade, number]) => {
    const row = element('tr');
    for (const [label, value] of TRADE_COLUMNS) {
      const cell = element('td', label === 'Getiri' ? tone(trade.getiri) : '', value(trade, number));
      row.append(cell);
    }
    body.append(row);
  });
  table.replaceChildren(head, body);
}

function renderEquityChart() {
  const container = $('sermaye-grafigi');
  if (!panel.result || container.offsetParent === null) return; // gizliyken boyut 0: görünür olunca çizilir
  if (!panel.equityChart) {
    panel.equityChart = createChart(container, {
      autoSize: true,
      layout: { background: { type: ColorType.Solid, color: '#0b0b0b' }, textColor: '#b3b3b3', attributionLogo: false },
      grid: { vertLines: { color: '#1c1c1c' }, horzLines: { color: '#1c1c1c' } },
      rightPriceScale: { borderColor: '#2e2e2e' },
      timeScale: { borderColor: '#2e2e2e' },
      localization: { locale: 'tr-TR', priceFormatter: (value) => decimalFormat.format(value) },
    });
    panel.benchmarkSeries = panel.equityChart.addSeries(LineSeries, { color: BENCHMARK_COLOR, lineWidth: 1, title: 'Al-tut' });
    panel.equitySeries = panel.equityChart.addSeries(LineSeries, { color: STRATEGY_COLOR, lineWidth: 2, title: 'Strateji' });
  }
  panel.equitySeries.setData(panel.result.equity);
  panel.benchmarkSeries.setData(panel.result.benchmark_equity);
  panel.equityChart.timeScale().fitContent();
}

// --- Test et -------------------------------------------------------------------

function setStatus(text, state) {
  const status = $('strateji-durum');
  status.textContent = text;
  status.dataset.durum = state;
}

function costBps() {
  const value = Number.parseFloat($('strateji-maliyet').value);
  return Number.isFinite(value) && value >= 0 ? value : 10;
}

async function runTest() {
  const button = $('strateji-test-et');
  const request = {
    code: $('strateji-kodu').value,
    symbol: panel.getSymbol(),
    timeframe: '1d',
    period: $('strateji-donem').value,
    cost_bps: costBps(),
  };
  button.disabled = true;
  setStatus(`${request.symbol} test ediliyor… (kod ayrı süreçte çalışıyor)`, 'calisiyor');
  try {
    const result = await postStrategyTest(request);
    panel.result = result;
    renderSummary(result, request);
    renderNotes(result);
    renderMetricsTable(result);
    renderTrades(result);
    renderEquityChart();
    setStatus('', 'tamam');
  } catch (error) {
    setStatus(error.message, 'hata');
  } finally {
    button.disabled = false;
  }
}

// --- Kayıtlı stratejilerim (G-103) ------------------------------------------------

const CONFIRM_MS = 3500;
const savedDate = new Intl.DateTimeFormat('tr-TR', { dateStyle: 'short', timeStyle: 'short' });

export function confirmFirst(button, text) {
  // İlk basış onay ister (düğme kırmızı, metin değişir); süre dolarsa eski hâline döner. İkinci basışta true.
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

async function saveCurrent() {
  const button = $('strateji-kaydet');
  const overwrite = button.dataset.onay === 'bekliyor';
  if (overwrite) confirmFirst(button);
  try {
    const result = await saveStrategy($('strateji-kodu').value, overwrite);
    setStatus(`Kaydedildi: ${result.name} (${result.file}.py)`, 'bilgi');
    if (!$('alt-kayitli').hidden) loadSaved();
  } catch (error) {
    if (error.status === 409) {
      confirmFirst(button, 'Üstüne yaz?');
      setStatus(`${error.message}. Üstüne yazmak için tekrar bas.`, 'bilgi');
    } else {
      setStatus(error.message, 'hata');
    }
  }
}

async function openSaved(file) {
  try {
    const strategy = await fetchSavedStrategy(file);
    const editor = $('strateji-kodu');
    editor.value = strategy.code;
    saveCode(strategy.code);
    showTab('kod');
    setStatus(`Açıldı: ${strategy.name}`, 'bilgi');
  } catch (error) {
    setStatus(error.message, 'hata');
  }
}

async function loadSaved() {
  const body = $('kayitli-tablosu').querySelector('tbody');
  let strategies;
  try {
    strategies = await fetchSavedStrategies();
  } catch (error) {
    body.replaceChildren(element('tr'));
    setStatus(error.message, 'hata');
    return;
  }
  const rows = strategies.map((strategy) => {
    const row = element('tr');
    row.dataset.dosya = strategy.file;
    const open = element('button', 'dugme', 'Aç');
    open.type = 'button';
    open.dataset.islem = 'ac';
    open.addEventListener('click', () => openSaved(strategy.file));
    const remove = element('button', 'dugme', 'Sil');
    remove.type = 'button';
    remove.dataset.islem = 'sil';
    remove.addEventListener('click', async () => {
      if (!confirmFirst(remove, 'Emin misin?')) return;
      try {
        await deleteSavedStrategy(strategy.file);
        setStatus(`Silindi: ${strategy.name}`, 'bilgi');
      } catch (error) {
        setStatus(error.message, 'hata');
      }
      loadSaved();
    });
    const actions = element('td');
    actions.append(open, remove);
    row.append(element('td', '', strategy.name), element('td', 'soluk-not', `${strategy.file}.py`),
      element('td', '', savedDate.format(new Date(strategy.updated_at))), actions);
    return row;
  });
  if (rows.length === 0) {
    const row = element('tr');
    const cell = element('td', 'soluk-not', 'Kayıtlı strateji yok. Python kodu sekmesinde "Kaydet"e bas.');
    cell.colSpan = 4;
    row.append(cell);
    rows.push(row);
  }
  body.replaceChildren(...rows);
}

function setupControls() {
  $('strateji-test-et').addEventListener('click', runTest);
  $('strateji-kaydet').addEventListener('click', saveCurrent);
  const period = $('strateji-donem');
  period.addEventListener('change', () => {
    $('final-uyarisi').hidden = period.value !== 'final';
  });
}

export function setupStrategyPanel({ getSymbol, onOpenSymbol }) {
  panel.getSymbol = getSymbol;
  setupEditor();
  setupTabs();
  setupControls();
  setupBatchTest({ getCode: () => $('strateji-kodu').value, getCost: costBps, onOpenSymbol });
}
