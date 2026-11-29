"""Strateji Laboratuvarı Streamlit web arayüzü (G-019, G-025, G-029, G-036, G-037, G-038, G-039, G-042, G-043, G-045, G-071)."""

import datetime
import os
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from stratlab.data.universe import all_tickers
from stratlab.strategies import STRATEGIES
from stratlab.strategies.cards import CARDS
from stratlab.strategies.rules import OPERATORS, Rule, indicator_names, rule_to_dict, spec_from_period
from stratlab.ui.logic import run_selected
from stratlab.ui.params import PARAM_SPECS
from stratlab.ui.charts import price_chart, strategy_overlays, trade_markers
from stratlab.ui.tv_chart import chart_height, chart_html, chart_payload
from stratlab.reports.format import fmt_pct, fmt_num
from stratlab.results.db import count_trials, log_trial
from stratlab.validation.holdout import holdout_start
from stratlab.ui.options import run_options, options_note, EXECUTION_LABELS, CURRENCY_LABELS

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

# G-043: grafik türü (TradingView tarzı internet gerektirir; yoksa Plotly)
# Testlerde (conftest) STRATLAB_GRAFIK=plotly ile varsayılan Plotly olur; eski grafik testleri değişmeden çalışır.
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
    """Kenar çubuğunda bir kuralın (gösterge, işlem, karşı taraf) seçim kutularını çizer (G-042)."""
    st.sidebar.markdown(f"**{title}**")
    name = st.sidebar.selectbox(f"{title}: gösterge", indicator_names(), index=indicator_names().index("rsi"),
                                key=f"{prefix}_ind")
    period = st.sidebar.number_input(f"{title}: periyot", min_value=1, max_value=500, value=14, key=f"{prefix}_p")
    op = st.sidebar.selectbox(f"{title}: işlem", OPERATORS, index=1 if prefix == "entry" else 0, key=f"{prefix}_op")
    side = st.sidebar.selectbox(f"{title}: karşı taraf", ["Sayı", "Gösterge"], key=f"{prefix}_side")
    if side == "Sayı":
        right = float(st.sidebar.number_input(f"{title}: değer", value=default_value, key=f"{prefix}_val"))
    else:
        r_name = st.sidebar.selectbox(f"{title}: karşı gösterge", indicator_names(), index=indicator_names().index("sma"),
                                      key=f"{prefix}_r_ind")
        r_period = st.sidebar.number_input(f"{title}: karşı periyot", min_value=1, max_value=500, value=50,
                                           key=f"{prefix}_r_p")
        right = spec_from_period(r_name, int(r_period))
    return Rule(spec_from_period(name, int(period)), op, right)


# Strateji parametreleri (G-038): varsayılanlar STRATEGY_PARAMS ile aynı
user_params = {}
custom_rules = None
if selected_strategy == CUSTOM:
    # G-042: özel strateji; varsayılan örnek RSI < 30 giriş, RSI > 70 çıkış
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

# Strateji Kartı Bilgileri (G-029)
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
def_start = datetime.date(2015, 1, 1)  # geliştirme dönemi son 2 yıl hariç olduğu için uzun veri
def_end = datetime.date.today()

start_date = st.sidebar.date_input("Başlangıç Tarihi", def_start, key="start_date")
end_date = st.sidebar.date_input("Bitiş Tarihi", def_end, key="end_date")

cost_bps = st.sidebar.number_input(
    "İşlem Maliyeti (baz puan)", min_value=0.0, value=10.0, step=1.0, key="cost_bps"
)

# G-071: İşlem seçenekleri
execution = st.sidebar.selectbox(
    "İşlem zamanı",
    list(EXECUTION_LABELS.keys()),
    format_func=lambda x: EXECUTION_LABELS[x],
    key="execution_select",
)
borrow_bps = st.sidebar.number_input(
    "Ödünç maliyeti (yıllık baz puan)",
    min_value=0.0,
    value=0.0,
    step=5.0,
    key="borrow_bps_input",
)
base_currency = st.sidebar.selectbox(
    "Ölçüm para birimi",
    list(CURRENCY_LABELS.keys()),
    format_func=lambda x: CURRENCY_LABELS[x],
    key="currency_select",
)
cash_enabled = st.sidebar.checkbox("Nakit getirisi (faiz)", value=True, key="cash_checkbox")

run_clicked = st.sidebar.button("Çalıştır", key="run_button")

if run_clicked:
    try:
        # Seçenekleri doğrula
        opts = run_options(
            execution=execution,
            borrow_bps=borrow_bps,
            base_currency=base_currency,
            cash=cash_enabled,
        )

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
                cutoff=holdout_start(),  # G-045: sabit final sınırı
                **opts,
            )

        # G-039: her çalıştırma bir deneme olarak kaydedilir (deflated Sharpe'ın deneme sayısına girer)
        try:
            log_trial(db_path, {
                "ticker": selected_ticker, "strategy": selected_strategy,
                "params": user_params if custom_rules is None else {"giris": rule_to_dict(custom_rules[0]),
                                                                   "cikis": rule_to_dict(custom_rules[1])},
                "start": str(start_date), "end": str(end_date), "period": selected_period, "source": "arayuz",
            })
        except Exception as log_err:  # kayıt başarısızsa gizlenmez: deneme sayısı eksik kalır
            st.warning(f"Deneme kaydedilemedi ({log_err}); deflated Sharpe'ın deneme sayısı eksik kalabilir.")

        st.subheader(f"Sonuçlar: {selected_ticker} – {selected_strategy} ({period_labels[selected_period]}) ")

        # G-071: Çalıştırma özeti ve notlar
        st.caption(options_note(opts, result["cash_currency"], result["cash_rates_found"]))
        if result.get("notes"):
            for note in result["notes"]:
                st.caption(f"Not: {note}")

        if selected_period == "final":
            # G-045: final döneminin kaç kez görüldüğü (bu çalıştırma dahil)
            st.info(f"Final dönemi bu veritabanında {count_trials(db_path, 'final')} kez çalıştırıldı.")

        # G-036 / G-037: Gösterge katmanları, işaretler ve Hacim Mum Grafiği (Plotly)
        st.subheader("Fiyat, Göstergeler ve İşaretler")
        overlays, panels = (({}, []) if custom_rules is not None
                            else strategy_overlays(selected_strategy, result["prices"], params=user_params))
        markers = trade_markers(result["positions"])
        if chart_engine == "TradingView tarzı":
            payload = chart_payload(result["prices"], overlays=overlays, panels=panels, markers=markers)
            components.html(chart_html(payload), height=chart_height(payload))
        else:
            fig = price_chart(result["prices"], overlays=overlays, panels=panels, markers=markers)
            st.plotly_chart(fig, use_container_width=True)

        # Sermaye Eğrisi Grafiği
        st.subheader("Sermaye Eğrisi")
        chart_df = pd.DataFrame(
            {
                "Strateji": result["strat_equity"],
                "Al-tut": result["bench_equity"],
            }
        )
        st.line_chart(chart_df)

        # Karşılaştırma Tablosu (G-025)
        st.subheader("Performans Karşılaştırması")
        comp_df = result["comparison"]

        # Tabloyu Türkçe formatta göster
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

        # İşlem İstatistikleri (Tablonun altında)
        st.subheader("İşlem İstatistikleri")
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
