"""Zaman damgalı piyasa verisi arşivi testleri (G-054).

Kur, faiz ve emtia serilerinin her gün bilinen hâliyle saklanmasını,
sonradan düzeltilen değerlerin geçmişe sızmamasını doğrular.
"""

from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

from stratlab.archive.snapshot import ARCHIVE_SERIES, as_known_on, take_snapshot


EXPECTED_SERIES = {
    "usdtry": "TRY=X",
    "eurusd": "EURUSD=X",
    "eurtry": "EURTRY=X",
    "brent": "BZ=F",
    "altin": "GC=F",
    "abd10y": "^TNX",
    "vix": "^VIX",
}


def _ohlcv(dates, close: float) -> pd.DataFrame:
    """Tek kapanış değerli sahte OHLCV tablosu üretir."""
    idx = pd.DatetimeIndex(pd.to_datetime(dates))
    return pd.DataFrame(
        {
            "open": close,
            "high": close,
            "low": close,
            "close": close,
            "volume": 1_000.0,
        },
        index=idx,
    )


def _make_source(close_by_ticker: dict[str, float] | None = None, fail_tickers: set[str] | None = None):
    """ticker, start, end imzalı sahte kaynak döndürür."""
    closes = close_by_ticker if close_by_ticker is not None else {}
    fails = fail_tickers or set()

    def source(ticker: str, start: str, end: str) -> pd.DataFrame:
        if ticker in fails:
            raise RuntimeError(f"sahte indirme hatası: {ticker}")
        start_ts = pd.Timestamp(start)
        end_ts = pd.Timestamp(end)
        # Bitiş hariç iş günleri (yfinance ile uyumlu aralık)
        dates = pd.bdate_range(start_ts, end_ts - pd.Timedelta(days=1))
        if len(dates) == 0:
            dates = pd.DatetimeIndex([start_ts])
        value = float(closes.get(ticker, 10.0))
        return _ohlcv(dates, value)

    return source


def test_archive_series_contains_expected_mappings():
    """ARCHIVE_SERIES başlangıç ad → ticker eşlemesini tutar."""
    assert ARCHIVE_SERIES == EXPECTED_SERIES


def test_take_snapshot_writes_files_with_alindi_header(tmp_path):
    """Anlık görüntü her seri için CSV yazar; ilk satır UTC ISO zaman yorumudur."""
    archive_dir = tmp_path / "arsiv"
    asof = "2026-12-01"
    written = take_snapshot(asof, archive_dir, source=_make_source(), lookback_days=10)

    assert len(written) == len(EXPECTED_SERIES)
    day_dir = archive_dir / asof
    for name in EXPECTED_SERIES:
        path = day_dir / f"{name}.csv"
        assert path.is_file()
        assert str(path) in written or path.resolve() in {Path(p).resolve() for p in written}

        lines = path.read_text(encoding="utf-8").splitlines()
        assert lines, f"{name}.csv boş"
        assert lines[0].startswith("# alindi: ")
        stamp = lines[0][len("# alindi: "):].strip()
        parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        assert parsed.tzinfo is not None
        assert parsed.utcoffset().total_seconds() == 0


def test_take_snapshot_second_call_same_day_does_not_overwrite(tmp_path):
    """Aynı gün ikinci çağrı dosyaları değiştirmez ve boş liste döner."""
    archive_dir = tmp_path / "arsiv"
    asof = "2026-12-01"
    source = _make_source({t: 1.0 for t in EXPECTED_SERIES.values()})

    first = take_snapshot(asof, archive_dir, source=source, lookback_days=5)
    assert len(first) == len(EXPECTED_SERIES)

    before = {
        p.name: p.read_bytes()
        for p in (archive_dir / asof).glob("*.csv")
    }

    second = take_snapshot(
        asof,
        archive_dir,
        source=_make_source({t: 99.0 for t in EXPECTED_SERIES.values()}),
        lookback_days=5,
    )
    assert second == []

    after = {
        p.name: p.read_bytes()
        for p in (archive_dir / asof).glob("*.csv")
    }
    assert after == before


def test_take_snapshot_continues_when_one_series_fails(tmp_path):
    """Bir seri hata verince diğerleri yazılır ve hata hatalar.txt'e eklenir."""
    archive_dir = tmp_path / "arsiv"
    asof = "2026-12-01"
    fail_ticker = EXPECTED_SERIES["vix"]
    source = _make_source(fail_tickers={fail_ticker})

    written = take_snapshot(asof, archive_dir, source=source, lookback_days=5)
    day_dir = archive_dir / asof

    assert (day_dir / "hatalar.txt").is_file()
    err_text = (day_dir / "hatalar.txt").read_text(encoding="utf-8")
    assert "vix" in err_text or fail_ticker in err_text

    ok_names = [n for n in EXPECTED_SERIES if n != "vix"]
    for name in ok_names:
        assert (day_dir / f"{name}.csv").is_file()
    assert not (day_dir / "vix.csv").exists()
    assert len(written) == len(ok_names)


