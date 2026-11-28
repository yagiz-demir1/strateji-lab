'''Strateji Laboratuvarı Streamlit web arayüzü (G-019, G-025, G-029, G-036, G-037, G-038, G-039, G-042).'''

import datetime
import os
import pandas as pd
import streamlit as st

from stratlab.data.universe import all_tickers
from stratlab.strategies import STRATEGIES
from stratlab.strategies.cards import CARDS
from stratlab.strategies.rules import IndicatorSpec, Rule, rule_positions
from stratlab.ui.logic import run_selected
from stratlab.ui.params import PARAM_SPECS
from stratlab.ui.charts import price_chart, strategy_overlays, trade_markers
from stratlab.reports.format import fmt_pct, fmt_num
from stratlab.results.db import log_trial

st.set_page_config(page_title="Strateji Laboratuvarı", layout="wide")

st.title("Strateji Laboratuvarı")
st.write("Yatırım stratejilerini test edin ve al-tut ile karşılaştırın.")

st.sidebar.header("Ayarlar")

# G-039: denemelerin kaydedileceği veritabanı (testlerde STRATLAB_DB ile geçici dosya verilir)
db_path = st.sidebar.text_input(
    "Veritabanı Yolu", value=os.environ.get("STRATLAB_DB", "results/sonuclar.sqlite"), key="db_path_input"
)

# G-039: Dönem seçimi; elle denemeler varsayılan olarak ayrılmış son 2 yılı görmez (G-030)
period_labels = {"gelistirme": "Geliştirme", "final": "Final"}
selected_period = st.sidebar.selectbox(
    "Dönem", list(period_labels), index=0, format_func=lambda p: period_labels[p], key="period_select"
)
if selected_period == "final":
    st.warning("Final dönemi: bu sonuçlara bakarak strateji değiştirmeyin (aşırı uyum).")

# Varlık seçimi
all_t = all_tickers()
selected_ticker = st.sidebar.selectbox("Varlık (Ticker)", all_t, key="ticker_select")

# Strateji seçimi (Özel strateji dahil)
strategy_options = list(STRATEGIES.keys()) + ["ozel"]
selected_strategy = st.sidebar.selectbox(
    "Strateji", strategy_options,
    format_func=lambda s: "Özel Strateji (Kural Kurucu)" if s == "ozel" else s,
    key="strategy_select"
)

# Özel strateji (G-042) veya standart strateji parametreleri
custom_rules = None
if selected_strategy == "ozel":
    st.sidebar.subheader("Özel Strateji Kural Kurucu")
    ind_choices = ["close", "sma", "ema", "rsi", "macd", "stochastic", "williams_r", "cci", "adx"]
    op_choices = [">", "<", "crosses_above", "crosses_below"]

    st.sidebar.markdown("**Giriş Kuralı**")
    ent_name = st.sidebar.selectbox("Giriş Gösterge", ind_choices, key="ent_ind")
    ent_p = st.sidebar.number_input("Giriş Periyot", min_value=1, value=14, key="ent_p")
    ent_op = st.sidebar.selectbox("Giriş Operatör", op_choices, key="ent_op")
    ent_target_type = st.sidebar.selectbox("Giriş Karşı Taraf", ["Sayı", "Gösterge"], key="ent_t_type")
    if ent_target_type == "Sayı":
        ent_right = st.sidebar.number_input("Giriş Değer", value=30.0, key="ent_val")
    else:
        ent_r_name = st.sidebar.selectbox("Giriş Sağ Gösterge", ind_choices, key="ent_r_ind")
        ent_r_p = st.sidebar.number_input("Giriş Sağ Periyot", min_value=1, value=50, key="ent_r_p")
        ent_right = IndicatorSpec(name=ent_r_name, params={"window": int(ent_r_p)})

    st.sidebar.markdown("**Çıkış Kuralı**")
    ext_name = st.sidebar.selectbox("Çıkış Gösterge", ind_choices, key="ext_ind")
    ext_p = st.sidebar.number_input("Çıkış Periyot", min_value=1, value=14, key="ext_p")
    ext_op = st.sidebar.selectbox("Çıkış Operatör", op_choices, key="ext_op")
    ext_target_type = st.sidebar.selectbox("Çıkış Karşı Taraf", ["Sayı", "Gösterge"], key="ext_t_type")
    if ext_target_type == "Sayı":
        ext_right = st.sidebar.number_input("Çıkış Değer", value=70.0, key="ext_val")
    else:
        ext_r_name = st.sidebar.selectbox("Çıkış Sağ Gösterge", ind_choices, key="ext_r_ind")
        ext_r_p = st.sidebar.number_input("Çıkış Sağ Periyot", min_value=1, value=200, key="ext_r_p")
        ext_right = IndicatorSpec(name=ext_r_name, params={"window": int(ext_r_p)})

    entry_spec = IndicatorSpec(name=ent_name, params={"window": int(ent_p)})
    exit_spec = IndicatorSpec(name=ext_name, params={"window": int(ext_p)})
    custom_rules = {
        "entry": Rule(left=entry_spec, op=ent_op, right=ent_right),
        "exit": Rule(left=exit_spec, op=ext_op, right=ext_right)
    }
    user_params = {}
