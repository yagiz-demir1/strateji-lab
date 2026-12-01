"""Deney tanımı: doğrulama, varsayılanlar ve özet (G-049).

Bir deney tanımı JSON'a çevrilebilen bir sözlüktür. İnsan ya da araştırma ajanı (Faz 3) kod yazmaz,
bu tanımları yazar; deney motoru (runner.py) çalıştırır.

    {"asset": "AAPL",
     "strategy": {"name": "kombinasyon", "params": {"method": "vote", "members": [{"name": "macd"}, ...]}},
     "start": "2015-01-01", "end": "2024-11-29", "cost_bps": 10, "period": "gelistirme"}

validate_spec tanımı tek bir biçime (kanonik biçim) getirir: eksik alanlar sabit varsayılanlarla, stratejinin
verilmeyen parametreleri varsayılan değerleriyle doldurulur; sayılar tek türe çevrilir. Böylece aynı deneyi
anlatan farklı yazımlar (anahtar sırası, 10 / 10.0, açıkça yazılmış varsayılan) aynı özeti verir.
Varsayılanlar bugünün tarihine bağlı değildir; aynı tanım her zaman aynı özeti verir.
"""

from dataclasses import asdict
from datetime import date
import hashlib
import json
import re

import stratlab.strategies  # noqa: F401  (yerleşik stratejiler ve "kombinasyon" kayıt sistemine girer)
from stratlab.config import HOLDOUT_START
from stratlab.strategies.builtin import rule_from_dict
from stratlab.strategies.registry import get as get_strategy
from stratlab.strategies.rules import INDICATOR_NAMES, OPERATORS, IndicatorSpec
from stratlab.strategies.specs import PARAM_SPECS
from stratlab.ui.params import build_strategy

FIELDS = ("asset", "strategy", "start", "end", "cost_bps", "period")
PERIODS = ("gelistirme", "final")
DEFAULT_START = "2015-01-01"
DEFAULT_COST_BPS = 10.0
COMBINATION = "kombinasyon"
RULE = "kural"
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _date(value, field: str) -> str:
    """YYYY-AA-GG biçimindeki tarihi doğrular."""
    text = str(value)
    try:
        if not _DATE.match(text):
            raise ValueError
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise ValueError(f"'{field}' YYYY-AA-GG biçiminde bir tarih olmalı: {value!r}") from None


