// Parametre taraması sekmesi (G-116): editördeki stratejinin parametreleri bir ızgarada denenir.
// Sonuç: kombinasyon tablosu, en iyinin şans eseri olma olasılığını gösteren deflated Sharpe ve kayan pencere
// (her yıl, önceki 3 yılda en iyi olan parametreyle ölçülür). Sadece geliştirme dönemi; her kombinasyon bir deneme.
// G-137: sağlamlık haritası: en iyi ayarın komşu değerlerde de çalışıp çalışmadığı (skor, ısı haritası).

import { postStrategySweep } from './api.js';
import { percent, decimal, tone, isoDay } from './format.js';
import { $, element, card, statRow } from './dom.js';
import { getAssumptions, assumptionsLabel } from './assumptions.js';
import { parseGrid, suggestGrid, neighborGrid, comboCount, heatLevel } from './sweep-grid.js';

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
  const robust = result.robustness;
  if (robust) { // G-137
    const robustTone = { 'sağlam': 'yukari', 'kırılgan': 'asagi' }[robust.label] ?? '';
    $('param-ozet').append(card('Sağlamlık', robust.score === null ? '–' : `${robust.score} · ${robust.label}`, robustTone));
  }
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
  notes.push(...robustnessNotes(result.robustness));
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

function robustnessNotes(robust) {
  if (!robust) return [];
  const { best, plateau } = robust;
  const notes = [];
  if (robust.score === null) {
    notes.push(element('p', 'not', 'Sağlamlık ölçülemedi: en iyinin komşusu yok. Bir parametreye en az 2 değer ver (ör. "Komşular").'));
  } else {
    notes.push(element('p', robust.label === 'kırılgan' ? 'uyari-kutusu' : 'not',
      `Sağlamlık ${robust.score}/100 (${robust.label}): en iyi ayarın ${best.neighbors} komşusu en iyinin Sharpe'ının `
      + `ortalama %${robust.score}'ini koruyor (komşu ortalaması ${decimal(best.neighbor_mean)}, en kötüsü `
      + `${decimal(best.neighbor_min)}; en iyi ${decimal(best.sharpe)}). Bir adım yanında çalışmayan ayar büyük olasılıkla `
      + 'geçmişe uydurulmuştur. 70 ve üstü sağlam, 40 altı kırılgan.'));
  }
  if (paramsText(plateau.params) !== paramsText(best.params)) {
    notes.push(element('p', 'not', `Sağlam bölgenin ortası: ${paramsText(plateau.params)} (Sharpe ${decimal(plateau.sharpe)}, `
      + `çevresiyle ortalama ${decimal(plateau.neighborhood_mean)}). Tek bir tepe yerine bunu seçmek uydurma riskini azaltır.`));
  }
  if (best.edge) {
    notes.push(element('p', 'not', 'En iyi ayar ızgaranın kenarında: öte tarafı denenmedi; ızgarayı o yöne genişletip tekrar tara.'));
  }
  const beat = robust.beat_share === null ? '' : `, %${Math.round(robust.beat_share * 100)}'i al-tut'un Sharpe'ını geçti`;
  notes.push(element('p', 'not', `Kombinasyonların %${Math.round(robust.positive_share * 100)}'inde Sharpe 0'ın üstünde${beat}.`));
  return notes;
}

function heatTable(map, best, plateau) {
  const table = element('table', 'harita-tablosu');
  const head = element('tr');
  head.append(element('th', '', map.y ? `${map.y} ↓  ${map.x} →` : map.x), ...map.x_values.map((value) => element('th', '', String(value))));
  table.append(head);
  const rowValues = map.y ? map.y_values : [null];
  map.sharpe.forEach((row, i) => {
    const tr = element('tr');
    tr.append(element('th', '', map.y ? String(rowValues[i]) : 'Sharpe'));
    row.forEach((value, j) => {
      const td = element('td', heatLevel(value, best.sharpe), value === null ? '–' : decimal(value));
      const at = { ...map.fixed, [map.x]: map.x_values[j], ...(map.y ? { [map.y]: rowValues[i] } : {}) };
      if (paramsText(sortKeys(at)) === paramsText(sortKeys(best.params))) td.dataset.enIyi = '1';
      if (paramsText(sortKeys(at)) === paramsText(sortKeys(plateau.params))) td.dataset.saglam = '1';
      tr.append(td);
    });
    table.append(tr);
  });
  return table;
}

function sortKeys(params) {
  return Object.fromEntries(Object.entries(params).sort(([a], [b]) => a.localeCompare(b)));
}

function renderHeatmap(result) {
  const box = $('param-harita');
  const robust = result.robustness;
  if (!robust || robust.heatmaps.length === 0) {
    box.replaceChildren();
    box.hidden = true;
    return;
  }
  const title = element('div', 'harita-baslik', 'Sağlamlık haritası (Sharpe)');
  const holder = element('div');
  const legend = element('p', 'harita-aciklama');
  const show = (index) => {
    const map = robust.heatmaps[index];
    holder.replaceChildren(heatTable(map, robust.best, robust.plateau));
    const fixed = Object.keys(map.fixed).length ? ` Sabit: ${paramsText(map.fixed)} (en iyinin değeri).` : '';
    const marked = holder.querySelector('td[data-saglam]') ? '; ◆: sağlam bölge ortası' : '';
    legend.textContent = "Koyu yeşil: en iyinin Sharpe'ının %70'i ve üstü; açık: %40–70; soluk: %40 altı; kırmızı: "
      + `kaybettiriyor; – : denenmedi ya da hata. Çerçeve: en iyi${marked}.${fixed}`;
  };
  if (robust.heatmaps.length > 1) { // 3–4 parametrede eksen çifti seçilir
    const select = element('select', 'kucuk-kontrol');
    select.id = 'param-harita-eksen';
    select.setAttribute('aria-label', 'Haritanın eksenleri');
    robust.heatmaps.forEach((map, i) => select.append(new Option(`${map.x} × ${map.y}`, String(i))));
    select.addEventListener('change', () => show(Number(select.value)));
    title.append(select);
  }
  show(0);
  box.replaceChildren(title, holder, legend);
  box.hidden = false;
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
  $('param-harita').replaceChildren();
  $('param-harita').hidden = true;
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
    renderHeatmap(result);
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
  $('param-komsu').addEventListener('click', () => { $('param-izgara').value = neighborGrid(sweep.getCode()); });
}
