// Ana ekran (G-075): sembol seçimi, zaman dilimi, mum grafiği, sol üstte mum bilgisi, sağda hazır listeler.
// G-081: Göstergeler menüsü ve grafikte göstergeler.
// G-090: Finansallar sekmesi.
// G-091: Finansal özet kartları ve dönem düğmeleri.
// G-092: Finansal tablolar (gelir, bilanço, nakit akışı).
// G-095: Strateji testi paneli (strategy.js); Finansallar sekmesinde gizlenir.
// G-096: Çizim araçları (drawings.js): trend ve yatay çizgi, sembol başına kayıt.
// G-099: Yapay zeka araştırması sayfası (research.js); dönüşte grafik sekmesi açılır (strateji paneli görünsün).
// G-101: Tarayıcı sayfası (scanner.js); sayfa geçişi pages.js'de.
// G-102: Finansallar grafikleri (financial-charts.js).
// G-106: Tarayıcının geri/ileri tuşları: sembol, sekme ve sayfa geçmişe yazılır; popstate ile geri uygulanır.

import {
  createChart, CandlestickSeries, HistogramSeries, LineSeries, ColorType, CrosshairMode, PriceScaleMode,
} from '../vendor/lightweight-charts.standalone.production.mjs';
import { formatPrice, legendParts, priceDecimals } from './format.js';
import { formatAmount, formatRatio, tableUnit, formatInUnit } from './financials.js';
import { TIMEFRAMES, DEFAULT_TIMEFRAME, timeframeByCode, isIntraday } from './timeframes.js';
import {
  buildLists, DEFAULT_LIST, displayCode, resolveSymbol, userLists, chooseList, listNameError,
} from './lists.js';
import {
  fetchCandles, fetchSymbols, fetchIndicators, fetchIndicatorData, fetchFinancials, fetchWatchlists, saveWatchlist,
  deleteWatchlist,
} from './api.js';
import {
  alignToBars, indicatorLabel, paneLayout, defaultParams, validateParams, outputStyle, paramLabel, outputLabel,
  LINE_WIDTHS,
} from './indicators.js';
import { setupStrategyPanel, confirmFirst } from './strategy.js';
import { setupDrawings } from './drawings.js';
import { setupResearchPage } from './research.js';
import { setupScannerPage } from './scanner.js';
import { onPageChange, currentPage, showPage } from './pages.js';
import { barChartSvg, missingNote } from './financial-charts.js';

const UP = '#26a69a';
const DOWN = '#ef5350';
const DEFAULT_SYMBOL = 'THYAO.IS';
const VISIBLE_BARS = 200;

const state = {
  symbols: [],
  bySymbol: new Map(),
  lists: [],
  list: DEFAULT_LIST,
  symbol: DEFAULT_SYMBOL,
  timeframe: DEFAULT_TIMEFRAME,
  tab: 'grafik', // 'grafik' ya da 'finansallar' (G-090)
  financialPeriod: 'annual', // 'annual' ya da 'quarterly' (G-091)
  financialTable: 'gelir', // 'gelir', 'bilanco' ya da 'nakit' (G-092)
  financialData: null, // son gelen finansal veri: tablo değişince yeniden istenmez (G-092)
  bars: [],
  indexByTime: new Map(),
  decimals: 2,
  logScale: false,
  warning: null,
  request: 0,
  indicatorDefs: new Map(),
  indicators: [], // { id, name, params, style, def, data: null, series: [], symbol, timeframe }
};

const $ = (id) => document.getElementById(id);

// --- Grafik -----------------------------------------------------------------

const chart = createChart($('grafik'), {
  autoSize: true,
  layout: {
    background: { type: ColorType.Solid, color: '#0b0b0b' },
    textColor: '#b3b3b3',
    fontFamily: 'Inter, system-ui, sans-serif',
    attributionLogo: true,
  },
  grid: { vertLines: { color: '#1c1c1c' }, horzLines: { color: '#1c1c1c' } },
  rightPriceScale: { borderColor: '#2e2e2e', scaleMargins: { top: 0.12, bottom: 0.22 } },
  timeScale: { borderColor: '#2e2e2e', rightOffset: 6 },
  crosshair: { mode: CrosshairMode.Normal },
  localization: { locale: 'tr-TR' },
});

const candleSeries = chart.addSeries(CandlestickSeries, {
  upColor: UP,
  downColor: DOWN,
  borderVisible: false,
  wickUpColor: UP,
  wickDownColor: DOWN,
  priceFormat: { type: 'custom', minMove: 0.01, formatter: (price) => formatPrice(price, state.decimals) },
});

const volumeSeries = chart.addSeries(HistogramSeries, {
  priceScaleId: 'hacim',
  priceFormat: { type: 'volume' },
  lastValueVisible: false,
  priceLineVisible: false,
});
chart.priceScale('hacim').applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });

const drawings = setupDrawings({
  chart, series: candleSeries, container: $('grafik'), formatPrice: (price) => formatPrice(price, state.decimals),
});

chart.subscribeCrosshairMove((param) => {
  const index = param.time !== undefined ? state.indexByTime.get(param.time) : undefined;
  const bar = index !== undefined ? state.bars[index] : state.bars.at(-1);
  renderLegend(bar);
  renderIndicatorLegend(index !== undefined ? index : state.bars.length - 1);
});

