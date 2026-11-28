"""TradingView Lightweight Charts (v4.2.3) tabanlı fiyat grafiği ve veri payload hazırlama modülü (G-043)."""

import json
import pandas as pd
from stratlab.reports.format import fmt_num


def chart_payload(prices: pd.DataFrame, overlays: dict | None = None, panels: dict | None = None, markers: list | None = None) -> dict:
    """Streamlit / JS arayüzü için OHLCV, göstergeler, paneller ve al/sat işaretlerini hazır eder."""
    candles = []
    volume = []
    
    for idx, row in prices.iterrows():
        time_str = idx.strftime("%Y-%m-%d")
        o, h, l, c = float(row["open"]), float(row["high"]), float(row["low"]), float(row["close"])
        vol = float(row.get("volume", 0.0))
        
        candles.append({"time": time_str, "open": o, "high": h, "low": l, "close": c})
        
        # Hacim rengi: yeşil (#26a69a80) eğer kapanış >= açılış, aksi halde kırmızı (#ef535080)
        v_color = "#26a69a80" if c >= o else "#ef535080"
        volume.append({"time": time_str, "value": vol, "color": v_color})
        
    formatted_overlays = {}
    if overlays:
        for name, series in overlays.items():
            pts = []
            if isinstance(series, pd.Series):
                s_clean = series.dropna()
                for t_idx, val in s_clean.items():
                    pts.append({"time": t_idx.strftime("%Y-%m-%d"), "value": float(val)})
            formatted_overlays[name] = pts
            
    formatted_panels = {}
    if panels:
        for name, series_dict in panels.items():
            panel_lines = {}
            for line_name, series in series_dict.items():
                if isinstance(series, pd.Series):
                    s_clean = series.dropna()
                    pts = []
                    for t_idx, val in s_clean.items():
                        pts.append({"time": t_idx.strftime("%Y-%m-%d"), "value": float(val)})
                    panel_lines[line_name] = pts
            formatted_panels[name] = panel_lines
            
    formatted_markers = []
    if markers:
        for m in markers:
            if isinstance(m, dict):
                formatted_markers.append(m)
            elif isinstance(m, (tuple, list)) and len(m) >= 2:
                t_str = pd.to_datetime(m[0]).strftime("%Y-%m-%d")
                side = m[1]
                if side in [1, "buy", "AL", "al"]:
                    formatted_markers.append({
                        "time": t_str,
                        "position": "belowBar",
                        "shape": "arrowUp",
                        "color": "#26a69a",
                        "text": "AL"
                    })
                else:
                    formatted_markers.append({
                        "time": t_str,
                        "position": "aboveBar",
                        "shape": "arrowDown",
                        "color": "#ef5350",
                        "text": "SAT"
                    })
                    
    return {
        "candles": candles,
        "volume": volume,
        "overlays": formatted_overlays,
        "panels": formatted_panels,
        "markers": formatted_markers
    }


