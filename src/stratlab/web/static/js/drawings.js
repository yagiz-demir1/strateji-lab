// Çizim araçları (G-096, G-100): trend çizgisi, yatay çizgi, paralel kanal, Fibonacci, ölçüm, dikdörtgen, metin;
// seçme, taşıma, silme; kilitle, gizle, hepsini sil; mıknatıs.
// 06.12 (Yağız): çizgi türleri soldaki tek "Çizgiler" düğmesinin küçük menüsünde (trend, ışın, uzatılmış, yatay,
// yatay ışın, dikey, kanal); seçili çizimin rengi ve kalınlığı grafiğin üstündeki küçük çubuktan değişir.
//
// Çizimler mum serisine bağlı bir "series primitive" ile çizilir (Lightweight Charts v5). Fare etkileşimini bu
// modül yönetir: çizim aracı seçiliyken ya da imleç bir çizimin üstündeyken basış grafiğe iletilmez (grafik
// kaymaz); boş yerde grafik eskisi gibi kayar. Noktalar mumun zamanına ve serbest fiyata bağlıdır
// (drawing-geometry.js). Çizimler sembol başına sunucuya kaydedilir (/api/drawings).
//
// Testler için #grafik üzerinde: data-cizim-sayisi, data-secili-cizim, data-cizim-araci, data-cizimler-gizli.

import {
  timeToLogical, logicalToTime, hitTest, fibLevels, measure, channelLines, snapToBar, extendSegment,
} from './drawing-geometry.js';
import { fetchDrawings, saveDrawings } from './api.js';

const TOLERANCE = 6;
const DRAG_THRESHOLD = 3;
const CONFIRM_MS = 3000;
const SETTINGS_KEY = 'stratlab.cizim.ayarlar';
const FONT = '13px Inter, system-ui, sans-serif';
const LABEL_FONT = '11px Inter, system-ui, sans-serif';

// Araç → nokta sayısı ve renk. Yeni araç buraya ve drawShape'e eklenir (sunucuda: stratlab/ui/drawings.py).
const TOOLS = {
  trend: { points: 2, color: '#2962ff' },
  yatay: { points: 1, color: '#f5d27a' },
  kanal: { points: 3, color: '#2962ff' },
  fib: { points: 2, color: '#b3b3b3' },
  olcum: { points: 2, color: '#26a69a' },
  dikdortgen: { points: 2, color: '#9c27b0' },
  metin: { points: 1, color: '#d6d6d6' },
  isin: { points: 2, color: '#2962ff' },
  uzatilmis: { points: 2, color: '#2962ff' },
  'yatay-isin': { points: 1, color: '#f5d27a' },
  dikey: { points: 1, color: '#b3b3b3' },
};
// Soldaki "Çizgiler" menüsündeki araçlar (menü düğmesi seçili olanın simgesini gösterir).
const LINE_TOOLS = new Set(['trend', 'isin', 'uzatilmis', 'yatay', 'yatay-isin', 'dikey', 'kanal']);
const HORIZONTAL = new Set(['yatay', 'yatay-isin']);
const NO_HANDLES = new Set(['yatay', 'dikey']); // bütün genişlikte/yükseklikte: uç noktası gösterilmez
export const PALETTE = ['#2962ff', '#26a69a', '#ef5350', '#f5d27a', '#ff9800', '#9c27b0', '#d6d6d6', '#ffffff'];
export const WIDTHS = [1, 2, 3, 4];

const ratioFormat = new Intl.NumberFormat('tr-TR', { maximumFractionDigits: 3 });
const percentFormat = new Intl.NumberFormat('tr-TR', { style: 'percent', minimumFractionDigits: 2, maximumFractionDigits: 2 });
const measureContext = document.createElement('canvas').getContext('2d');

function readSettings() {
  try {
    const saved = JSON.parse(localStorage.getItem(SETTINGS_KEY) ?? '{}');
    return { locked: saved.locked === true, hidden: saved.hidden === true, magnet: saved.magnet === true };
  } catch {
    return { locked: false, hidden: false, magnet: false };
  }
}