// --- Mum bilgisi (sol üst) ----------------------------------------------------

function span(className, text) {
  const node = document.createElement('span');
  if (className) node.className = className;
  node.textContent = text;
  return node;
}

function renderLegend(bar) {
  const box = $('mum-bilgisi');
  if (!box) return;
  box.replaceChildren();
  const info = state.bySymbol.get(state.symbol);
  const timeframe = timeframeByCode(state.timeframe);
  const title = [state.symbol, info?.name, timeframe?.label, info?.exchange].filter(Boolean).join(' · ');
  const first = document.createElement('div');
  first.append(span('baslik', title));
  if (bar) {
    const index = state.indexByTime.get(bar.time);
    const prevClose = index > 0 ? state.bars[index - 1].close : undefined;
    const parts = legendParts(bar, prevClose, state.decimals);
    const tone = parts.up ? 'yukari' : 'asagi';
    for (const [label, value] of [['A', parts.open], ['Y', parts.high], ['D', parts.low], ['K', parts.close]]) {
      first.append(span('etiket', label), span(tone, value));
    }
    first.append(span(`${tone} degisim`, ` ${parts.change}`));
    const second = document.createElement('div');
    second.append(span('ikinci', `Hacim ${parts.volume}`));
    if (state.warning) second.append(span('uyari', state.warning));
    box.append(first, second);
  } else {
    box.append(first);
  }
}

// --- Göstergeler (G-081) ----------------------------------------------------

function renderIndicatorLegend(index) {
  const list = $('gosterge-listesi');
  if (!list) return;
  // Satırlar sadece gösterge listesi değişince kurulur; artı imleç hareketinde yalnızca değerler yazılır.
  // Neden: her harekette satırları baştan kurmak × düğmesini sürekli yeniler, tıklanamaz olur.
  const ids = state.indicators.map((ind) => ind.id).join(',');
  if (list.dataset.ids !== ids) {
    list.replaceChildren(...state.indicators.map((ind) => {
      const row = document.createElement('div');
      row.className = 'gosterge-satiri';
      row.dataset.id = ind.id;
      row.append(span('etiket', ''), span('degerler', ''));
      const gear = document.createElement('button');
      gear.type = 'button';
      gear.className = 'gosterge-ayar';
      gear.dataset.ayar = ind.name;
      gear.textContent = '⚙';
      gear.title = 'Ayarlar';
      gear.onclick = (e) => {
        e.stopPropagation();
        openIndicatorSettings(ind);
      };
      row.append(gear);
      const del = document.createElement('button');
      del.className = 'gosterge-kaldir';
      del.dataset.kaldir = ind.name;
      del.textContent = '×';
      del.title = 'Kaldır';
      del.onclick = (e) => {
        e.stopPropagation();
        removeIndicator(ind.id);
      };
      row.append(del);
      return row;
    }));
    list.dataset.ids = ids;
  }
  for (const ind of state.indicators) {
    const row = list.querySelector(`[data-id="${ind.id}"]`);
    if (!row) continue;
    row.querySelector('.etiket').textContent = indicatorLabel(ind.def, ind.params);
    // Her çıktının değeri kendi çizgi rengiyle yazılır (G-104).
    const values = [];
    if (ind.data && index >= 0 && index < ind.data.length) {
      const bar = ind.data[index];
      (ind.def?.outputs || []).forEach((col, i) => {
        const v = bar[col];
        const value = span('', Number.isFinite(v) ? formatPrice(v, state.decimals) : '–');
        value.style.color = outputStyle(ind.def, ind.style, col, i).color;
        if (values.length) values.push(document.createTextNode(' '));
        values.push(value);
      });
    }
    row.querySelector('.degerler').replaceChildren(...values);
  }
}

async function addIndicator(name, params = null) {
  const def = state.indicatorDefs.get(name);
  if (!def) return;
  const currentParams = params || defaultParams(def);

  const paramKey = JSON.stringify(currentParams);
  if (state.indicators.some((i) => i.name === name && JSON.stringify(i.params) === paramKey)) return;

  const { panelCount } = paneLayout(state.indicators);
  if (def.display === 'panel' && panelCount >= 3) {
    setStatus('En fazla 3 panel bölmesi eklenebilir.', true);
    return;
  }

  const ind = { id: Math.random().toString(36).slice(2), name, params: currentParams, def, data: null, series: [] };
  state.indicators.push(ind);
  saveIndicators();
  await updateIndicators();
}

function removeIndicator(id) {
  const ind = state.indicators.find((i) => i.id === id);
  if (!ind) return;
  ind.series.forEach((s) => { try { chart.removeSeries(s); } catch (e) {} });
  state.indicators = state.indicators.filter((i) => i.id !== id);
  saveIndicators();
  updateIndicators();
}

function saveIndicators() {
  const data = state.indicators.map((i) => ({ name: i.name, params: i.params, ...(i.style ? { style: i.style } : {}) }));
  localStorage.setItem('stratlab.gostergeler', JSON.stringify(data));
}