def _number(value, field: str) -> float:
    """Sayıyı float'a çevirir (bool kabul edilmez)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"'{field}' sayı olmalı: {value!r}")
    return float(value)


def _check_param(name: str, key: str, value, spec: dict):
    """Parametreyi tanımındaki türe çevirir ve sınırlarını denetler."""
    kind = spec.get("type")
    if kind == "int":
        number = _number(value, f"{name}.{key}")
        if number != int(number):
            raise ValueError(f"{name}.{key} tam sayı olmalı: {value!r}")
        value = int(number)
    elif kind == "float":
        value = _number(value, f"{name}.{key}")
    elif kind == "select":
        if value not in spec["options"]:
            raise ValueError(f"{name}.{key} şunlardan biri olmalı: {spec['options']}; verilen: {value!r}")
        return value
    if "min" in spec and value < spec["min"] or "max" in spec and value > spec["max"]:
        raise ValueError(f"{name}.{key} sınırlar dışında ({spec.get('min')}–{spec.get('max')}): {value!r}")
    return value


def _indicator(value, where: str):
    """Kural tarafını (gösterge sözlüğü ya da sayı) kanonik biçime getirir."""
    if isinstance(value, dict):
        if value.get("name") not in INDICATOR_NAMES:
            raise ValueError(f"{where}: bilinmeyen gösterge {value.get('name')!r}; seçenekler: {INDICATOR_NAMES}")
        if not set(value) <= {"name", "params", "column"}:
            raise ValueError(f"{where}: bilinmeyen alan {sorted(set(value) - {'name', 'params', 'column'})}")
        return value
    return _number(value, where)


def _rule(data, where: str) -> dict:
    """Kural sözlüğünü doğrular ve kanonik biçimde döndürür ({"left", "op", "right"})."""
    if not isinstance(data, dict) or set(data) != {"left", "op", "right"}:
        raise ValueError(f"{where}: kural {{'left', 'op', 'right'}} alanlarını içeren bir sözlük olmalı")
    if data["op"] not in OPERATORS:
        raise ValueError(f"{where}: bilinmeyen işlem {data['op']!r}; seçenekler: {OPERATORS}")
    _indicator(data["left"], f"{where}.left")
    _indicator(data["right"], f"{where}.right")
    rule = asdict(rule_from_dict(data))
    if not isinstance(rule_from_dict(data).left, IndicatorSpec):
        raise ValueError(f"{where}.left bir gösterge olmalı")
    return rule


def normalize_strategy(node, where: str = "strategy") -> dict:
    """Strateji düğümünü ({"name": ..., "params": {...}}) doğrular ve kanonik biçimde döndürür.

    Kombinasyonun üyeleri ve filtresi (gate) de aynı biçimde, iç içe doğrulanır.
    """
    if not isinstance(node, dict) or "name" not in node:
        raise ValueError(f"{where}: {{'name': ..., 'params': {{...}}}} biçiminde bir sözlük olmalı")
    if not set(node) <= {"name", "params"}:
        raise ValueError(f"{where}: bilinmeyen alan {sorted(set(node) - {'name', 'params'})}")
    name = node["name"]
    definition = get_strategy(name)  # bilinmeyen ad → ValueError
    params = node.get("params") or {}
    if not isinstance(params, dict):
        raise ValueError(f"{where}.params sözlük olmalı")

    if name in PARAM_SPECS:  # yerleşik stratejiler: parametre listesi tamdır
        unknown = set(params) - set(PARAM_SPECS[name])
        if unknown:
            raise ValueError(f"{where}: {name} için bilinmeyen parametre {sorted(unknown)}")
        merged = {key: spec["default"] for key, spec in PARAM_SPECS[name].items()}
        merged.update({key: _check_param(name, key, value, PARAM_SPECS[name][key]) for key, value in params.items()})
        build_strategy(name, merged)  # stratejiye özel koşullar (ör. fast < slow)
        return {"name": name, "params": merged}

    if name == COMBINATION:
        unknown = set(params) - {"method", "members", "weights", "gate"}
        if unknown:
            raise ValueError(f"{where}: kombinasyon için bilinmeyen parametre {sorted(unknown)}")
        method = _check_param(name, "method", params.get("method", "average"), definition.param_specs["method"])
        members = params.get("members")
        if not isinstance(members, list) or not members:
            raise ValueError(f"{where}: kombinasyonun en az bir üyesi olmalı ('members')")
        result = {"method": method,
                  "members": [normalize_strategy(m, f"{where}.members[{i}]") for i, m in enumerate(members)]}
        if params.get("weights") is not None:
            weights = params["weights"]
            if not isinstance(weights, list) or len(weights) != len(members):
                raise ValueError(f"{where}: ağırlık sayısı üye sayısına eşit olmalı")
            result["weights"] = [_number(w, f"{where}.weights") for w in weights]
            if any(w < 0 for w in result["weights"]) or sum(result["weights"]) == 0:
                raise ValueError(f"{where}: ağırlıklar negatif olamaz ve toplamı sıfır olamaz")
        if params.get("gate") is not None:
            result["gate"] = normalize_strategy(params["gate"], f"{where}.gate")
        return {"name": name, "params": result}

    if name == RULE:
        if set(params) != {"entry", "exit"}:
            raise ValueError(f"{where}: kural stratejisi 'entry' ve 'exit' parametrelerini ister")
        return {"name": name, "params": {"entry": _rule(params["entry"], f"{where}.entry"),
                                         "exit": _rule(params["exit"], f"{where}.exit")}}

    # Eklentiler (G-047): tanımı olan parametreler denetlenir ve varsayılanla doldurulur, diğerleri aynen geçer.
    merged = {key: spec["default"] for key, spec in definition.param_specs.items() if "default" in spec}
    for key, value in params.items():
        spec = definition.param_specs.get(key)
        merged[key] = _check_param(name, key, value, spec) if spec else value
    return {"name": name, "params": merged}


def validate_spec(spec: dict) -> dict:
    """Deney tanımını doğrular, eksik alanları sabit varsayılanlarla doldurur ve kanonik biçimini döndürür.

    Varsayılanlar: start 2015-01-01; end, geliştirme döneminde final sınırı (config.HOLDOUT_START);
    cost_bps 10; period "gelistirme". Final döneminde end açıkça verilmelidir (final verisi zamanla uzar).
    Eksik varlık ya da strateji; bilinmeyen alan, strateji, parametre ya da dönem; hatalı tarih → ValueError.
    """
    if not isinstance(spec, dict):
        raise ValueError("Deney tanımı bir sözlük olmalı.")
    unknown = set(spec) - set(FIELDS)
    if unknown:
        raise ValueError(f"Bilinmeyen alan: {sorted(unknown)}; izin verilenler: {list(FIELDS)}")
    asset = spec.get("asset")
    if not isinstance(asset, str) or not asset.strip():
        raise ValueError("'asset' (varlık kodu, ör. 'AAPL') zorunlu.")
    if "strategy" not in spec:
        raise ValueError("'strategy' zorunlu: {'name': ..., 'params': {...}}")

    period = spec.get("period", "gelistirme")
    if period not in PERIODS:
        raise ValueError(f"Bilinmeyen dönem: {period!r}; seçenekler: {list(PERIODS)}")
    if spec.get("end") is None and period == "final":
        raise ValueError("Final dönemi deneyinde 'end' açıkça verilmeli (final verisi zamanla uzar).")

    start = _date(spec.get("start", DEFAULT_START), "start")
    end = _date(spec.get("end", HOLDOUT_START), "end")
    if start >= end:
        raise ValueError(f"'start' ({start}) 'end' ({end}) tarihinden önce olmalı.")
    cost_bps = _number(spec.get("cost_bps", DEFAULT_COST_BPS), "cost_bps")
    if cost_bps < 0:
        raise ValueError("'cost_bps' negatif olamaz.")

    return {
        "asset": asset.strip(),
        "strategy": normalize_strategy(spec["strategy"]),
        "start": start,
        "end": end,
        "cost_bps": cost_bps,
        "period": period,
    }


def canonical_json(spec: dict) -> str:
    """Kanonik tanımın tek biçimli JSON metni (anahtarlar sıralı, boşluksuz)."""
    return json.dumps(validate_spec(spec), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def spec_hash(spec: dict) -> str:
    """Deney tanımının özeti: kanonik JSON'un SHA-256'sı (64 karakterlik onaltılık metin)."""
    return hashlib.sha256(canonical_json(spec).encode("utf-8")).hexdigest()
