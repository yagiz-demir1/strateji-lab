"""Sharpe farkının anlamlılık testi (G-061).

Eşleştirilmiş dairesel blok önyükleme (paired circular block bootstrap) yöntemi ile
iki getiri serisinin Sharpe oranları arasındaki farkın istatistiksel anlamlılığını ölçer.
"""

from __future__ import annotations

import math
import numpy as np
import pandas as pd


def sharpe_diff_test(
    ret_a: pd.Series,
    ret_b: pd.Series,
    n_boot: int = 2000,
    block: int | None = None,
    seed: int | None = 0,
) -> dict:
    """İki getiri serisinin Sharpe oranları arasındaki fark için bootstrap testi.

    Args:
        ret_a: Birinci getiri serisi.
        ret_b: İkinci getiri serisi.
        n_boot: Önyükleme (bootstrap) örnekleme sayısı.
        block: Blok uzunluğu (None ise max(1, round(N^(1/3)))).
        seed: Rastgele sayı üreteci tohumu.

    Returns:
        dict: "diff", "p_value", "ci_low", "ci_high", "block" anahtarlarını içeren sonuç.
    """
    if len(ret_a) != len(ret_b):
        raise ValueError("Serilerin uzunlukları eşit olmalıdır.")
    if not ret_a.index.equals(ret_b.index):
        raise ValueError("Serilerin tarih indeksleri aynı olmalıdır.")
    if len(ret_a) < 30:
        raise ValueError("Seriler en az 30 günlük olmalıdır.")
    if ret_a.isna().any() or ret_b.isna().any():
        raise ValueError("Seriler NaN değer içeremez.")

    n = len(ret_a)
    used_block = block if block is not None else max(1, round(n ** (1 / 3)))

    std_a = float(ret_a.std(ddof=1))
    std_b = float(ret_b.std(ddof=1))

    if std_a == 0 or std_b == 0 or math.isnan(std_a) or math.isnan(std_b):
        return {
            "diff": float("nan"),
            "p_value": 1.0,
            "ci_low": float("nan"),
            "ci_high": float("nan"),
            "block": used_block,
        }

    mean_a = float(ret_a.mean())
    mean_b = float(ret_b.mean())
    sqrt_252 = math.sqrt(252)

    sharpe_a = sqrt_252 * mean_a / std_a
    sharpe_b = sqrt_252 * mean_b / std_b
    diff = float(sharpe_a - sharpe_b)

    rng = np.random.default_rng(seed)
    k_blocks = math.ceil(n / used_block)

    starts = rng.integers(0, n, size=(n_boot, k_blocks))
    offsets = np.arange(used_block)
    block_indices = (starts[:, :, None] + offsets[None, None, :]).reshape(n_boot, k_blocks * used_block)[:, :n] % n

    vals_a = ret_a.values[block_indices]
    vals_b = ret_b.values[block_indices]

    boot_means_a = vals_a.mean(axis=1)
    boot_stds_a = vals_a.std(axis=1, ddof=1)
    boot_means_b = vals_b.mean(axis=1)
    boot_stds_b = vals_b.std(axis=1, ddof=1)

    with np.errstate(divide="ignore", invalid="ignore"):
        boot_sharpes_a = np.where(boot_stds_a > 0, sqrt_252 * boot_means_a / boot_stds_a, np.nan)
        boot_sharpes_b = np.where(boot_stds_b > 0, sqrt_252 * boot_means_b / boot_stds_b, np.nan)

    boot_diffs = boot_sharpes_a - boot_sharpes_b

    valid_mask = ~np.isnan(boot_diffs)
    if not np.any(valid_mask):
        return {
            "diff": diff,
            "p_value": 1.0,
            "ci_low": float("nan"),
            "ci_high": float("nan"),
            "block": used_block,
        }

    valid_diffs = boot_diffs[valid_mask]
    centered = valid_diffs - diff
    p_val = float(np.mean(np.abs(centered) >= np.abs(diff)))
    ci_low = float(np.percentile(valid_diffs, 2.5))
    ci_high = float(np.percentile(valid_diffs, 97.5))

    return {
        "diff": diff,
        "p_value": p_val,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "block": used_block,
    }