async function updateIndicators() {
  const { layout, totalPanes } = paneLayout(state.indicators);
  const grafik = $('grafik');
  if (grafik) grafik.dataset.bolmeSayisi = totalPanes.toString();

  for (const ind of state.indicators) {
    ind.series.forEach((s) => { try { chart.removeSeries(s); } catch (e) {} });
    ind.series = [];
    const paneIndex = layout.get(ind.id) || 0;

    try {
      if (!ind.data || ind.symbol !== state.symbol || ind.timeframe !== state.timeframe) {
        const result = await fetchIndicatorData(ind.name, state.symbol, state.timeframe, ind.params);
        ind.data = alignToBars(result.series, state.bars.map((bar) => bar.time));
        ind.symbol = state.symbol;
        ind.timeframe = state.timeframe;
      }

      ind.def.outputs.forEach((col, i) => {
        const isHist = col === 'hist' || col === 'histogram';
        const type = isHist ? HistogramSeries : LineSeries;
        const options = {
          ...outputStyle(ind.def, ind.style, col, i), // renk ve kalınlık: ayar penceresinden ya da varsayılan (G-104)
          priceFormat: { type: 'custom', formatter: (p) => formatPrice(p, state.decimals) },
        };
        const s = chart.addSeries(type, options, paneIndex);
        s.setData(ind.data.filter((d) => Number.isFinite(d[col])).map((d) => ({ time: d.time, value: d[col] })));
        ind.series.push(s);
      });

      if (ind.def.levels && ind.def.levels.length > 0) {
        ind.def.levels.forEach((level) => {
          ind.series[0].createPriceLine({
            price: level, color: '#787b86', lineWidth: 1, lineStyle: 2, axisLabelVisible: true,
          });
        });
      }
    } catch (error) {
      console.error(`Gösterge hatası (${ind.name}):`, error);
      setStatus(`${ind.def.title} verisi alınamadı.`, true);
    }
    renderIndicatorLegend(state.bars.length - 1);
  }
  renderIndicatorLegend(state.bars.length - 1); // gösterge kalmadıysa da liste boşalsın
}

function setupIndicatorMenu() {
  const menu = $('gosterge-menusu');
  const btn = $('gostergeler');
  if (!menu || !btn) return;
  
  btn.onclick = (e) => {
    e.stopPropagation();
    menu.style.display = menu.style.display === 'block' ? 'none' : 'block';
  };

  const defs = Array.from(state.indicatorDefs.values());
  menu.replaceChildren(...defs.map((def) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = def.title;
    b.dataset.gosterge = def.name;
    b.onclick = () => {
      addIndicator(def.name);
      menu.style.display = 'none';
    };
    return b;
  }));

  window.addEventListener('keydown', (e) => { if (e.key === 'Escape') menu.style.display = 'none'; });
  document.addEventListener('click', (e) => {
    if (!e.target.closest('#gosterge-menusu') && !e.target.closest('#gostergeler')) menu.style.display = 'none';
  });
}

// --- Gösterge ayarları penceresi (G-104) ---------------------------------------

let settingsTarget = null;

function settingsRow(labelText, ...controls) {
  const row = document.createElement('label');
  row.className = 'ayar-satiri';
  row.append(span('', labelText), ...controls);
  return row;
}

function fillIndicatorSettings(def, params, style) {
  const paramBox = $('gosterge-ayar-parametreler');
  const specs = Object.entries(def.params || {});
  const paramTitle = document.createElement('legend');
  paramTitle.textContent = 'Parametreler';
  paramBox.replaceChildren(paramTitle, ...specs.map(([key, spec]) => {
    const input = document.createElement('input');
    input.type = 'number';
    input.dataset.param = key;
    if (spec.min !== undefined) input.min = String(spec.min);
    if (spec.max !== undefined) input.max = String(spec.max);
    input.step = spec.step !== undefined ? String(spec.step) : 'any';
    input.value = String(params?.[key] ?? spec.default);
    return settingsRow(paramLabel(key, def.name), input);
  }));
  paramBox.hidden = specs.length === 0;

  const styleTitle = document.createElement('legend');
  styleTitle.textContent = 'Görünüm';
  $('gosterge-ayar-stil').replaceChildren(styleTitle, ...def.outputs.map((col, i) => {
    const current = outputStyle(def, style, col, i);
    const color = document.createElement('input');
    color.type = 'color';
    color.dataset.renk = col;
    color.value = current.color;
    color.setAttribute('aria-label', `${outputLabel(col)} rengi`);
    if (col === 'hist' || col === 'histogram') return settingsRow(outputLabel(col), color);
    const width = document.createElement('select');
    width.dataset.kalinlik = col;
    width.setAttribute('aria-label', `${outputLabel(col)} kalınlığı`);
    width.append(...LINE_WIDTHS.map((w) => new Option(`${String(w).replace('.', ',')} px`, String(w))));
    width.value = String(current.lineWidth);
    return settingsRow(outputLabel(col), color, width);
  }));
  $('gosterge-ayar-hata').textContent = '';
}

function openIndicatorSettings(ind) {
  settingsTarget = ind;
  $('gosterge-ayar-baslik').textContent = ind.def.title || ind.name;
  fillIndicatorSettings(ind.def, ind.params, ind.style);
  $('gosterge-ayarlari').showModal();
  $('gosterge-ayarlari').querySelector('input')?.focus();
}

