"""Strateji kartları (G-029) için testler."""

import datetime
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from stratlab.strategies import STRATEGIES, STRATEGY_PARAMS
from stratlab.strategies.cards import CARDS, StrategyCard


def test_strategy_cards_exist_for_all_strategies():
    """STRATEGIES içindeki her strateji için alanları dolu bir StrategyCard tanımlıdır."""
    for strat_name in STRATEGIES.keys():
        assert strat_name in CARDS, f"{strat_name} için strateji kartı eksik"
        card = CARDS[strat_name]
        assert isinstance(card, StrategyCard)
        assert card.name == strat_name
        assert bool(card.title)
        assert bool(card.source)
        assert bool(card.hypothesis)
        assert isinstance(card.rules, list) and len(card.rules) > 0
        assert isinstance(card.params, dict)
        # Parametreler STRATEGY_PARAMS ile eşleşmeli
        assert card.params == STRATEGY_PARAMS.get(strat_name, {})
        # Eklenme tarihi YYYY-MM-DD biçiminde olmalı
        try:
            datetime.date.fromisoformat(card.added)
        except ValueError:
            pytest.fail(f"{strat_name} eklenme tarihi YYYY-MM-DD biçiminde değil: {card.added}")


def test_specific_sources():
    """Görevde belirtilen akademik ve klasik kaynaklar kartlarda doğru yer alır."""
    assert "Brock" in CARDS["ma_crossover"].source
    assert "Wilder" in CARDS["rsi_reversion"].source
    assert "Moskowitz" in CARDS["momentum_12_1"].source
    assert "Bollinger" in CARDS["bollinger_breakout"].source
    assert "Appel" in CARDS["macd"].source


def test_rsi_card_source_matches_example():
    """Görevdeki örnek çıktı: RSI kartının kaynağı birebir aynıdır."""
    assert CARDS["rsi_reversion"].source == "J. Welles Wilder (1978), New Concepts in Technical Trading Systems"


def test_ui_shows_card_of_selected_strategy():
    """Arayüz hatasız açılır ve seçilen stratejinin kartını (kaynak dahil) gösterir; seçim değişince kart da değişir."""
    app_path = Path(__file__).parent.parent / "src" / "stratlab" / "ui" / "app.py"
    at = AppTest.from_file(str(app_path), default_timeout=30)
    at.run()
    assert not at.exception

    def sidebar_text():
        return "\n".join(m.value for m in at.sidebar.markdown)

    first = at.sidebar.selectbox(key="strategy_select").value
    assert CARDS[first].source in sidebar_text()

    at.sidebar.selectbox(key="strategy_select").set_value("macd").run()
    assert not at.exception
    assert CARDS["macd"].source in sidebar_text()
    assert CARDS["macd"].title in sidebar_text()
