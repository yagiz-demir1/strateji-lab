// Ana ekran (G-075, G-088): sembol seçimi, zaman dilimi, mum grafiğı, finansal tablolar.

import {
  createChart, CandlestickSeries, HistogramSeries, LineSeries, ColorType, CrosshairMode, PriceScaleMode,
} from '../vendor/lightweight-charts.standalone.production.mjs';
import { formatPrice, legendParts, priceDecimals } from './format.js';
import { TIMEFRAMES, DEFAULT_TIMEFRAME, timeframeByCode, isIntraday } from './timeframes.js';
import { buildLists, DEFAULT_LIST, displayCode, resolveSymbol } from './lists.js';
import { fetchCandles, fetchSymbols, fetchIndicators, fetchIndicatorData, fetchFinancials } from './api.js';
import { alignToBars, indicatorLabel, paneLayout } from './indicators.js';
import { renderFinancials } from './financials.js';

const UP = '#26a69a';
const DOWN = '#ef5350';
const COLORS = ['#2962ff', '#ff6d00', '#9c27b0', '#00897b', '#e91e63', '#795548'];
const DEFAULT_SYMBOL = 'THYAO.IS';
const VISIBLE_BARS = 200;

const state = {
  symbols: [],
  bySymbol: new Map(),
  lists: [],
  list: DEFAULT_LIST,
  symbol: DEFAULT_SYMBOL,
  timeframe: DEFAULT_TIMEFRAME,
  page: 'grafik', // 'grafik' veya 'finansallar'
  bars: [],
  indexByTime: new Map(),
  decimals: 2,
  logScale: false,
  warning: null,
  request: 0,
  indicatorDefs: new Map(),
  indicators: [],
  financialData: null,
  finPeriod: 'annual',
  finTable: 'gelir',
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
  upColor: UP, downColor: DOWN, borderVisible: false, wickUpColor: UP, wickDownColor: DOWN,
  priceFormat: { type: 'custom', minMove: 0.01, formatter: (price) => formatPrice(price, state.decimals) },
});

const volumeSeries = chart.addSeries(HistogramSeries, {
  priceScaleId: 'hacim', priceFormat: { type: 'volume' }, lastValueVisible: false, priceLineVisible: false,
});
chart.priceScale('hacim').applyOptions({ scaleMargins: { top: 0.82, bottom: 0 } });

chart.subscribeCrosshairMove((param) => {
  const index = param.time !== undefined ? state.indexByTime.get(param.time) : undefined;
  const bar = index !== undefined ? state.bars[index] : state.bars.at(-1);
  renderLegend(bar);
  renderIndicatorLegend(index !== undefined ? index : state.bars.length - 1);
});

// --- Yardımcılar ------------------------------------------------------------

function span(className, text) {
  const node = document.createElement('span');
  if (className) node.className = className;
  node.textContent = text;
  return node;
}

function setStatus(text, isError = false) {
  const box = $('durum');
  if (!box) return;
  box.textContent = text ?? '';
  box.classList.toggle('hata', Boolean(isError));
  if (text && !isError && text !== ' ') setTimeout(() => { if (box.textContent === text) box.textContent = ''; }, 4000);
}

function saveState() {
  localStorage.setItem('stratlab_indicators', JSON.stringify(state.indicators.map(i => ({ name: i.name, params: i.params }))));
  localStorage.setItem('stratlab_list', state.list);
}

function loadState() {
  const savedList = localStorage.getItem('stratlab_list');
  if (savedList) state.list = savedList;
  const savedInds = localStorage.getItem('stratlab_indicators');
  if (savedInds) {
    try {
      const inds = JSON.parse(savedInds);
      state.indicators = inds.map(i => {
        const def = state.indicatorDefs.get(i.name);
        if (!def) return null;
        return { id: Math.random().toString(36).slice(2), name: i.name, def, params: i.params, series: [] };
      }).filter(Boolean);
    } catch (e) {}
  }
}

// --- Sayfa Yönetimi ----------------------------------------------------------

