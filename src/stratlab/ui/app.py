"""Strateji Laboratuvarı Streamlit web arayüzü (G-019, G-025, G-029, G-036, G-037, G-038, G-039, G-042, G-043, G-045)."""

import datetime
import os
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from stratlab.data.universe import all_tickers
from stratlab.strategies import STRATEGIES
from stratlab.strategies.cards import CARDS
from stratlab.strategies.rules import INDICATOR_NAMES, OPERATORS, Rule, rule_to_dict, spec_from_period
from stratlab.ui.logic import run_selected
from stratlab.ui.params import PARAM_SPECS
from stratlab.ui.charts import price_chart, strategy_overlays, trade_markers
from stratlab.ui.tv_chart import chart_height, chart_html, chart_payload
from stratlab.reports.format import fmt_pct, fmt_num
from stratlab.results.db import log_trial, count_trials
from stratlab.validation.holdout import holdout_start

st.set_page_config(page_title="Strateji Laboratuvarı", layout="wide")

st.title("Strateji Laboratuvarı")
st.write("Yatırım stratejilerini test edin ve al-tut ile karşılaştırın.")

st.sidebar.header("Ayarlar")

# G-039: denemelerin kaydedileceği veritabanı
db_path = st.sidebar.text_input(
    "Veritabanı Yolu", value=os.environ.get("STRATLAB_DB", "results/sonuclar.sqlite"), key="db_path_input"
)

# G-039 & G-045: Dönem seçimi
period_labels = {"gelistirme": "Geliştirme", "final": "Final"}
selected_period = st.sidebar.selectbox(
    "Dönem", list(period_labels), index=0, format_func=lambda p: period_labels[p], key="period_select"
)

cutoff_val = holdout_start()
if selected_period == "final":
    st.warning("Final dönemi: bu sonuçlara bakarak strateji değiştirmeyin (aşırı uyum).")
    # G-045: Final seçiliyken kaç kez çalıştırıldığını göster
    final_runs_count = count_trials(db_path, "final")
    st.sidebar.info(f"Final dönemi bu veritabanında {final_runs_count} kez çalıştırıldı.")

# G-043: grafik türü
chart_options = ["TradingView tarzı", "Basit (Plotly)"]
chart_engine = st.sidebar.selectbox(
    "Grafik", chart_options, index=1 if os.environ.get("STRATLAB_GRAFIK") == "plotly" else 0,
    key="chart_engine_select",
)

# Varlık seçimi
all_t = all_tickers()
selected_ticker = st.sidebar.selectbox("Varlık (Ticker)", all_t, key="ticker_select")

# Strateji seçimi
CUSTOM = "ozel"
selected_strategy = st.sidebar.selectbox(
    "Strateji", list(STRATEGIES.keys()) + [CUSTOM],
    format_func=lambda s: "Özel strateji (kural kurucu)" if s == CUSTOM else s, key="strategy_select",
)


def rule_inputs(title: str, prefix: str, default_value: float) -> Rule:
    """Kenar çubuğunda bir kuralın seçim kutularını çizer (G-042)."""
    st.sidebar.markdown(f"**{title}**")
    name = st.sidebar.selectbox(f"{title}: gösterge", INDICATOR_NAMES, index=INDICATOR_NAMES.index("rsi"),
                                key=f"{prefix}_ind")
    period = st.sidebar.number_input(f"{title}: periyot", min_value=1, max_value=500, value=14, key=f"{prefix}_p")
    op = st.sidebar.selectbox(f"{title}: işlem", OPERATORS, index=1 if prefix == "entry" else 0, key=f"{prefix}_op")
    side = st.sidebar.selectbox(f"{title}: karşı taraf", ["Sayı", "Gösterge"], key=f"{prefix}_side")
    if side == "Sayı":
        right = float(st.sidebar.number_input(f"{title}: değer", value=default_value, key=f"{prefix}_val"))
    else:
        r_name = st.sidebar.selectbox(f"{title}: karşı gösterge", INDICATOR_NAMES, index=INDICATOR_NAMES.index("sma"),
                                      key=f"{prefix}_r_ind")
        r_period = st.sidebar.number_input(f"{title}: karşı periyot", min_value=1, max_value=500, value=50,
                                           key=f"{prefix}_r_p")
        right = spec_from_period(r_name, int(r_period))
    return Rule(spec_from_period(name, int(period)), op, right)


user_params = {}
custom_rules = None
if selected_strategy == CUSTOM:
    st.sidebar.subheader("Kural kurucu")
    custom_rules = (rule_inputs("Giriş", "entry", 30.0), rule_inputs("Çıkış", "exit", 70.0))
else:
    st.sidebar.subheader("Parametreler")