async function applyIndicatorSettings() {
  const ind = settingsTarget;
  const form = $('gosterge-ayar-formu');
  if (!ind || !state.indicators.includes(ind)) {
    $('gosterge-ayarlari').close();
    return;
  }
  const values = Object.fromEntries([...form.querySelectorAll('[data-param]')].map((i) => [i.dataset.param, i.value]));
  const { params, errors } = validateParams(ind.def, values);
  if (errors.length) {
    $('gosterge-ayar-hata').textContent = errors.join(' ');
    return;
  }
  const key = JSON.stringify(params);
  if (state.indicators.some((other) => other !== ind && other.name === ind.name && JSON.stringify(other.params) === key)) {
    $('gosterge-ayar-hata').textContent = 'Bu ayarlarla aynı gösterge zaten var.';
    return;
  }
  const style = {};
  for (const input of form.querySelectorAll('[data-renk]')) style[input.dataset.renk] = { color: input.value };
  for (const select of form.querySelectorAll('[data-kalinlik]')) style[select.dataset.kalinlik].lineWidth = Number(select.value);
  if (JSON.stringify(ind.params) !== key) ind.data = null; // parametre değişti: veri yeniden alınır
  ind.params = params;
  ind.style = style;
  $('gosterge-ayarlari').close();
  saveIndicators();
  await updateIndicators();
}

function setupIndicatorSettings() {
  $('gosterge-ayar-formu').addEventListener('submit', (event) => {
    event.preventDefault();
    applyIndicatorSettings();
  });
  $('gosterge-ayar-iptal').addEventListener('click', () => $('gosterge-ayarlari').close());
  $('gosterge-ayar-varsayilan').addEventListener('click', () => {
    if (settingsTarget) fillIndicatorSettings(settingsTarget.def, defaultParams(settingsTarget.def), null);
  });
  $('gosterge-ayarlari').addEventListener('close', () => { settingsTarget = null; });
}

// --- Durum mesajı -------------------------------------------------------------

function setStatus(text, isError = false) {
  const box = $('durum');
  if (!box) return;
  box.textContent = text ?? '';
  box.classList.toggle('hata', Boolean(isError));
  if (text && !isError) setTimeout(() => { if (box.textContent === text) box.textContent = ''; }, 4000);
}

// --- Veri yükleme -------------------------------------------------------------

async function loadChart() {
  const request = ++state.request;
  const info = state.bySymbol.get(state.symbol);
  state.decimals = priceDecimals(info?.asset_class);
  candleSeries.applyOptions({ priceFormat: { type: 'custom', minMove: 10 ** -state.decimals, formatter: (price) => formatPrice(price, state.decimals) } });
  chart.applyOptions({ timeScale: { timeVisible: isIntraday(state.timeframe) } });
  setStatus('Yükleniyor…');
  renderLegend(undefined);
  try {
    const data = await fetchCandles(state.symbol, state.timeframe);
    if (request !== state.request) return;
    state.warning = data.warning;
    state.bars = data.candles || [];
    state.indexByTime = new Map(state.bars.map((bar, i) => [bar.time, i]));
    candleSeries.setData(state.bars);
    drawings.setBars(state.symbol, state.bars);
    volumeSeries.setData(state.bars.map((bar, i) => ({
      time: bar.time,
      value: bar.volume,
      color: bar.close >= (i > 0 ? state.bars[i - 1].close : bar.open) ? 'rgba(38,166,154,0.35)' : 'rgba(239,83,80,0.35)',
    })));
    const count = state.bars.length;
    if (count > VISIBLE_BARS) {
      chart.timeScale().setVisibleLogicalRange({ from: count - VISIBLE_BARS, to: count + 5 });
    } else if (count > 0) {
      chart.timeScale().fitContent();
    }
    setStatus(count ? '' : 'Bu sembol için veri yok.');
    renderLegend(state.bars.at(-1));
    await updateIndicators();
  } catch (error) {
    if (request !== state.request) return;
    state.warning = null;
    candleSeries.setData([]);
    volumeSeries.setData([]);
    state.bars = [];
    drawings.setBars(state.symbol, []);
    state.indexByTime = new Map();
    setStatus(error.message, true);
  }
}

// --- Finansallar (G-090, G-091, G-092) -----------------------------------------

// Özet kartları: etiket, API'deki `stats` alanı, biçim (financials.js; G-089).
const SUMMARY_CARDS = [
  ['Piyasa değeri', 'market_cap', 'tutar'],
  ['F/K', 'pe', 'kat'],
  ['PD/DD', 'pb', 'kat'],
  ['Temettü verimi', 'dividend_yield', 'yuzde'],
  ['Net kâr marjı', 'net_margin', 'yuzde'],
  ['Özsermaye kârlılığı', 'roe', 'yuzde'],
  ['Borç/özsermaye', 'debt_to_equity', 'kat'],
];

function renderFinancialSummary(data) {
  const stats = data.stats || {};
  $('finansal-ozet').replaceChildren(...SUMMARY_CARDS.map(([label, key, kind]) => {
    const value = kind === 'tutar' ? formatAmount(stats[key], data.currency) : formatRatio(stats[key], kind);
    const card = document.createElement('div');
    card.className = 'kart';
    card.append(span('etiket', label), span('deger', value));
    return card;
  }));
}

// Tablo düğmesi → API alanı (G-092).
const TABLE_FIELDS = { gelir: 'income', bilanco: 'balance', nakit: 'cashflow' };

function cell(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}