else:
    st.sidebar.subheader("Parametreler")
    user_params = {}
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

# Strateji Kartı Bilgileri (G-029)
if selected_strategy != "ozel":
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

# Tarih aralığı
def_start = datetime.date(2015, 1, 1)
def_end = datetime.date.today()

start_date = st.sidebar.date_input("Başlangıç Tarihi", def_start, key="start_date")
end_date = st.sidebar.date_input("Bitiş Tarihi", def_end, key="end_date")

cost_bps = st.sidebar.number_input(
    "İşlem Maliyeti (baz puan)", min_value=0.0, value=10.0, step=1.0, key="cost_bps"
)

run_clicked = st.sidebar.button(
    "Çalıştır", key="run_button"
)

if run_clicked:
    try:
        with st.spinner("Backtest çalıştırılıyor..."):
            if selected_strategy == "ozel":
                from stratlab.data.loader import load_prices
                from stratlab.data.cleaning import clean_prices
                from stratlab.engine.backtest import run_backtest
                from stratlab.reports.comparison import comparison_table
                from stratlab.metrics import trade_count, hit_rate

                df = load_prices(selected_ticker, str(start_date), str(end_date))
                df, _ = clean_prices(df)
                close = df["close"]
                positions = rule_positions(df, custom_rules["entry"], custom_rules["exit"])
                strat_bt = run_backtest(close, positions, cost_bps=float(cost_bps))
                bench_positions = pd.Series(1, index=close.index)
                bench_bt = run_backtest(close, bench_positions, cost_bps=float(cost_bps))
                comp = comparison_table(strat_bt["equity"], bench_bt["equity"])
                t_count = trade_count(positions)
                h_rate = hit_rate(close, positions)
                metrics = {
                    "Toplam Getiri": comp.loc["Toplam Getiri", "Strateji"],
                    "Yıllık Getiri": comp.loc["Yıllık Getiri", "Strateji"],
                    "Yıllık Volatilite": comp.loc["Yıllık Volatilite", "Strateji"],
                    "Sharpe Oranı": comp.loc["Sharpe Oranı", "Strateji"],
                    "En Büyük Düşüş": comp.loc["En Büyük Düşüş", "Strateji"],
                    "İşlem Sayısı": t_count,
                    "İsabet Oranı": h_rate,
                }
                result = {
                    "prices": df,
                    "positions": positions,
                    "strat_equity": strat_bt["equity"],
                    "bench_equity": bench_bt["equity"],
                    "comparison": comp,
                    "metrics": metrics,
                }
            else:
                result = run_selected(
                    ticker=selected_ticker,
                    strategy=selected_strategy,
                    start=str(start_date),
                    end=str(end_date),
                    cost_bps=float(cost_bps),
                    period=selected_period,
                    params=user_params,
                )

        try:
            log_trial(db_path, {
                "ticker": selected_ticker, "strategy": selected_strategy,
                "params": user_params if selected_strategy != "ozel" else {"custom": True},
                "start": str(start_date), "end": str(end_date), "period": selected_period, "source": "arayuz",
            })
        except Exception as log_err:
            st.warning(f"Deneme kaydedilemedi ({log_err}); deflated Sharpe'ın deneme sayısı eksik kalabilir.")

        st.subheader(f"Sonuçlar: {selected_ticker} – {selected_strategy} ({period_labels[selected_period]})")

        st.subheader("Fiyat, Göstergeler ve İşaretler")
        overlays, panels = ({}, []) if selected_strategy == "ozel" else strategy_overlays(selected_strategy, result["prices"], params=user_params)
        markers = trade_markers(result["positions"])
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

        st.subheader("İşlem İstatistikleri")
        metrics_dict = result["metrics"]
        t_count = metrics_dict.get("İşlem Sayısı", 0)
        h_rate = metrics_dict.get("İsabet Oranı", float("nan"))
        h_rate_str = fmt_pct(h_rate)

        st.write(f"- **İşlem Sayısı:** {t_count}")
        st.write(f)- **İsabet Oranı:** {h_rate_str}")

    except Exception as e:
        st.error(f"Hata oluştu: {e}")
else:
    st.info("Kenar çubuğundan ayarları seçip 'Çalıştır' butonuna basın.")
