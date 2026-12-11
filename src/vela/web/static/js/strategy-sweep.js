// Parametre taraması sekmesi (G-116): editördeki stratejinin parametreleri bir ızgarada denenir.
// Sonuç: kombinasyon tablosu, en iyinin şans eseri olma olasılığını gösteren deflated Sharpe ve kayan pencere
// (her yıl, önceki 3 yılda en iyi olan parametreyle ölçülür). Sadece geliştirme dönemi; her kombinasyon bir deneme.
// G-138: sağlamlık haritası: en iyi ayarın komşu değerlerde de çalışıp çalışmadığı (skor, ısı haritası).
// G-241: walk-forward ayarları (eğitim/test yılı, kayan ya da genişleyen pencere), birleşik test eğrisi, pencere
// tablosu, verim oranı ve olasılıklar. Ayarlar saklanır.

import { createChart, LineSeries } from '../vendor/lightweight-charts.standalone.production.mjs';
import { chartTheme, themedChart } from './theme.js';
import { t, locale } from './i18n.js';

import { postStrategySweep } from './api.js';
import { percent, decimal, tone, isoDay } from './format.js';
import { $, element, card, statRow } from './dom.js';
import { getAssumptions, assumptionsLabel } from './assumptions.js';
import { parseGrid, suggestGrid, neighborGrid, comboCount, heatLevel } from './sweep-grid.js';

const DSR_GOOD = 0.95; // araştırma ajanıyla aynı eşik: bunun üstü şansla açıklanması zor
const MAX_COMBOS = 200;

const WF_KEY = 'vela.walkforward'; // G-241: {train, test, mode}
const WF_GOOD = 0.5; // verim oranı: eğitimdeki yıllık getirinin en az yarısı testte de sürüyor (Pardo)
const STRATEGY_COLOR = '#2962ff';
const BENCHMARK_COLOR = '#8f8f8f';

const sweep = { getCode: () => '', getCost: () => 10, getSymbol: () => '', running: false, chart: null };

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
    + `${isoDay(result.start)} – ${isoDay(result.end)} · ${['market', 'liquidity'].includes(result.assumptions?.costs) ? '' : `${costBps} bps · `}${assumptionsLabel(result.assumptions)} · günlük`;
  const working = result.combos.filter((combo) => !combo.error).length;
  const dsr = result.deflated_sharpe;
  const dsrTone = dsr === null ? '' : (dsr >= DSR_GOOD ? 'yukari' : (dsr < 0.5 ? 'asagi' : ''));
  const walk = result.walk_forward;
  $('param-ozet').replaceChildren(
    card('En iyi Sharpe', decimal(result.best.sharpe)),
    card('Al-tut Sharpe', decimal(result.benchmark.sharpe)),
    card('Deflated Sharpe', decimal(dsr), dsrTone),
    card('Çalışan kombinasyon', `${working} / ${result.combos.length}`),
    card('Walk-forward getirisi', walk ? percent(walk.oos_total_return, true) : '–', walk ? tone(walk.oos_total_return) : ''),
    card("Al-tut'tan iyi pencere", walk ? `${walk.beat} / ${walk.count}` : '–',
      walk ? (walk.beat * 2 > walk.count ? 'yukari' : (walk.beat * 2 < walk.count ? 'asagi' : '')) : ''),
    card('Verim oranı', walk && walk.efficiency !== null ? decimal(walk.efficiency) : '–', efficiencyTone(walk)),
  );
  const robust = result.robustness;
  if (robust) { // G-138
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
  notes.push(...walkForwardNotes(result.walk_forward));
  notes.push(element('p', 'not', `Final dönemi (${isoDay(result.cutoff)} ve sonrası) taramada kullanılmadı. `
    + `Ekrandan yapılan geliştirme denemesi: ${result.trials}.`));
  $('param-notlar').replaceChildren(...notes);
}

function efficiencyTone(walk) {
  if (!walk || walk.efficiency === null) return '';
  if (walk.efficiency >= WF_GOOD) return 'yukari';
  return walk.efficiency < 0 ? 'asagi' : '';
}

function probability(value) {
  return value === null ? '–' : percent(value);
}