def test_as_known_on_returns_value_from_that_days_snapshot(tmp_path):
    """Sonradan düzeltilmiş veride as_known_on her gün için o günün görüntüsünü verir."""
    archive_dir = tmp_path / "arsiv"
    name = "usdtry"
    ticker = EXPECTED_SERIES[name]

    take_snapshot(
        "2026-11-01",
        archive_dir,
        source=_make_source({ticker: 34.0}),
        lookback_days=10,
    )
    take_snapshot(
        "2026-12-01",
        archive_dir,
        source=_make_source({ticker: 35.5}),
        lookback_days=10,
    )

    early = as_known_on(name, "2026-11-01", archive_dir)
    late = as_known_on(name, "2026-12-01", archive_dir)
    mid = as_known_on(name, "2026-11-15", archive_dir)

    assert not early.empty and not late.empty
    assert float(early["close"].iloc[-1]) == pytest.approx(34.0)
    assert float(late["close"].iloc[-1]) == pytest.approx(35.5)
    # Ara tarih, o gün ve öncesindeki en son görüntüyü (2026-11-01) kullanır.
    assert float(mid["close"].iloc[-1]) == pytest.approx(34.0)


def test_as_known_on_raises_when_no_snapshot(tmp_path):
    """Hiç anlık görüntü yoksa as_known_on ValueError verir."""
    with pytest.raises(ValueError):
        as_known_on("usdtry", "2026-12-01", tmp_path / "bos_arsiv")


def test_cli_asof_and_dir_arguments(tmp_path, monkeypatch):
    """Komut satırı --asof ve --dir ile anlık görüntü alır."""
    from stratlab.archive import run as archive_run

    calls: list[dict] = []

    def fake_take_snapshot(asof, archive_dir, source=None, lookback_days=30, **kwargs):
        calls.append(
            {
                "asof": asof,
                "archive_dir": str(archive_dir),
                "lookback_days": lookback_days,
            }
        )
        return []

    monkeypatch.setattr(archive_run, "take_snapshot", fake_take_snapshot)
    out_dir = tmp_path / "veri" / "arsiv"
    code = archive_run.main(["--asof", "2026-12-01", "--dir", str(out_dir)])

    assert code == 0
    assert len(calls) == 1
    assert calls[0]["asof"] == "2026-12-01"
    assert Path(calls[0]["archive_dir"]) == out_dir



# --- İnceleme ekleri (Claude, G-054) ---


def test_empty_download_is_an_error_and_retried_later(tmp_path):
    """Boş veri dosyaya yazılmaz, hata kaydedilir; aynı gün tekrar çalıştırınca indirme yeniden denenir."""
    archive_dir = tmp_path / "arsiv"
    errors = []
    empty_vix = lambda ticker, start, end: pd.DataFrame() if ticker == "^VIX" else _ohlcv(["2026-12-01"], 10.0)
    written = take_snapshot("2026-12-01", archive_dir, source=empty_vix, errors=errors)
    assert len(written) == len(EXPECTED_SERIES) - 1
    assert not (archive_dir / "2026-12-01" / "vix.csv").exists()
    assert errors and errors[0][0] == "vix"
    assert "boş" in (archive_dir / "2026-12-01" / "hatalar.txt").read_text(encoding="utf-8")

    again = take_snapshot("2026-12-01", archive_dir, source=lambda t, s, e: _ohlcv(["2026-12-01"], 20.0))
    assert again == [str(archive_dir / "2026-12-01" / "vix.csv")]


def test_timestamp_asof_uses_date_folder(tmp_path):
    written = take_snapshot(pd.Timestamp("2026-12-01"), tmp_path, source=lambda t, s, e: _ohlcv(["2026-12-01"], 1.0))
    assert written and all("/2026-12-01/" in path.replace("\\", "/") for path in written)


def test_cli_returns_1_when_a_series_fails(tmp_path, monkeypatch, capsys):
    from stratlab.archive import run as archive_run

    def failing(asof, archive_dir, errors=None, **kwargs):
        errors.append(("vix", "ValueError: kaynak boş veri döndürdü"))
        return []

    monkeypatch.setattr(archive_run, "take_snapshot", failing)
    assert archive_run.main(["--asof", "2026-12-01", "--dir", str(tmp_path)]) == 1
    assert "vix" in capsys.readouterr().err