function switchPage(page) {
  state.page = page;
  document.querySelectorAll('.sekme').forEach(s => s.classList.remove('secili'));
  if (page === 'grafik') {
    $('sekme-grafik').classList.add('secili');
    $('section-grafik').style.display = 'block';
    $('finansallar').style.display = 'none';
    $('zaman-dilimleri').style.display = 'flex';
    $('gostergeler').parentElement.style.display = 'block';
    $('log-olcek').style.display = 'block';
    loadChart();
  } else {
    $('sekme-finansallar').classList.add('secili');
    $('section-grafik').style.display = 'none';
    $('finansallar').style.display = 'block';
    $('zaman-dilimleri').style.display = 'none';
    $('gostergeler').parentElement.style.display = 'none';
    $('log-olcek').style.display = 'none';
    loadFinancials();
  }
  writeHash();
}

// --- Veri Yükleme ------------------------------------------------------------

async function loadChart() {
  if (state.page !== 'grafik') return;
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
    state.warning = null; candleSeries.setData([]); volumeSeries.setData([]); state.bars = []; state.indexByTime = new Map();
    let msg = error.message; if (msg.includes('Bilinmeyen sembol')) msg = 'Sembol bulunamadı';
    setStatus(msg, true);
  }
}

async function loadFinancials() {
  if (state.page !== 'finansallar') return;
  state.financialData = null;
  $('finansallar').replaceChildren(); // Eski veriyi temizle
  renderLegend();
  setStatus('Yükleniyor…');
  try {
    state.financialData = await fetchFinancials(state.symbol, state.finPeriod);
    renderFinancials($('finansallar'), state.financialData, { period: state.finPeriod, tableKey: state.finTable });
    renderLegend();
    setStatus(' '); // READY_SCRIPT beklerken status dolu olmalı
  } catch (error) {
    let msg = error.message; if (msg.includes('Bilinmeyen sembol')) msg = 'Sembol bulunamadı';
    setStatus(msg, true);
  }
}

// --- Mum bilgisi & Göstergeler -----------------------------------------------

