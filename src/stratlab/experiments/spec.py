"""Deney tanımının doğrulanması ve özeti (hash) (G-049, G-052, G-057, G-072)."""

import hashlib
import json

import pandas as pd

from stratlab.strategies.registry import get as get_strategy
from stratlab.strategies.registry import load_plugins

ALLOWED_FIELDS = ("asset", "strategy", "start", "end", "cost_bps", "period", "cash", "execution", "borrow_bps")
STRATEGY_FIELDS = ("name", "params")
PERIODS = ("gelistirme", "final")
DEFAULTS = {"start": "2015-01-01", "end": None, "cost_bps": 10.0, "period": "gelistirme", "cash": True,
            "execution": "close", "borrow_bps": 0.0}
EXECUTIONS = ("close", "next_open")
HASH_OPTIONAL_DEFAULTS = {"execution": "close", "borrow_bps": 0.0}


def _check_date(field: str, value) -> str:
    """Tarih metnini doğrular."""
    if not isinstance(value, str):
        raise ValueError(f"'{field}' YYYY-AA-GG biçiminde bir metin olmalı.")
    try:
        return pd.Timestamp(value).strftime("%Y-%m-%d")
    except (ValueError, TypeError) as exc:
        raise ValueError(f"'{field}' geçerli bir tarih değil: {value}") from exc


def _check_params(name: str, params: dict) -> None:
    """Parametreleri denetler."""
    specs = get_strategy(name).param_specs or {}
    for key, value in params.items():
        spec = specs.get(key)
        if not spec or spec.get("type") not in ("int", "float"):
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name}.{key} sayı olmalı: {value!r}")
        if value < spec["min"] or value > spec["max"]:
            raise ValueError(f"{name}.{key} sınırlar dışında: {value}")


def _normalize_strategy(node, path: str = "strategy") -> dict:
    """Strateji düğümünü doğrular."""
    if not isinstance(node, dict) or "name" not in node:
        raise ValueError(f"'{path}' {{'name': ..., 'params': {{...}}}} biçiminde olmalı.")
    unknown = set(node) - set(STRATEGY_FIELDS)
    if unknown:
        raise ValueError(f"'{path}' içinde bilinmeyen alan: {', '.join(sorted(unknown))}")
    name = node["name"]
    get_strategy(name)
    params = node.get("params", {})
    if not isinstance(params, dict):
        raise ValueError(f"'{path}.params' sözlük olmalı.")
    _check_params(name, params)
    if name == "kombinasyon":
        for i, member in enumerate(params.get("members", [])):
            _normalize_strategy(member, f"{path}.params.members[{{i}}]")
        if params.get("gate") is not None:
            _normalize_strategy(params["gate"], f"{path}.params.gate")
    return {"name": name, "params": params}


def validate_spec(spec: dict) -> dict:
    """Deney tanımını doğrular."""
    if not isinstance(spec, dict):
        raise ValueError("Deney tanımı bir sözlük olmalı.")
    unknown = set(spec) - set(ALLOWED_FIELDS)
    if unknown:
        raise ValueError(f"Deney tanımında bilinmeyen alan: {', '.join(sorted(unknown))}")

    asset = spec.get("asset")
    if not isinstance(asset, str) or not asset.strip():
        raise ValueError("Deney tanımında 'asset' zorunlu.")

    from stratlab.strategies.card_strategies import load_card_strategies
    load_plugins()
    load_card_strategies()

    strategy = _normalize_strategy(spec.get("strategy"))

    start = _check_date("start", spec.get("start", DEFAULTS["start"]))
    end = spec.get("end", DEFAULTS["end"])
    if end is not None:
        end = _check_date("end", end)
        if end <= start:
            raise ValueError(f"'end' ({end}) 'start'tan ({start}) sonra olmalı.")

    cost = spec.get("cost_bps", DEFAULTS["cost_bps"])
    if isinstance(cost, bool) or not isinstance(cost, (int, float)) or cost < 0:
        raise ValueError(f"'cost_bps' 0 ya da pozitif bir sayı olmalı.")

    period = spec.get("period", DEFAULTS["period"])
    if period not in PERIODS:
        raise ValueError(f"Bilinmeyen dönem: {period}.")

    cash = spec.get("cash", DEFAULTS["cash"])
    if not isinstance(cash, bool):
        raise ValueError("'cash' boolean olmalı.")

    execution = spec.get("execution", DEFAULTS["execution"])
    if execution not in EXECUTIONS:
        raise ValueError(f"'execution' {', '.join(EXECUTIONS)} olmalı.")
    borrow = spec.get("borrow_bps", DEFAULTS["borrow_bps"])
    if isinstance(borrow, bool) or not isinstance(borrow, (int, float)) or not borrow >= 0:
        raise ValueError(f"'borrow_bps' 0 ya da pozitif bir sayı olmalı.")

    return {
        "asset": asset.strip(),
        "strategy": strategy,
        "start": start,
        "end": end,
        "cost_bps": float(cost),
        "period": period,
        "cash": cash,
        "execution": execution,
        "borrow_bps": float(borrow),
    }


def spec_hash(spec: dict) -> str:
    """Doğrulanmış tanımın SHA-256 özeti."""
    validated = validate_spec(spec)
    for key, default in HASH_OPTIONAL_DEFAULTS.items():
        if validated[key] == default:
            del validated[key]
    canonical = json.dumps(validated, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
