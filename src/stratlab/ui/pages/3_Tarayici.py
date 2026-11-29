"""Bütün sembollerde koşul arama arayüzü (G-068)."""

import json
import streamlit as st
import pandas as pd

from stratlab.data.symbols import load_symbols
from stratlab.scan.screener import scan
from stratlab.ui.charts import price_chart
from stratlab.data.store import read_prices, update_store

st.set_page_config(page_title="Tarayıcı | Strateji Laboratuvarı", layout="wide")

st.title("🔍 Tarayıcı")
st.markdown("Belirlediğiniz koşula uyan sembolleri bütün piyasada arayın.")

with st.sidebar:
    st.header("⚙️ Tarama Ayarları")
    
    # Sembol kümeleri G-062 listesinden: hepsi, grup ya da endeks (izleme listeleri G-067'de eklenecek).
    symbols_df = load_symbols()
    groups = sorted(symbols_df["group"].dropna().unique())
    indices = sorted({name for names in symbols_df["indices"] for name in names})
    choices = ["Hepsi"] + [f"Grup: {g}" for g in groups] + [f"Endeks: {i}" for i in indices]
    universe_type = st.selectbox("Sembol kümesi", choices, key="universe_select")
    if universe_type == "Hepsi":
        symbols = symbols_df["symbol"].tolist()
    elif universe_type.startswith("Grup: "):
        symbols = symbols_df.loc[symbols_df["group"] == universe_type[6:], "symbol"].tolist()
    else:
        name = universe_type[8:]
        symbols = symbols_df.loc[symbols_df["indices"].apply(lambda names: name in names), "symbol"].tolist()

    st.info(f"Toplam {len(symbols)} sembol taranacak.")
    # Tarayıcı depodan okur (G-063); depo boşsa ya da eskiyse önce buradan doldurulur.
    if st.button("Depodaki veriyi güncelle", key="update_store_button", use_container_width=True):
        with st.spinner("Fiyatlar indiriliyor..."):
            report = update_store(symbols, start="2015-01-01", end=(pd.Timestamp.now() + pd.Timedelta(days=1)).strftime("%Y-%m-%d"))
        st.success(f"{len(report['yazilan'])} sembol güncellendi.")
        if report["hatalar"]:
            st.warning("İndirilemeyen: " + ", ".join(report["hatalar"]))

    condition = st.text_area(
        "Arama Koşulu", key="condition_input",
        value="close > sma(close, 200) and rsi(close, 14) < 30",
        help="Örn: close > sma(close, 200) and rsi(close, 14) < 30"
    )

    cols_json = st.text_area(
        "Ek Sütunlar (JSON)", key="columns_input",
        value='{"RSI": "rsi(close, 14)", "SMA200": "sma(close, 200)"}',
        help='{"Sütun Adı": "Formül"}'
    )

    asof_date = st.date_input("Tarama Tarihi (Asof)", value=pd.Timestamp.now(), key="asof_input")
    timeframe = st.selectbox("Zaman Dilimi", ["1d", "1w", "1mo"], key="timeframe_select")

    scan_button = st.button("🚀 Taramayı Başlat", use_container_width=True, key="scan_button")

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