function renderFinancialTable(data) {
  for (const button of document.querySelectorAll('#finansal-secimi button[data-tablo]')) {
    button.setAttribute('aria-pressed', String(button.dataset.tablo === state.financialTable));
  }
  const rows = data[TABLE_FIELDS[state.financialTable]] || [];
  // Birim gelir tablosundan seçilir (varsa): üç tabloda aynı birim olsun; bilançonun büyük kalemleri
  // (ör. 1.250 milyar) trilyona yuvarlanıp ayrıntı kaybetmesin.
  const unit = tableUnit(data.income?.length ? data.income : rows, data.currency);
  $('finansal-birim').textContent = unit.label;

  const header = document.createElement('tr');
  header.append(cell('th', 'Kalem'), ...(data.columns || []).map((column) => cell('th', column)));
  const body = rows.map((row) => {
    const tr = document.createElement('tr');
    tr.dataset.kalem = row.key;
    tr.append(cell('td', row.title), ...(row.values || []).map((value) => cell('td',
      // Hisse başı kâr birimsiz, 2 ondalık; diğerleri tablonun biriminde.
      row.key === 'eps' ? formatPrice(value, 2) : formatInUnit(value, unit.divisor))));
    return tr;
  });
  const thead = document.createElement('thead');
  thead.append(header);
  const tbody = document.createElement('tbody');
  tbody.append(...body);
  $('finansal-tablo').replaceChildren(thead, tbody);
}

// Hasılat ve net kâr; serbest nakit akışı (G-102). Birim tablonunkiyle aynı.
function renderFinancialCharts(data) {
  const row = (rows, key) => (rows || []).find((item) => item.key === key)?.values ?? [];
  const categories = data.columns || [];
  const unit = tableUnit(data.income?.length ? data.income : data.cashflow || [], data.currency);
  const revenue = row(data.income, 'revenue');
  const netIncome = row(data.income, 'net_income');
  const freeCash = row(data.cashflow, 'free_cash_flow');
  $('hasilat-birim').textContent = unit.label;
  $('nakit-birim').textContent = unit.label;
  $('hasilat-grafigi').innerHTML = barChartSvg({
    categories, divisor: unit.divisor,
    series: [{ name: 'Hasılat', color: '#8f8f8f', values: revenue }, { name: 'Net kâr', color: '#26a69a', values: netIncome }],
  });
  $('hasilat-notu').textContent = missingNote(categories, revenue);
  $('nakit-grafigi').innerHTML = barChartSvg({
    categories, divisor: unit.divisor, valueLabels: true,
    signColors: { positive: '#26a69a', negative: '#ef5350' },
    series: [{ name: 'Serbest nakit akışı', values: freeCash }],
  });
  $('nakit-notu').textContent = missingNote(categories, freeCash);
}

function showFinancialContent(visible) {
  for (const id of ['finansal-kontroller', 'finansal-ozet', 'finansal-grafikler', 'finansal-tablo-konteyner']) {
    const el = $(id);
    if (el) el.hidden = !visible;
  }
}

function updatePeriodButtons() {
  for (const button of document.querySelectorAll('#finansal-kontroller button[data-donem]')) {
    button.setAttribute('aria-pressed', String(button.dataset.donem === state.financialPeriod));
  }
}


async function loadFinancials() {
  const box = $('finansal-mesaj');
  const baslik = $('finansal-baslik');
  if (!box || !baslik) return;
  const symbol = state.symbol;
  const info = state.bySymbol.get(symbol);
  baslik.textContent = info ? `${info.name} · ${info.symbol}` : symbol;
  if (state.tab !== 'finansallar') return;
  const period = state.financialPeriod;
  showFinancialContent(false);
  updatePeriodButtons();
  box.textContent = 'Yükleniyor…';
  box.style.display = 'block';
  try {
    const data = await fetchFinancials(symbol, period);
    // Bu arada başka sembol ya da dönem seçildiyse onun cevabı gelecek.
    if (symbol !== state.symbol || period !== state.financialPeriod) return;
    const parts = [info?.name || data.symbol, data.symbol, data.currency].filter(Boolean);
    baslik.textContent = parts.join(' · ');
    if (data.available === false) {
      box.textContent = data.message || 'Finansal veriler bu sembol için uygun değil.';
    } else {
      box.textContent = '';
      box.style.display = 'none';
      state.financialData = data;
      renderFinancialSummary(data);
      renderFinancialCharts(data);
      renderFinancialTable(data);
      showFinancialContent(true);
    }
  } catch (error) {
    if (symbol !== state.symbol || period !== state.financialPeriod) return;
    box.textContent = 'Finansal tablolar alınamadı: ' + error.message;
  }
}

// --- Adres çubuğu ------------------------------------------------------------

function readHash() {
  // Adres: #SEMBOL/<zaman dilimi> ya da #SEMBOL/finansallar (G-090).
  let address = '';
  try {
    address = decodeURIComponent(location.hash.slice(1));
  } catch { /* G-106: elle yazılan bozuk adres (ör. "#%zz") hata vermesin; ekrandaki sembol ve zaman dilimi kalır */ }
  const [symbol, view] = address.split('/');
  if (symbol && state.bySymbol.has(symbol)) state.symbol = symbol;
  if (view === 'finansallar') {
    state.tab = 'finansallar';
  } else {
    state.tab = 'grafik';
    const tf = timeframeByCode(view);
    if (tf?.ready) state.timeframe = tf.code;
  }
}

