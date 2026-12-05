// G-102: Finansallar sekmesinin çubuk grafikleri (saf SVG üretimi).
import test from 'node:test';
import assert from 'node:assert';
import { barChartSvg, missingNote } from '../../src/stratlab/web/static/js/financial-charts.js';

const count = (svg, pattern) => (svg.match(pattern) || []).length;
const bars = (svg) => [...svg.matchAll(/<rect class="cubuk"[^>]*>/g)].map((m) => m[0]);
const attr = (tag, name) => Number.parseFloat(tag.match(new RegExp(`${name}="([-\\d.]+)"`))[1]);

test('her değer için bir çubuk; seri ve kategori işaretli', () => {
  const svg = barChartSvg({
    categories: ['2022', '2023', '2024'], divisor: 1e9,
    series: [{ name: 'Hasılat', color: '#8f8f8f', values: [260e9, 474e9, 690e9] },
             { name: 'Net kâr', color: '#26a69a', values: [80e9, 160e9, 227e9] }],
  });
  assert.ok(svg.startsWith('<svg'));
  assert.strictEqual(bars(svg).length, 6);
  assert.strictEqual(count(svg, /data-seri="Hasılat"/g), 3);
  assert.strictEqual(count(svg, /data-kategori="2024"/g), 2);
  // Büyük değer daha yüksek çubuk.
  const revenue = bars(svg).filter((b) => b.includes('Hasılat'));
  assert.ok(attr(revenue[2], 'height') > attr(revenue[0], 'height'));
});

test('eksi değer sıfır çizgisinin altında ve kırmızı; eksik değerde çubuk yok, – yazılı', () => {
  const svg = barChartSvg({
    categories: ['2020', '2021', '2022'], divisor: 1e9, valueLabels: true,
    signColors: { positive: '#26a69a', negative: '#ef5350' },
    series: [{ name: 'Serbest nakit akışı', values: [null, 31e9, -14e9] }],
  });
  const [positive, negative] = bars(svg);
  assert.strictEqual(bars(svg).length, 2);
  const zero = attr(svg.match(/<line class="sifir"[^>]*>/)[0], 'y1');
  assert.ok(attr(positive, 'y') + attr(positive, 'height') <= zero + 1e-9); // artı: sıfırın üstünde
  assert.ok(Math.abs(attr(negative, 'y') - zero) < 1e-9); // eksi: sıfırdan aşağı
  assert.ok(negative.includes('#ef5350') && positive.includes('#26a69a'));
  assert.ok(svg.includes('>31<') && svg.includes('>-14<') && svg.includes('>–<'));
});

test('hiç veri yoksa çubuk yok; metinler kaçışlı', () => {
  const svg = barChartSvg({ categories: ['<b>'], divisor: 1, series: [{ name: 'X', values: [null] }] });
  assert.strictEqual(bars(svg).length, 0);
  assert.ok(svg.includes('&lt;b&gt;') && !svg.includes('<b>'));
});

test('missingNote', () => {
  assert.strictEqual(missingNote(['2020', '2021'], [null, 5]), '2020 verisi bulunamadı: çubuk yok, değer –');
  assert.strictEqual(missingNote(['2020', '2021', '2022'], [null, null, 1]),
    '2020, 2021 verileri bulunamadı: çubuk yok, değer –');
  assert.strictEqual(missingNote(['2020'], [3]), '');
});
