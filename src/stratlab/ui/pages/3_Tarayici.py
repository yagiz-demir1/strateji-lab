"""Bütün sembollerde koşul arama arayüzü (G-068)."""

import json
import streamlit as st
import pandas as pd

from stratlab.data.universe import UNIVERSE, all_tickers
from stratlab.data.symbols import select_symbols
from stratlab.scan.screener import scan
from stratlab.ui.charts import strategy_overlays, price_chart
from stratlab.data.store import read_prices

st.set_page_config(page_title="Tarayıcı | Strateji Laboratuvarı", layout="wide")

st.title("🔍 Tarayıcı")
st.markdown("Belirlediğiniz koşula uyan sembolleri bütün piyasada arayın.")

with st.sidebar:
    st.header("⚙️ Tarama Ayarları")
    
    universe_type = st.selectbox(
        "Sembol Grubu",
        ["Hepsi", "BIST", "DAX", "Nasdaq", "Endeksler", "Emtia", "XU100", "BIST30"]
    )
    
    if universe_type == "Hepsi":
        symbols = all_tickers()
    elif universe_type == "XU100":
        symbols = select_symbols(index="XU100")
    elif universe_type == "BIST30":
        symbols = select_symbols(index="BIST30")
    else:
        symbols = UNIVERSE.get(universe_type.lower(), [])

    st.info(f"Toplam {len(symbols)} sembol taranacak.")

    condition = st.text_area(
        "Arama Koşulu",
        value="close > sma(close, 200) and rsi(close, 14) < 30",
        help="Örn: close > sma(close, 200) and rsi(close, 14) < 30"
    )

    cols_json = st.text_area(
        "Ek Sütunlar (JSON)",
        value='{"RSI": "rsi(close, 14)", "SMA200": "sma(close, 200)"}',
        help='{"Sütun Adı": "Formül"}'
    )

    asof_date = st.date_input("Tarama Tarihi (Asof)", value=pd.Timestamp.now())
    timeframe = st.selectbox("Zaman Dilimi", ["1d", "1w", "1mo"])

    scan_button = st.button("🚀 Taramayı Başlat", use_container_width=True)

if scan_button:
    try:
        cols_dict = json.loads(cols_json) if cols_json.strip() else {}
        with st.spinner("Taranıyor..."):
            results = scan(
                symbols=symbols,
                condition=condition,
                columns=cols_dict,
                asof=asof_date.strftime("%Y-%m-%d"),
                timeframe=timeframe
            )
        
        st.session_state["scan_results"] = results
        st.session_state["scan_asof"] = asof_date
        st.session_state["scan_tf"] = timeframe
        st.success(f"{len(results)} sembol koşula uyuyor.")
        
    except Exception as e:
        st.error(f"Tarama hatası: {e}")

if "scan_results" in st.session_state:
    df = st.session_state["scan_results"]
    
    if not df.empty or df.attrs.get("errors"):
        # Hataları göster
        errs = df.attrs.get("errors", {})
        if errs:
            with st.expander(f"⚠️ Hatalı Semboller ({len(errs)})"):
                for s, m in errs.items():
                    st.write(f"- **{s}**: {m}")

        if not df.empty:
            st.subheader("📊 Sonuçlar")
            # Seçim için bir kolon ekleyelim
            selected_symbol = st.selectbox("Grafikte incelemek için sembol seçin", [""] + df["symbol"].tolist())
            
            st.dataframe(df, use_container_width=True, hide_index=True)

            if selected_symbol:
                st.divider()
                st.subheader(f"📈 {selected_symbol} Grafiği")
                try:
                    asof = st.session_state["scan_asof"]
                    tf = st.session_state["scan_tf"]
                    end_str = (pd.Timestamp(asof) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
                    prices = read_prices(selected_symbol, end=end_str, timeframe=tf)
                    
                    # Grafik için basit bir SMA200 ekleyelim
                    overlays = {"SMA200": prices["close"].rolling(200).mean()}
                    fig = price_chart(prices, overlays=overlays)
                    st.plotly_chart(fig, use_container_width=True)
                except Exception as e:
                    st.error(f"Grafik yüklenemedi: {e}")
    else:
        st.warning("Koşula uyan sembol bulunamadı.")