// G-106: geçmiş kaydı = adres (sembol + sekme ya da zaman dilimi) + history.state.sayfa (açık sayfa; adreste görünmez).
let applyingHistory = false; // geri/ileri uygulanırken adres yazılmaz: yazılırsa gezilen kaydın üstüne yazar ya da yeni kayıt açar
let pushedInThisTask = false; // aynı kullanıcı hareketinde en çok bir yeni kayıt

/** Adresi ve geçmiş kaydını günceller. mode 'push': yeni kayıt (geri tuşu buraya döner); 'replace': kayıt yerinde değişir. */
function writeHash(mode = 'replace') {
  if (applyingHistory) return;
  const view = state.tab === 'finansallar' ? 'finansallar' : state.timeframe;
  const url = `#${encodeURIComponent(state.symbol)}/${view}`;
  const entry = { sayfa: currentPage() };
  // Aynı sembole ya da sekmeye yeniden basmak yeni kayıt açmaz; yoksa geri tuşu aynı ekranda kalır.
  const changed = url !== location.hash || entry.sayfa !== (history.state?.sayfa ?? null);
  if (mode === 'push' && changed && !pushedInThisTask) {
    history.pushState(entry, '', url);
    // Tarayıcı sonucuna tıklamak hem sayfayı kapatır hem sembolü değiştirir: iki ayrı kayıt olursa geri tuşu
    // önce hiç görülmemiş bir ara ekrana (eski sembolün grafiği) gider. İkinci yazma ilk kaydı günceller.
    pushedInThisTask = true;
    queueMicrotask(() => { pushedInThisTask = false; });
  } else {
    history.replaceState(entry, '', url);
  }
}

/** Geri/ileri tuşu ya da elle değişen adres: geçmiş kaydındaki sayfa ve adresteki sembol, sekme, zaman dilimi uygulanır. */
function applyHistory() {
  const before = { page: currentPage(), symbol: state.symbol, tab: state.tab, timeframe: state.timeframe };
  applyingHistory = true;
  try {
    showPage(history.state?.sayfa ?? null); // elle yazılan adresin kaydında sayfa yoktur: grafik açılır
    readHash();
  } finally {
    applyingHistory = false;
  }
  const symbolChanged = state.symbol !== before.symbol;
  const timeframeChanged = state.timeframe !== before.timeframe;
  const tabChanged = state.tab !== before.tab;
  // Geri/ileride hem popstate hem hashchange gelir; ikincisinde değişen bir şey yoktur, ekran yeniden kurulmaz.
  if (symbolChanged || timeframeChanged || tabChanged || currentPage() !== before.page) {
    renderTabs();
    renderTimeframes();
    setList(chooseList(state.lists, state.list, state.symbol));
    renderSymbolList();
    if (symbolChanged || timeframeChanged) loadChart();
    if (state.tab === 'finansallar' && (symbolChanged || tabChanged)) loadFinancials();
  }
  writeHash(); // elle yazılan adres geçersizse (bilinmeyen sembol ya da zaman dilimi) ekrandakiyle düzeltilir
}

// --- Kontroller ---------------------------------------------------------------

function selectSymbol(symbol) {
  if (!state.bySymbol.has(symbol)) return;
  state.symbol = symbol;
  const searchInput = $('sembol-ara');
  if (searchInput) searchInput.value = '';
  setList(chooseList(state.lists, state.list, symbol));
  writeHash('push'); // G-106: geri tuşu önceki sembole döner
  renderSymbolList();
  loadChart();
  if (state.tab === 'finansallar') loadFinancials();
}

function renderTimeframes() {
  const group = $('zaman-dilimleri');
  if (!group) return;
  group.replaceChildren();
  for (const tf of TIMEFRAMES) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = tf.label;
    button.title = tf.title;
    button.disabled = !tf.ready;
    button.setAttribute('aria-pressed', String(tf.code === state.timeframe));
    button.addEventListener('click', () => {
      state.timeframe = tf.code;
      writeHash(); // G-106: zaman dilimi geçmişe eklenmez (kayıt yerinde değişir); yoksa geri tuşu her denemede bir adım ister
      renderTimeframes();
      loadChart();
    });
    group.append(button);
  }
}

function renderTabs() {
  const grafikSekme = $('sekme-grafik');
  const finansalSekme = $('sekme-finansallar');
  const grafikAlani = document.querySelector('.grafik-alani');
  const finansalAlani = $('finansallar');
  if (!grafikSekme || !finansalSekme || !grafikAlani || !finansalAlani) return;

  const isGrafik = state.tab === 'grafik';
  grafikSekme.classList.toggle('secili', isGrafik);
  grafikSekme.setAttribute('aria-current', isGrafik ? 'page' : 'false');
  finansalSekme.classList.toggle('secili', !isGrafik);
  finansalSekme.setAttribute('aria-current', isGrafik ? 'false' : 'page');

  grafikAlani.hidden = !isGrafik;
  finansalAlani.hidden = isGrafik;
  const altPanel = $('alt-panel');
  if (altPanel) altPanel.hidden = !isGrafik;
  // Grafik gizliyken boyutu 0 olur; görünür olunca yeniden boyutlandır.
  if (isGrafik) chart.resize(grafikAlani.clientWidth, grafikAlani.clientHeight);
}

// --- Listeler (G-075 hazır listeler, G-105 kendi listelerim) ---------------------------

