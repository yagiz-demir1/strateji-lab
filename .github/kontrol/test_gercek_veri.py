"""gercek_veri.py: yerleşik 5 strateji yerine parametresiz çalışabilen bütün stratejiler (eklentiler, kartlar; G-072)."""

import gercek_veri as gv


def test_runs_every_runnable_strategy_including_cards(monkeypatch, capsys):
    calls = []
    monkeypatch.setattr(gv, "UNIVERSE", {"BIST": ["THYAO.IS"]})
    monkeypatch.setattr(gv, "load_plugins", lambda: calls.append("eklentiler"))
    monkeypatch.setattr(gv, "load_card_strategies", lambda: calls.append("kartlar"))
    monkeypatch.setattr(gv, "runnable_strategies", lambda: ["ma_crossover", "kart:rsi_dip"])

    def fake_run(ticker, name, start, end, cost, cache_dir, **options):
        calls.append(name)
        return {"metrics": {"Toplam Getiri": 0.1, "Al-tut Toplam Getiri": 0.2, "Sharpe Oranı": 0.5, "İşlem Sayısı": 3}}

    monkeypatch.setattr(gv, "run_selected", fake_run)
    assert gv.main(["2020-01-01"]) == 0
    out = capsys.readouterr().out
    assert calls == ["eklentiler", "kartlar", "ma_crossover", "kart:rsi_dip"]
    assert "| BIST | THYAO.IS | kart:rsi_dip | 10.0 | 20.0 | 0.50 | 3 |" in out
    assert "Hatalı satır: 0 / 2" in out