def chart_html(payload: dict, height: int = 560) -> str:
    """TradingView Lightweight Charts v4 kullanan ve çoklu panelleri senkronize eden HTML string üretir."""
    payload_json = json.dumps(payload)
    has_panels = len(payload.get("panels", {})) > 0
    main_height = int(height * 0.7) if has_panels else height
    panel_height = int(height * 0.3) if has_panels else 0
    
    html = f"""
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<script src="https://cdn.jsdelivr.net/npm/lightweight-charts@4.2.3/dist/lightweight-charts.standalone.production.js"></script>
<style>
  body {{ margin: 0; padding: 0; font-family: -apple-system, BlinkMacSystemFont, sans-serif; background: #ffffff; }}
  #chart-container {{ position: relative; width: 100%; height: {height}px; }}
  #main-chart {{ width: 100%; height: {main_height}px; }}
  #sub-chart {{ width: 100%; height: {panel_height}px; }}
  #legend {{ position: absolute; top: 8px; left: 8px; z-index: 10; font-size: 12px; background: rgba(255,255,255,0.85); padding: 4px 8px; border-radius: 4px; pointer-events: none; border: 1px solid #e1e3eb; }}
</style>
</head>
<body>
<div id="chart-container">
  <div id="legend">Yükleniyor...</div>
  <div id="main-chart"></div>
  {('<div id="sub-chart"></div>' if has_panels else '')}
</div>
<script>
  const payload = {payload_json};
  
  const container = document.getElementById('main-chart');
  const chart = LightweightCharts.createChart(container, {{
    width: container.clientWidth,
    height: container.clientHeight,
    layout: {{ background: {{ type: 'solid', color: '#ffffff' }}, textColor: '#191919' }},
    grid: {{ vertLines: {{ color: '#f0f3fa' }}, horzLines: {{ color: '#f0f3fa' }} }},
    crosshair: {{ mode: LightweightCharts.CrosshairMode.Normal }},
    handleScale: {{ axisPressedMouseMove: {{ time: true, price: true }}, mouseWheel: true, pinch: true }},
    timeScale: {{ borderColor: '#dfe1e6' }},
  }});
  
  const candleSeries = chart.addCandlestickSeries({{
    upColor: '#26a69a', downColor: '#ef5350',
    wickUpColor: '#26a69a', wickDownColor: '#ef5350',
    borderVisible: false,
  }});
  candleSeries.setData(payload.candles);
  
  if (payload.markers && payload.markers.length > 0) {{
    candleSeries.setMarkers(payload.markers);
  }}
  
  const volumeSeries = chart.addHistogramSeries({{
    priceFormat: {{ type: 'volume' }},
    priceScaleId: '',
  }});
  volumeSeries.priceScale().applyOptions({{
    scaleMargins: {{ top: 0.8, bottom: 0 }},
  }});
  volumeSeries.setData(payload.volume);
  
  if (payload.overlays) {{
    for (const [name, pts] of Object.entries(payload.overlays)) {{
      const s = chart.addLineSeries({{ color: '#2962ff', lineWidth: 2 }});
      s.setData(pts);
    }}
  }}
  
  let subChart = null;
  const panelsKeys = Object.keys(payload.panels || {{}});
  if (panelsKeys.length > 0) {{
    const subContainer = document.getElementById('sub-chart');
    subChart = LightweightCharts.createChart(subContainer, {{
      width: subContainer.clientWidth,
      height: subContainer.clientHeight,
      layout: {{ background: {{ type: 'solid', color: '#ffffff' }}, textColor: '#191919' }},
      grid: {{ vertLines: {{ color: '#f0f3fa' }}, horzLines: {{ color: '#f0f3fa' }} }},
      crosshair: {{ mode: LightweightCharts.CrosshairMode.Normal }},
      handleScale: {{ axisPressedMouseMove: {{ time: true, price: true }}, mouseWheel: true, pinch: true }},
      timeScale: {{ borderColor: '#dfe1e6' }},
    }});
    
    const firstPanelName = panelsKeys[0];
    const lines = payload.panels[firstPanelName];
    for (const [lineName, pts] of Object.entries(lines)) {{
      const s = subChart.addLineSeries({{ color: '#ff6d00', lineWidth: 1.5 }});
      s.setData(pts);
    }}
    
    chart.timeScale().subscribeVisibleLogicalRangeChange(range => {{
      if (range) subChart.timeScale().setVisibleLogicalRange(range);
    }});
    subChart.timeScale().subscribeVisibleLogicalRangeChange(range => {{
      if (range) chart.timeScale().setVisibleLogicalRange(range);
    }});
  }}
  
  const legend = document.getElementById('legend');
  const candles = payload.candles;
  
  function updateLegend(param) {{
    let data = candles[candles.length - 1];
    if (param && param.time) {{
      const found = candles.find(c => c.time === param.time);
      if (found) data = found;
    }}
    if (!data) return;
    const prevClose = candles.find(c => c.time < data.time) || data;
    const chg = ((data.close - prevClose.close) / prevClose.close) * 100;
    legend.innerHTML = `<b>${{data.time}}</b> | Açılış: ${{data.close}} | Yüksek: ${{data.high}} | Düşük: ${{data.low}} | Kapanış: ${{data.close}} | Değişim: ${{chg.toFixed(2)}}%`;
  }}
  
  updateLegend(null);
  chart.subscribeCrosshairMove(updateLegend);
  
  window.addEventListener('resize', () => {{
    chart.resize(container.clientWidth, container.clientHeight);
    if (subChart) {{
      subContainer.style.width = container.clientWidth + 'px';
      subChart.resize(container.clientWidth, subContainer.clientHeight);
    }}
  }});
</script>
</body>
</html>
"""
    return html
