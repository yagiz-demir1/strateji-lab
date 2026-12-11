// Finansallar sekmesi (G-090, G-091, G-092, G-102): özet kartları, grafikler ve tablolar. G-110'da app.js'den ayrıldı.

import { formatPrice } from './format.js';
import { formatAmount, formatRatio, tableUnit, formatInUnit } from './financials.js';
import { fetchFinancials } from './api.js';
import { barChartSvg, missingNote } from './financial-charts.js';
import { state } from './state.js';
import { $, span } from './dom.js';

// --- Finansallar (G-090, G-091, G-092) -----------------------------------------

// Özet kartları (G-203: 4 grup): etiket, API'deki `stats` alanı, biçim (financials.js; G-089).
const SUMMARY_GROUPS = [
  ['Değerleme', [
    ['Piyasa değeri', 'market_cap', 'tutar'],
    ['F/K', 'pe', 'kat'],
    ['PD/DD', 'pb', 'kat'],
    ['FD/FAVÖK', 'ev_to_ebitda', 'kat'],
    ['Serbest nakit verimi', 'fcf_yield', 'yuzde'],
    ['Temettü verimi', 'dividend_yield', 'yuzde'],
  ]],
  ['Kârlılık', [
    ['Brüt kâr marjı', 'gross_margin', 'yuzde'],
    ['FAVÖK marjı', 'ebitda_margin', 'yuzde'],
    ['Esas faaliyet marjı', 'operating_margin', 'yuzde'],
    ['Net kâr marjı', 'net_margin', 'yuzde'],
    ['Özsermaye kârlılığı', 'roe', 'yuzde'],
  ]],
  ['Büyüme', [
    ['Hasılat büyümesi', 'revenue_growth', 'yuzde'],
    ['Net kâr büyümesi', 'net_income_growth', 'yuzde'],
  ]],
  ['Borçluluk', [
    ['Borç/özsermaye', 'debt_to_equity', 'kat'],
    ['Net borç/FAVÖK', 'net_debt_to_ebitda', 'kat'],
  ]],
];

/** Oranların hangi dönemden hesaplandığı (G-203). */
export function basisNote(basis, period) {
  const market = 'Piyasa değeri, F/K ve PD/DD kaynağın güncel değeridir; FD = piyasa değeri + borç − nakit.';
  if (basis?.kind === 'annual') {
    return `Oranlar ${basis.to} yılı verisinden; büyüme bir önceki yıla göre. ${market}`;
  }
  if (basis?.kind === 'ttm') {
    return `Oranlar son 4 çeyreğin toplamından (${basis.from} – ${basis.to}), bilanço kalemleri son çeyrekten; `
      + `büyüme son çeyreğin geçen yılın aynı çeyreğine göre değişimi. ${market}`;
  }
  return period === 'quarterly'
    ? 'Tablodan hesaplanan oranlar için art arda 4 çeyrek gerekir; bu kaynakta yok.'
    : 'Tablodan hesaplanan oranlar için veri yok.';
}

function renderFinancialSummary(data) {
  const stats = data.stats || {};
  $('finansal-ozet').replaceChildren(...SUMMARY_GROUPS.map(([title, cards]) => {
    const group = document.createElement('section');
    group.className = 'oran-grubu';
    const heading = document.createElement('h3');
    heading.textContent = title;
    const list = document.createElement('div');
    list.className = 'kartlar';
    list.append(...cards.map(([label, key, kind]) => {
      const value = kind === 'tutar' ? formatAmount(stats[key], data.currency) : formatRatio(stats[key], kind);
      const card = document.createElement('div');
      card.className = 'kart';
      card.dataset.oran = key;
      card.append(span('etiket', label), span('deger', value));
      return card;
    }));
    group.append(heading, list);
    return group;
  }));
  $('finansal-dayanak').textContent = basisNote(data.stats_basis, data.period);
}

// Tablo düğmesi → API alanı (G-092).
const TABLE_FIELDS = { gelir: 'income', bilanco: 'balance', nakit: 'cashflow' };

function cell(tag, text) {
  const el = document.createElement(tag);
  el.textContent = text;
  return el;
}

function renderFinancialTable(data) {
  for (const button of document.querySelectorAll('#finansal-secimi button[data-tablo]')) {
    button.setAttribute('aria-pressed', String(button.dataset.tablo === state.financialTable));
  }
  const rows = data[TABLE_FIELDS[state.financialTable]] || [];
  // Birim gelir tablosundan seçilir (varsa): üç tabloda aynı birim olsun; bilançonun büyük kalemleri
  // (ör. 1.250 milyar) trilyona yuvarlanıp ayrıntı kaybetmesin.
  const unit = tableUnit(data.income?.length ? data.income : rows, data.currency);
  $('finansal-birim').textContent = unit.label;

  const header = document.createElement('tr');
  header.append(cell('th', 'Kalem'), ...(data.columns || []).map((column) => cell('th', column)));
  const body = rows.map((row) => {
    const tr = document.createElement('tr');
    tr.dataset.kalem = row.key;
    tr.append(cell('td', row.title), ...(row.values || []).map((value) => cell('td',
      // Hisse başı kâr birimsiz, 2 ondalık; diğerleri tablonun biriminde.
      row.key === 'eps' ? formatPrice(value, 2) : formatInUnit(value, unit.divisor))));
    const growth = data.growth?.[row.key];
    if (!growth || TABLE_FIELDS[state.financialTable] !== 'income') return [tr];
    // G-203: hasılat ve net kârın altında bir yıl önceki döneme göre değişim (çeyreklikte geçen yılın aynı çeyreği).
    const change = document.createElement('tr');
    change.className = 'degisim-satiri';
    change.dataset.kalem = `${row.key}_growth`;
    change.append(cell('td', 'Yıllık değişim'), ...growth.map((value) => cell('td', formatRatio(value, 'yuzde'))));
    return [tr, change];
  }).flat();
  const thead = document.createElement('thead');
  thead.append(header);
  const tbody = document.createElement('tbody');
  tbody.append(...body);
  $('finansal-tablo').replaceChildren(thead, tbody);
}

