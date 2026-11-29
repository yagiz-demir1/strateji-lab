// Ana ekran (G-075): sembol seçimi, zaman dilimi, mum grafiği, sol üstte mum bilgisi, sağda hazır listeler.
// Göstergeler, çizim araçları, izleme listesi düzenleme ve Python editörü sonraki görevlerde bu dosyaya
// değil kendi modüllerine yazılır; burası sadece parçaları birbirine bağlar.

import {
  createChart, CandlestickSeries, HistogramSeries, ColorType, CrosshairMode, PriceScaleMode,
} from '../vendor/lightweight-charts.standalone.production.mjs';
import { formatPrice, legendParts, priceDecimals } from './format.js';
import { TIMEFRAMES, DEFAULT_TIMEFRAME, timeframeByCode, isIntraday } from './timeframes.js';
import { buildLists, DEFAULT_LIST, displayCode, resolveSymbol } from './lists.js';
import { fetchCandles, fetchSymbols } from './api.js';

const UP = '#26a69a';
const DOWN = '#ef5350';
const DEFAULT_SYMBOL = 'THYAO.IS';
const VISIBLE_BARS = 200; // açılışta görünen son mum sayısı

const state = {
  symbols: [],
  bySymbol: new Map(),
  lists: [],
  list: DEFAULT_LIST,
  symbol: DEFAULT_SYMBOL,
  timeframe: DEFAULT_TIMEFRAME,
  bars: [],
  indexByTime: new Map(),
  decimals: 2,
  logScale: false,
  warning: null,
  request: 0, // eski isteklerin geç gelen cevabı yeni grafiği bozmasın
};

const $ = (id) => document.getElementById(id);

// --- Grafik -----------------------------------------------------------------

