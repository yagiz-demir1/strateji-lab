import {
  createChart, CandlestickSeries, HistogramSeries, LineSeries, ColorType, CrosshairMode, PriceScaleMode,
} from '../vendor/lightweight-charts.standalone.production.mjs';
import { formatPrice, legendParts, priceDecimals } from './format.js';
import { timeframeByCode, isIntraday, TIMEFRAMES, DEFAULT_TIMEFRAME } from './timeframes.js';
import { mergeLists, DEFAULT_LIST, displayCode, resolveSymbol } from './lists.js';
import { fetchCandles, fetchSymbols, fetchIndicators, fetchIndicatorData, fetchWatchlists, saveWatchlist, deleteWatchlist, fetchFinancials } from './api.js';
import { alignToBars, indicatorLabel, paneLayout } from './indicators.js';

const UP = '#26a69a';
const DOWN = '#ef5350';
const COLORS = ['#2962ff', '#ff6d00', '#9c27b0', '#00897b', '#e91e63', '#795548'];
const DEFAULT_SYMBOL = 'THYAO.IS';
const VISIBLE_BARS = 200;

const state = {
  symbols: [],
  bySymbol: new Map(),
  lists: [],
  list: localStorage.getItem('stratlab.secili_liste') || DEFAULT_LIST,
  symbol: DEFAULT_SYMBOL,
  timeframe: DEFAULT_TIMEFRAME,
  tab: 'grafik',
  financialPeriod: 'annual',
  financialTable: 'income',
  financialData: null,
  bars: [],
  indexByTime: new Map(),
  decimals: 2,
  logScale: false,
  warning: null,
  request: 0,
  indicatorDefs: new Map(),
  indicators: JSON.parse(localStorage.getItem('stratlab.gostergeler') || '[]'),
};

const $ = (id) => document.getElementById(id);