const LIST_KEY = 'stratlab.secili_liste';

function setList(key) {
  const changed = key !== state.list;
  state.list = key;
  try { localStorage.setItem(LIST_KEY, key); } catch { /* tarayıcı saklamaya izin vermiyorsa seçim sadece bu oturumda */ }
  if (changed) renderListChips();
}

function currentList() {
  return state.lists.find((l) => l.key === state.list);
}

/** Kullanıcı listelerini sunucudan yeniden okur; seçili liste silindiyse grafikteki sembole uygun listeye geçer. */
async function reloadUserLists() {
  const apiLists = await fetchWatchlists().catch((error) => {
    setStatus(`Listeler okunamadı: ${error.message}`, true);
    return null;
  });
  if (apiLists) state.lists = [...buildLists(state.symbols), ...userLists(apiLists, state.symbols)];
  setList(chooseList(state.lists, state.list, state.symbol));
  renderListChips();
  renderSymbolList();
}

/** Kullanıcı listesini kaydeder; hata olursa mesaj verir. Her durumda liste sunucudaki hâliyle yeniden çizilir. */
async function storeUserList(name, symbols) {
  try {
    await saveWatchlist(name, symbols);
    return true;
  } catch (error) {
    setStatus(`Liste kaydedilemedi: ${error.message}`, true);
    return false;
  } finally {
    await reloadUserLists();
  }
}

async function createUserList() {
  const input = $('yeni-liste-adi');
  const error = listNameError(input.value, state.lists);
  if (error) {
    setStatus(error, true);
    return;
  }
  const name = input.value.trim();
  try {
    await saveWatchlist(name, []);
  } catch (failure) {
    setStatus(`Liste oluşturulamadı: ${failure.message}`, true);
    return;
  }
  $('yeni-liste-kutusu').hidden = true;
  input.value = '';
  setStatus('');
  state.list = `kullanici:${name}`;
  await reloadUserLists();
}

function setupUserLists() {
  const input = $('yeni-liste-adi');
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') createUserList();
    if (event.key === 'Escape') {
      $('yeni-liste-kutusu').hidden = true;
      input.value = '';
    }
  });
  $('listeye-ekle').addEventListener('click', () => {
    const list = currentList();
    if (!list?.user) return;
    const symbols = list.symbols.map((s) => s.symbol);
    if (symbols.includes(state.symbol)) {
      setStatus(`${displayCode(state.symbol)} zaten listede.`);
      return;
    }
    storeUserList(list.name, [...symbols, state.symbol]);
  });
  $('listeyi-sil').addEventListener('click', async () => {
    const list = currentList();
    if (!list?.user || !confirmFirst($('listeyi-sil'), 'Emin misin?')) return;
    try {
      await deleteWatchlist(list.name);
    } catch (error) {
      setStatus(`Liste silinemedi: ${error.message}`, true);
    }
    await reloadUserLists();
  });
}

function renderListChips() {
  const group = $('liste-secimi');
  if (!group) return;
  group.replaceChildren();
  for (const list of state.lists) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = list.label;
    button.setAttribute('aria-pressed', String(list.key === state.list));
    button.addEventListener('click', () => {
      setList(list.key);
      renderListChips();
      renderSymbolList();
    });
    group.append(button);
  }
  const add = document.createElement('button');
  add.type = 'button';
  add.id = 'yeni-liste';
  add.className = 'yeni-liste';
  add.textContent = '+ Liste';
  add.title = 'Yeni liste oluştur';
  add.addEventListener('click', () => {
    $('yeni-liste-kutusu').hidden = false;
    $('yeni-liste-adi').focus();
  });
  group.append(add);
  const editable = Boolean(currentList()?.user);
  $('liste-araclari').hidden = !editable;
  if (!editable && $('listeyi-sil').dataset.onay) confirmFirst($('listeyi-sil')); // bekleyen silme onayı iptal
}

function renderSymbolList() {
  const ul = $('sembol-listesi');
  if (!ul) return;
  ul.replaceChildren();
  const list = currentList();
  if (list?.user && list.symbols.length === 0) {
    const empty = document.createElement('li');
    empty.className = 'liste-bos';
    empty.textContent = 'Liste boş. Grafikteki sembolü eklemek için "+ Grafikteki sembol"e bas.';
    ul.append(empty);
  }
  for (const item of list?.symbols ?? []) {
    const li = document.createElement('li');
    li.dataset.sembol = item.symbol;
    const button = document.createElement('button');
    button.type = 'button';
    button.title = `${item.symbol} · ${item.name}`;
    button.setAttribute('aria-current', String(item.symbol === state.symbol));
    button.append(span('kod', displayCode(item.symbol)), span('ad', item.name));
    button.addEventListener('click', () => selectSymbol(item.symbol));
    li.append(button);
    if (list.user) {
      const remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'liste-cikar';
      remove.dataset.cikar = item.symbol;
      remove.textContent = '×';
      remove.title = 'Listeden çıkar';
      remove.addEventListener('click', () => {
        storeUserList(list.name, list.symbols.map((s) => s.symbol).filter((s) => s !== item.symbol));
      });
      li.append(remove);
    }
    ul.append(li);
  }
}