/** G-241: walk-forward özeti, verim oranı ve iki olasılık (sade dille). */
function walkForwardNotes(walk) {
  if (!walk) return [];
  const notes = [];
  const kind = walk.anchored ? 'Genişleyen pencere' : 'Kayan pencere';
  notes.push(element('p', 'not', `Walk-forward (${kind}, ${walk.train_years} yıl eğitim → ${walk.test_years} yıl test): `
    + `her test diliminde, hemen önceki eğitim diliminde en iyi Sharpe'ı veren parametre kullanıldı. Test dilimleri art arda: `
    + `${percent(walk.oos_total_return, true)} (yıllık ${percent(walk.oos_annual, true)}, Sharpe ${decimal(walk.oos_sharpe)}); `
    + `al-tut ${percent(walk.oos_bench_return, true)} (yıllık ${percent(walk.oos_bench_annual, true)}, Sharpe `
    + `${decimal(walk.oos_bench_sharpe)}).`));
  if (walk.efficiency === null) {
    notes.push(element('p', 'not', 'Verim oranı hesaplanamadı: seçilen parametreler eğitimde ortalama yıllık %1 bile kazandırmadı.'));
  } else {
    const verdict = walk.efficiency >= WF_GOOD ? 'eğitimdeki başarının çoğu testte de sürüyor'
      : (walk.efficiency < 0 ? 'testte kaybettiriyor: geçmişe uydurma olasılığı yüksek' : 'eğitimdeki başarı testte büyük ölçüde kayboluyor');
    notes.push(element('p', walk.efficiency < WF_GOOD ? 'uyari-kutusu' : 'not',
      `Verim oranı ${decimal(walk.efficiency)}: testteki yıllık getiri / eğitimdeki yıllık getiri. ${decimal(WF_GOOD)} ve üstü `
      + `kabul edilir; ${verdict}.`));
  }
  if (walk.beat_p !== null) {
    notes.push(element('p', 'not', `${walk.count} pencereden ${walk.beat} tanesinde al-tut'u geçti. Her pencere yazı-tura olsaydı `
      + `en az bu kadarını şansla geçme olasılığı ${probability(walk.beat_p)}.`));
  }
  if (walk.sharpe_p !== null) {
    notes.push(element('p', 'not', `Test dilimlerindeki Sharpe farkı (strateji − al-tut) `
      + `${decimal(walk.sharpe_diff)}; bu kadar farkın şansla çıkma olasılığı ${probability(walk.sharpe_p)}. `
      + '%5 altı: şansla açıklanması zor.'));
  }
  notes.push(element('p', 'not', `${walk.count} pencerede ${walk.distinct_params} farklı parametre seçildi`
    + `${walk.distinct_params > Math.ceil(walk.count / 2) ? ' (parametre pencereden pencereye değişiyor: kararsız)' : ''}.`));
  return notes;
}

function renderWalkForward(result) {
  const box = $('param-wf');
  const walk = result.walk_forward;
  if (!walk) {
    box.hidden = true;
    return;
  }
  box.hidden = false;
  const rows = walk.windows.map((window) => {
    const tr = element('tr', window.beat ? 'iyi' : '');
    tr.append(
      element('td', '', `${isoDay(window.test_start)} – ${isoDay(window.test_end)}`),
      element('td', '', paramsText(window.params)),
      element('td', '', decimal(window.train_sharpe)),
      element('td', window.test_sharpe < 0 ? 'asagi' : '', decimal(window.test_sharpe)),
      element('td', tone(window.test_return), percent(window.test_return, true)),
      element('td', '', percent(window.bench_return, true)),
    );
    return tr;
  });
  $('param-wf-tablosu').querySelector('tbody').replaceChildren(...rows);
  if (sweep.chart) sweep.chart.remove();
  const panelTheme = () => chartTheme({ background: '--panel' });
  sweep.chart = themedChart(createChart($('param-wf-grafigi'), {
    autoSize: true, ...panelTheme(), localization: { locale: locale(), priceFormatter: (value) => decimal(value) },
    timeScale: { ...panelTheme().timeScale, minBarSpacing: 0.05 }, // 15 yıllık günlük eğri de sığsın
  }), panelTheme);
  sweep.chart.addSeries(LineSeries, { color: BENCHMARK_COLOR, lineWidth: 1, title: t('Al-tut'), priceLineVisible: false })
    .setData(walk.bench_equity);
  sweep.chart.addSeries(LineSeries, { color: STRATEGY_COLOR, lineWidth: 2, title: t('Walk-forward') })
    .setData(walk.equity);
  const chart = sweep.chart;
  chart.timeScale().fitContent();
  requestAnimationFrame(() => { if (sweep.chart === chart) chart.timeScale().fitContent(); }); // kutu yeni açıldı: boyut sonra gelir
}

function walkForwardSettings() {
  return {
    train_years: Number($('param-egitim').value),
    test_years: Number($('param-test').value),
    anchored: $('param-pencere').value === 'genisleyen',
  };
}

function saveWalkForwardSettings() {
  const value = { train: $('param-egitim').value, test: $('param-test').value, mode: $('param-pencere').value };
  try { localStorage.setItem(WF_KEY, JSON.stringify(value)); } catch { /* saklama kapalı */ }
}

function loadWalkForwardSettings() {
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem(WF_KEY) ?? 'null'); } catch { /* bozuk ya da kapalı: varsayılan */ }
  if (!saved) return;
  const pick = (id, value) => {
    const select = $(id);
    if ([...select.options].some((option) => option.value === String(value))) select.value = String(value);
  };
  pick('param-egitim', saved.train);
  pick('param-test', saved.test);
  pick('param-pencere', saved.mode);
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
  $('param-wf').hidden = true;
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
      ...walkForwardSettings(),
    });
    renderSummary(result, costBps);
    renderNotes(result);
    renderTable(result);
    renderHeatmap(result);
    renderWalkForward(result);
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
  loadWalkForwardSettings();
  for (const id of ['param-egitim', 'param-test', 'param-pencere']) $(id).addEventListener('change', saveWalkForwardSettings);
}