for p_name, spec in PARAM_SPECS.get(selected_strategy, {}).items():
    widget_key = f"param_{selected_strategy}_{p_name}"
    if spec["type"] == "select":
        options = spec["options"]
        user_params[p_name] = st.sidebar.selectbox(
            p_name, options, index=options.index(spec["default"]), key=widget_key
        )
    elif spec["type"] == "int":
        user_params[p_name] = int(st.sidebar.number_input(
            p_name, min_value=int(spec["min"]), max_value=int(spec["max"]),
            value=int(spec["default"]), step=int(spec["step"]), key=widget_key,
        ))
    else:
        user_params[p_name] = float(st.sidebar.number_input(
            p_name, min_value=float(spec["min"]), max_value=float(spec["max"]),
            value=float(spec["default"]), step=float(spec["step"]), key=widget_key,
        ))

card = CARDS.get(selected_strategy)
if card:
    st.sidebar.markdown("---")
    st.sidebar.subheader("Strateji Kartı")
    st.sidebar.markdown(f"**Başlık:** {card.title}")
    st.sidebar.markdown(f"**Kaynak:** {card.source}")
    st.sidebar.markdown(f"**Hipotez:** {card.hypothesis}")
    rules_md = "\n".join([f"- {r}" for r in card.rules])
    st.sidebar.markdown(f"**Kurallar:**\n{rules_md}")
    st.sidebar.markdown(f"**Parametreler:** `{card.params}`")

def_start = datetime.date(2015, 1, 1)
def_end = datetime.date.today()

start_date = st.sidebar.date_input("Başlangıç Tarihi", def_start, key="start_date")
end_date = st.sidebar.date_input("Bitiş Tarihi", def_end, key="end_date")

cost_bps = st.sidebar.number_input(
    "İşlem Maliyeti (baz puan)", min_value=0.0, value=10.0, step=1.0, key="cost_bps"
)

run_clicked = st.sidebar.button("Çalıştır", key="run_button")

if run_clicked:
    try:
        with st.spinner("Backtest çalıştırılıyor..."):
            result = run_selected(
                ticker=selected_ticker,
                strategy=selected_strategy,
                start=str(start_date),
                end=str(end_date),
                cost_bps=float(cost_bps),
                period=selected_period,
                params=user_params if custom_rules is None else None,
                rules=custom_rules,
                cutoff=cutoff_val,
            )

        try:
            log_trial(db_path, {
                "ticker": selected_ticker, "strategy": selected_strategy,
                "params": user_params if custom_rules is None else {"giris": rule_to_dict(custom_rules[0]),
                                                                   "cikis": rule_to_dict(custom_rules[1])},
                "start": str(start_date), "end": str(end_date), "period": selected_period, "source": "arayuz",
            })
        except Exception as log_err:
            st.warning(f"Deneme kaydedilemedi ({log_err}); deflated Sharpe'ın deneme sayısı eksik kalabilir.")

        st.subheader(f"Sonuçlar: {selected_ticker} – {selected_strategy} ({period_labels[selected_period]})")

        st.subheader("Fiyat, Göstergeler ve İşaretler")
        overlays, panels = (({}, []) if custom_rules is not None
                            else strategy_overlays(selected_strategy, result["prices"], params=user_params))
        markers = trade_markers(result[
            "positions"
        ])
        if chart_engine == "TradingView tarzı":
            payload = chart_payload(result["prices"], overlays=overlays, panels=panels, markers=markers)
            components.html(chart_html(payload), height=chart_height(payload))
        else:
            fig = price_chart(result["prices"], overlays=overlays, panels=panels, markers=markers)
            st.plotly_chart(fig, use_container_width=True)

        st.subheader("Sermaye Eğrisi")
        chart_df = pd.DataFrame(
            {
                "Strateji": result["strat_equity"],
                "Al-tut": result["bench_equity"],
            }
        )
        st.line_chart(chart_df)

        st.subheader("Performans Karşılaştırması")
        comp_df = result["comparison"]

        formatted_rows = []
        for idx, row in comp_df.iterrows():
            formatter = fmt_num if idx == "Sharpe Oranı" else fmt_pct
            formatted_rows.append(
                {
                    "Metrik": idx,
                    "Strateji": formatter(row["Strateji"]),
                    "Al-tut": formatter(row["Al-tut"]),
                    "Fark": formatter(row["Fark"]),
                }
            )

        st.table(pd.DataFrame(formatted_rows))

        st.subheader(
            "İşlem İstatistikleri"
        )
        metrics_dict = result["metrics"]
        t_count = metrics_dict.get("İşlem Sayısı", 0)
        h_rate = metrics_dict.get("İsabet Oranı", float("nan"))
        h_rate_str = fmt_pct(h_rate)

        st.write(f"- **İşlem Sayısı:** {t_count}")
        st.write(f"- **İsabet Oranı:** {h_rate_str}")

    except Exception as e:
        st.error(f"Hata oluştu: {e}")
else:
    st.info("Kenar çubuğundan ayarları seçip 'Çalıştır' butonuna basın.")
