'''Karşılaştırma sayfası için arka plan veri işleme ve özet fonksiyonları (G-028, G-033, G-034, G-035, G-039).'''

import pandas as pd

MIN_TRADES = 30


def comparison_frame(
    runs: pd.DataFrame,
    groups: list[str] | None = None,
    strategies: list[str] | None = None,
    period: str | None = None,
) -> pd.DataFrame:
    """Veritabanından gelen runs DataFrame'ini filtreler ve karşılaştırma tablosuna dönüştürür."""
    if runs.empty:
        return pd.DataFrame(
            columns=[
                "Grup",
                "Varlık",
                "Strateji",
                "Dönem",
                "Strateji getirisi",
                "Al-tut getirisi",
                "Getiri farkı",
                "Sharpe",
                "Al-tut Sharpe",
                "Sharpe farkı",
                "En büyük düşüş",
                "İşlem",
                "Yeterli işlem",
            ]
        )

    # Hatalı satırları ele
    df = runs[runs["error"].isna() | (runs["error"].astype(str) == "")].copy()

    # Toplu çalıştırma aynı veritabanına tekrar yapılırsa aynı kombinasyon birden çok kez bulunur;
    # her (varlık, strateji, dönem) için en son kayıt (en büyük id) kullanılır.
    if "id" in df.columns:
        df = df.sort_values("id")
    key = [col for col in ("ticker", "strategy", "period") if col in df.columns]
    df = df.drop_duplicates(subset=key, keep="last")
    if df.empty:
        return pd.DataFrame()

    if groups:
        df = df[df["grp"].isin(groups)]
    if strategies:
        df = df[df["strategy"].isin(strategies)]
    if period is not None:
        df = df[df["period"] == period]

    if df.empty:
        return pd.DataFrame()

    records = []
    for _, row in df.iterrows():
        t_ret = row.get("total_return", 0.0)
        b_ret = row.get("bench_total_return", 0.0)
        ret_diff = (t_ret - b_ret) if (pd.notna(t_ret) and pd.notna(b_ret)) else float("nan")

        sh = row.get("sharpe", 0.0)
        b_sh = row.get("bench_sharpe", 0.0)
        sh_diff = (sh - b_sh) if (pd.notna(sh) and pd.notna(b_sh)) else float(
            "nan"
        )

        trades = row.get("trades", 0)
        if pd.isna(trades):
            trades = 0
        trades = int(trades)

        sufficient = bool(trades >= MIN_TRADES)

        records.append({
            "Grup": row.get("grp"),
            "Varlık": row.get("ticker"),
            "Strateji": row.get("strategy"),
            "Dönem": row.get("period"),
            "Strateji getirisi": t_ret,
            "Al-tut getirisi": b_ret,
            "Getiri farkı": ret_diff,
            "Sharpe": sh,
            "Al-tut Sharpe": b_sh,
            "Sharpe farkı": sh_diff,
            "En büyük düşüş": row.get("max_drawdown", 0.0),
            "İşlem": trades,
            "Yeterli işlem": sufficient,
            "_sr_daily": row.get("sr_daily"),
            "_ret_skew": row.get("ret_skew"),
            "_ret_kurt": row.get("ret_kurt"),
            "_ex_sr_daily": row.get("ex_sr_daily"),
            "_ex_ret_skew": row.get("ex_ret_skew"),
            "_ex_ret_kurt": row.get("ex_ret_kurt"),
            "_n_days": row.get("n_days"),
        })

    res_df = pd.DataFrame(records)

    # Sharpe farkına göre büyükten küçüğe sırala
    if "Sharpe farkı" in res_df.columns:
        res_df = res_df.sort_values(by="Sharpe farkı", ascending=False).reset_index(drop=True)

    return res_df


