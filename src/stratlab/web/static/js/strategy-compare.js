// Strateji karşılaştırması (G-131): seçilen stratejiler aynı listede sırayla toplu test edilir (POST
// /api/strategy/batch; her biri Geçmiş'e yazılır, her strateji × sembol bir deneme sayılır). Sonuç strateji × sembol
// tablosudur: hücre = stratejinin Sharpe'ı − al-tut Sharpe'ı. Eski Streamlit karşılaştırma sayfasının karşılığı.

import { fetchSavedStrategies, fetchSavedStrategy, fetchStrategyTemplates, postStrategyBatch } from './api.js';
import { decimal, isoDay, percent, tone } from './format.js';
import { $, card, element } from './dom.js';
import { getAssumptions, assumptionsLabel } from './assumptions.js';

const MAX_STRATEGIES = 8;
const compare = { getCode: () => '', getCost: () => 10, onOpenSymbol: () => {}, running: false };

function setStatus(text, state) {
  const status = $('toplu-durum');
  status.textContent = text;
  status.dataset.durum = state;
}

function option(value, label, checked = false) {
  const row = element('label');
  const box = element('input');
  box.type = 'checkbox';
  box.value = value;
  box.checked = checked;
  row.append(box, document.createTextNode(label));
  return row;
}

async function openDialog() {
  const error = $('karsilastir-hata');
  error.textContent = '';
  let templates = [];
  let saved = [];
  try {
    [templates, saved] = await Promise.all([fetchStrategyTemplates(), fetchSavedStrategies()]);
  } catch (problem) {
    error.textContent = `Stratejiler okunamadı: ${problem.message}`;
  }
  const items = [option('editor', 'Editördeki kod', true)];
  items.push(element('div', 'grup-basligi', 'Hazır stratejiler'));
  items.push(...templates.map((item, index) => option(`hazir:${item.key}`, item.title, index < 2)));
  if (saved.length) {
    items.push(element('div', 'grup-basligi', 'Kayıtlı stratejilerim'));
    items.push(...saved.map((item) => option(`kayitli:${item.file}`, item.name)));
  }
  compare.templates = templates;
  $('karsilastir-secenekleri').replaceChildren(...items);
  $('karsilastir-penceresi').showModal();
}

async function codeFor(value) {
  if (value === 'editor') return compare.getCode();
  if (value.startsWith('hazir:')) return compare.templates.find((item) => `hazir:${item.key}` === value).code;
  return (await fetchSavedStrategy(value.slice('kayitli:'.length))).code;
}

