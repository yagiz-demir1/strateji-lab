"""Sanal portföy günlüğü (forward journal) modülü testleri (G-053)."""

import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from stratlab.forward import FORWARD_SET
from stratlab.forward.journal import record_signals, forward_equity
from stratlab.forward.run import main as forward_run_main


def _create_dummy_df(dates: list[str], price_mult: float = 1.0) -> pd.DataFrame:
    """Test için basit OHLCV veri tablosu oluşturur."""
    idx = pd.DatetimeIndex(dates)
    base = 100.0 * price_mult
    n = len(dates)
    prices = [base + i * 1.5 for i in range(n)]
    df = pd.DataFrame(
        {
            "open": prices,
            "high": [p + 2.0 for p in prices],
            "low": [p - 2.0 for p in prices],
            "close": prices,
            "volume": [1000.0] * n,
        },
        index=idx,
    )
    return df


def test_forward_set_structure():
    """FORWARD_SET tanımının 21 varlık x 5 klasik strateji içerdiğini ve yapısını doğrular."""
    assert isinstance(FORWARD_SET, list)
    # 21 çekirdek evren varlığı x 5 klasik strateji = 105 girdi
    assert len(FORWARD_SET) == 105
    for item in FORWARD_SET:
        assert "ticker" in item
        assert "strategy" in item
        assert "params" in item
        assert isinstance(item["params"], dict)


def test_record_signals_first_call_and_idempotency(tmp_path):
    """İlk çağrıda kayıtların eklendiğini, ikinci çağrıda 0 eklenip dosyanın bayt bayt aynı kaldığını test eder."""
    journal_path = tmp_path / "journal.csv"
    asof = "2023-01-02"
    dates = ["2023-01-01", "2023-01-02"]
    df = _create_dummy_df(dates)

    def source(ticker, start, end):
        return df

    # Sadece 2 girdi ile deneyelim (hız için)
    entries = FORWARD_SET[:2]

    added = record_signals(asof, journal_path, source=source, entries=entries)
    assert added == 2
    assert journal_path.exists()

    content_first = journal_path.read_bytes()

    # İkinci çağrı (aynı gün)
    added2 = record_signals(asof, journal_path, source=source, entries=entries)
    assert added2 == 0
    content_second = journal_path.read_bytes()
    assert content_first == content_second


def test_record_signals_different_days(tmp_path):
    """Ertesi gün eklenen satırların eskileri değiştirmediğini doğrular."""
    journal_path = tmp_path / "journal.csv"
    dates = ["2023-01-01", "2023-01-02", "2023-01-03"]
    df = _create_dummy_df(dates)

    def source(ticker, start, end):
        return df

    entries = FORWARD_SET[:1]

    record_signals("2023-01-02", journal_path, source=source, entries=entries)
    record_signals("2023-01-03", journal_path, source=source, entries=entries)

    res = pd.read_csv(journal_path)
    assert len(res) == 2
    assert res.iloc[0]["asof"] == "2023-01-02"
    assert res.iloc[1]["asof"] == "2023-01-03"


def test_record_signals_holiday_skip(tmp_path):
    """Tatil günlerinde (verisi olmayan) varlığın atlandığını doğrular."""
    journal_path = tmp_path / "journal.csv"
    asof = "2023-01-02"
    df = _create_dummy_df(["2023-01-01"])

    def source(ticker, start, end):
        return df

    entries = FORWARD_SET[:1]
    added = record_signals(asof, journal_path, source=source, entries=entries)
    assert added == 0
    assert not journal_path.exists()


def test_forward_equity_calculation(tmp_path):
    """forward_equity'nin ardışık kayıtlardan doğru getiri hesapladığını doğrular."""
    journal_path = tmp_path / "journal.csv"
    # Elle veri hazırlayalım
    # D1: Pos 1, Close 100
    # D2: Pos 0.5, Close 110 -> Getiri = 1 * (110/100 - 1) = 0.1. Equity = 1.1
    # D3: Pos 1, Close 121 -> Getiri = 0.5 * (121/110 - 1) = 0.05. Equity = 1.1 * 1.05 = 1.155
    data = [
        {
            "asof": "2023-01-01",
            "ticker": "T1",
            "strategy": "S1",
            "params": "{}",
            "position": 1.0,
            "close": 100.0,
            "code_version": "v1",
            "recorded_at": "now",
        },
        {
            "asof": "2023-01-02",
            "ticker": "T1",
            "strategy": "S1",
            "params": "{}",
            "position": 0.5,
            "close": 110.0,
            "code_version": "v1",
            "recorded_at": "now",
        },
        {
            "asof": "2023-01-03",
            "ticker": "T1",
            "strategy": "S1",
            "params": "{}",
            "position": 1.0,
            "close": 121.0,
            "code_version": "v1",
            "recorded_at": "now",
        },
    ]
    pd.DataFrame(data).to_csv(journal_path, index=False)

    eq = forward_equity(journal_path)
    t1 = eq[eq["ticker"] == "T1"].sort_values("asof")
    assert len(t1) == 3

    # Bench Equity (Al-tut): 1.0, 1.1, 1.21
    np.testing.assert_allclose(t1["bench_equity"].values, [1.0, 1.1, 1.21])
    # Strat Equity: 1.0, 1.1, 1.155
    np.testing.assert_allclose(t1["strat_equity"].values, [1.0, 1.1, 1.155])


def test_no_lookahead(tmp_path):
    """Sinyalin sadece asof tarihine kadarki veriyle hesaplandığını doğrular."""
    journal_path = tmp_path / "journal.csv"
    asof = "2023-01-02"

    # 01-01 -> 100, 01-02 -> 101.5, 01-03 -> 103.
    df_full = _create_dummy_df(["2023-01-01", "2023-01-02", "2023-01-03"])

    def source(ticker, start, end):
        return df_full

    # ma_crossover ile test edelim (fast=1, slow=2 için 2 gün yeterli).
    entries = [{"ticker": "AAPL", "strategy": "ma_crossover", "params": {"fast": 1, "slow": 2}}]

    record_signals(asof, journal_path, source=source, entries=entries)
    assert journal_path.exists()
    res1 = pd.read_csv(journal_path)
    pos1 = res1.iloc[0]["position"]

    # 01-03 verisini aşırı değiştirsek bile (gelecek), 01-02 sinyali değişmemeli.
    df_full.loc["2023-01-03", "close"] = 0.01
    journal_path2 = tmp_path / "journal2.csv"
    record_signals(asof, journal_path2, source=source, entries=entries)
    assert journal_path2.exists()
    res2 = pd.read_csv(journal_path2)
    pos2 = res2.iloc[0]["position"]

    assert pos1 == pos2


def test_forward_run_main(tmp_path, monkeypatch):
    """CLI arayüzünün (main) çalıştığını doğrular."""
    journal_path = tmp_path / "cli_journal.csv"
    today = pd.Timestamp.now().strftime("%Y-%m-%d")

    import stratlab.forward.journal as journal_mod

    def mock_record(asof, journal_path, **kwargs):
        assert asof == today
        Path(journal_path).write_text("dummy")
        return 42

    monkeypatch.setattr(journal_mod, "record_signals", mock_record)

    ret = forward_run_main(["--journal", str(journal_path)])
    assert ret == 0