function writeSettings(settings) {
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
  } catch {
    // Saklanamazsa ayar sadece bu oturumda geçerli.
  }
}

function newId() {
  return `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
}

function isTyping(target) {
  return Boolean(target?.closest?.('input, textarea, select, [contenteditable="true"]'));
}

function withAlpha(hex, alpha) {
  const value = Number.parseInt(hex.slice(1), 16);
  return `rgba(${(value >> 16) & 255}, ${(value >> 8) & 255}, ${value & 255}, ${alpha})`;
}

export function setupDrawings({ chart, series, container, formatPrice }) {
  const settings = readSettings();
  const state = {
    symbol: null,
    times: [],
    bars: [],
    drawings: [],
    tool: 'imlec',
    selected: null,
    pending: null, // çizilirken: { type, points: [...], preview }
    drag: null,
    locked: settings.locked,
    hidden: settings.hidden,
    magnet: settings.magnet,
    loadToken: 0,
  };
  let shapes = []; // ekran koordinatlarında çizimler (her çizimde yeniden hesaplanır)
  let requestUpdate = () => {};
  let ownsGesture = false;
  let saving = Promise.resolve();
  let textEditor = null;

  const timeScale = () => chart.timeScale();
  const lineMenuButton = document.getElementById('cizgi-menusu-dugmesi');
  const lineMenu = document.getElementById('cizgi-menusu');
  const styleBar = document.getElementById('cizim-stili');
  const find = (id) => state.drawings.find((drawing) => drawing.id === id);

  // --- Koordinat dönüşümü ------------------------------------------------------

  function toScreen(point) {
    const logical = timeToLogical(state.times, point.time);
    if (logical === null) return null;
    const x = timeScale().logicalToCoordinate(logical);
    const y = series.priceToCoordinate(point.price);
    return x === null || y === null ? null : { x, y };
  }

  function fromScreen(x, y, snap = true) {
    const logical = timeScale().coordinateToLogical(x);
    let price = series.coordinateToPrice(y);
    if (logical === null || price === null || state.times.length === 0) return null;
    const index = Math.round(logical);
    if (snap && state.magnet) price = snapToBar(price, state.bars[index]);
    return { time: logicalToTime(state.times, index), price }; // zaman mumun zamanına oturur
  }

  function barsBetween(point0, point1) {
    return timeToLogical(state.times, point1.time) - timeToLogical(state.times, point0.time);
  }

  function textBox(text, at) {
    measureContext.font = FONT;
    const width = measureContext.measureText(text).width;
    return { x: at.x, y: at.y - 14, width, height: 18 };
  }

  function computeShape(drawing) {
    const points = drawing.points.map(toScreen);
    if (points.some((point) => point === null)) return null;
    let type = drawing.type;
    const shape = { id: drawing.id, color: drawing.color, points, source: drawing };
    if (type === 'kanal' && points.length === 3) shape.lines = channelLines(points[0], points[1], points[2]);
    else if (type === 'kanal') type = 'trend'; // çizilirken ilk iki nokta: taban çizgisi
    if (type === 'fib') {
      shape.levels = fibLevels(drawing.points[0].price, drawing.points[1].price)
        .map((level) => ({ ...level, y: series.priceToCoordinate(level.price) }))
        .filter((level) => level.y !== null);
    }
    if ((type === 'isin' || type === 'uzatilmis') && points.length === 2) {
      shape.segment = extendSegment(points[0], points[1], { back: type === 'uzatilmis', forward: true });
    }
    if (type === 'olcum') shape.info = measure(drawing.points[0], drawing.points[1], barsBetween(drawing.points[0], drawing.points[1]));
    if (type === 'metin') shape.box = textBox(drawing.text ?? '', points[0]);
    shape.type = type;
    return shape;
  }

  function computeShapes() {
    const list = state.hidden ? [] : [...state.drawings];
    if (state.pending) {
      const { type, points, preview } = state.pending;
      list.push({ id: '__onizleme', type, color: TOOLS[type].color, points: [...points, preview] });
    }
    shapes = list.map(computeShape).filter((shape) => shape !== null);
  }

  // --- Çizim (series primitive) ------------------------------------------------

  function line(context, a, b) {
    context.beginPath();
    context.moveTo(a.x, a.y);
    context.lineTo(b.x, b.y);
    context.stroke();
  }

  function label(context, text, x, y, color, background) {
    context.font = LABEL_FONT;
    const width = context.measureText(text).width + 10;
    if (background) {
      context.fillStyle = background;
      context.fillRect(x, y - 15, width, 18);
    }
    context.fillStyle = color;
    context.fillText(text, x + 5, y - 2);
  }

  function drawShape(context, shape, width, height) {
    const [a, b] = shape.points;
    context.strokeStyle = shape.color;
    switch (shape.type) {
      case 'yatay':
        line(context, { x: 0, y: a.y }, { x: width, y: a.y });
        break;
      case 'yatay-isin':
        line(context, a, { x: width, y: a.y });
        break;
      case 'dikey':
        line(context, { x: a.x, y: 0 }, { x: a.x, y: height });
        break;
      case 'isin':
      case 'uzatilmis':
        if (shape.segment) line(context, shape.segment[0], shape.segment[1]);
        else if (b) line(context, a, b);
        break;
      case 'trend':
        line(context, a, b);
        break;
      case 'kanal': {
        const { base, parallel } = shape.lines;
        context.fillStyle = withAlpha(shape.color, 0.08);
        context.beginPath();
        context.moveTo(base[0].x, base[0].y);
        context.lineTo(base[1].x, base[1].y);
        context.lineTo(parallel[1].x, parallel[1].y);
        context.lineTo(parallel[0].x, parallel[0].y);
        context.closePath();
        context.fill();
        line(context, base[0], base[1]);
        line(context, parallel[0], parallel[1]);
        break;
      }
      case 'fib': {
        const left = Math.min(a.x, b.x);
        const right = Math.max(a.x, b.x);
        context.save();
        context.setLineDash([4, 3]);
        line(context, a, b);
        context.restore();
        for (const level of shape.levels) {
          line(context, { x: left, y: level.y }, { x: right, y: level.y });
          label(context, `${ratioFormat.format(level.ratio)} (${formatPrice(level.price)})`, left, level.y, shape.color);
        }
        break;
      }
      case 'dikdortgen':
      case 'olcum': {
        const up = shape.type === 'olcum' ? shape.info.diff >= 0 : true;
        const color = shape.type === 'olcum' ? (up ? '#26a69a' : '#ef5350') : shape.color;
        context.strokeStyle = color;
        context.fillStyle = withAlpha(color, 0.15);
        context.fillRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y));
        context.strokeRect(Math.min(a.x, b.x), Math.min(a.y, b.y), Math.abs(b.x - a.x), Math.abs(b.y - a.y));
        if (shape.type === 'olcum') {
          const { diff, percent, bars } = shape.info;
          const sign = diff > 0 ? '+' : '';
          const text = `${sign}${formatPrice(diff)} (${sign}${percentFormat.format(percent)}) · ${bars} mum`;
          label(context, text, Math.min(a.x, b.x), Math.min(a.y, b.y) - 4, '#ffffff', withAlpha(color, 0.85));
        }
        break;
      }
      case 'metin':
        context.font = FONT;
        context.fillStyle = shape.color;
        context.fillText(shape.source.text ?? '', a.x, a.y);
        break;
      default:
        break;
    }
  }

  function drawAll(context, width, height) {
    for (const shape of shapes) {
      const selected = shape.id === state.selected || shape.id === '__onizleme';
      context.save();
      const base = shape.source?.width ?? (shape.type === 'fib' ? 1 : 2);
      context.lineWidth = selected ? base + 0.5 : base;
      drawShape(context, shape, width, height);
      if (selected && shape.type === 'metin') {
        const box = shape.box;
        context.strokeStyle = '#8f8f8f';
        context.lineWidth = 1;
        context.strokeRect(box.x - 3, box.y - 2, box.width + 6, box.height + 4);
      } else if (selected && !NO_HANDLES.has(shape.type)) {
        context.strokeStyle = shape.color;
        context.lineWidth = 2;
        for (const point of shape.points) {
          context.beginPath();
          context.arc(point.x, point.y, 4.5, 0, 2 * Math.PI);
          context.fillStyle = '#0b0b0b';
          context.fill();
          context.stroke();
        }
      }
      context.restore();
    }
  }

  const paneView = {
    zOrder: () => 'top',
    renderer: () => ({
      draw: (target) => target.useMediaCoordinateSpace(({ context, mediaSize }) => drawAll(context, mediaSize.width, mediaSize.height)),
    }),
  };

  function axisViews() {
    return shapes.filter((shape) => HORIZONTAL.has(shape.type)).map((shape) => ({
      coordinate: () => shape.points[0].y,
      text: () => formatPrice(shape.source.points[0].price),
      textColor: () => '#0b0b0b',
      backColor: () => shape.color,
      visible: () => true,
      tickVisible: () => true,
    }));
  }

  const savedShapes = () => shapes.filter((shape) => shape.id !== '__onizleme');

  series.attachPrimitive({
    attached: (param) => {
      requestUpdate = param.requestUpdate;
      requestUpdate();
    },
    detached: () => {
      requestUpdate = () => {};
    },
    updateAllViews: computeShapes,
    paneViews: () => [paneView],
    priceAxisViews: axisViews,
    hitTest: (x, y) => {
      if (state.hidden || state.tool !== 'imlec') return null;
      const hit = hitTest(savedShapes(), x, y, TOLERANCE);
      if (!hit) return null;
      const cursorStyle = state.locked ? 'default' : (hit.part === 'body' ? 'move' : 'pointer');
      return { cursorStyle, externalId: hit.id, zOrder: 'top' };
    },
  });

  // --- Durum ve kayıt ----------------------------------------------------------

  function updateDataset() {
    renderStyleBar();
    container.dataset.cizimSayisi = String(state.drawings.length);
    container.dataset.seciliCizim = state.selected ?? '';
    container.dataset.cizimAraci = state.tool;
    container.dataset.cizimlerGizli = String(state.hidden);
  }

  function refresh() {
    updateDataset();
    requestUpdate();
  }

  function payload() {
    return state.drawings.map(({ id, type, color, points, text, width }) => {
      const item = type === 'metin' ? { id, type, color, points, text } : { id, type, color, points };
      if (width !== undefined && type !== 'metin') item.width = width;
      return item;
    });
  }

  function save() {
    const symbol = state.symbol;
    const drawings = payload();
    refresh();
    saving = saving
      .then(() => saveDrawings(symbol, drawings))
      .then(() => { delete container.dataset.cizimHatasi; })
      .catch((error) => { container.dataset.cizimHatasi = error.message; });
  }

  async function load(symbol) {
    const token = ++state.loadToken;
    state.drawings = [];
    state.selected = null;
    state.pending = null;
    closeTextEditor(false);
    refresh();
    try {
      const data = await fetchDrawings(symbol);
      if (token !== state.loadToken) return;
      state.drawings = data.drawings ?? [];
    } catch (error) {
      if (token !== state.loadToken) return;
      container.dataset.cizimHatasi = error.message;
    }
    refresh();
  }

  function select(id) {
    state.selected = id;
    refresh();
  }

  function add(drawing) {
    state.drawings.push(drawing);
    state.selected = drawing.id;
    save();
  }

  function remove(id) {
    state.drawings = state.drawings.filter((drawing) => drawing.id !== id);
    if (state.selected === id) state.selected = null;
    save();
  }

  // --- Metin girişi ----------------------------------------------------------------

  function closeTextEditor(commit) {
    if (!textEditor) return;
    const { input, onCommit } = textEditor;
    textEditor = null;
    const text = input.value.trim();
    input.remove();
    if (commit && text) onCommit(text.slice(0, 200));
    refresh();
  }

  function openTextEditor(x, y, value, onCommit) {
    closeTextEditor(false);
    const input = document.createElement('input');
    input.id = 'cizim-metin-girisi';
    input.className = 'cizim-metin-girisi';
    input.maxLength = 200;
    input.value = value;
    input.placeholder = 'Metin yaz, Enter';
    input.style.left = `${x}px`;
    input.style.top = `${y - 16}px`;
    container.parentElement.append(input);
    textEditor = { input, onCommit };
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter') {
        closeTextEditor(true);
      } else if (event.key === 'Escape') {
        closeTextEditor(false);
        if (state.tool === 'metin') setTool('imlec'); // yeni metin iptal: imlece dön
      }
      event.stopPropagation();
    });
    input.addEventListener('blur', () => closeTextEditor(true));
    input.focus(); // hemen: hızlı yazılan ilk harfler kaybolmasın (basışın varsayılanı engellendiği için odak kalır)
  }

  // --- Araçlar -----------------------------------------------------------------

  const toolButtons = [...document.querySelectorAll('#cizim-araclari [data-arac]')];
  const lockButton = document.getElementById('cizim-kilit');
  const hideButton = document.getElementById('cizim-gizle');
  const magnetButton = document.getElementById('cizim-miknatis');
  const clearButton = document.getElementById('cizim-hepsini-sil');
  let clearTimer = null;

  function setTool(tool) {
    state.tool = tool;
    state.pending = null;
    for (const button of toolButtons) {
      const active = button.dataset.arac === tool;
      button.classList.toggle('secili', active);
      button.setAttribute('aria-pressed', String(active));
    }
    if (lineMenuButton) {
      const isLine = LINE_TOOLS.has(tool);
      lineMenuButton.classList.toggle('secili', isLine);
      lineMenuButton.setAttribute('aria-pressed', String(isLine));
      if (isLine) {
        const item = lineMenu.querySelector(`[data-arac="${tool}"] svg`);
        const icon = lineMenuButton.querySelector('svg');
        if (item && icon) icon.replaceWith(item.cloneNode(true));
        lineMenuButton.dataset.secim = tool;
      }
    }
    closeLineMenu();
    refresh();
  }

  function openLineMenu() {
    lineMenu.hidden = false;
    lineMenuButton.setAttribute('aria-expanded', 'true');
  }

  function closeLineMenu() {
    if (!lineMenu || lineMenu.hidden) return;
    lineMenu.hidden = true;
    lineMenuButton.setAttribute('aria-expanded', 'false');
  }

  // --- Seçili çizimin rengi ve kalınlığı (06.12) -----------------------------------

  function selectedDrawing() {
    return state.selected ? find(state.selected) : null;
  }

  function renderStyleBar() {
    if (!styleBar) return;
    const drawing = selectedDrawing();
    const visible = Boolean(drawing) && !state.locked && !state.hidden;
    styleBar.hidden = !visible;
    if (!visible) return;
    styleBar.dataset.tur = drawing.type;
    for (const swatch of styleBar.querySelectorAll('[data-renk]')) {
      swatch.setAttribute('aria-pressed', String(swatch.dataset.renk.toLowerCase() === drawing.color.toLowerCase()));
    }
    const width = drawing.width ?? (drawing.type === 'fib' ? 1 : 2);
    for (const button of styleBar.querySelectorAll('[data-kalinlik]')) {
      button.setAttribute('aria-pressed', String(Number(button.dataset.kalinlik) === width));
      button.disabled = drawing.type === 'metin';
    }
  }

  function restyle(change) {
    const drawing = selectedDrawing();
    if (!drawing || state.locked) return;
    Object.assign(drawing, change);
    save();
  }

  function storeSettings() {
    writeSettings({ locked: state.locked, hidden: state.hidden, magnet: state.magnet });
  }

  function renderToggles() {
    lockButton.setAttribute('aria-pressed', String(state.locked));
    lockButton.title = state.locked ? 'Çizimlerin kilidini aç' : 'Çizimleri kilitle';
    hideButton.setAttribute('aria-pressed', String(state.hidden));
    hideButton.title = state.hidden ? 'Çizimleri göster' : 'Çizimleri gizle';
    magnetButton.setAttribute('aria-pressed', String(state.magnet));
    magnetButton.title = state.magnet ? 'Mıknatısı kapat' : 'Mıknatıs: noktalar mumun açılış, yüksek, düşük ya da kapanışına oturur';
  }

  function resetClear() {
    clearTimeout(clearTimer);
    delete clearButton.dataset.onay;
    clearButton.title = 'Bütün çizimleri sil (iki kez bas)';
  }

  for (const button of toolButtons) button.addEventListener('click', () => setTool(button.dataset.arac));
  if (lineMenuButton) {
    lineMenuButton.addEventListener('click', (event) => {
      event.stopPropagation();
      if (lineMenu.hidden) openLineMenu();
      else closeLineMenu();
    });
    document.addEventListener('click', (event) => {
      if (!lineMenu.hidden && !lineMenu.contains(event.target)) closeLineMenu();
    });
  }
  if (styleBar) {
    for (const swatch of styleBar.querySelectorAll('[data-renk]')) {
      swatch.style.background = swatch.dataset.renk;
      swatch.addEventListener('click', () => restyle({ color: swatch.dataset.renk }));
    }
    for (const button of styleBar.querySelectorAll('[data-kalinlik]')) {
      button.addEventListener('click', () => restyle({ width: Number(button.dataset.kalinlik) }));
    }
    styleBar.querySelector('#cizim-stili-sil')?.addEventListener('click', () => {
      if (state.selected && !state.locked) remove(state.selected);
    });
  }
  lockButton.addEventListener('click', () => {
    state.locked = !state.locked;
    storeSettings();
    renderToggles();
    refresh();
  });
  hideButton.addEventListener('click', () => {
    state.hidden = !state.hidden;
    if (state.hidden) state.selected = null;
    storeSettings();
    renderToggles();
    refresh();
  });
  magnetButton.addEventListener('click', () => {
    state.magnet = !state.magnet;
    storeSettings();
    renderToggles();
  });
  clearButton.addEventListener('click', () => {
    if (state.locked || state.drawings.length === 0) return;
    if (clearButton.dataset.onay !== 'bekliyor') {
      clearButton.dataset.onay = 'bekliyor';
      clearButton.title = 'Silmek için tekrar bas';
      clearTimer = setTimeout(resetClear, CONFIRM_MS);
      return;
    }
    resetClear();
    state.drawings = [];
    state.selected = null;
    save();
  });

  // --- Fare ve klavye ----------------------------------------------------------

  function local(event) {
    const rect = container.getBoundingClientRect();
    return { x: event.clientX - rect.left, y: event.clientY - rect.top };
  }

  function inMainPane({ x, y }) {
    const pane = chart.panes()[0];
    const height = pane ? pane.getHeight() : container.clientHeight;
    return x >= 0 && x <= timeScale().width() && y >= 0 && y <= height;
  }

  function claim(event) {
    // Basış grafiğe iletilmez: grafik kaymaz. Kod alanı odaktaysa bırakılır (Delete çizimi silsin).
    ownsGesture = true;
    event.stopPropagation();
    event.preventDefault();
    if (isTyping(document.activeElement) && document.activeElement.id !== 'cizim-metin-girisi') {
      document.activeElement.blur();
    }
  }

  function samePoint(a, b) {
    return a.time === b.time && Math.abs(a.price - b.price) < 1e-12;
  }

  function finish(type, points, extra = {}) {
    state.pending = null;
    add({ id: newId(), type, color: TOOLS[type].color, points, ...extra });
    setTool('imlec');
  }

  function toolClick(position) {
    const point = fromScreen(position.x, position.y);
    if (!point) return;
    const tool = state.tool;
    if (tool === 'metin') {
      openTextEditor(position.x, position.y, '', (text) => finish('metin', [point], { text }));
      return;
    }
    const pending = state.pending ?? { type: tool, points: [], preview: point };
    const last = pending.points.at(-1);
    if (last && samePoint(last, point)) return; // aynı yere ikinci tıklama
    pending.points.push(point);
    pending.preview = point;
    if (pending.points.length === TOOLS[tool].points) {
      finish(tool, pending.points);
      return;
    }
    state.pending = pending;
    requestUpdate();
  }

  function onDragMove(event) {
    const drag = state.drag;
    const drawing = drag && find(drag.id);
    if (!drawing) return;
    const position = local(event);
    const dx = position.x - drag.start.x;
    const dy = position.y - drag.start.y;
    if (!drag.moved && Math.hypot(dx, dy) < DRAG_THRESHOLD) return;
    drag.moved = true;
    if (drag.part === 'body') {
      const startLogical = timeScale().coordinateToLogical(drag.start.x);
      const nowLogical = timeScale().coordinateToLogical(position.x);
      const bars = startLogical === null || nowLogical === null ? 0 : Math.round(nowLogical - startLogical);
      drawing.points = drag.original.map((point) => {
        const y = series.priceToCoordinate(point.price);
        const price = y === null ? null : series.coordinateToPrice(y + dy);
        const time = drawing.type === 'yatay' || bars === 0
          ? point.time
          : logicalToTime(state.times, timeToLogical(state.times, point.time) + bars);
        return { time, price: price ?? point.price };
      });
    } else {
      const point = fromScreen(position.x, position.y);
      if (point) drawing.points[drag.part] = point;
    }
    requestUpdate();
  }

  function onDragEnd() {
    window.removeEventListener('pointermove', onDragMove);
    if (state.drag?.moved) save();
    state.drag = null;
  }

  container.addEventListener('pointerdown', (event) => {
    ownsGesture = false;
    if (event.button !== 0) return;
    const position = local(event);
    if (!inMainPane(position)) return;
    if (state.tool !== 'imlec') {
      claim(event);
      toolClick(position);
      return;
    }
    const hit = state.hidden ? null : hitTest(savedShapes(), position.x, position.y, TOLERANCE);
    if (!hit) {
      if (state.selected) select(null);
      return; // boş yer: grafik kayar
    }
    claim(event);
    select(hit.id);
    if (state.locked) return;
    const drawing = find(hit.id);
    state.drag = { id: hit.id, part: hit.part, start: position, original: drawing.points.map((p) => ({ ...p })), moved: false };
    window.addEventListener('pointermove', onDragMove);
    window.addEventListener('pointerup', onDragEnd, { once: true });
  }, true);

  // Bazı tarayıcılar basışı ayrıca "mousedown" olarak da gönderir; o da grafiğe iletilmez.
  container.addEventListener('mousedown', (event) => {
    if (!ownsGesture) return;
    event.stopPropagation();
    event.preventDefault();
  }, true);

  // Metne çift tıklayınca yazı düzenlenir (kilitli değilse); grafiğin çift tıklaması çalışmaz.
  container.addEventListener('dblclick', (event) => {
    if (state.tool !== 'imlec' || state.hidden || state.locked) return;
    const position = local(event);
    const hit = hitTest(savedShapes(), position.x, position.y, TOLERANCE);
    const drawing = hit && find(hit.id);
    if (!drawing || drawing.type !== 'metin') return;
    event.stopPropagation();
    event.preventDefault();
    const shape = savedShapes().find((item) => item.id === drawing.id);
    openTextEditor(shape.points[0].x, shape.points[0].y, drawing.text ?? '', (text) => {
      drawing.text = text;
      save();
    });
  }, true);

  container.addEventListener('pointermove', (event) => {
    if (!state.pending) return;
    const position = local(event);
    const point = fromScreen(position.x, position.y);
    if (!point) return;
    state.pending.preview = point;
    requestUpdate();
  });

  document.addEventListener('keydown', (event) => {
    if (isTyping(event.target)) return;
    if (event.key === 'Escape') {
      if (lineMenu && !lineMenu.hidden) { closeLineMenu(); return; }
      if (state.tool !== 'imlec' || state.pending) setTool('imlec');
      else if (state.selected) select(null);
      return;
    }
    if ((event.key === 'Delete' || event.key === 'Backspace') && state.selected && !state.locked && !state.hidden) {
      event.preventDefault();
      remove(state.selected);
    }
  });

  renderToggles();
  updateDataset();

  return {
    /** Grafiğe yeni mumlar yüklenince çağrılır; sembol değiştiyse o sembolün çizimleri yüklenir. */
    setBars(symbol, bars) {
      state.times = bars.map((bar) => bar.time);
      state.bars = bars;
      if (symbol !== state.symbol) {
        state.symbol = symbol;
        load(symbol);
      }
      requestUpdate();
    },
  };
}
