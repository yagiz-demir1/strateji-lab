"""Toplu backtest çalıştırma ve sonuçları veritabanına kaydetme modülü (G-027, G-030, G-032, G-035, G-045, G-052, G-055, G-057, G-072)."""

import argparse
import os
from datetime import date
import sys
import pandas as pd

from stratlab.data.universe import all_tickers, group_of
from stratlab.metrics import max_drawdown, sharpe, total_return
from stratlab.results.db import save_run, log_trial
from stratlab.strategies import STRATEGY_PARAMS
from stratlab.ui.logic import run_selected
from stratlab.validation.holdout import holdout_start


def return_stats(returns: pd.Series) -> tuple[float, float, float]:
    """Günlük getirilerden (Sharpe, çarpıklık, basıklık) döndürür (G-031 tanımları: mean/std, skew, kurt + 3).

    Standart sapma 0'a çok yakınsa (< 1e-12; ör. hiç işlem yapmayan strateji ya da al-tut ile
    aynı strateji) sayısal gürültü dev bir Sharpe üretmesin diye (0, 0, 3) döner.
    """
    returns = returns.dropna()
    if len(returns) < 2 or not (returns.std() >= 1e-12):
        return 0.0, 0.0, 3.0
    skew = float(returns.skew()) if len(returns) > 2 else 0.0
    kurt = float(returns.kurt() + 3.0) if len(returns) > 3 else 3.0
    return float(returns.mean() / returns.std()), skew, kurt


def excess_return_stats(strat_equity: pd.Series, bench_equity: pd.Series) -> tuple[float, float, float]:
    """Stratejinin al-tut'a göre günlük fazla getirisinin (strateji − al-tut) istatistikleri (G-035)."""
    strat_ret = strat_equity.pct_change().dropna()
    bench_ret = bench_equity.pct_change().dropna()
    common = strat_ret.index.intersection(bench_ret.index)
    return return_stats(strat_ret.loc[common] - bench_ret.loc[common])


def run_batch(
    tickers: list[str] | str,
    strategies: list[str] | str,
    start: str,
    end: str,
    cost_bps: float,
    db_path: str,
    source=None,
    cache_dir: str | None = None,
    final: bool = False,
    cutoff: str | None = None,
    cash: bool = True,
    execution: str = "close",
    borrow_bps: float = 0.0,
) -> pd.DataFrame:
    """Seçilen varlık ve stratejilerin tüm kombinasyonları için backtest çalıştırır ve sonuçları SQLite'a kaydeder.

    Hata durumunda çalışma durmaz, error alanına hata mesajı yazılır. Her başarılı çalışma trials tablosuna kaydedilir (G-055).
    final=False iken sadece geliştirme dönemi (period='gelistirme'), final=True iken sadece
    ayrılmış son 2 yıl (period='final') kullanılır. cutoff verilirse dönem sınırı bu tarihtir (G-045).
    """
    if cache_dir is None:
        cache_dir = os.environ.get("STRATLAB_CACHE_DIR", ".cache/prices")

    if tickers == "all":
        t_list = all_tickers()
    elif isinstance(tickers, str):
        t_list = [t.strip() for t in tickers.split(",")]
    else:
        t_list = list(tickers)

    if strategies == "all":
        # G-072: eklentiler ve atölye kartları da; parametresiz çalışabilen bütün stratejiler (kural/formul/kombinasyon hariç).
        from stratlab.strategies.card_strategies import load_card_strategies, runnable_strategies
        from stratlab.strategies.registry import load_plugins
        load_plugins()
        load_card_strategies()
        s_list = runnable_strategies()
    elif isinstance(strategies, str):
        s_list = [s.strip() for s in strategies.split(",")]
    else:
        s_list = list(strategies)

    run_records = []
    period_val = "final" if final else "gelistirme"

    for ticker in t_list:
        try:
            grp = group_of(ticker)
        except KeyError:
            grp = "unknown"

        for strategy in s_list:
            params = STRATEGY_PARAMS.get(strategy, {})
            run_dict = {
                "ticker": ticker,
                "grp": grp,
                "strategy": strategy,
                "params": params,
                "start": start,
                "end": end,
                "cost_bps": cost_bps,
                "period": period_val,
                "cash": int(cash),
                "execution": execution,
                "borrow_bps": float(borrow_bps),
                "error": None,
            }

            try:
                res = run_selected(
                    ticker=ticker,
                    strategy=strategy,
                    start=start,
                    end=end,
                    cost_bps=cost_bps,
                    source=source,
                    cache_dir=cache_dir,
                    period=period_val,
                    cutoff=cutoff,
                    cash=cash,
                    execution=execution,
                    borrow_bps=borrow_bps,
                )
                metrics = res["metrics"]
                notes_list = res.get("notes", [])
                notes_str = "; ".join(notes_list) if notes_list else None

                # Al-tut metrikleri her zaman al-tut sermaye eğrisinden hesaplanır.
                bench_eq = res["bench_equity"]
                bench_total = total_return(bench_eq)
                bench_sharpe = metrics.get("Al-tut Sharpe Oranı", sharpe(bench_eq))
                bench_mdd = max_drawdown(bench_eq)

                strat_eq = res["strat_equity"]
                # G-032: deflated Sharpe için günlük getiri istatistikleri (G-031 tanımları).
                # Hiç işlem yapmayan (getirisi sabit 0) stratejide Sharpe 0, çarpıklık 0, basıklık 3 yazılır.
                # G-052: mutlak Sharpe de nakit getirisine göre fazla getiriden ("Sharpe Oranı" ile tutarlı);
                # yoksa hep nakitte duran strateji TL'de faiz kadar "anlamlı" görünür.
                strat_ret = strat_eq.pct_change()
                cash_ret = res.get("cash_returns")
                if cash_ret is not None:
                    strat_ret = strat_ret - cash_ret.reindex(strat_ret.index)
                sr_daily, ret_skew, ret_kurt = return_stats(strat_ret)
                # G-035: al-tut'a göre fazla getiri istatistikleri.
                ex_sr_daily, ex_ret_skew, ex_ret_kurt = excess_return_stats(strat_eq, bench_eq)

                run_dict.update({
                    "total_return": metrics.get("Toplam Getiri"),
                    "annual_return": metrics.get("Yıllık Getiri"),
                    "annual_volatility": metrics.get("Yıllık Volatilite"),
                    "sharpe": metrics.get("Sharpe Oranı"),
                    "max_drawdown": metrics.get("En Büyük Düşüş"),
                    "trades": int(metrics.get("İşlem Sayısı", 0)),
                    "hit_rate": metrics.get("İsabet Oranı"),
                    "bench_total_return": bench_total,
                    "bench_sharpe": bench_sharpe,
                    "bench_max_drawdown": bench_mdd,
                    "n_days": len(strat_eq),
                    "notes": notes_str,
                    "sr_daily": sr_daily,
                    "ret_skew": ret_skew,
                    "ret_kurt": ret_kurt,
                    "ex_sr_daily": ex_sr_daily,
                    "ex_ret_skew": ex_ret_skew,
                    "ex_ret_kurt": ex_ret_kurt,
                })

                # G-055: Başarılı çalışmayı trials tablosuna kaydet
                log_trial(db_path, {
                    "ticker": ticker,
                    "strategy": strategy,
                    "params": params,
                    "start": start,
                    "end": end,
                    "period": period_val,
                    "source": "toplu"
                })

            except Exception as e:
                run_dict.update({
                    "total_return": None,
                    "annual_return": None,
                    "annual_volatility": None,
                    "sharpe": None,
                    "max_drawdown": None,
                    "trades": None,
                    "hit_rate": None,
                    "bench_total_return": None,
                    "bench_sharpe": None,
                    "bench_max_drawdown": None,
                    "n_days": None,
                    "notes": None,
                    "sr_daily": None,
                    "ret_skew": None,
                    "ret_kurt": None,
                    "ex_sr_daily": None,
                    "ex_ret_skew": None,
                    "ex_ret_kurt": None,
                    "error": str(e),
                })

            run_id = save_run(db_path, run_dict)
            run_dict["id"] = run_id
            run_records.append(run_dict)

    return pd.DataFrame(run_records)


