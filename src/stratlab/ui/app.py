'''Strateji Laboratuvari Streamlit web arayuzu (G-019, G-025, G-029, G-036, G-037, G-038).'''

import datetime
import pandas as pd
import streamlit as st

from stratlab.data.universe import all_tickers
from stratlab.strategies import STRATEGIES
from stratlab.strategies.cards import CARDS
from stratlab.ui.params import PARAM_SPECS, build_strategy
from stratlab.ui.logic import run_selected
from stratlab.ui.charts import price_chart, strategy_overlays, trade_markers
from stratlab.reports.format import fmt_pct, fmt_num

st.set_page_config(page_title="Strateji Laboratuvari", layout="wide")

st.title("Strateji Laboratuvari")
st.write("Yatirim stratejilerini test edin ve al-tut ile karsilastirin.")

st.sidebar.header("Ayarlar")

# Varlik secimi
all_t = all_tickers()
selected_ticker = st.sidebar.selectbox("Varlik (Ticker)", all_t, key="ticker_select")

# Strateji secimi
selected_strategy = st.sidebar.selectbox("Strateji", list(STRATEGIES.keys()), key="strategy_select")

# Strateji Parametreleri (G-038)
st.sidebar.markdown("---")
st.sidebar.subheader("Parametreler")
param_specs = PARAM_SPECS.get(selected_strategy, {})
user_params = {}

for p_name, spec in param_specs.items():
    p_type = spec["type"]
    p_default = spec["default"]
    if p_type == "int":
        user_params[p_name] = st.sidebar.number_input(
            p_name,
            min_value=int(spec["min"]),
            max_value=int(spec["max"]),
            value=int(p_default),
            step=int(spec.get("step", 1)),
            key=f"param_{selected_strategy}_{p_name}",
        )
    elif p_type == "float":
        user_params[p_name] = st.sidebar.number_input(
            p_name,
            min_value=float(spec["min"]),
            max_value=float(spec["max"]),
            value=float(p_default),
            step=float(spec.get("step", 0.1)),
            key=f"param_{selected_strategy}_{p_name}",
        )
    elif p_type == "select":
        opts = spec["options"]
        user_params[p_name] = st.sidebar.selectbox(
            p_name,
            options=opts,
            index=opts.index(p_default) if p_default in opts else 0,
            key=f"param_{selected_strategy}_{p_name}",
        )

# Strateji Karti Bilgileri (G-029)
card = CARDS.get(selected_strategy)
if card:
    st.sidebar.markdown("---")
    st.sidebar.subheader("Strateji Karti")
    st.sidebar.markdown(f"**Baslik:** {card.title}")
    st.sidebar.markdown(f"**Kaynak:** {card.source}")
    st.sidebar.markdown(f"**Hipotez:** {card.hypothesis}")
    rules_md = "\n".join([f"- {r}" for r in card.rules])
    st.sidebar.markdown(f"**Kurallar:**\n{rules_md}")
    st.sidebar.markdown(f"**Parametreler:** `{card.params}`")

# Tarih araligi
def_start = datetime.date(2023, 1, 1)
def_end = datetime.date.today()

start_date = st.sidebar.date_input("Başlangıç Tarihi", def_start, key="start_date")
end_date = st.sidebar.date_input("Bitiş Tarihi", def_end, key="end_date")

cost_bps = st.sidebar.number_input(
    "Islem Maliyeti (baz puan)", min_value=0.0, value=10.0, step=1.0, key="cost_bps"
)

run_clicked = st.sidebar.button("Çalıştır", key="run_button")

if run_clicked:
    try:
        with st.spinner("Backtest calistiriliyor..."):
            result = run_selected(
                ticker=selected_ticker,
                strategy=selected_strategy,
                start=str(start_date),
                end=str(end_date),
                cost_bps=float(cost_bps),
                params=user_params,
            )

        st.subheader(f"Sonuclar: {selected_ticker} – {selected_strategy}")

        # G-036 / G-037: Gosterge katmanlari, isaretler ve Hacim Mum Grafik (Plotly)
        st.subheader("Fiyat, Gostergeler ve Isaretler")
        overlays, panels = strategy_overlays(selected_strategy, result["prices"], params=user_params)
        markers = trade_markers(result["positions"])
        fig = price_chart(result["prices"], overlays=overlays, panels=panels, markers=markers)
        st.plotly_chart(fig, use_container_width=True)

        # Sermaye Egrisi Grafigi
        st.subheader("Sermaye Egrisi")
        chart_df = pd.DataFrame(
            {
                "Strateji": result["strat_equity"],
                "Al-tut": result["bench_equity"],
            }
        )
        st.line_chart(chart_df)

        # Karsilastirma Tablosu (G-025)
        st.subheader(
            "Performans Karsilastirmasi"
        )
        comp_df = result[
            "comparison"
        ]

        # Tabloyu Turkce formatta goster
        formatted_rows = []
        for idx, row in comp_df.iterrows():
            formatter = fmt_num if idx == "Sharpe Oranı" else fmt_pct
            formatted_rows.append(
                {
                    "Metrik": idx,
                    "Strateji": formatter(row["Strateji"]),
                    "Al-tut": formatter(row["Al-tut"]),
                    "Fark": formatter(row[
                        "Fark"
                    ]),
                }
            )

        st.table(pd.DataFrame(formatted_rows))

        # Islem Istatistikleri
        st.subheader("Islem Istatistikleri")
        metrics_dict = result["metrics"]
        t_count = metrics_dict.get("Islem Sayisi", 0)
        h_rate = metrics_dict.get("Isabet Orani", float("nan"))
        h_rate_str = fmt_pct(h_rate)

        st.write(f"- **Islem Sayisi:** {t_count}")
        st.write(f"- **Isabet Orani:** {h_rate_str}")

    except Exception as e:
        st.error(f"Hata olustu: {e}")
else:
    st.info("Kenar cubugundan ayarlanip 'Calistir' butonuna basin.")