function renderLegend(bar) {
  const box = $('mum-bilgisi'); if (!box) return;
  const info = state.bySymbol.get(state.symbol);
  if (state.page !== 'grafik') {
    const suffix = state.financialData ? ' · Finansallar (Hacim –)' : ' · Finansallar';
    box.textContent = `${state.symbol} · ${info?.name || ''}${suffix}`;
    return;
  }
  box.replaceChildren();
  const timeframe = timeframeByCode(state.timeframe);
  const title = [state.symbol, info?.name, timeframe?.label, info?.exchange].filter(Boolean).join(' · ');
  const first = document.createElement('div'); first.append(span('baslik', title));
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

function renderIndicatorLegend(index) {
  const list = $('gosterge-listesi');
  if (!list || state.page !== 'grafik') return;
  const ids = state.indicators.map((ind) => ind.id).join(',');
  if (list.dataset.ids !== ids) {
    list.replaceChildren(...state.indicators.map((ind) => {
      const row = document.createElement('div'); row.className = 'gosterge-satiri'; row.dataset.id = ind.id;
      row.append(span('etiket', ''), span('degerler', ''));
      const del = document.createElement('button'); del.className = 'gosterge-kaldir'; del.textContent = '×';
      del.dataset.kaldir = ind.name; del.onclick = (e) => { e.stopPropagation(); removeIndicator(ind.id); };
      row.append(del); return row;
    }));
    list.dataset.ids = ids;
  }
  for (const ind of state.indicators) {
    const row = list.querySelector(`[data-id="${ind.id}"]`);
    if (!row) continue;
    row.querySelector('.etiket').textContent = indicatorLabel(ind.def, ind.params);
    let text = '';
    if (ind.data && index >= 0 && index < ind.data.length) {
      const bar = ind.data[index];
      text = (ind.def?.outputs || []).map((col) => {
        const v = bar[col]; return Number.isFinite(v) ? formatPrice(v, state.decimals) : '–';
      }).join(' ');
    }
    row.querySelector('.degerler').textContent = text;
  }
}

async function updateIndicators() {
  const { layout, totalPanes } = paneLayout(state.indicators);
  $('grafik').dataset.bolmeSayisi = totalPanes.toString();
  for (const ind of state.indicators) {
    ind.series.forEach((s) => { try { chart.removeSeries(s); } catch (e) {} }); ind.series = [];
    const paneIndex = layout.get(ind.id) || 0;
    try {
      if (!ind.data || ind.symbol !== state.symbol || ind.timeframe !== state.timeframe) {
        const result = await fetchIndicatorData(ind.name, state.symbol, state.timeframe, ind.params);
        ind.data = alignToBars(result.series, state.bars.map((bar) => bar.time));
        ind.symbol = state.symbol; ind.timeframe = state.timeframe;
      }
      ind.def.outputs.forEach((col, i) => {
        const isHist = col === 'hist' || col === 'histogram';
        const s = chart.addSeries(isHist ? HistogramSeries : LineSeries, {
          color: isHist ? '#787b86' : COLORS[i % COLORS.length], lineWidth: 1.5,
          priceFormat: { type: 'custom', formatter: (p) => formatPrice(p, state.decimals) },
        }, paneIndex);
        s.setData(ind.data.filter((d) => Number.isFinite(d[col])).map((d) => ({ time: d.time, value: d[col] })));
        ind.series.push(s);
      });
    } catch (e) {}
  }
  renderIndicatorLegend(state.bars.length - 1);
  saveState();
}

function removeIndicator(id) {
  const ind = state.indicators.find((i) => i.id === id);
  if (ind) ind.series.forEach(s => { try { chart.removeSeries(s); } catch(e) {} });
  state.indicators = state.indicators.filter(i => i.id !== id);
  updateIndicators();
}

function addIndicator(name) {
  const def = state.indicatorDefs.get(name);
  if (!def) return;
  const { totalPanes } = paneLayout([...state.indicators, { id: 'temp', name, def, params: {}, series: [] }]);
  if (totalPanes > 4) {
    setStatus('En fazla 3 panel göstergesi ekleyebilirsiniz.', true); return;
  }
  const id = Math.random().toString(36).slice(2);
  const params = {}; Object.entries(def.params || {}).forEach(([k, v]) => { params[k] = v.default; });
  state.indicators.push({ id, name, def, params, series: [] });
  document.querySelectorAll('.menu').forEach(m => m.classList.remove('acik'));
  updateIndicators();
}

function renderIndicatorMenu() {
  const menu = $('gosterge-menusu');
  menu.replaceChildren(...Array.from(state.indicatorDefs.values()).map(def => {
    const btn = document.createElement('button'); btn.textContent = def.title || def.name; btn.dataset.gosterge = def.name;
    btn.onclick = () => { try { addIndicator(def.name); } finally { menu.classList.remove('acik'); } };
    return btn;
  }));
}

// --- Adres & Kontroller ------------------------------------------------------

function readHash() {
  const parts = decodeURIComponent(location.hash.slice(1)).split('/');
  const symbol = parts[0]; const mode = parts[1];
  if (symbol && state.bySymbol.has(symbol)) state.symbol = symbol;
  if (mode === 'finansallar') { state.page = 'finansallar'; } else {
    state.page = 'grafik'; const tf = timeframeByCode(mode); if (tf?.ready) state.timeframe = tf.code;
  }
}

function writeHash() {
  const mode = state.page === 'finansallar' ? 'finansallar' : state.timeframe;
  history.replaceState(null, '', `#${encodeURIComponent(state.symbol)}/${mode}`);
}

function selectSymbol(symbol) {
  if (!state.bySymbol.has(symbol)) return;
  state.symbol = symbol;
  if (state.page === 'grafik') loadChart(); else loadFinancials();
  const owner = state.lists.find(l => l.symbols.some(s => s.symbol === symbol));
  if (owner) { state.list = owner.key; renderListChips(); } else { saveState(); }
  renderSymbolList(); writeHash();
}

function renderTimeframes() {
  const group = $('zaman-dilimleri');
  group.replaceChildren(...TIMEFRAMES.map(tf => {
    const btn = document.createElement('button'); btn.textContent = tf.label; btn.disabled = !tf.ready;
    btn.setAttribute('aria-pressed', String(tf.code === state.timeframe));
    btn.onclick = () => { state.timeframe = tf.code; writeHash(); renderTimeframes(); loadChart(); };
    return btn;
  }));
}

function renderListChips() {
  const group = $('liste-secimi');
  group.replaceChildren(...state.lists.map(list => {
    const btn = document.createElement('button'); btn.textContent = list.label;
    btn.setAttribute('aria-pressed', String(list.key === state.list));
    btn.onclick = () => { state.list = list.key; saveState(); renderListChips(); renderSymbolList(); };
    return btn;
  }));
}

function renderSymbolList() {
  const ul = $('sembol-listesi');
  ul.replaceChildren(...(state.lists.find(l => l.key === state.list)?.symbols || []).map(item => {
    const li = document.createElement('li');
    const btn = document.createElement('button'); btn.setAttribute('aria-current', String(item.symbol === state.symbol));
    btn.title = `${item.symbol} · ${item.name}`;
    btn.innerHTML = `<span class="kod">${displayCode(item.symbol)}</span><span class="ad">${item.name}</span>`;
    btn.onclick = () => selectSymbol(item.symbol); li.appendChild(btn); return li;
  }));
}

// --- Başlangıç ---------------------------------------------------------------

async function start() {
  window.addEventListener('hashchange', () => {
    const oldPage = state.page; const oldSymbol = state.symbol;
    readHash();
    if (state.page !== oldPage || state.symbol !== oldSymbol) {
      switchPage(state.page); renderListChips(); renderSymbolList();
    }
  });

  $('sekme-grafik').onclick = (e) => { e.preventDefault(); switchPage('grafik'); };
  $('sekme-finansallar').onclick = (e) => { e.preventDefault(); switchPage('finansallar'); };

  $('finansallar').onclick = (e) => {
    const btn = e.target.closest('button'); if (!btn) return;
    if (btn.dataset.donem) { state.finPeriod = btn.dataset.donem; loadFinancials(); }
    else if (btn.dataset.tablo) { state.finTable = btn.dataset.tablo; renderFinancials($('finansallar'), state.financialData, { period: state.finPeriod, tableKey: state.finTable }); }
  };

  const input = $('sembol-ara');
  const submit = () => {
    const query = input.value.trim(); if (!query) return;
    const s = resolveSymbol(state.symbols, query); if (s) selectSymbol(s); else setStatus(`"${query}" bulunamadı.`);
    input.value = '';
  };
  input.onkeydown = (e) => { if (e.key === 'Enter') submit(); };

  $('gostergeler').onclick = (e) => {
    e.stopPropagation();
    const menu = $('gosterge-menusu'); const isVisible = menu.classList.contains('acik');
    document.querySelectorAll('.menu').forEach(m => m.classList.remove('acik'));
    if (!isVisible) { renderIndicatorMenu(); menu.classList.add('acik'); }
  };
  document.addEventListener('click', () => { document.querySelectorAll('.menu').forEach(m => m.classList.remove('acik')); });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      document.querySelectorAll('.menu').forEach(m => m.classList.remove('acik'));
    }
  });

  $('log-olcek').onclick = () => {
    state.logScale = !state.logScale;
    $('log-olcek').setAttribute('aria-pressed', String(state.logScale));
    chart.priceScale('right').applyOptions({ mode: state.logScale ? PriceScaleMode.Logarithmic : PriceScaleMode.Normal });
  };

  const symbols = await fetchSymbols().catch(() => []);
  state.symbols = symbols; state.bySymbol = new Map(symbols.map(s => [s.symbol, s]));
  state.lists = buildLists(symbols);

  const indList = await fetchIndicators().catch(() => []);
  state.indicatorDefs = new Map(indList.map(d => [d.name, d]));

  loadState();
  readHash(); renderTimeframes(); renderListChips(); renderSymbolList();
  switchPage(state.page);
}

start();
