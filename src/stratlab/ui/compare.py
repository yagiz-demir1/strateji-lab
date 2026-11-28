'''Karşılaştırma sayfası için arka plan veri işleme ve özet fonksiyonları (G-028, G-033, G-034).'''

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
        sh_diff = (sh - b_sh) if (pd.notna(sh) and pd.notna(b_sh)) else float("nan")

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
            "_n_days": row.get("n_days"),
        })

    res_df = pd.DataFrame(records)

    # Sharpe farkına göre büyükten küçüğe sırala
    if "Sharpe farkı" in res_df.columns:
        res_df = res_df.sort_values(by="Sharpe farkı", ascending=False).reset_index(drop=True)

    return res_df


def add_deflated_sharpe(frame: pd.DataFrame, runs: pd.DataFrame) -> pd.DataFrame:
    """Karşılaştırma tablosuna Deflated Sharpe Ratio (DSR) ve Anlamlılık sütunlarını ekler."""
    if frame.empty:
        frame["DSR"] = float("nan")
        frame["Anlamlı"] = False
        return frame

    from stratlab.validation.dsr import expected_max_sharpe, probabilistic_sharpe

    # runs içinden deduplicated (tekil) hatasız kayıtları al
    clean_runs = runs[runs["error"].isna() | (runs["error"].astype(str) == "")].copy()
    if "id" in clean_runs.columns:
        clean_runs = clean_runs.sort_values("id")
    key = ["ticker", "strategy", "period"]
    clean_runs = clean_runs.drop_duplicates(subset=key, keep="last")

    # Her dönem için deneme sayısı N ve sr_daily varyansını hesapla
    stats_map = {}
    for p in frame["Dönem"].unique():
        p_runs = clean_runs[(clean_runs["period"] == p) & (clean_runs["sr_daily"].notna())]
        n = len(p_runs)
        var_sr = p_runs["sr_daily"].var(ddof=1) if n > 1 else 0.0
        stats_map[p] = (n, var_sr)

    dsr_list = []
    sig_list = []

    for _, row in frame.iterrows():
        period = row["Dönem"]
        n_trials, var_sr = stats_map.get(period, (0, 0.0))
        
        sr_daily = row.get("_sr_daily")
        n_days = row.get("_n_days")
        skew = row.get("_ret_skew")
        kurt = row.get("_ret_kurt")

        if pd.isna(sr_daily) or n_trials == 0 or pd.isna(n_days):
            dsr_list.append(float("nan"))
            sig_list.append(False)
            continue

        sr_star = expected_max_sharpe(n_trials, var_sr)
        dsr_val = probabilistic_sharpe(sr_daily, sr_star, int(n_days), skew, kurt)
        
        dsr_list.append(dsr_val)
        sig_list.append(bool(dsr_val >= 0.95))

    frame["DSR"] = dsr_list
    frame["Anlamlı"] = sig_list

    # Yardımcı sütunları temizle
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