function renderMatrix(universe, results) {
  const table = $('karsilastirma-matrisi');
  const head = element('tr');
  head.append(element('th', '', 'Sembol'), element('th', '', 'Ad'));
  for (const result of results) {
    const th = element('th', '', result.name);
    const params = Object.entries(result.params ?? {}).map(([key, value]) => `${key}=${value}`).join(', ');
    if (params) th.append(element('span', 'alt-satir', params)); // aynı adlı iki strateji ayırt edilsin
    th.append(element('span', 'alt-satir', `al-tut'tan iyi ${result.summary.beat}/${result.summary.tested}`));
    head.append(th);
  }
  const thead = element('thead');
  thead.append(head);
  // Satırlar: listenin bütün sembolleri (bir stratejide hata veren sembol o hücrede "–").
  const symbols = new Map();
  for (const result of results) for (const row of result.rows) if (!symbols.has(row.symbol)) symbols.set(row.symbol, row.name);
  const tbody = element('tbody');
  for (const [symbol, name] of symbols) {
    const tr = element('tr');
    tr.dataset.sembol = symbol;
    tr.title = `${symbol} grafiğini aç`;
    tr.addEventListener('click', () => compare.onOpenSymbol(symbol));
    tr.append(element('td', '', symbol), element('td', '', name));
    const diffs = results.map((result) => {
      const row = result.rows.find((item) => item.symbol === symbol);
      return row && row.sharpe !== null && row.bench_sharpe !== null ? { row, diff: row.sharpe - row.bench_sharpe } : { row };
    });
    const best = Math.max(...diffs.map((item) => item.diff ?? -Infinity));
    for (const item of diffs) {
      const cell = element('td', item.diff === undefined ? '' : tone(item.diff), item.diff === undefined ? '–' : decimal(item.diff, true));
      if (item.diff !== undefined && item.diff === best && results.length > 1) cell.classList.add('en-iyi');
      if (item.row) cell.title = `Getiri ${percent(item.row.total_return, true)} (al-tut ${percent(item.row.bench_total_return, true)}), Sharpe ${decimal(item.row.sharpe)}`;
      tr.append(cell);
    }
    tbody.append(tr);
  }
  table.replaceChildren(thead, tbody);
  table.hidden = false;
  $('toplu-tablosu').hidden = true;
  const first = results[0];
  $('toplu-baslik').textContent = `Karşılaştırma · ${universe} · Geliştirme dönemi ${isoDay(first.start)} – ${isoDay(first.end)} · `
    + `${compare.getCost()} bps · ${assumptionsLabel(first.assumptions)} · günlük`;
  $('toplu-ozet').replaceChildren(...results.map((result) => card(result.name,
    `${result.summary.beat}/${result.summary.tested} · ${percent(result.summary.portfolio.total_return, true)}`,
    tone(result.summary.portfolio.total_return))));
  const last = results[results.length - 1];
  $('toplu-notlar').replaceChildren(
    element('p', 'not', 'Hücre: stratejinin Sharpe\'ı eksi o sembolü alıp tutmanın Sharpe\'ı (pozitif: al-tut\'tan iyi); altı çizili: '
      + 'o sembolde en iyisi. Kartlar: al-tut\'tan iyi olduğu sembol sayısı ve eşit ağırlıklı portföy getirisi.'),
    element('p', 'not', `Her stratejinin portföy özeti Geçmiş sayfasına yazıldı. Final dönemi (${isoDay(last.cutoff)} ve sonrası) `
      + `kullanılmadı. Ekrandan yapılan geliştirme denemesi: ${last.trials}; deneme arttıkça şans eseri iyi sonuç bulma olasılığı artar.`),
    ...(results.some((result) => result.lookahead)
      ? [element('p', 'uyari-kutusu ciddi', 'Uyarı: en az bir strateji gelecekteki veriye bakıyor; onun sonuçları geçersizdir.')] : []),
  );
}

async function run(event) {
  event.preventDefault();
  if (compare.running) return;
  const values = [...$('karsilastir-secenekleri').querySelectorAll('input:checked')].map((box) => box.value);
  const error = $('karsilastir-hata');
  if (values.length < 2) {
    error.textContent = 'En az iki strateji seç.';
    return;
  }
  if (values.length > MAX_STRATEGIES) {
    error.textContent = `En çok ${MAX_STRATEGIES} strateji seçilebilir.`;
    return;
  }
  const universe = $('toplu-evren').value;
  if (!universe) {
    error.textContent = 'Önce Toplu test sekmesinde bir liste seç.';
    return;
  }
  $('karsilastir-penceresi').close();
  compare.running = true;
  const buttons = [$('toplu-karsilastir'), $('toplu-test-et')];
  for (const button of buttons) button.disabled = true;
  const results = [];
  try {
    for (const [index, value] of values.entries()) {
      setStatus(`${index + 1}/${values.length}: ${universe} listesinde test ediliyor…`, 'calisiyor');
      results.push(await postStrategyBatch(await codeFor(value), universe, compare.getCost(), getAssumptions()));
    }
    renderMatrix(universe, results);
    setStatus(`${results.length} strateji karşılaştırıldı.`, 'tamam');
  } catch (problem) {
    if (results.length >= 2) renderMatrix(universe, results);
    setStatus(`${results.length + 1}. strateji test edilemedi: ${problem.message}`, 'hata');
  } finally {
    compare.running = false;
    for (const button of buttons) button.disabled = false;
  }
}

export function setupStrategyCompare({ getCode, getCost, onOpenSymbol }) {
  Object.assign(compare, { getCode, getCost, onOpenSymbol });
  $('toplu-karsilastir').addEventListener('click', openDialog);
  $('karsilastir-formu').addEventListener('submit', run);
  $('karsilastir-iptal').addEventListener('click', () => $('karsilastir-penceresi').close());
}
