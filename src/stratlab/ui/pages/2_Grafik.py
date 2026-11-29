"""Grafik İnceleme Sayfası (G-066)."""

import datetime
import os
import streamlit as st
import streamlit.components.v1 as components

from stratlab.data.loader import load_prices
from stratlab.data.symbols import load_symbols
from stratlab.data.store import resample_prices
from stratlab.indicators import registry as indicator_registry
from stratlab.ui.layers import indicator_layers
from stratlab.ui.charts import price_chart
from stratlab.ui.tv_chart import chart_height, chart_html, chart_payload

st.set_page_config(page_title="Grafik İnceleme - Strateji Laboratuvarı", layout="wide")

st.title("Grafik İnceleme")
st.write("Sembolleri, teknik göstergeleri ve formülleri grafik üzerinde inceleyin.")

st.sidebar.header("Ayarlar")

symbols_df = load_symbols()  # G-062 listesi; bozuksa hata görünsün (sessizce eski listeye dönülmez)
groups = ["Tümü"] + sorted(symbols_df["group"].dropna().unique())
indices = ["Tümü"] + sorted({name for names in symbols_df["indices"] for name in names})

selected_group = st.sidebar.selectbox("Grup", groups, key="group_filter")
selected_index = st.sidebar.selectbox("Endeks", indices, key="index_filter")

filtered = symbols_df
if selected_group != "Tümü":
    filtered = filtered[filtered["group"] == selected_group]
if selected_index != "Tümü":
    filtered = filtered[filtered["indices"].apply(lambda names: selected_index in names)]
filtered_syms = filtered["symbol"].tolist()
if not filtered_syms:
    st.sidebar.warning("Bu süzgeçle sembol yok; bütün liste gösteriliyor.")
    filtered_syms = symbols_df["symbol"].tolist()

selected_symbol = st.sidebar.selectbox("Sembol", filtered_syms, key="symbol_select")

def_start = datetime.date(2020, 1, 1)
def_end = datetime.date.today()
start_date = st.sidebar.date_input("Başlangıç Tarihi", def_start, key="start_date")
end_date = st.sidebar.date_input("Bitiş Tarihi", def_end, key="end_date")

tf_options = {"1d": "Günlük", "1w": "Haftalık", "1mo": "Aylık"}
timeframe = st.sidebar.selectbox(
    "Zaman Dilimi", list(tf_options.keys()), format_func=lambda x: tf_options[x], key="timeframe_select"
)

log_scale = st.sidebar.checkbox("Logaritmik Ölçek", value=False, key="log_scale_check")
chart_options = ["TradingView tarzı", "Basit (Plotly)"]
chart_engine = st.sidebar.selectbox(
    "Grafik Motoru",
    chart_options,
    index=1 if os.environ.get("STRATLAB_GRAFIK") == "plotly" else 0,
    key="chart_engine_select",
)

st.sidebar.subheader("Göstergeler")
available_indicators = sorted(indicator_registry.names())
selected_inds = st.sidebar.multiselect("Göstergeler", available_indicators, key="indicators_select")

selections = []
for ind_name in selected_inds:
    st.sidebar.markdown(f"**{ind_name.upper()} Parametreleri**")
    defn = indicator_registry.get(ind_name)
    param_specs = defn.param_specs

    params = {}
    for p_name, spec in param_specs.items():
        p_type = spec.get("type", "int")
        default_val = spec.get("default", 14)
        min_val = spec.get("min", 1)
        max_val = spec.get("max", 500)

        if p_type == "int":
            params[p_name] = int(
                st.sidebar.number_input(
                    f"{ind_name} - {p_name}",
                    min_value=int(min_val),
                    max_value=int(max_val),
                    value=int(default_val),
                    key=f"{ind_name}_{p_name}",
                )
            )
        elif p_type == "float":
            params[p_name] = float(
                st.sidebar.number_input(
                    f"{ind_name} - {p_name}",
                    min_value=float(min_val),
                    max_value=float(max_val),
                    value=float(default_val),
                    key=f"{ind_name}_{p_name}",
                )
            )

    disp = st.sidebar.selectbox(
        f"{ind_name} Konumu",
        ["fiyat", "panel"],
        index=0 if defn.display == "fiyat" else 1,  # varsayılan konum kayıttan (G-064)
        key=f"{ind_name}_disp",
    )
    selections.append({"name": ind_name, "params": params, "display": disp})

st.sidebar.subheader("Özel Formül")
formula_input = st.sidebar.text_input("Formül (örn: rsi(close, 14))", value="", key="formula_input")
if formula_input.strip():
    formula_disp = st.sidebar.selectbox("Formül Konumu", ["panel", "fiyat"], index=0, key="formula_disp")
    selections.append({"formula": formula_input.strip(), "display": formula_disp})

if selected_symbol:
    try:
        df = load_prices(selected_symbol, str(start_date), str(end_date))
        if timeframe in ["1w", "1mo"]:
            df = resample_prices(df, timeframe)

        overlays, panels = indicator_layers(df, selections)

        st.subheader(f"{selected_symbol} ({tf_options[timeframe]})")
        st.caption(f"{len(df)} mum")

        if chart_engine == "TradingView tarzı":
            payload = chart_payload(df, overlays=overlays, panels=panels, log_scale=log_scale)
            components.html(chart_html(payload), height=chart_height(payload))
        else:
            fig = price_chart(df, overlays=overlays, panels=panels)
            if log_scale:
                fig.update_yaxes(type="log", row=1, col=1)
            st.plotly_chart(fig, use_container_width=True)

    except Exception as e:
        st.error(f"Grafik oluşturulurken hata: {e}")
