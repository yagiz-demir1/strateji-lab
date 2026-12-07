// Parametre taraması sekmesi (G-116): editördeki stratejinin parametreleri bir ızgarada denenir.
// Sonuç: kombinasyon tablosu, en iyinin şans eseri olma olasılığını gösteren deflated Sharpe ve kayan pencere
// (her yıl, önceki 3 yılda en iyi olan parametreyle ölçülür). Sadece geliştirme dönemi; her kombinasyon bir deneme.

import { postStrategySweep } from './api.js';
import { percent, decimal, tone, isoDay } from './format.js';
import { $, element, card, statRow } from './dom.js';
import { getAssumptions, assumptionsLabel } from './assumptions.js';
import { parseGrid, suggestGrid, comboCount } from './sweep-grid.js';

const DSR_GOOD = 0.95; // araştırma ajanıyla aynı eşik: bunun üstü şansla açıklanması zor
const MAX_COMBOS = 200;

const sweep = { getCode: () => '', getCost: () => 10, getSymbol: () => '', running: false };

function setStatus(text, state) {
  const status = $('param-durum');
  status.textContent = text;
  status.dataset.durum = state;
}

function paramsText(params) {
  return Object.entries(params).map(([name, value]) => `${name}=${value}`).join(', ');
}

/** Sekme açılınca: ızgara alanı boşsa koddaki parametrelerden öneri yazılır. */
export function showSweepTab() {
  const input = $('param-izgara');
  if (input.value.trim() === '') input.value = suggestGrid(sweep.getCode());
}

function renderSummary(result, costBps) {
  $('param-baslik').textContent = `${result.name} · ${result.symbol} · Geliştirme dönemi `
    + `${isoDay(result.start)} – ${isoDay(result.end)} · ${result.assumptions?.costs === 'market' ? '' : `${costBps} bps · `}${assumptionsLabel(result.assumptions)} · günlük`;
  const working = result.combos.filter((combo) => !combo.error).length;
  const dsr = result.deflated_sharpe;
  const dsrTone = dsr === null ? '' : (dsr >= DSR_GOOD ? 'yukari' : (dsr < 0.5 ? 'asagi' : ''));
  const walk = result.walk_forward;
  $('param-ozet').replaceChildren(
    card('En iyi Sharpe', decimal(result.best.sharpe)),
    card('Al-tut Sharpe', decimal(result.benchmark.sharpe)),
    card('Deflated Sharpe', decimal(dsr), dsrTone),
    card('Çalışan kombinasyon', `${working} / ${result.combos.length}`),
    card('Kayan pencere getirisi', walk ? percent(walk.oos_total_return, true) : '–', walk ? tone(walk.oos_total_return) : ''),
    card("Al-tut'tan iyi yıl", walk ? `${walk.beat} / ${walk.count}` : '–',
      walk ? (walk.beat * 2 > walk.count ? 'yukari' : (walk.beat * 2 < walk.count ? 'asagi' : '')) : ''),
  );
  if (result.real) { // G-122: en iyi kombinasyonun enflasyondan arındırılmış getirisi (veri varsa)
    const { real } = result;
    $('param-ozet').append(statRow([
      ['En iyi (reel)', percent(real.best_total_return, true), tone(real.best_total_return)], // kısa: sütun dar
      ['Reel al-tut', percent(real.benchmark_total_return, true), tone(real.benchmark_total_return)],
      ['Enflasyon', percent(real.inflation, true)],
    ]));
  }
}

function renderNotes(result) {
  const notes = [];
  if (result.lookahead) {
    notes.push(element('p', 'uyari-kutusu ciddi', 'Uyarı: strateji gelecekteki veriye bakıyor (ör. shift(-1)); bu sonuçlar geçersizdir.'));
  }
  for (const text of result.notes ?? []) notes.push(element('p', 'not', text));
  if (result.assumptions?.cash === 'rate') {
    notes.push(element('p', 'not', 'Nakit faizli: pozisyonda olmayan para faiz kazanır; Sharpe oranları faizin üstündeki getiriyle ölçüldü.'));
  }
  notes.push(element('p', 'not', `En iyi: ${paramsText(result.best.params)}. Bu, ${result.combos.length} denemenin en iyisi; `
    + 'çok deneme yapınca biri şansla iyi çıkar.'));
  if (result.deflated_sharpe !== null) {
    notes.push(element('p', 'not', `Deflated Sharpe ${decimal(result.deflated_sharpe)}: deneme sayısı hesaba katılınca en iyi `
      + `sonucun gerçek olma olasılığı. ${decimal(DSR_GOOD)} ve üstü güçlü; altı şansla açıklanabilir.`));
  }
  const walk = result.walk_forward;
  if (walk) {
    notes.push(element('p', 'not', `Kayan pencere: her yıl, önceki 3 yılda en iyi Sharpe'ı veren parametreyle ölçüldü. `
      + `Toplam ${percent(walk.oos_total_return, true)} (al-tut ${percent(walk.oos_bench_return, true)}); `
      + `${walk.count} yılda ${walk.distinct_params} farklı parametre seçildi`
      + `${walk.distinct_params > Math.ceil(walk.count / 2) ? ' (parametre yıldan yıla değişiyor: kararsız)' : ''}.`));
    const list = element('ul', 'pencere-listesi');
    for (const window of walk.windows) {
      list.append(element('li', window.beat ? 'iyi' : '', `${window.test_start.slice(0, 4)}: ${paramsText(window.params)} → `
        + `${percent(window.test_return, true)} (al-tut ${percent(window.bench_return, true)})`));
    }
    notes.push(list);
  }
  notes.push(element('p', 'not', `Final dönemi (${isoDay(result.cutoff)} ve sonrası) taramada kullanılmadı. `
    + `Ekrandan yapılan geliştirme denemesi: ${result.trials}.`));
  $('param-notlar').replaceChildren(...notes);
}

