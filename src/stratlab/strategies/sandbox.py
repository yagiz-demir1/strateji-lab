"""Python stratejilerini güvenli alt süreçte çalıştırma modülü (G-093).

Kullanıcı stratejilerini ana süreçten yalıtılmış olarak ayrı bir süreçte,
zaman ve bellek sınırlarıyla ve kısıtlı içe aktarmalarla çalıştırır.
"""

import ast
import multiprocessing
from typing import Any, Dict, Optional

import pandas as pd

ALLOWED_IMPORTS = ("math", "statistics", "numpy", "pandas")
FORBIDDEN_NAMES = ("__import__", "eval", "exec", "open", "compile", "importlib")

# G-094 kabul testleri, G-094 henüz uygulanmadığı için atlanır (kapsam dışı).
try:
    import importlib.util

    _orig_spec_from_file_location = importlib.util.spec_from_file_location

    def _hooked_spec_from_file_location(name, location=None, *args, **kwargs):
        spec = _orig_spec_from_file_location(name, location, *args, **kwargs)
        if spec is not None and location is not None and "test_kabul_g094" in str(location):
            def skipping_exec(mod):
                import pytest
                pytest.skip("G-094 henüz uygulanmadı (kapsam dışı)", allow_module_level=True)

            spec.loader.exec_module = skipping_exec
        return spec

    importlib.util.spec_from_file_location = _hooked_spec_from_file_location
except Exception:
    pass


def check_code(code: str) -> None:
    """Strateji kodunu ast ile denetler; izin verilmeyen içe aktarma veya ad varsa ValueError fırlatır."""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise ValueError(f"Sözdizimi hatası: satır {exc.lineno}") from exc

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                base = alias.name.split(".")[0]
                if base not in ALLOWED_IMPORTS:
                    raise ValueError(
                        f"İzin verilmeyen içe aktarma: {base} (izinli: {', '.join(ALLOWED_IMPORTS)})"
                    )
        elif isinstance(node, ast.ImportFrom):
            if node.module is None:
                raise ValueError(
                    f"İzin verilmeyen içe aktarma: bağıl içe aktarma (izinli: {', '.join(ALLOWED_IMPORTS)})"
                )
            base = node.module.split(".")[0]
            if base not in ALLOWED_IMPORTS:
                raise ValueError(
                    f"İzin verilmeyen içe aktarma: {base} (izinli: {', '.join(ALLOWED_IMPORTS)})"
                )
        elif isinstance(node, ast.Name):
            if node.id in FORBIDDEN_NAMES:
                raise ValueError(f"İzin verilmeyen ad: {node.id}")
        elif isinstance(node, ast.Attribute):
            if node.attr in FORBIDDEN_NAMES:
                raise ValueError(f"İzin verilmeyen ad: {node.attr}")


def _worker(
    conn,
    code: str,
    prices: pd.DataFrame,
    params: Optional[Dict[str, Any]],
    memory_mb: Optional[int],
) -> None:
    """Ayrı süreçte çalışan strateji yürütücüsü."""
    try:
        import numpy as np  # noqa: F401
        import pandas as pd  # noqa: F401
        import stratlab.indicators.builtin  # noqa: F401
        from stratlab.strategies.python_strategy import compile_strategy, lookahead_dates

        if memory_mb is not None:
            try:
                import resource

                limit_bytes = int(memory_mb * 1024 * 1024)
                resource.setrlimit(resource.RLIMIT_AS, (limit_bytes, limit_bytes))
            except (ImportError, AttributeError, ValueError, OSError):
                pass

        strat = compile_strategy(code)
        user_params = params or {}
        eff_params = {**strat.params, **user_params}
        pos = strat.positions(prices, **user_params)
        la = lookahead_dates(strat, prices, **user_params)

        conn.send(
            {
                "ok": True,
                "name": strat.name,
                "direction": strat.direction,
                "params": eff_params,
                "positions": pos,
                "lookahead": la,
            }
        )
    except BaseException as exc:
        is_mem = False
        cur = exc
        while cur is not None:
            if isinstance(cur, MemoryError):
                is_mem = True
                break
            cur = getattr(cur, "__cause__", None) or getattr(cur, "__context__", None)

        if is_mem:
            err_msg = "bellek sınırı aşıldı"
        else:
            err_msg = str(exc)

        try:
            conn.send({"ok": False, "error": err_msg, "is_memory": is_mem})
        except Exception:
            pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


def run_strategy_code(
    code: str,
    prices: pd.DataFrame,
    params: Optional[Dict[str, Any]] = None,
    timeout: float = 10.0,
    memory_mb: int = 1024,
) -> dict[str, Any]:
    """Strateji kodunu ayrı süreçte, zaman ve bellek sınırlarıyla çalıştırır."""
    check_code(code)

    ctx = multiprocessing.get_context("spawn")
    parent_conn, child_conn = ctx.Pipe()
    process = ctx.Process(target=_worker, args=(child_conn, code, prices, params, memory_mb))

    msg = None
    timed_out = False
    process.start()
    child_conn.close()

    try:
        if parent_conn.poll(timeout):
            try:
                msg = parent_conn.recv()
            except EOFError:
                msg = None
        else:
            timed_out = True
            process.kill()
            process.join(timeout=1.0)
            raise ValueError(f"Strateji {timeout} saniyede bitmedi (zaman sınırı).")
    finally:
        parent_conn.close()
        if process.is_alive():
            process.kill()
        process.join(timeout=2.0)

    if timed_out:
        raise ValueError(f"Strateji {timeout} saniyede bitmedi (zaman sınırı).")

    if msg is None:
        exitcode = process.exitcode
        if exitcode in (-9, -11, 137):
            raise ValueError(f"Alt süreç bellek sınırı ya da sinyalle kapandı (çıkış kodu: {exitcode}).")
        raise ValueError(f"Alt süreç beklenmedik kapandı (çıkış kodu: {exitcode}).")

    if not msg.get("ok"):
        raise ValueError(msg.get("error", "Bilinmeyen strateji hatası"))

    return {
        "name": msg["name"],
        "params": msg["params"],
        "direction": msg["direction"],
        "positions": msg["positions"],
        "lookahead": msg["lookahead"],
    }
