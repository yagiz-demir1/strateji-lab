"""TradingView tarzı fiyat grafiği: Lightweight Charts 4.2.3 ile (G-043, G-066).

İki saf fonksiyon:
- chart_payload: fiyat, gösterge, panel ve al/sat işaretlerini grafiğin beklediği JSON biçimine çevirir.
- chart_html: bu veriyi kullanan tek bir HTML sayfası üretir (Streamlit'te components.html ile gösterilir).

Kütüphane tarayıcıda CDN'den yüklenir (internet gerekir; yoksa arayüzde Plotly seçeneği kullanılır).
Lisans gereği TradingView logosu (attributionLogo) kapatılmaz.
"""

import json

import pandas as pd

LWC_URL = "https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js"
UP_COLOR = "#26a69a"
DOWN_COLOR = "#ef5350"
LINE_COLORS = ["#2962ff", "#ff6d00", "#9c27b0", "#00897b", "#e91e63", "#795548"]


def _day(value) -> str:
    """Tarihi grafiğin beklediği "YYYY-AA-GG" metnine çevirir."""
    return pd.Timestamp(value).strftime("%Y-%m-%d")


def _points(series: pd.Series) -> list[dict]:
    """Seriyi [{time, value}] listesine çevirir; NaN günler atılır."""
    return [{"time": _day(t), "value": float(v)} for t, v in series.dropna().items()]


def _panel_payload(panel: dict) -> dict:
    """G-037'deki panel sözlüğünü (series/lines ya da traces/histogram) grafik biçimine çevirir."""
    lines, levels, histogram = [], [], []
    if "series" in panel:
        lines.append({"name": panel.get("name", "Panel"), "color": LINE_COLORS[0], "data": _points(panel["series"])})
        for label, value, color in panel.get("lines", []):
            levels.append({"label": label, "value": float(value), "color": color})
    for i, trace in enumerate(panel.get("traces", [])):
        color = trace.get("color") or LINE_COLORS[i % len(LINE_COLORS)]
        lines.append({"name": trace["name"], "color": color, "data": _points(trace["series"])})
    if panel.get("histogram") is not None:
        histogram = [{"time": p["time"], "value": p["value"], "color": UP_COLOR if p["value"] >= 0 else DOWN_COLOR}
                     for p in _points(panel["histogram"])]
    return {"name": panel.get("name", "Panel"), "lines": lines, "levels": levels, "histogram": histogram}


def chart_payload(prices: pd.DataFrame, overlays: dict | None = None, panels: list | None = None,
                  markers: pd.DataFrame | None = None, log_scale: bool = False) -> dict:
    """Fiyat (OHLCV), üst göstergeler, alt paneller ve al/sat işaretlerini grafik verisine çevirir.

    overlays: ad → Series (G-037 strategy_overlays); panels: G-037 panel listesi;
    markers: G-037 trade_markers tablosu (date, side).
    log_scale: fiyat ekseni logaritmik (G-066; sadece ana grafik, paneller doğrusal kalır).
    """
    candles, volume = [], []
    for t, row in prices.iterrows():
        day = _day(t)
        o, h, l, c = (float(row[k]) for k in ("open", "high", "low", "close"))
        candles.append({"time": day, "open": o, "high": h, "low": l, "close": c})
        vol = float(row["volume"]) if "volume" in row and pd.notna(row["volume"]) else 0.0
        volume.append({"time": day, "value": vol, "color": UP_COLOR + "80" if c >= o else DOWN_COLOR + "80"})

    overlay_list = [{"name": name, "color": LINE_COLORS[i % len(LINE_COLORS)], "data": _points(series)}
                    for i, (name, series) in enumerate((overlays or {}).items())]

    marker_list = []
    if markers is not None and len(markers) > 0:
        for _, m in markers.iterrows():
            buy = m["side"] == "al"
            marker_list.append({
                "time": _day(m["date"]),
                "position": "belowBar" if buy else "aboveBar",
                "shape": "arrowUp" if buy else "arrowDown",
                "color": UP_COLOR if buy else DOWN_COLOR,
                "text": "AL" if buy else "SAT",
            })

    return {
        "candles": candles,
        "volume": volume,
        "overlays": overlay_list,
        "panels": [_panel_payload(p) for p in (panels or [])],
        "markers": marker_list,
        "log_scale": bool(log_scale),
    }


