"""12.12 (Yağız): tema ve arka plana uymayan yerler. İki temada yazı ile arkasındaki zemin arasındaki karşıtlık
(WCAG oranı) ölçülür; 3'ün altı okunmaz sayılır. Açık temada beyaz kalan yazılar (tarama ısı haritası, Finansallar
çubuk grafikleri), siyah görünen renk kutuları ve beyaz kalan sermaye eğrisi buradan yakalanır."""

import pytest

# Sayfadaki görünür her yazının rengi ile arkasındaki (saydamlar üst üste katlanmış) zeminin karşıtlık oranı.
CONTRAST = """(args) => {
  const [scope, limit] = args;
  const parse = (s) => { const m = s.match(/rgba?\\(([^)]+)\\)/); if (!m) return null;
    const p = m[1].split(/[ ,\\/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; };
  const lum = ([r, g, b]) => { const f = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const blend = (top, bottom) => { const a = top[3]; return [0, 1, 2].map((i) => top[i] * a + bottom[i] * (1 - a)).concat(1); };
  const background = (node) => {
    const layers = [];
    for (let e = node; e; e = e.parentElement) {
      const color = parse(getComputedStyle(e).backgroundColor);
      if (color && color[3] > 0) { layers.push(color); if (color[3] >= 1) break; }
    }
    let base = document.documentElement.dataset.tema === 'acik' ? [255, 255, 255, 1] : [11, 11, 11, 1];
    for (let i = layers.length - 1; i >= 0; i -= 1) base = blend(layers[i], base);
    return base;
  };
  const bad = [];
  const seen = new Set();
  const root = document.querySelector(scope);
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    const el = n.parentElement;
    if (!n.textContent.trim() || !el || seen.has(el)) continue;
    seen.add(el);
    if (el.closest('script, style, option, [hidden]')) continue;
    const box = el.getBoundingClientRect();
    if (box.width < 1 || box.height < 1) continue;
    const style = getComputedStyle(el);
    const svg = el instanceof SVGElement;
    const bg = background(svg ? el.ownerSVGElement.parentElement : el);
    const fg = blend(parse(svg ? style.fill : style.color), bg);
    const [a, b] = [lum(fg), lum(bg)];
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    if (ratio < limit) bad.push(`${el.tagName}.${el.getAttribute('class') || ''} "${n.textContent.trim().slice(0, 20)}" ${ratio.toFixed(2)}`);
  }
  return bad;
}"""


def set_theme(app, theme, address=""):
    # Sayfa yüklenmeden önce (ilk çizim temayı okur); sonradan eklenen betik öncekini ezer.
    app.page.add_init_script(f"try {{ localStorage.setItem('vela.tema', '{theme}'); }} catch (e) {{}}")
    app.open(address)
    assert app.page.evaluate("() => document.documentElement.dataset.tema") == theme


def unreadable(app, scope):
    return app.page.evaluate(CONTRAST, [scope, 3.0])


@pytest.mark.parametrize("theme", ["koyu", "acik"])
def test_financial_bar_charts_are_readable_in_both_themes(app, theme):
    set_theme(app, theme, "#THYAO.IS/finansallar")
    app.page.wait_for_selector("#nakit-grafigi svg text.deger", state="attached")
    app.page.wait_for_selector("#hasilat-grafigi svg text.kategori", state="attached")
    assert unreadable(app, "#hasilat-grafigi") == []
    assert unreadable(app, "#nakit-grafigi") == []


@pytest.mark.parametrize("theme", ["koyu", "acik"])
def test_sweep_heatmap_is_readable_in_both_themes(app, theme):
    set_theme(app, theme)
    app.strategy_tab("param")
    app.page.click("#param-tara")
    app.page.wait_for_selector(".harita-tablosu td.h0, .harita-tablosu td.h1, .harita-tablosu td.h2, .harita-tablosu td.h3",
                               timeout=120_000)
    assert unreadable(app, ".harita-tablosu") == []


def test_empty_chart_color_boxes_show_the_current_theme_color(app):
    set_theme(app, "acik")
    app.page.click("#grafik-ayarlari-dugmesi")
    assert app.page.input_value("#grafik-renk-zemin") == "#ffffff"
    assert app.page.input_value("#grafik-renk-izgara") == "#ededf0"
    set_theme(app, "koyu")
    app.page.click("#grafik-ayarlari-dugmesi")
    assert app.page.input_value("#grafik-renk-zemin") == "#0b0b0b"
    assert app.problems == []