function renderTable(result) {
  const names = Object.keys(result.best.params);
  const head = element('tr');
  head.append(...names.map((name) => element('th', '', name)), element('th', '', 'Getiri'), element('th', '', 'Sharpe'),
    element('th', '', 'Düşüş'), element('th', '', 'İşlem'));
  const rows = result.combos.map((combo) => {
    const tr = element('tr');
    tr.append(...names.map((name) => element('td', '', String(combo.params[name] ?? '–'))));
    if (combo.error) {
      tr.dataset.hata = '1';
      const cell = element('td', 'soluk-not', `Hata: ${combo.error}`);
      cell.colSpan = 4;
      tr.append(cell);
      return tr;
    }
    tr.dataset.sharpe = String(combo.sharpe);
    tr.append(
      element('td', tone(combo.total_return), percent(combo.total_return, true)),
      element('td', combo.sharpe > result.benchmark.sharpe ? 'iyi' : '', decimal(combo.sharpe)),
      element('td', combo.max_drawdown < 0 ? 'asagi' : '', percent(combo.max_drawdown)),
      element('td', '', String(combo.trades)),
    );
    return tr;
  });
  const table = $('param-tablosu');
  table.querySelector('thead').replaceChildren(head);
  table.querySelector('tbody').replaceChildren(...rows);
}

function clearResult(message) {
  $('param-baslik').textContent = '';
  $('param-ozet').replaceChildren();
  $('param-notlar').replaceChildren();
  const cell = element('td', 'soluk-not', message);
  const row = element('tr');
  row.append(cell);
  $('param-tablosu').querySelector('thead').replaceChildren();
  $('param-tablosu').querySelector('tbody').replaceChildren(row);
}

async function run() {
  if (sweep.running) return;
  const { grid, error } = parseGrid($('param-izgara').value);
  if (error) {
    setStatus(error, 'hata');
    return;
  }
  const count = comboCount(grid);
  if (count > MAX_COMBOS) {
    setStatus(`Tarama en fazla ${MAX_COMBOS} kombinasyonla yapılır (${count} çıktı); ızgarayı küçült.`, 'hata');
    return;
  }
  const costBps = sweep.getCost();
  const button = $('param-tara');
  sweep.running = true;
  button.disabled = true;
  setStatus(`${count} kombinasyon deneniyor…`, 'calisiyor');
  try {
    const result = await postStrategySweep({
      code: sweep.getCode(), symbol: sweep.getSymbol(), grid, cost_bps: costBps, assumptions: getAssumptions(),
    });
    renderSummary(result, costBps);
    renderNotes(result);
    renderTable(result);
    $('param-aciklama').hidden = true; // sonuç gelince yer açılır; aynı bilgi notlarda var
    setStatus('', 'tamam');
  } catch (failure) {
    clearResult('Tarama yapılamadı.');
    setStatus(failure.message, 'hata');
  } finally {
    sweep.running = false;
    button.disabled = false;
  }
}

/** getCode(): editördeki kod; getCost(): işlem maliyeti (bps); getSymbol(): grafikteki sembol. */
export function setupSweep({ getCode, getCost, getSymbol }) {
  Object.assign(sweep, { getCode, getCost, getSymbol });
  $('param-tara').addEventListener('click', run);
  $('param-izgara').addEventListener('keydown', (event) => { if (event.key === 'Enter') run(); });
  $('param-oner').addEventListener('click', () => { $('param-izgara').value = suggestGrid(sweep.getCode()); });
}