function setupSearch() {
  const options = $('sembol-secenekleri');
  if (!options) return;
  options.replaceChildren(...state.symbols.map((s) => {
    const option = document.createElement('option');
    option.value = s.symbol; option.label = s.name;
    return option;
  }));
  const input = $('sembol-ara');
  if (!input) return;
  const submit = () => {
    const symbol = resolveSymbol(state.symbols, input.value);
    if (symbol) selectSymbol(symbol);
    else if (input.value.trim()) setStatus(`Sembol bulunamadı: ${input.value.trim()}`, true);
  };
  input.addEventListener('keydown', (event) => { if (event.key === 'Enter') submit(); });
  input.addEventListener('change', submit);
}

function setupLogScale() {
  const button = $('log-olcek');
  if (!button) return;
  button.addEventListener('click', () => {
    state.logScale = !state.logScale;
    button.setAttribute('aria-pressed', String(state.logScale));
    chart.priceScale('right').applyOptions({ mode: state.logScale ? PriceScaleMode.Logarithmic : PriceScaleMode.Normal });
  });
}

function setupTabs() {
  const handle = (event, tab) => {
    event.preventDefault();
    state.tab = tab;
    writeHash('push'); // G-106: geri tuşu önceki sekmeye döner
    renderTabs();
    if (tab === 'finansallar') loadFinancials();
  };
  const grafik = $('sekme-grafik');
  const finansallar = $('sekme-finansallar');
  if (grafik) grafik.onclick = (event) => handle(event, 'grafik');
  if (finansallar) finansallar.onclick = (event) => handle(event, 'finansallar');
}

function setupFinancialControls() {
  for (const button of document.querySelectorAll('#finansal-kontroller button[data-donem]')) {
    button.addEventListener('click', () => {
      if (button.dataset.donem === state.financialPeriod) return;
      state.financialPeriod = button.dataset.donem;
      loadFinancials();
    });
  }
  for (const button of document.querySelectorAll('#finansal-secimi button[data-tablo]')) {
    button.addEventListener('click', () => {
      state.financialTable = button.dataset.tablo;
      if (state.financialData) renderFinancialTable(state.financialData);
    });
  }
}

// --- Başlangıç ----------------------------------------------------------------

async function start() {
  renderTimeframes();
  setupLogScale();
  setupTabs();
  setupFinancialControls();
  setupStrategyPanel({ getSymbol: () => state.symbol, onOpenSymbol: selectSymbol }); // G-108: toplu test satırı grafiği açar
  setupResearchPage();
  setupScannerPage({ onOpenSymbol: selectSymbol });
  onPageChange((now) => {
    if (applyingHistory) return; // G-106: geri/ileride sekmeyi geçmiş kaydı belirler; yeni kayıt da açılmaz
    if (now === null && state.tab !== 'grafik') { // grafiğe dönüşte grafik sekmesi (strateji paneli görünür)
      state.tab = 'grafik';
      renderTabs();
    }
    writeHash('push'); // G-106: sayfa açmak ve kapatmak geçmişe yazılır (geri tuşu önceki sayfaya döner)
  });
  setStatus('Yükleniyor…'); 

  try {
    const symbols = await fetchSymbols().catch(() => []);
    state.symbols = symbols || [];
    state.bySymbol = new Map(state.symbols.map((s) => [s.symbol, s]));
    const apiLists = await fetchWatchlists().catch(() => []);
    state.lists = [...buildLists(state.symbols), ...userLists(apiLists, state.symbols)];
    try {
      const saved = localStorage.getItem(LIST_KEY);
      if (saved && state.lists.some((l) => l.key === saved)) state.list = saved;
    } catch { /* saklama kapalı: varsayılan liste */ }

    const indicatorList = await fetchIndicators().catch(() => []);
    const indicatorArr = Array.isArray(indicatorList) ? indicatorList : [];
    state.indicatorDefs = new Map(indicatorArr.map((d) => [d.name, d]));
    
    setupSearch();
    setupIndicatorMenu();
    setupIndicatorSettings();
    setupUserLists();
    renderListChips();
    renderSymbolList();
    
    const saved = localStorage.getItem('stratlab.gostergeler');
    if (saved) {
      try {
        const savedList = JSON.parse(saved);
        if (Array.isArray(savedList)) {
          let panelCount = 0;
          for (const item of savedList) {
            const def = state.indicatorDefs.get(item.name);
            if (def) {
              if (def.display === 'panel') {
                if (panelCount >= 3) continue;
                panelCount++;
              }
              // Kayıtlı parametre geçersizse (ör. eski sürümden) varsayılana dönülür.
              const params = validateParams(def, item.params || {}).params || defaultParams(def);
              state.indicators.push({
                id: Math.random().toString(36).slice(2), name: item.name,
                params, style: item.style && typeof item.style === 'object' ? item.style : undefined,
                def, data: null, series: [],
              });
            }
          }
        }
      } catch (e) {}
    }
  } catch (error) {
    console.error('Start error', error);
    setStatus('Başlatma hatası: ' + error.message, true);
  }

  readHash();
  renderTabs();
  setList(chooseList(state.lists, state.list, state.symbol));
  renderSymbolList();

  writeHash();
  // G-106: semboller ve ilk adres hazır olduktan sonra dinlenir. popstate: geri/ileri; hashchange: elle değişen adres.
  window.addEventListener('popstate', applyHistory);
  window.addEventListener('hashchange', applyHistory);
  await loadChart();
  if (state.tab === 'finansallar') loadFinancials();
}

start();