def main(argv: list[str] | None = None, source=None) -> int:
    """Toplu çalıştırma komut satırı arayüzü."""
    parser = argparse.ArgumentParser(description="Strateji Laboratuvarı Toplu Backtest CLI")
    parser.add_argument("--tickers", default="all", help="Varlıklar (virgülle ayrılmış veya 'all')")
    parser.add_argument("--strategies", default="all", help="Stratejiler (virgülle ayrılmış veya 'all')")
    parser.add_argument("--start", required=True, help="Başlangıç tarihi (YYYY-AA-GG)")
    parser.add_argument("--end", default=date.today().strftime("%Y-%m-%d"), help="Bitiş tarihi")
    parser.add_argument("--cost-bps", type=float, default=10.0, help="İşlem maliyeti (baz puan)")
    parser.add_argument("--db", default="results/sonuclar.sqlite", help="Veritabanı yolu")
    parser.add_argument("--cache-dir", default=None, help="Önbellek klasörü")
    parser.add_argument("--final", action="store_true", help="Ayrılmış son 2 yıllık final dönemini çalıştır")
    parser.add_argument("--nakitsiz", action="store_true", help="Nakit getirisini (faiz) hesaplamaya dahil etme")
    parser.add_argument("--islem", choices=["kapanis", "acilis"], default="kapanis",
                        help="İşlem zamanı: kapanis (sinyal günü kapanışı) ya da acilis (ertesi gün açılışı)")
    parser.add_argument("--odunc-bps", type=float, default=0.0, help="Açığa satış ödünç maliyeti (yıllık baz puan)")

    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return 2

    try:
        run_batch(
            tickers=args.tickers,
            strategies=args.strategies,
            start=args.start,
            end=args.end,
            cost_bps=args.cost_bps,
            db_path=args.db,
            source=source,
            cache_dir=args.cache_dir,
            final=args.final,
            cutoff=holdout_start(),
            cash=not args.nakitsiz,
            execution="next_open" if args.islem == "acilis" else "close",
            borrow_bps=args.odunc_bps,
        )
    except Exception as e:
        print(f"Toplu çalıştırma hatası: {e}")
        return 1

    print(f"Toplu çalıştırma tamamlandı. Veritabanı: {args.db}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