const chart = createChart($('grafik'), {
  autoSize: true,
  layout: {
    background: { type: ColorType.Solid, color: '#0b0b0b' },
    textColor: '#b3b3b3',
    fontFamily: 'Inter, system-ui, sans-serif',
    attributionLogo: true, // Lightweight Charts lisansının istediği TradingView bağlantısı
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

chart.subscribeCrosshairMove((param) => {
  // Serinin verdiği mumda hacim yok; mum, kendi listemizden zamanına göre alınır.
  const index = param.time !== undefined ? state.indexByTime.get(param.time) : undefined;
  renderLegend(index !== undefined ? state.bars[index] : state.bars.at(-1));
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

// --- Durum mesajı -------------------------------------------------------------

function setStatus(text, isError = false) {
  const box = $('durum');
  box.textContent = text ?? '';
  box.classList.toggle('hata', Boolean(isError));
}

// --- Veri yükleme -------------------------------------------------------------

async function loadChart() {
  const request = ++state.request;
  const info = state.bySymbol.get(state.symbol);
  state.decimals = priceDecimals(info?.asset_class);
  candleSeries.applyOptions({ priceFormat: { type: 'custom', minMove: 10 ** -state.decimals,
    formatter: (price) => formatPrice(price, state.decimals) } });
  chart.applyOptions({ timeScale: { timeVisible: isIntraday(state.timeframe) } });
  setStatus('Yükleniyor…');
  renderLegend(undefined);
  try {
    const data = await fetchCandles(state.symbol, state.timeframe);
    if (request !== state.request) return;
    state.warning = data.warning; // ör. veri güncellenemedi, eski veri gösteriliyor
    state.bars = data.candles;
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
    } else {
      chart.timeScale().fitContent();
    }
    setStatus(count ? '' : 'Bu sembol için veri yok.');
    renderLegend(state.bars.at(-1));
  } catch (error) {
    if (request !== state.request) return;
    state.warning = null;
    candleSeries.setData([]);
    volumeSeries.setData([]);
    state.bars = [];
    state.indexByTime = new Map();
    setStatus(error.message, true);
  }
}

// --- Adres çubuğu: #THYAO.IS/1d (sayfa yenilenince aynı grafik gelir) --------

function readHash() {
  const [symbol, timeframe] = decodeURIComponent(location.hash.slice(1)).split('/');
  if (symbol && state.bySymbol.has(symbol)) state.symbol = symbol;
  const tf = timeframeByCode(timeframe);
  if (tf?.ready) state.timeframe = tf.code;
}

function writeHash() {
  history.replaceState(null, '', `#${encodeURIComponent(state.symbol)}/${state.timeframe}`);
}

// --- Kontroller ---------------------------------------------------------------

function selectSymbol(symbol) {
  if (!state.bySymbol.has(symbol)) return;
  state.symbol = symbol;
  $('sembol-ara').value = '';
  // Aramayla başka listeden bir sembol seçildiyse o listeyi aç; sembol listede işaretli görünsün.
  const inCurrent = state.lists.find((l) => l.key === state.list)?.symbols.some((s) => s.symbol === symbol);
  const owner = state.lists.find((l) => l.symbols.some((s) => s.symbol === symbol));
  if (!inCurrent && owner) {
    state.list = owner.key;
    renderListChips();
  }
  writeHash();
  renderSymbolList();
  loadChart();
}

function renderTimeframes() {
  const group = $('zaman-dilimleri');
  group.replaceChildren();
  for (const tf of TIMEFRAMES) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = tf.label;
    button.title = tf.ready ? tf.title : `${tf.title} (saatlik veri hazır olunca açılacak)`;
    button.disabled = !tf.ready;
    button.setAttribute('aria-pressed', String(tf.code === state.timeframe));
    button.addEventListener('click', () => {
      state.timeframe = tf.code;
      writeHash();
      renderTimeframes();
      loadChart();
    });
    group.append(button);
  }
}

function renderListChips() {
  const group = $('liste-secimi');
  group.replaceChildren();
  for (const list of state.lists) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = list.label;
    button.setAttribute('aria-pressed', String(list.key === state.list));
    button.addEventListener('click', () => {
      state.list = list.key;
      renderListChips();
      renderSymbolList();
    });
    group.append(button);
  }
}

function renderSymbolList() {
  const ul = $('sembol-listesi');
  ul.replaceChildren();
  const list = state.lists.find((l) => l.key === state.list);
  for (const item of list?.symbols ?? []) {
    const li = document.createElement('li');
    const button = document.createElement('button');
    button.type = 'button';
    button.title = `${item.symbol} · ${item.name}`;
    button.setAttribute('aria-current', String(item.symbol === state.symbol));
    button.append(span('kod', displayCode(item.symbol)), span('ad', item.name));
    button.addEventListener('click', () => selectSymbol(item.symbol));
    li.append(button);
    ul.append(li);
  }
}

function setupSearch() {
  const options = $('sembol-secenekleri');
  options.replaceChildren(...state.symbols.map((s) => {
    const option = document.createElement('option');
    option.value = s.symbol;
    option.label = s.name;
    return option;
  }));
  const input = $('sembol-ara');
  const submit = () => {
    const symbol = resolveSymbol(state.symbols, input.value);
    if (symbol) selectSymbol(symbol);
    else if (input.value.trim()) setStatus(`Sembol bulunamadı: ${input.value.trim()}`, true);
  };
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') submit();
  });
  input.addEventListener('change', submit); // listeden seçince
}

function setupLogScale() {
  const button = $('log-olcek');
  button.addEventListener('click', () => {
    state.logScale = !state.logScale;
    button.setAttribute('aria-pressed', String(state.logScale));
    chart.priceScale('right').applyOptions({
      mode: state.logScale ? PriceScaleMode.Logarithmic : PriceScaleMode.Normal,
    });
  });
}

// --- Başlangıç ----------------------------------------------------------------

async function start() {
  renderTimeframes();
  setupLogScale();
  try {
    state.symbols = await fetchSymbols();
  } catch (error) {
    setStatus(`Sembol listesi alınamadı: ${error.message}`, true);
    return;
  }
  state.bySymbol = new Map(state.symbols.map((s) => [s.symbol, s]));
  state.lists = buildLists(state.symbols);
  readHash();
  const current = state.lists.find((l) => l.symbols.some((s) => s.symbol === state.symbol));
  if (current) state.list = current.key;
  setupSearch();
  renderTimeframes();
  renderListChips();
  renderSymbolList();
  writeHash();
  loadChart();
}

start();
