// Grafikteki göstergeler (G-081) ve gösterge ayarları penceresi (G-104). G-110'da app.js'den ayrıldı.
// Göstergeler state.indicators'ta durur; seçim tarayıcıda saklanır (vela.gostergeler).

import { HistogramSeries, LineSeries } from '../vendor/lightweight-charts.standalone.production.mjs';
import { formatPrice } from './format.js';
import { fetchIndicators, fetchIndicatorData } from './api.js';
import {
  alignToBars, indicatorLabel, paneLayout, defaultParams, validateParams, outputStyle, paramLabel, outputLabel,
  LINE_WIDTHS,
} from './indicators.js';
import { state } from './state.js';
import { $, span, setStatus } from './dom.js';

let chart = null; // setupIndicatorPanel verir

// --- Göstergeler (G-081) ----------------------------------------------------

export function renderIndicatorLegend(index) {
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

export async function addIndicator(name, params = null) {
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
  localStorage.setItem('vela.gostergeler', JSON.stringify(data));
}

export async function updateIndicators() {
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
        // Kendi göstergelerinde (06.12) çıktı adları ancak kod çalışınca bilinir: cevaptan alınır.
        if (Array.isArray(result.outputs)) ind.def.outputs = result.outputs;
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
      setStatus(ind.def.custom ? `${ind.def.title}: ${error.message}` : `${ind.def.title} verisi alınamadı.`, true);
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

  renderIndicatorMenu();

  window.addEventListener('keydown', (e) => { if (e.key === 'Escape') menu.style.display = 'none'; });
  document.addEventListener('click', (e) => {
    if (!e.target.closest('#gosterge-menusu') && !e.target.closest('#gostergeler')) menu.style.display = 'none';
  });
}

let openCustomEditor = null; // custom-indicators.js verir (06.12)

/** Menüdeki "Kendi göstergeni yaz" düğmesinin açacağı editör. */
export function setCustomEditorOpener(open) {
  openCustomEditor = open;
}

function renderIndicatorMenu() {
  const menu = $('gosterge-menusu');
  const item = (text, onClick, className = '') => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = className;
    b.textContent = text;
    b.onclick = () => {
      menu.style.display = 'none';
      onClick();
    };
    return b;
  };
  const defs = Array.from(state.indicatorDefs.values());
  const builtin = defs.filter((def) => !def.custom).map((def) => {
    const b = item(def.title, () => addIndicator(def.name));
    b.dataset.gosterge = def.name;
    return b;
  });
  const custom = defs.filter((def) => def.custom).map((def) => {
    const b = item(`★ ${def.title}`, () => addIndicator(def.name));
    b.dataset.gosterge = def.name;
    return b;
  });
  const divider = document.createElement('div');
  divider.className = 'menu-ayirici';
  const write = item('✎ Kendi göstergeni yaz…', () => openCustomEditor?.(), 'menu-ozel');
  write.id = 'gosterge-yaz';
  menu.replaceChildren(...builtin, divider, ...custom, write);
}

/** Gösterge tanımlarını yeniden okur (kendi göstergesi kaydedilince ya da silinince, 06.12). */
export async function reloadIndicatorDefs() {
  const list = await fetchIndicators().catch(() => null);
  if (!Array.isArray(list)) return;
  state.indicatorDefs = new Map(list.map((d) => [d.name, d]));
  for (const ind of [...state.indicators]) {
    if (!ind.def?.custom) continue;
    const def = state.indicatorDefs.get(ind.name);
    if (def) {
      ind.def = def;
      ind.data = null; // kod değişmiş olabilir
    } else {
      removeIndicator(ind.id); // silindi
    }
  }
  renderIndicatorMenu();
  await updateIndicators();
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

// --- Başlangıç ------------------------------------------------------------------

function restoreIndicators() {
  const saved = localStorage.getItem('vela.gostergeler');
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
}

/** Gösterge tanımlarını yükler, menüyü ve ayar penceresini kurar, tarayıcıda saklı seçimi geri getirir. */
export async function setupIndicatorPanel(mainChart) {
  chart = mainChart;
  const indicatorList = await fetchIndicators().catch(() => []);
  const indicatorArr = Array.isArray(indicatorList) ? indicatorList : [];
  state.indicatorDefs = new Map(indicatorArr.map((d) => [d.name, d]));
  setupIndicatorMenu();
  setupIndicatorSettings();
  restoreIndicators();
}