// Hasılat ve net kâr; serbest nakit akışı (G-102). Birim tablonunkiyle aynı.
function renderFinancialCharts(data) {
  const row = (rows, key) => (rows || []).find((item) => item.key === key)?.values ?? [];
  const categories = data.columns || [];
  const unit = tableUnit(data.income?.length ? data.income : data.cashflow || [], data.currency);
  const revenue = row(data.income, 'revenue');
  const netIncome = row(data.income, 'net_income');
  const freeCash = row(data.cashflow, 'free_cash_flow');
  $('hasilat-birim').textContent = unit.label;
  $('nakit-birim').textContent = unit.label;
  $('hasilat-grafigi').innerHTML = barChartSvg({
    categories, divisor: unit.divisor,
    series: [{ name: 'Hasılat', color: '#8f8f8f', values: revenue }, { name: 'Net kâr', color: '#26a69a', values: netIncome }],
  });
  $('hasilat-notu').textContent = missingNote(categories, revenue);
  $('nakit-grafigi').innerHTML = barChartSvg({
    categories, divisor: unit.divisor, valueLabels: true,
    signColors: { positive: '#26a69a', negative: '#ef5350' },
    series: [{ name: 'Serbest nakit akışı', values: freeCash }],
  });
  $('nakit-notu').textContent = missingNote(categories, freeCash);
}

function showFinancialContent(visible) {
  for (const id of ['finansal-kontroller', 'finansal-ozet', 'finansal-dayanak', 'finansal-grafikler', 'finansal-tablo-konteyner']) {
    const el = $(id);
    if (el) el.hidden = !visible;
  }
}

function updatePeriodButtons() {
  for (const button of document.querySelectorAll('#finansal-kontroller button[data-donem]')) {
    button.setAttribute('aria-pressed', String(button.dataset.donem === state.financialPeriod));
  }
}


export async function loadFinancials() {
  const box = $('finansal-mesaj');
  const baslik = $('finansal-baslik');
  if (!box || !baslik) return;
  const symbol = state.symbol;
  const info = state.bySymbol.get(symbol);
  baslik.textContent = info ? `${info.name} · ${info.symbol}` : symbol;
  if (state.tab !== 'finansallar') return;
  const period = state.financialPeriod;
  showFinancialContent(false);
  $('finansal-kaynak').textContent = '';
  updatePeriodButtons();
  box.textContent = 'Yükleniyor…';
  box.style.display = 'block';
  try {
    const data = await fetchFinancials(symbol, period);
    // Bu arada başka sembol ya da dönem seçildiyse onun cevabı gelecek.
    if (symbol !== state.symbol || period !== state.financialPeriod) return;
    const parts = [info?.name || data.symbol, data.symbol, data.currency].filter(Boolean);
    baslik.textContent = parts.join(' · ');
    if (data.available === false) {
      box.textContent = data.message || 'Finansal veriler bu sembol için uygun değil.';
    } else {
      box.textContent = '';
      box.style.display = 'none';
      state.financialData = data;
      renderFinancialSummary(data);
      // 08.12: BIST tabloları İş Yatırım'dan (KAP'a gönderilen tablolar), diğerleri Yahoo'dan.
      $('finansal-kaynak').textContent = data.source ? `Kaynak: ${data.source}` : '';
      renderFinancialCharts(data);
      renderFinancialTable(data);
      showFinancialContent(true);
    }
  } catch (error) {
    if (symbol !== state.symbol || period !== state.financialPeriod) return;
    box.textContent = 'Finansal tablolar alınamadı: ' + error.message;
  }
}

export function setupFinancialControls() {
  for (const button of document.querySelectorAll('#finansal-kontroller button[data-donem]')) {
    button.addEventListener('click', () => {
      if (button.dataset.donem === state.financialPeriod) return;
      state.financialPeriod = button.dataset.donem;
      loadFinancials();
    });
  }
  for (const button of document.querySelectorAll('#finansal-secimi button[data-tablo]')) {
    button.addEventListener('click', () => {
      state.financialTable = button.dataset.tablo;
      if (state.financialData) renderFinancialTable(state.financialData);
    });
  }
}
