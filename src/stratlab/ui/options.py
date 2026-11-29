"""Arayüzdeki işlem seçenekleri ve etiketleri (G-071)."""

EXECUTION_LABELS = {
    "close": "Sinyal günü kapanışı",
    "next_open": "Ertesi gün açılışı",
}

CURRENCY_LABELS = {
    "local": "Varlığın para birimi",
    "USD": "USD",
}


def run_options(
    execution: str = "close",
    borrow_bps: float = 0.0,
    base_currency: str = "local",
    cash: bool = True,
) -> dict:
    """Arayüzden gelen seçenekleri doğrular ve run_selected için sözlük döndürür."""
    if execution not in EXECUTION_LABELS:
        raise ValueError(f"Bilinmeyen işlem zamanı: {execution}")
    if isinstance(borrow_bps, bool) or not isinstance(borrow_bps, (int, float)) or not borrow_bps >= 0:
        raise ValueError(f"Ödünç maliyeti negatif ya da geçersiz olamaz: {borrow_bps}")
    if base_currency not in CURRENCY_LABELS:
        raise ValueError(f"Bilinmeyen para birimi: {base_currency}")
    if not isinstance(cash, bool):
        raise ValueError(f"Nakit getirisi boolean olmalı: {cash}")

    return {
        "execution": execution,
        "borrow_bps": float(borrow_bps),
        "base_currency": base_currency,
        "cash": cash,
    }


def options_note(options: dict, cash_currency: str, rates_found: bool) -> str:
    """Çalıştırma seçeneklerinin Türkçe özetini döndürür."""
    exec_text = EXECUTION_LABELS.get(options["execution"], options["execution"])
    borrow = f"{options['borrow_bps']:g} bps"  # 50.0 → "50 bps"
    curr = CURRENCY_LABELS.get(options["base_currency"], options["base_currency"])

    if not options["cash"]:
        cash_text = "kapalı"
    else:
        # Faiz verisi yoksa nakit getirisi sessizce sıfır sayılır; bu özetten görünmeli.
        rate_info = f"{cash_currency} faizi" if rates_found else f"{cash_currency} faiz verisi yok (%0)"
        cash_text = rate_info

    return f"İşlem: {exec_text} · Ödünç: {borrow} · Ölçüm: {curr} · Nakit getirisi: {cash_text}"
