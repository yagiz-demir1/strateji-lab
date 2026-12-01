/* Finansal tablo ve oranları biçimlendirme ve render mantığı (G-088). */

const CURRENCY_SYMBOLS = {
  'TRY': '₺', 'USD': '$', 'EUR': '€'
};

const SCALE_NAMES = {
  1e12: 'tn',
  1e9: 'mr',
  1e6: 'mn',
  1e3: 'bin'
};

const TABLE_SCALE_NAMES = {
  1e12: 'trilyon',
  1e9: 'milyar',
  1e6: 'milyon',
  1e3: 'bin'
};

export function formatAmount(value, currency) {
  if (value === null || value === undefined || Number.isNaN(value)) return '–';
  const sym = CURRENCY_SYMBOLS[currency] || currency;
  const abs = Math.abs(value);
  let scaled = abs;
  let suffix = '';

  const limits = Object.entries(SCALE_NAMES).map(([l, n]) => [Number(l), n]).sort((a, b) => b[0] - a[0]);
  for (const [limit, label] of limits) {
    if (abs >= limit) {
      scaled = abs / limit;
      suffix = ' ' + label;
      break;
    }
  }

  const num = scaled.toLocaleString('tr-TR', {
    minimumFractionDigits: 0,
    maximumFractionDigits: (suffix === '' || scaled < 10) ? 2 : 0
  });
  return (value < 0 ? '-' : '') + num + suffix + ' ' + sym;
}

export function formatRatio(value, kind) {
  if (value === null || value === undefined || Number.isNaN(value)) return '–';
  const num = Math.abs(kind === 'yuzde' ? value * 100 : value).toLocaleString('tr-TR', {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1
  });
  const sign = value < 0 ? '-' : '';
  return kind === 'yuzde' ? `${sign}%${num}` : `${sign}${num}`;
}

export function tableUnit(rows, currency) {
  const sym = CURRENCY_SYMBOLS[currency] || currency;
  if (!rows || rows.length === 0) return sym;

  let maxAbs = 0;
  for (const row of rows) {
    for (const val of row.values) {
      if (val !== null) maxAbs = Math.max(maxAbs, Math.abs(val));
    }
  }

  const limits = Object.entries(TABLE_SCALE_NAMES).map(([l, n]) => [Number(l), n]).sort((a, b) => b[0] - a[0]);
  for (const [limit, label] of limits) {
    if (maxAbs >= limit) return `${label} ${sym}`;
  }
  return sym;
}

function getVal(obj, ...keys) {
  for (const k of keys) {
    if (obj[k] !== undefined && obj[k] !== null) return obj[k];
  }
  return null;
}

export function renderFinancials(container, data, state) {
  const { period, tableKey } = state;
  container.replaceChildren();

  if (!data || !data.available) {
    const msg = document.createElement('div');
    msg.id = 'finansal-mesaj';
    msg.className = 'finansal-mesaj';
    msg.textContent = data?.message || 'Bu sembol için finansal tablo verisi bulunmuyor.';
    container.appendChild(msg);
    return;
  }

  const header = document.createElement('div');
  header.id = 'finansal-baslik';
  header.className = 'finansal-baslik';
  header.innerHTML = `<h2>${data.name} <small>${data.symbol} · ${data.currency}</small></h2>`;
  container.appendChild(header);

  const controls = document.createElement('div');
  controls.className = 'finansal-kontroller';

  const periodGroup = document.createElement('div');
  periodGroup.className = 'dugme-grubu';
  [['annual', 'Yıllık'], ['quarterly', 'Çeyreklik']].forEach(([p, label]) => {
    const btn = document.createElement('button');
    btn.textContent = label;
    btn.dataset.donem = p;
    btn.setAttribute('aria-pressed', String(p === period));
    periodGroup.appendChild(btn);
  });

  const tableGroup = document.createElement('div');
  tableGroup.className = 'dugme-grubu';
  [['gelir', 'Gelir'], ['bilanco', 'Bilanço'], ['nakit', 'Nakit Akışı']].forEach(([t, label]) => {
    const btn = document.createElement('button');
    btn.textContent = label;
    btn.dataset.tablo = t;
    btn.setAttribute('aria-pressed', String(t === tableKey));
    tableGroup.appendChild(btn);
  });

  controls.append(periodGroup, tableGroup);
  container.appendChild(controls);

  const summary = document.createElement('div');
  summary.id = 'finansal-ozet';
  summary.className = 'finansal-ozet';
  const s = data.summary || {};
  const cards = [
    { label: 'Piyasa değeri', val: formatAmount(getVal(s, 'market_cap', 'marketCap'), data.currency) },
    { label: 'F/K', val: formatRatio(getVal(s, 'pe', 'pe_ratio', 'trailingPE'), 'kat') },
    { label: 'PD/DD', val: formatRatio(getVal(s, 'pb', 'pb_ratio', 'priceToBook'), 'kat') },
    { label: 'Temettü verimi', val: formatRatio(getVal(s, 'div_yield', 'dividendYield'), 'yuzde') },
    { label: 'Net kâr marjı', val: formatRatio(getVal(s, 'net_margin'), 'yuzde') },
    { label: 'Özsermaye kârlılığı', val: formatRatio(getVal(s, 'roe'), 'yuzde') },
    { label: 'Borç/özsermaye', val: formatRatio(getVal(s, 'debt_equity'), 'kat') },
  ];
  cards.forEach(c => {
    const div = document.createElement('div');
    div.className = 'kart';
    div.innerHTML = `<span class="etiket">${c.label}</span><span class="deger">${c.val}</span>`;
    summary.appendChild(div);
  });
  container.appendChild(summary);

  const apiTableKey = tableKey === 'gelir' ? 'income' : (tableKey === 'bilanco' ? 'balance' : 'cash');
  const tData = data.tables?.[period];
  const rows = tData?.[apiTableKey]?.rows || [];
  const unit = tableUnit(rows, data.currency);

  const tableWrap = document.createElement('div');
  tableWrap.className = 'tablo-konteyner';
  tableWrap.innerHTML = `<div class="tablo-birim">Birim: ${unit}</div>`;

  const table = document.createElement('table');
  table.id = 'finansal-tablo';
  table.className = 'finansal-tablo';

  const thead = document.createElement('thead');
  const headRow = document.createElement('tr');
  headRow.innerHTML = '<th>Kalem</th>' + (tData?.columns || []).map(c => `<th>${c}</th>`).join('');
  thead.appendChild(headRow);
  table.appendChild(thead);

  const tbody = document.createElement('tbody');
  rows.forEach(row => {
    const tr = document.createElement('tr');
    tr.dataset.kalem = row.key;
    let cells = `<td>${row.label}</td>`;
    const divisor = (unit.includes('trilyon') ? 1e12 : (unit.includes('milyar') ? 1e9 : (unit.includes('milyon') ? 1e6 : (unit.includes('bin') ? 1e3 : 1))));
    row.values.forEach(v => {
      const display = (v === null || v === undefined) ? '–' : (v / divisor).toLocaleString('tr-TR', { maximumFractionDigits: 1 });
      cells += `<td>${display}</td>`;
    });
    tr.innerHTML = cells;
    tbody.appendChild(tr);
  });
  table.appendChild(tbody);
  tableWrap.appendChild(table);
  container.appendChild(tableWrap);
}
