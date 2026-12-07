"""Piyasa özeti hesaplama fonksiyonları testleri (G-134)."""

import numpy as np

import pandas as pd

import pytest

from vela.data.market_summary import period_changes, rate_summary, sparkline


def test_period_changes_full():
    """Dönem değişimlerinin eksiksiz hesaplandığını doğrular."""
    idx = pd.bdate_range("2023-01-01", "2025-06-30")
    close = pd.Series(np.linspace(100.0, 200.0, len(idx)), index=idx)

    res = period_changes(close)
    assert res["last"] == 200.0
    assert res["last_date"] == "2025-06-30"
    assert isinstance(res["1g"], float)
    assert isinstance(res["1h"], float)
    assert isinstance(res["1a"], float)
    assert isinstance(res["3a"], float)
    assert isinstance(res["ybb"], float)
    assert isinstance(res["1y"], float)
    assert res["1y"] > 0


def test_period_changes_validation():
    """Boş veya geçersiz serilerde hata fırlatıldığını doğrular."""
    with pytest.raises(ValueError, match="boş"):
        period_changes(pd.Series([], dtype=float))

    with pytest.raises(ValueError, match="boş"):
        period_changes(pd.Series([np.nan, np.nan], index=pd.date_range("2024-01-01", periods=2)))


def test_sparkline_reduction_and_ordering():
    """Sparkline noktalarının sınırlandırıldığını ve artan sırada olduğunu doğrular."""
    idx = pd.date_range("2024-01-01", "2024-05-01", freq="D")
    close = pd.Series(np.arange(len(idx), dtype=float) + 50.0, index=idx)

    pts = sparkline(close, days=60, points=15)
    assert len(pts) <= 15
    assert pts[-1][0] == "2024-05-01"
    assert pts[-1][1] == float(close.iloc[-1])

    # Tarihlerin artan sırada olduğunu kontrol et
    dates = [p[0] for p in pts]
    assert dates == sorted(dates)


def test_sparkline_empty():
    """Boş serilerde boş liste döndüğünü doğrular."""
    assert sparkline(pd.Series([], dtype=float)) == []
    assert sparkline(pd.Series([np.nan], index=pd.date_range("2024-01-01", periods=1))) == []


def test_rate_summary_logic():
    """Faiz kararlarının as_of ve önceki değer mantığını doğrular."""
    dates = pd.to_datetime(["2023-06-22", "2023-07-20", "2024-03-21"])
    rates = pd.Series([15.0, 17.5, 50.0], index=dates)

    latest = rate_summary(rates)
    assert latest == {
        "rate": 50.0,
        "since": "2024-03-21",
        "previous": 17.5,
        "change": 32.5,
    }

    as_of_mid = rate_summary(rates, as_of="2023-12-31")
    assert as_of_mid == {
        "rate": 17.5,
        "since": "2023-07-20",
        "previous": 15.0,
        "change": 2.5,
    }

    as_of_first = rate_summary(rates, as_of="2023-06-25")
    assert as_of_first == {
        "rate": 15.0,
        "since": "2023-06-22",
        "previous": None,
        "change": None,
    }

    assert rate_summary(rates, as_of="2020-01-01") is None
    assert rate_summary(pd.Series([], dtype=float)) is None


# --- 07.12: tahvil getirilerinde değişim puan olarak ------------------------------------------------------


def test_period_changes_in_points_for_yields():
    """Getiri 4,00'dan 4,40'a çıkınca yüzde değişim (+%10) yanıltıcıdır; fark puan olarak verilir (+0,40)."""
    import pandas as pd
    import pytest

    from vela.data.market_summary import period_changes

    index = pd.to_datetime(["2025-12-31", "2026-11-04", "2026-11-27", "2026-12-03", "2026-12-04"])
    close = pd.Series([3.50, 4.00, 4.10, 4.30, 4.40], index=index)
    result = period_changes(close, points=True)
    assert result["last"] == pytest.approx(4.40)
    assert result["1g"] == pytest.approx(0.10)
    assert result["1h"] == pytest.approx(0.30)  # 27.11'e göre
    assert result["1a"] == pytest.approx(0.40)  # 04.11'e göre
    assert result["ybb"] == pytest.approx(0.90)
    assert result["1y"] is None  # bir yıl öncesinin verisi yok
    # Varsayılan (oran) değişmedi.
    assert period_changes(close)["1g"] == pytest.approx(4.40 / 4.30 - 1)
    # Eksi ya da sıfır getiride de fark hesaplanır (oranda taban ≤ 0 ise None).
    negative = pd.Series([-0.20, 0.10], index=index[-2:])
    assert period_changes(negative, points=True)["1g"] == pytest.approx(0.30)
