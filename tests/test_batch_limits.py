"""07.12: en büyük hazır liste (Nikkei 225) toplu test, durum ve taramada kullanılabilmeli."""

from vela.data.symbols import select_symbols
from vela.web import batch_api, status_api


def test_largest_builtin_list_fits_the_batch_limit():
    largest = max(len(select_symbols(index=tag)) for tag in ("BIST100", "NASDAQ100", "SP100", "FTSE100", "N225"))
    assert largest == 225
    assert batch_api.MAX_SYMBOLS >= largest
    assert status_api.MAX_SYMBOLS == batch_api.MAX_SYMBOLS
