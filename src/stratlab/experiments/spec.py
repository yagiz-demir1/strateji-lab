"""Deney tanımı doğrulama ve SHA-256 özet (hash) hesaplama modülü (G-049)."""

from datetime import date
import hashlib
import json

from stratlab.strategies.registry import get as get_strategy


def validate_spec(spec: dict) -> dict:
    """Deney tanımı sözlüğünü doğrular ve eksik alanlara varsayılan değerleri atar.

    Geçersiz strateji, bilinmeyen alan veya dönem ValueError fırlatır.
    """
    if not isinstance(spec, dict):
        raise ValueError("Deney tanımı sözlük (dict) olmalıdır.")

    validated = dict(spec)

    # Varlık kontrolü
    if "asset" not in validated:
        raise ValueError("Deney tanımında 'asset' alanı zorunludur.")

    # Strateji kontrolü
    strategy_spec = validated.get("strategy")
    if not isinstance(strategy_spec, dict) or "name" not in strategy_spec:
        raise ValueError("Deney tanımında geçerli bir 'strategy' sözlüğü gereklidir.")
    
    strat_name = strategy_spec["name"]
    try:
        get_strategy(strat_name)
    except KeyError as e:
        raise ValueError(f"Bilinmeyen strateji: {strat_name}") from e

    # Dönem kontrolü
    period = validated.get("period", "gelistirme")
    if period not in ["gelistirme", "final"]:
        raise ValueError(f"Bilinmeyen dönem: {period}. 'gelistirme' veya 'final' olmalıdır.")
    validated["period"] = period

    # Varsayılanlar
    if "start" not in validated:
        validated["start"] = "2020-01-01"
    if "end" not in validated:
        validated["end"] = date.today().strftime("%Y-%m-%d")
    if "cost_bps" not in validated:
        validated["cost_bps"] = 10.0

    return validated


def spec_hash(spec: dict) -> str:
    """Deney tanımının anahtarları sıralı JSON temsilinin SHA-256 özetini (64 karakter) döndürür."""
    validated = validate_spec(spec)
    # Anahtarların sırasından bağımsız tutarlı özet için sort_keys=True kullanılır
    encoded = json.dumps(validated, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()