def add_deflated_sharpe(frame: pd.DataFrame, runs: pd.DataFrame, db_path: str | None = None) -> pd.DataFrame:
    """Karşılaştırma tablosuna Deflated Sharpe Ratio (DSR) ve Anlamlılık sütunlarını ekler.

    G-039: Deneme sayısı N = toplu çalıştırma satırları + arayüz denemeleri (count_trials).
    """
    if frame.empty:
        frame["DSR"] = float("nan")
        frame["DSR (mutlak)"] = float("nan")
        frame["Anlamlı"] = False
        return frame

    from stratlab.validation.dsr import expected_max_sharpe, probabilistic_sharpe
    from stratlab.results.db import count_trials

    clean_runs = runs[runs["error"].isna() | (runs["error"].astype(str) == "")].copy()
    if "id" in clean_runs.columns:
        clean_runs = clean_runs.sort_values("id")
    key = [col for col in ("ticker", "strategy", "period") if col in clean_runs.columns]
    if key:
        clean_runs = clean_runs.drop_duplicates(subset=key, keep="last")

    # Fazla getiri ve mutlak Sharpe varyans haritaları (deneme sayısı N = toplu satır + arayüz denemesi)
    ex_stats_map = {}
    abs_stats_map = {}
    for p in frame["Dönem"].unique():
        p_runs = clean_runs[clean_runs["period"] == p]
        
        # Arayüz denemeleri (varsayılan veritabanı yolu results/sonuclar.sqlite)
        target_db = db_path if db_path is not None else "results/sonuclar.sqlite"
        ui_trials_count = count_trials(target_db, p)

        # Fazla getiri
        if "ex_sr_daily" in p_runs.columns:
            p_ex = p_runs[p_runs["ex_sr_daily"].notna()]
            n_batch = len(p_ex)
            total_trials_ex = n_batch + ui_trials_count
            var_ex = p_ex["ex_sr_daily"].var(ddof=1) if n_batch > 1 else 0.0
            ex_stats_map[p] = (total_trials_ex, var_ex)
        else:
            ex_stats_map[p] = (ui_trials_count, 0.0)

        # Mutlak Sharpe
        if "sr_daily" in p_runs.columns:
            p_abs = p_runs[p_runs["sr_daily"].notna()]
            n_batch_abs = len(p_abs)
            total_trials_abs = n_batch_abs + ui_trials_count
            var_abs = p_abs["sr_daily"].var(ddof=1) if n_batch_abs > 1 else 0.0
            abs_stats_map[p] = (total_trials_abs, var_abs)
        else:
            abs_stats_map[p] = (ui_trials_count, 0.0)

    dsr_list = []
    dsr_abs_list = []
    sig_list = []

    for _, row in frame.iterrows():
        period = row["Dönem"]
        
        # --- 1. Fazla Getiri Tabanlı DSR (G-035/G-039) ---
        n_trials_ex, var_ex = ex_stats_map.get(period, (0, 0.0))
        ex_sr = row.get("_ex_sr_daily")
        n_days = row.get("_n_days")
        ex_skew = row.get("_ex_ret_skew")
        ex_kurt = row.get("_ex_ret_kurt")

        if pd.isna(ex_sr) or n_trials_ex == 0 or pd.isna(n_days):
            dsr_list.append(float("nan"))
            sig_list.append(False)
        else:
            sr_star_ex = expected_max_sharpe(n_trials_ex, var_ex)
            dsr_val = probabilistic_sharpe(ex_sr, sr_star_ex, int(n_days), ex_skew, ex_kurt)
            dsr_list.append(dsr_val)
            sig_list.append(bool(dsr_val >= 0.95))

        # --- 2. Mutlak DSR (Eski G-033 uyumluluğu için 'DSR (mutlak)') ---
        n_trials_abs, var_abs = abs_stats_map.get(period, (0, 0.0))
        abs_sr = row.get("_sr_daily")
        abs_skew = row.get("_ret_skew")
        abs_kurt = row.get("_ret_kurt")

        if pd.isna(abs_sr) or n_trials_abs == 0 or pd.isna(n_days):
            dsr_abs_list.append(float(
                "nan"
            ))
        else:
            sr_star_abs = expected_max_sharpe(n_trials_abs, var_abs)
            dsr_abs_val = probabilistic_sharpe(abs_sr, sr_star_abs, int(n_days), abs_skew, abs_kurt)
            dsr_abs_list.append(dsr_abs_val)

    frame["DSR"] = dsr_list
    frame["DSR (mutlak)"] = dsr_abs_list
    frame["Anlamlı"] = sig_list

    internal_cols = [c for c in frame.columns if c.startswith("_")]
    return frame.drop(columns=internal_cols)


def beat_count(frame: pd.DataFrame) -> tuple[int, int]:
    """Sharpe'ı al-tut'tan büyük olan satır sayısını ve toplam hatasız satır sayısını döndürür."""
    if frame.empty:
        return (0, 0)
    beaten = int((frame["Sharpe"] > frame["Al-tut Sharpe"]).sum())
    return (beaten, len(frame))


def sharpe_diff_pivot(frame: pd.DataFrame) -> pd.DataFrame:
    """Varlık x Strateji Sharpe farkı pivot tablosunu döndürür."""
    if frame.empty:
        return pd.DataFrame()
    pivot = frame.pivot(index="Varlık", columns="Strateji", values="Sharpe farkı")
    return pivot