_TEMPLATE = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<script src="__LWC_URL__"></script>
<style>
  body { margin: 0; font-family: -apple-system, "Segoe UI", Roboto, sans-serif; background: #ffffff; }
  #wrap { position: relative; width: 100%; }
  .pane { width: 100%; border-top: 1px solid #e0e3eb; }
  #legend { position: absolute; top: 6px; right: 70px; z-index: 10; font-size: 12px; line-height: 1.45;
            background: rgba(255, 255, 255, 0.9); padding: 4px 8px; border: 1px solid #e0e3eb; border-radius: 4px;
            pointer-events: none; text-align: right; color: #131722; }
  #legend .up { color: __UP__; } #legend .down { color: __DOWN__; }
</style>
</head>
<body>
<div id="wrap">
  <div id="legend"></div>
  <div id="main" class="pane" style="height: __MAIN_H__px;"></div>
  <div id="panels"></div>
</div>
<script>
const payload = __PAYLOAD__;
const PANEL_H = __PANEL_H__;
const common = {
  autoSize: true,
  localization: {
    locale: "tr-TR",
    dateFormat: "dd.MM.yyyy",
    priceFormatter: v => v.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
  },
  layout: { background: { type: "solid", color: "#ffffff" }, textColor: "#131722" },
  grid: { vertLines: { color: "#e6e9f0", visible: true }, horzLines: { color: "#e6e9f0", visible: true } },
  crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
  handleScale: { axisPressedMouseMove: { time: true, price: true }, mouseWheel: true, pinch: true },
  handleScroll: { mouseWheel: false, pressedMouseMove: true, horzTouchDrag: true, vertTouchDrag: false },
  rightPriceScale: { borderColor: "#d1d4dc" },
  timeScale: { borderColor: "#d1d4dc", rightOffset: 5 },
};

// Ana grafik: mumlar, hacim, göstergeler, al/sat işaretleri
const chart = LightweightCharts.createChart(document.getElementById("main"), common);
// G-066: logaritmik ölçek sadece fiyat eksenine (MACD gibi negatif değerli paneller doğrusal kalmalı).
chart.priceScale("right").applyOptions({ mode: payload.log_scale ? LightweightCharts.PriceScaleMode.Logarithmic
                                                                : LightweightCharts.PriceScaleMode.Normal });
const candles = chart.addCandlestickSeries({
  upColor: "__UP__", downColor: "__DOWN__", wickUpColor: "__UP__", wickDownColor: "__DOWN__", borderVisible: false,
});
candles.setData(payload.candles);
if (payload.markers.length) candles.setMarkers(payload.markers);
const vol = chart.addHistogramSeries({ priceFormat: { type: "volume" }, priceScaleId: "" });
vol.priceScale().applyOptions({ scaleMargins: { top: 0.8, bottom: 0 } });
vol.setData(payload.volume);
const overlayValues = [];
for (const o of payload.overlays) {
  const s = chart.addLineSeries({ color: o.color, lineWidth: 2, priceLineVisible: false, lastValueVisible: false });
  s.setData(o.data);
  overlayValues.push({ name: o.name, color: o.color, byTime: new Map(o.data.map(p => [p.time, p.value])) });
}
const charts = [chart];

// Alt paneller (RSI, MACD): ayrı grafikler, zaman eksenleri bağlı
for (const p of payload.panels) {
  const div = document.createElement("div");
  div.className = "pane";
  div.style.height = PANEL_H + "px";
  document.getElementById("panels").appendChild(div);
  const pc = LightweightCharts.createChart(div, common);
  // Boş (whitespace) seri: panelde de her mum gününün bir çubuğu olur; böylece zaman eksenleri çubuk çubuk hizalanır
  // (göstergenin ilk NaN günleri atıldığı için aksi hâlde panel kayardı).
  pc.addLineSeries({ visible: false }).setData(payload.candles.map(c => ({ time: c.time })));
  let first = null;
  if (p.histogram.length) {
    const h = pc.addHistogramSeries({ priceLineVisible: false, lastValueVisible: false });
    h.setData(p.histogram);
  }
  for (const line of p.lines) {
    const s = pc.addLineSeries({ color: line.color, lineWidth: 1.5, priceLineVisible: false, title: line.name });
    s.setData(line.data);
    if (!first) first = s;
  }
  for (const lv of p.levels) {
    if (first) first.createPriceLine({ price: lv.value, color: lv.color, lineWidth: 1, lineStyle: 2, title: lv.label });
  }
  charts.push(pc);
}
let syncing = false;
for (const c of charts) {
  c.timeScale().subscribeVisibleLogicalRangeChange(range => {
    if (syncing || !range) return;
    syncing = true;
    for (const other of charts) if (other !== c) other.timeScale().setVisibleLogicalRange(range);
    syncing = false;
  });
}

// Sağ üstte ayrıntılar (Türkçe sayı biçimi: 1.234,56)
const byTime = new Map(payload.candles.map((c, i) => [c.time, i]));
const volByTime = new Map(payload.volume.map(v => [v.time, v.value]));
const num = v => v.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const pct = v => (v < 0 ? "-%" : "%") + num(Math.abs(v));
function timeKey(t) {
  if (typeof t === "string") return t;
  if (t && t.year) return t.year + "-" + String(t.month).padStart(2, "0") + "-" + String(t.day).padStart(2, "0");
  return null;
}
function updateLegend(param) {
  const key = param && param.time ? timeKey(param.time) : null;
  let i = key !== null && byTime.has(key) ? byTime.get(key) : payload.candles.length - 1;
  const c = payload.candles[i];
  if (!c) return;
  const prev = i > 0 ? payload.candles[i - 1].close : c.open;
  const chg = (c.close - prev) / prev * 100;
  let html = "<b>" + c.time + "</b><br>"
    + "A " + num(c.open) + " &nbsp; Y " + num(c.high) + " &nbsp; D " + num(c.low) + " &nbsp; K " + num(c.close)
    + " &nbsp; <span class='" + (chg >= 0 ? "up" : "down") + "'>" + pct(chg) + "</span>"
    + "<br>Hacim " + Math.round(volByTime.get(c.time) || 0).toLocaleString("tr-TR");
  for (const o of overlayValues) {
    const v = o.byTime.get(c.time);
    if (v !== undefined) html += "<br><span style='color:" + o.color + "'>" + o.name + " " + num(v) + "</span>";
  }
  document.getElementById("legend").innerHTML = html;
}
updateLegend(null);
for (const c of charts) c.subscribeCrosshairMove(updateLegend);
chart.timeScale().fitContent();
</script>
</body>
</html>
"""


def chart_html(payload: dict, height: int = 560) -> str:
    """Grafik verisini kullanan HTML sayfasını üretir.

    Ayarlar: ızgara görünür; fiyat ve tarih ekseni tutulup sürüklenince ölçek büyür/küçülür
    (handleScale.axisPressedMouseMove); fare tekerleği yakınlaştırır; alt paneller ana grafiğin zaman
    eksenine bağlıdır; imlecin olduğu günün ayrıntıları sağ üstte yazar.
    """
    panel_count = len(payload.get("panels", []))
    panel_h = 150
    main_h = max(height - panel_count * panel_h, 300)
    data = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")  # metin içinde </script> olamaz
    return (_TEMPLATE.replace("__LWC_URL__", LWC_URL)
            .replace("__PAYLOAD__", data)
            .replace("__MAIN_H__", str(main_h))
            .replace("__PANEL_H__", str(panel_h))
            .replace("__UP__", UP_COLOR)
            .replace("__DOWN__", DOWN_COLOR))


def chart_height(payload: dict, height: int = 560) -> int:
    """Sayfadaki toplam yükseklik (ana grafik + paneller), components.html için."""
    panel_count = len(payload.get("panels", []))
    return max(height - panel_count * 150, 300) + panel_count * 150 + 10
