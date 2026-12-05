// Çizim araçları 1 (G-096): trend çizgisi ve yatay çizgi; seçme, taşıma, silme; kilitle, gizle, hepsini sil.
//
// Çizimler mum serisine bağlı bir "series primitive" ile çizilir (Lightweight Charts v5). Fare etkileşimini bu
// modül yönetir: çizim aracı seçiliyken ya da imleç bir çizimin üstündeyken basış grafiğe iletilmez (grafik
// kaymaz); boş yerde grafik eskisi gibi kayar. Noktalar mumun zamanına ve serbest fiyata bağlıdır
// (drawing-geometry.js). Çizimler sembol başına sunucuya kaydedilir (/api/drawings).
//
// Testler için #grafik üzerinde: data-cizim-sayisi, data-secili-cizim, data-cizim-araci, data-cizimler-gizli.

import { timeToLogical, logicalToTime, hitTest } from './drawing-geometry.js';
import { fetchDrawings, saveDrawings } from './api.js';

const TOLERANCE = 6;
const DRAG_THRESHOLD = 3;
const COLORS = { trend: '#2962ff', yatay: '#f5d27a' };
const CONFIRM_MS = 3000;
const SETTINGS_KEY = 'stratlab.cizim.ayarlar';

function readSettings() {
  try {
    const saved = JSON.parse(localStorage.getItem(SETTINGS_KEY) ?? '{}');
    return { locked: saved.locked === true, hidden: saved.hidden === true };
  } catch {
    return { locked: false, hidden: false };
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

export function setupDrawings({ chart, series, container, formatPrice }) {
  const settings = readSettings();
  const state = {
    symbol: null,
    times: [],
    drawings: [],
    tool: 'imlec',
    selected: null,
    pending: null, // trend çizilirken: { points: [ilk], preview }
    drag: null,
    locked: settings.locked,
    hidden: settings.hidden,
    loadToken: 0,
  };
  let shapes = []; // ekran koordinatlarında çizimler (her çizimde yeniden hesaplanır)
  let requestUpdate = () => {};
  let ownsGesture = false;
  let saving = Promise.resolve();

  const timeScale = () => chart.timeScale();
  const find = (id) => state.drawings.find((drawing) => drawing.id === id);

  // --- Koordinat dönüşümü ------------------------------------------------------

  function toScreen(point) {
    const logical = timeToLogical(state.times, point.time);
    if (logical === null) return null;
    const x = timeScale().logicalToCoordinate(logical);
    const y = series.priceToCoordinate(point.price);
    return x === null || y === null ? null : { x, y };
  }

  function fromScreen(x, y) {
    const logical = timeScale().coordinateToLogical(x);
    const price = series.coordinateToPrice(y);
    if (logical === null || price === null || state.times.length === 0) return null;
    return { time: logicalToTime(state.times, Math.round(logical)), price }; // zaman mumun zamanına oturur
  }

  function computeShapes() {
    const list = state.hidden ? [] : [...state.drawings];
    if (state.pending) {
      list.push({ id: '__onizleme', type: 'trend', color: COLORS.trend, points: [state.pending.points[0], state.pending.preview] });
    }
    shapes = [];
    for (const drawing of list) {
      const points = drawing.points.map(toScreen);
      if (points.some((point) => point === null)) continue;
      shapes.push({ id: drawing.id, type: drawing.type, color: drawing.color, price: drawing.points[0].price, points });
    }
  }

  // --- Çizim (series primitive) ------------------------------------------------

  function drawAll(context, width) {
    for (const shape of shapes) {
      const selected = shape.id === state.selected || shape.id === '__onizleme';
      context.save();
      context.strokeStyle = shape.color;
      context.lineWidth = selected ? 2.5 : 2;
      context.beginPath();
      if (shape.type === 'yatay') {
        context.moveTo(0, shape.points[0].y);
        context.lineTo(width, shape.points[0].y);
      } else {
        context.moveTo(shape.points[0].x, shape.points[0].y);
        context.lineTo(shape.points[1].x, shape.points[1].y);
      }
      context.stroke();
      if (selected && shape.type === 'trend') {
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
      draw: (target) => target.useMediaCoordinateSpace(({ context, mediaSize }) => drawAll(context, mediaSize.width)),
    }),
  };

  function axisViews() {
    return shapes.filter((shape) => shape.type === 'yatay').map((shape) => ({
      coordinate: () => shape.points[0].y,
      text: () => formatPrice(shape.price),
      textColor: () => '#0b0b0b',
      backColor: () => shape.color,
      visible: () => true,
      tickVisible: () => true,
    }));
  }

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
      const hit = hitTest(shapes, x, y, TOLERANCE);
      if (!hit) return null;
      const cursorStyle = state.locked ? 'default' : (hit.part === 'body' ? 'move' : 'pointer');
      return { cursorStyle, externalId: hit.id, zOrder: 'top' };
    },
  });

  // --- Durum ve kayıt ----------------------------------------------------------

  function updateDataset() {
    container.dataset.cizimSayisi = String(state.drawings.length);
    container.dataset.seciliCizim = state.selected ?? '';
    container.dataset.cizimAraci = state.tool;
    container.dataset.cizimlerGizli = String(state.hidden);
  }

  function refresh() {
    updateDataset();
    requestUpdate();
  }

  function save() {
    const symbol = state.symbol;
    const payload = state.drawings.map(({ id, type, color, points }) => ({ id, type, color, points }));
    refresh();
    saving = saving
      .then(() => saveDrawings(symbol, payload))
      .then(() => { delete container.dataset.cizimHatasi; })
      .catch((error) => { container.dataset.cizimHatasi = error.message; });
  }

  async function load(symbol) {
    const token = ++state.loadToken;
    state.drawings = [];
    state.selected = null;
    state.pending = null;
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

  // --- Araçlar -----------------------------------------------------------------

  const toolButtons = [...document.querySelectorAll('#cizim-araclari [data-arac]')];
  const lockButton = document.getElementById('cizim-kilit');
  const hideButton = document.getElementById('cizim-gizle');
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
    refresh();
  }

  function renderToggles() {
    lockButton.setAttribute('aria-pressed', String(state.locked));
    lockButton.title = state.locked ? 'Çizimlerin kilidini aç' : 'Çizimleri kilitle';
    hideButton.setAttribute('aria-pressed', String(state.hidden));
    hideButton.title = state.hidden ? 'Çizimleri göster' : 'Çizimleri gizle';
  }

  function resetClear() {
    clearTimeout(clearTimer);
    delete clearButton.dataset.onay;
    clearButton.title = 'Bütün çizimleri sil (iki kez bas)';
  }

  for (const button of toolButtons) button.addEventListener('click', () => setTool(button.dataset.arac));
  lockButton.addEventListener('click', () => {
    state.locked = !state.locked;
    writeSettings({ locked: state.locked, hidden: state.hidden });
    renderToggles();
    refresh();
  });
  hideButton.addEventListener('click', () => {
    state.hidden = !state.hidden;
    if (state.hidden) state.selected = null;
    writeSettings({ locked: state.locked, hidden: state.hidden });
    renderToggles();
    refresh();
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
    if (isTyping(document.activeElement)) document.activeElement.blur();
  }

  function toolClick(position) {
    const point = fromScreen(position.x, position.y);
    if (!point) return;
    if (state.tool === 'yatay') {
      add({ id: newId(), type: 'yatay', color: COLORS.yatay, points: [point] });
      setTool('imlec');
      return;
    }
    if (!state.pending) {
      state.pending = { points: [point], preview: point };
      requestUpdate();
      return;
    }
    const first = state.pending.points[0];
    if (first.time === point.time && Math.abs(first.price - point.price) < 1e-12) return; // aynı yere ikinci tıklama
    state.pending = null;
    add({ id: newId(), type: 'trend', color: COLORS.trend, points: [first, point] });
    setTool('imlec');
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
    const hit = state.hidden ? null : hitTest(shapes, position.x, position.y, TOLERANCE);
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

  container.addEventListener('pointermove', (event) => {
    if (!state.pending) return;
    const point = fromScreen(local(event).x, local(event).y);
    if (!point) return;
    state.pending.preview = point;
    requestUpdate();
  });

  document.addEventListener('keydown', (event) => {
    if (isTyping(event.target)) return;
    if (event.key === 'Escape') {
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
      if (symbol !== state.symbol) {
        state.symbol = symbol;
        load(symbol);
      }
      requestUpdate();
    },
  };
}