const chart = createChart($('grafik'), {
  autoSize: true,
  layout: { background: { type: ColorType.Solid, color: '#0b0b0b' }, textColor: '#b3b3b3', fontFamily: 'Inter, system-ui, sans-serif', attributionLogo: true },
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

function renderIndicatorLegend(index) {
  const list = $('gosterge-listesi');
  if (!list) return;
  const ids = state.indicators.map((ind) => ind.id).join(',');
  if (list.dataset.ids !== ids) {
    list.replaceChildren(...state.indicators.map((ind) => {
      const row = document.createElement('div');
      row.className = 'gosterge-satiri';
      row.dataset.id = ind.id;
      row.append(span('etiket', ''), span('degerler', ''));
      const del = document.createElement('button');
      del.className = 'gosterge-kaldir';
      del.textContent = '×';
      del.title = 'Kaldır';
      del.dataset.kaldir = ind.name;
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
    let text = '';
    if (ind.data && index >= 0 && index < ind.data.length) {
      const bar = ind.data[index];
      text = (ind.def?.outputs || []).map((col) => {
        const v = bar[col];
        return Number.isFinite(v) ? formatPrice(v, state.decimals) : '–';
      }).join(' ');
    }
    row.querySelector('.degerler').textContent = text;
  }
}

async function addIndicator(name, params = null) {
  const def = state.indicatorDefs.get(name);
  if (!def) return;
  const currentParams = params || Object.fromEntries(Object.entries(def.params || {}).map(([k, v]) => [k, v.default]));
  const ind = {
    id: Math.random().toString(36).slice(2), name, params: currentParams, def, data: null, series: [],
  };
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
  const data = state.indicators.map((i) => ({ name: i.name, params: i.params }));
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
      if (ind.def.levels) {
        ind.def.levels.forEach((lvl) => ind.series[0].createPriceLine({
          price: lvl, color: '#787b86', lineWidth: 1, lineStyle: 2,
        }));
      }
    } catch (e) {
      console.error(e); setStatus(`${ind.def.title} verisi alınamadı.`, true);
    }
  }
  renderIndicatorLegend(state.bars.length - 1);
}

function setStatus(text, isError = false) {
  const box = $('durum');
  if (!box) return;
  box.textContent = text ?? '';
  box.classList.toggle('hata', Boolean(isError));
  if (text && !isError) setTimeout(() => { if (box.textContent === text) box.textContent = ''; }, 4000);
}

function updateHash() {
  const suffix = state.tab === 'finansallar' ? 'finansallar' : state.timeframe;
  const hash = `#${encodeURIComponent(state.symbol)}/${suffix}`;
  if (location.hash !== hash) history.replaceState(null, '', hash);
}

async function loadChart() {
  const req = ++state.request;
  const info = state.bySymbol.get(state.symbol);
  state.decimals = priceDecimals(info?.asset_class);
  candleSeries.applyOptions({ priceFormat: { type: 'custom', minMove: 10 ** -state.decimals, formatter: (p) => formatPrice(p, state.decimals) } });
  chart.applyOptions({ timeScale: { timeVisible: isIntraday(state.timeframe) } });
  setStatus('Yükleniyor…');
  try {
    const data = await fetchCandles(state.symbol, state.timeframe);
    if (req !== state.request) return;
    state.warning = data.warning;
    state.bars = data.candles || [];
    state.indexByTime = new Map(state.bars.map((b, i) => [b.time, i]));
    candleSeries.setData(state.bars);
    volumeSeries.setData(state.bars.map((b, i) => ({
      time: b.time,
      value: b.volume,
      color: b.close >= (i > 0 ? state.bars[i - 1].close : b.open) ? 'rgba(38,166,154,0.35)' : 'rgba(239,83,80,0.35)',
    })));
    if (state.bars.length > VISIBLE_BARS) chart.timeScale().setVisibleLogicalRange({ from: state.bars.length - VISIBLE_BARS, to: state.bars.length + 5 });
    else if (state.bars.length) chart.timeScale().fitContent();
    setStatus(state.bars.length ? '' : 'Bu sembol için veri yok.');
    renderLegend(state.bars.at(-1));
    await updateIndicators();
  } catch (e) { if (req !== state.request) return; setStatus(e.message, true); }
}

async function updateWatchlists() {
  try {
    const lists = await fetchWatchlists();
    state.lists = mergeLists(lists, state.symbols);
    if (!state.lists.some((l) => l.key === state.list)) state.list = DEFAULT_LIST;
    renderListChips(); renderSymbolList();
  } catch (e) { setStatus(e.message, true); }
}

function renderListChips() {
  const group = $('liste-secimi');
  if (!group) return;
  group.replaceChildren();
  for (const list of state.lists) {
    const btn = document.createElement('button');
    btn.type = 'button'; btn.textContent = list.label; btn.setAttribute('aria-pressed', String(list.key === state.list));
    btn.onclick = () => {
      state.list = list.key; localStorage.setItem('stratlab.secili_liste', list.key);
      renderListChips(); renderSymbolList();
    };
    group.append(btn);
  }
  const add = document.createElement('button');
  add.id = 'yeni-liste'; add.type = 'button'; add.textContent = '+ Liste';
  add.onclick = () => { $('yeni-liste-alani').hidden = false; $('yeni-liste-adi').focus(); };
  group.append(add);
}

function renderSymbolList() {
  const ul = $('sembol-listesi'); if (!ul) return;
  ul.replaceChildren();
  const list = state.lists.find((l) => l.key === state.list);
  if ($('liste-yonetimi')) $('liste-yonetimi').hidden = !list || list.builtin;
  if ($('listeyi-sil')) $('listeyi-sil').textContent = 'Sil';
  for (const sym of list?.symbols || []) {
    const li = document.createElement('li');
    const btn = document.createElement('button'); btn.type = 'button'; btn.title = `${sym.symbol} · ${sym.name}`; btn.setAttribute('aria-current', String(sym.symbol === state.symbol));
    btn.append(span('kod', displayCode(sym.symbol)), span('ad', sym.name));
    btn.onclick = () => selectSymbol(sym.symbol);
    li.append(btn);
    if (!list.builtin) {
      const x = document.createElement('button'); x.className = 'satir-cikar'; x.textContent = '×'; x.dataset.cikar = sym.symbol;
      x.onclick = (e) => { e.stopPropagation(); removeFromList(list.key, sym.symbol); };
      li.append(x);
    }
    ul.append(li);
  }
}

async function createList(name) {
  const trimmed = name.trim(); if (!trimmed) return;
  try {
    await saveWatchlist(trimmed, []);
    state.list = trimmed; localStorage.setItem('stratlab.secili_liste', trimmed);
    await updateWatchlists(); $('yeni-liste-alani').hidden = true; $('yeni-liste-adi').value = '';
  } catch (e) { setStatus(e.message, true); }
}

async function addToList(listName, symbol) {
  const list = state.lists.find((l) => l.key === listName);
  if (!list || list.builtin) return;
  const symbols = list.symbols.map((s) => s.symbol);
  if (symbols.includes(symbol)) return;
  try { symbols.push(symbol); await saveWatchlist(listName, symbols); await updateWatchlists(); } catch (e) { setStatus(e.message, true); }
}

async function removeFromList(listName, symbol) {
  const list = state.lists.find((l) => l.key === listName); if (!list || list.builtin) return;
  try {
    const symbols = list.symbols.map((s) => s.symbol).filter((s) => s !== symbol);
    await saveWatchlist(listName, symbols); await updateWatchlists();
  } catch (e) { setStatus(e.message, true); }
}

function selectSymbol(sym) {
  if (!state.bySymbol.has(sym)) return;
  state.symbol = sym;
  const current = state.lists.find((l) => l.key === state.list);
  if (!current || !current.symbols.some((s) => s.symbol === sym)) {
    const found = state.lists.find((l) => l.symbols.some((s) => s.symbol === sym));
    if (found) { state.list = found.key; localStorage.setItem('stratlab.secili_liste', state.list); renderListChips(); }
  }
  $('sembol-ara').value = ''; updateHash(); renderSymbolList(); loadChart();
  if (state.tab === 'finansallar') loadFinancials();
}

function switchTab(tab) {
  state.tab = tab; $('grafik-sekmesi').hidden = tab !== 'grafik'; $('finansal-sekmesi').hidden = tab !== 'finansallar';
  $('sekme-grafik').classList.toggle('secili', tab === 'grafik'); $('sekme-finansallar').classList.toggle('secili', tab === 'finansallar');
  updateHash(); if (tab === 'finansallar') loadFinancials();
}

function formatVal(val) {
  if (!Number.isFinite(val)) return '–';
  const abs = Math.abs(val);
  if (abs >= 1e9) return `${(val / 1e9).toLocaleString('tr-TR', { maximumFractionDigits: 2 })} Mlr`;
  if (abs >= 1e6) return `${(val / 1e6).toLocaleString('tr-TR', { maximumFractionDigits: 2 })} Mn`;
  return val.toLocaleString('tr-TR');
}

async function loadFinancials() {
  const info = state.bySymbol.get(state.symbol);
  $('finansal-baslik').textContent = info ? `${info.name} (${info.symbol})` : state.symbol;
  const msg = $('finansal-mesaj'); msg.className = ''; msg.textContent = 'Finansal veriler yükleniyor…';
  try {
    const data = await fetchFinancials(state.symbol, state.financialPeriod);
    state.financialData = data;
    if (!data.available) { msg.textContent = 'Bu sembol için finansal tablo yok.'; return; }
    msg.textContent = ''; renderFinancials();
  } catch (e) { msg.className = 'hata'; msg.textContent = `Finansal veriler alınamadı: ${e.message}`; }
}

function renderFinancials() {
  const d = state.financialData; if (!d) return;
  const summary = $('finansal-ozet'); summary.replaceChildren();
  [['F/K', d.info.trailingPE], ['PD/DD', d.info.priceToBook], ['FD/FAVÖK', d.info.enterpriseToEbitda]].forEach(([label, val]) => {
    const k = document.createElement('div'); k.className = 'kart';
    k.append(span('etiket', label), span('deger', Number.isFinite(val) ? val.toLocaleString('tr-TR', { maximumFractionDigits: 2 }) : '–'));
    summary.append(k);
  });
  const periods = $('finansal-donemler'); periods.replaceChildren();
  [['annual', 'Yıllık'], ['quarterly', 'Çeyreklik']].forEach(([p, label]) => {
    const b = document.createElement('button'); b.textContent = label; b.setAttribute('aria-pressed', String(p === state.financialPeriod));
    b.onclick = () => { state.financialPeriod = p; loadFinancials(); }; periods.append(b);
  });
  const tabs = $('finansal-tablo-secimi'); tabs.replaceChildren();
  [['income', 'Gelir'], ['balance', 'Bilanço'], ['cashflow', 'Nakit Akışı']].forEach(([t, label]) => {
    const b = document.createElement('button'); b.textContent = label; b.setAttribute('aria-pressed', String(t === state.financialTable));
    b.onclick = () => { state.financialTable = t; renderFinancials(); }; tabs.append(b);
  });
  const table = $('finansal-tablo'); table.replaceChildren();
  const df = d[state.financialTable === 'income' ? 'financials' : (state.financialTable === 'balance' ? 'balance_sheet' : 'cashflow')];
  if (df) {
    const head = document.createElement('thead'); const tr = document.createElement('tr'); tr.append(document.createElement('th'));
    d.columns.forEach((c) => { const th = document.createElement('th'); th.textContent = c; tr.append(th); }); head.append(tr); table.append(head);
    const body = document.createElement('tbody');
    Object.entries(df).forEach(([label, vals]) => {
      const trb = document.createElement('tr'); const thb = document.createElement('th'); thb.textContent = label; trb.append(thb);
      d.columns.forEach((_, i) => { const td = document.createElement('td'); td.textContent = formatVal(vals[i]); trb.append(td); });
      body.append(trb);
    }); table.append(body);
  }
}

async function start() {
  try {
    const res = await fetchSymbols(); state.symbols = res || []; state.bySymbol = new Map(state.symbols.map((s) => [s.symbol, s]));
    const indRes = await fetchIndicators(); state.indicatorDefs = new Map((indRes || []).map((d) => [d.name, d]));
    const menu = $('gosterge-menusu');
    if (menu) menu.replaceChildren(...indRes.map((d) => { const b = document.createElement('button'); b.className = 'menu-oge'; b.dataset.gosterge = d.name; b.textContent = d.title; b.onclick = () => { addIndicator(d.name); menu.classList.remove('acik'); }; return b; }));
    $('gostergeler').onclick = () => menu.classList.toggle('acik');
    document.addEventListener('click', (e) => { if (!e.target.closest('.menulu-dugme')) menu.classList.remove('acik'); });
    await updateWatchlists();
    const hash = location.hash.slice(1);
    if (hash) {
      const [sym, tf] = decodeURIComponent(hash).split('/');
      if (state.bySymbol.has(sym)) state.symbol = sym;
      if (tf === 'finansallar') switchTab('finansallar');
      else if (timeframeByCode(tf)) state.timeframe = tf;
    }
    $('sekme-grafik').onclick = () => switchTab('grafik'); $('sekme-finansallar').onclick = () => switchTab('finansallar');
    const nameInput = $('yeni-liste-adi');
    if (nameInput) {
      nameInput.onkeydown = (e) => {
        if (e.key === 'Enter') createList(e.target.value);
        if (e.key === 'Escape') { $('yeni-liste-alani').hidden = true; e.target.value = ''; }
      };
    }
    if ($('listeye-ekle')) $('listeye-ekle').onclick = () => addToList(state.list, state.symbol);
    if ($('listeyi-sil')) {
      $('listeyi-sil').onclick = async (e) => {
        if (e.target.textContent === 'Sil') {
          e.target.textContent = 'Emin misin?';
          setTimeout(() => { if (e.target.textContent === 'Emin misin?') e.target.textContent = 'Sil'; }, 3000);
          return;
        }
        try { await deleteWatchlist(state.list); state.list = DEFAULT_LIST; localStorage.setItem('stratlab.secili_liste', state.list); await updateWatchlists(); } catch (err) { setStatus(err.message, true); }
      };
    }
    setupTimeframes(); setupSearch(); selectSymbol(state.symbol);
    for (const ind of state.indicators) { const def = state.indicatorDefs.get(ind.name); if (def) ind.def = def; }
    await updateIndicators();
  } catch (e) { setStatus(e.message, true); }
}

function setupTimeframes() {
  const group = $('zaman-dilimleri'); if (!group) return;
  group.replaceChildren();
  for (const tf of TIMEFRAMES) {
    const b = document.createElement('button'); b.textContent = tf.label; b.disabled = !tf.ready; b.setAttribute('aria-pressed', String(tf.code === state.timeframe));
    b.onclick = () => {
      state.timeframe = tf.code; setupTimeframes(); updateHash(); loadChart();
    };
    group.append(b);
  }
}

function setupSearch() {
  const listNode = $('sembol-secenekleri'); if (!listNode) return;
  listNode.replaceChildren(...state.symbols.map((s) => {
    const o = document.createElement('option'); o.value = s.symbol; return o;
  }));
  $('sembol-ara').onkeydown = (e) => {
    if (e.key === 'Enter') {
      const s = resolveSymbol(state.symbols, e.target.value);
      if (s) selectSymbol(s); else setStatus(`"${e.target.value}" sembolü bulunamadı.`, true);
    }
  };
  $('log-olcek').onclick = () => {
    state.logScale = !state.logScale;
    chart.priceScale('right').applyOptions({ mode: state.logScale ? PriceScaleMode.Logarithmic : PriceScaleMode.Normal });
    $('log-olcek').setAttribute('aria-pressed', String(state.logScale));
  };
}

start();
