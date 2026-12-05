// Toplu test sekmesi (G-108): editördeki Python stratejisi seçilen listenin her sembolünde ayrı ayrı test edilir.
// Sonuç: özet kartları (kaç sembolde al-tut'tan iyi, medyan Sharpe, eşit ağırlıklı portföy) ve sembol tablosu.
// Sadece geliştirme dönemi (final testi tek sembolde yapılır); her sembol bir deneme sayılır.

import { fetchUniverses, postStrategyBatch } from './api.js';

const UNIVERSE_KEY = 'stratlab.toplu.evren';
const DEFAULT_UNIVERSE = 'BIST30';

const $ = (id) => document.getElementById(id);
const percentFormat = new Intl.NumberFormat('tr-TR', { style: 'percent', minimumFractionDigits: 1, maximumFractionDigits: 1 });
const decimalFormat = new Intl.NumberFormat('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

const batch = { getCode: () => '', getCost: () => 10, onOpenSymbol: () => {}, universesLoaded: false, running: false };

function isMissing(value) {
  return value === null || value === undefined || Number.isNaN(value);
}

function percent(value, signed = false) {
  if (isMissing(value)) return '–';
  const text = percentFormat.format(value);
  return signed && value > 0 ? `+${text}` : text;
}

function decimal(value) {
  return isMissing(value) ? '–' : decimalFormat.format(value);
}

function tone(value) {
  if (isMissing(value) || value === 0) return '';
  return value > 0 ? 'yukari' : 'asagi';
}

function isoDay(text) {
  const [year, month, day] = text.split('-');
  return `${day}.${month}.${year}`;
}

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function card(label, value, className = '') {
  const node = element('div', 'kart');
  node.append(element('span', 'etiket', label), element('span', `deger ${className}`.trim(), value));
  return node;
}

function setStatus(text, state) {
  const status = $('toplu-durum');
  status.textContent = text;
  status.dataset.durum = state;
}

/** Sekme açılınca çağrılır: liste seçenekleri bir kez yüklenir (hata olursa sonraki açılışta yeniden denenir). */
export async function showBatchTab() {
  if (batch.universesLoaded) return;
  const select = $('toplu-evren');
  let universes;
  try {
    universes = await fetchUniverses();
  } catch (error) {
    setStatus(`Listeler okunamadı: ${error.message}`, 'hata');
    return;
  }
  let saved = null;
  try { saved = localStorage.getItem(UNIVERSE_KEY); } catch { /* saklama kapalı: varsayılan liste */ }
  select.replaceChildren(...universes.map((universe) => {
    const option = new Option(`${universe.name} (${universe.count})`, universe.name);
    option.disabled = universe.count === 0;
    return option;
  }));
  const names = universes.filter((universe) => universe.count > 0).map((universe) => universe.name);
  select.value = names.includes(saved) ? saved : (names.includes(DEFAULT_UNIVERSE) ? DEFAULT_UNIVERSE : names[0] ?? '');
  batch.universesLoaded = true;
}

function renderSummary(result, costBps) {
  const { summary } = result;
  $('toplu-baslik').textContent = `${result.name} · ${result.universe} · Geliştirme dönemi `
    + `${isoDay(result.start)} – ${isoDay(result.end)} · ${costBps} bps · günlük`;
  const beatTone = summary.beat * 2 > summary.tested ? 'yukari' : (summary.beat * 2 < summary.tested ? 'asagi' : '');
  $('toplu-ozet').replaceChildren(
    card("Al-tut'tan iyi", `${summary.beat} / ${summary.tested}`, beatTone),
    card('Medyan Sharpe', decimal(summary.median_sharpe)),
    card('Al-tut medyanı', decimal(summary.median_bench_sharpe)),
    card('Portföy getirisi', percent(summary.portfolio.total_return, true), tone(summary.portfolio.total_return)),
    card('Portföy Sharpe', decimal(summary.portfolio.sharpe)),
    card('Al-tut portföyü', percent(summary.benchmark.total_return, true), tone(summary.benchmark.total_return)),
  );
}

function renderNotes(result) {
  const notes = [];
  if (result.lookahead) {
    notes.push(element('p', 'uyari-kutusu ciddi', 'Uyarı: strateji gelecekteki veriye bakıyor (ör. shift(-1)); bu sonuçlar geçersizdir.'));
  }
  const errors = Object.entries(result.errors);
  if (errors.length) {
    notes.push(element('p', 'uyari-kutusu', `Hata veren semboller: ${errors.map(([symbol, text]) => `${symbol} (${text})`).join('; ')}`));
  }
  if (result.failed.length) {
    notes.push(element('p', 'not', `Geliştirme döneminde verisi olmayan semboller: ${result.failed.join(', ')}`));
  }
  notes.push(
    element('p', 'not', '"Al-tut\'tan iyi": Sharpe oranı o sembolü alıp tutmaktan yüksek. Portföy: her gün pozisyondaki '
      + 'sembollere eşit pay; al-tut portföyü: bütün sembollere eşit pay.'),
    element('p', 'not', `Final dönemi (${isoDay(result.cutoff)} ve sonrası) bu testte kullanılmadı. Ekrandan yapılan `
      + `geliştirme denemesi: ${result.trials}. Deneme arttıkça şans eseri iyi sonuç bulma olasılığı artar.`),
  );
  $('toplu-notlar').replaceChildren(...notes);
}

function renderTable(result) {
  const rows = result.rows.map((row) => {
    const tr = element('tr');
    tr.dataset.sembol = row.symbol;
    tr.dataset.sharpe = String(row.sharpe ?? '');
    tr.title = `${row.symbol} grafiğini aç`;
    tr.append(
      element('td', '', row.symbol),
      element('td', '', row.name),
      element('td', tone(row.total_return), percent(row.total_return, true)),
      element('td', tone(row.bench_total_return), percent(row.bench_total_return, true)),
      element('td', row.beat ? 'iyi' : '', decimal(row.sharpe)),
      element('td', '', decimal(row.bench_sharpe)),
      element('td', row.max_drawdown < 0 ? 'asagi' : '', percent(row.max_drawdown)),
      element('td', '', String(row.trades)),
    );
    tr.addEventListener('click', () => batch.onOpenSymbol(row.symbol));
    return tr;
  });
  $('toplu-tablosu').querySelector('tbody').replaceChildren(...rows);
}

function clearResult(message) {
  $('toplu-baslik').textContent = '';
  $('toplu-ozet').replaceChildren();
  $('toplu-notlar').replaceChildren();
  const cell = element('td', 'soluk-not', message);
  cell.colSpan = 8;
  const row = element('tr');
  row.append(cell);
  $('toplu-tablosu').querySelector('tbody').replaceChildren(row);
}

async function run() {
  if (batch.running) return;
  const universe = $('toplu-evren').value;
  if (!universe) {
    setStatus('Önce bir liste seç.', 'hata');
    return;
  }
  const costBps = batch.getCost();
  const button = $('toplu-test-et');
  batch.running = true;
  button.disabled = true;
  setStatus('Toplu test çalışıyor… (ilk seferde listedeki sembollerin verisi indirilir)', 'calisiyor');
  try {
    const result = await postStrategyBatch(batch.getCode(), universe, costBps);
    try { localStorage.setItem(UNIVERSE_KEY, universe); } catch { /* saklama kapalı */ }
    renderSummary(result, costBps);
    renderNotes(result);
    renderTable(result);
    $('toplu-aciklama').hidden = true; // sonuç gelince yer açılır; aynı bilgi notlarda ve başlıkta var
    setStatus('', 'tamam');
  } catch (error) {
    clearResult('Toplu test yapılamadı.');
    setStatus(error.message, 'hata');
  } finally {
    batch.running = false;
    button.disabled = false;
  }
}

/** getCode(): editördeki kod; getCost(): işlem maliyeti (bps); onOpenSymbol(sembol): satıra tıklanınca. */
export function setupBatchTest({ getCode, getCost, onOpenSymbol }) {
  Object.assign(batch, { getCode, getCost, onOpenSymbol: onOpenSymbol ?? (() => {}) });
  $('toplu-test-et').addEventListener('click', run);
}
