"""Makro serileri kaynaktan (FRED) indirip `veri/makro/` altına yazar (G-118).

Kullanım: `python -m stratlab.data.macro_update` (GitHub iş akışı çalıştırır; internete çıkar).
Katalog (`seriler.csv`) satırlarından `fred_id` dolu olanlar indirilir; `published = dönem + lag_days`.

Güvenlik ağları (yanlış veri sessizce yazılmasın):
- Kaynak beklenen biçimde değilse (`parse_fred_csv` hatası) o seri atlanır, eski dosya kalır.
- Yeni veri eskisinden kısa ise (kaynak boş ya da kesik cevap verdi) yazılmaz.
- Sıfır ya da negatif değer içeren seri yazılmaz (fiyat endeksi pozitif olur).
Bir serinin hatası diğerlerini durdurmaz; hepsi başarısızsa çıkış kodu 1.
"""

import sys
import urllib.request
from pathlib import Path
from typing import Callable

import pandas as pd

from stratlab.data import macro

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={fred_id}"
TIMEOUT_SECONDS = 60


def fetch_fred(fred_id: str) -> str:
    """FRED'den serinin CSV metni (anahtar gerekmez)."""
    request = urllib.request.Request(FRED_URL.format(fred_id=fred_id), headers={"User-Agent": "strateji-lab"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310 (sabit https adresi)
        return response.read().decode("utf-8")


def normalize_header(text: str) -> str:
    """FRED'in eski çıktısında ilk sütun `DATE` idi; yenisinde `observation_date`. İkisi de kabul edilir."""
    first, _, rest = text.partition("\n")
    columns = first.strip().split(",")
    if columns and columns[0].strip().upper() == "DATE":
        columns[0] = "observation_date"
    return ",".join(columns) + "\n" + rest


def update_all(fetch: Callable[[str], str] = fetch_fred, folder: str | Path | None = None) -> list[dict]:
    """Katalogdaki FRED serilerini günceller. Döner: seri başına `{name, status, rows, last_period, message}`.

    status: "guncellendi" (dosya değişti), "ayni" (değişiklik yok), "hata" (yazılmadı; eski dosya duruyor).
    """
    root = Path(folder) if folder is not None else macro.default_macro_dir()
    catalog_path = root / "seriler.csv"
    if not catalog_path.is_file():
        raise FileNotFoundError(f"Katalog yok: {catalog_path}")
    catalog = pd.read_csv(catalog_path, dtype=str).fillna("")
    report = []
    for row in catalog.to_dict("records"):
        name, fred_id = row["name"].strip(), row.get("fred_id", "").strip()
        if not fred_id:
            continue
        entry = {"name": name, "status": "hata", "rows": 0, "last_period": None, "message": ""}
        report.append(entry)
        try:
            lag_days = int(row.get("lag_days") or 0)
            frame = macro.parse_fred_csv(normalize_header(fetch(fred_id)), lag_days=lag_days)
            if frame.empty:
                raise ValueError("kaynak boş veri döndürdü")
            if (frame["value"] <= 0).any():
                raise ValueError("sıfır ya da negatif değer var; fiyat endeksi pozitif olmalı")
            try:
                old = macro.load_series(name, macro_dir=root)
            except KeyError:
                old = None
            if old is not None and len(frame) < len(old):
                raise ValueError(f"yeni veri eskisinden kısa ({len(frame)} < {len(old)} satır); yazılmadı")
            entry.update(rows=len(frame), last_period=frame["period"].iloc[-1].date().isoformat())
            if old is not None and old.equals(frame):
                entry["status"] = "ayni"
                continue
            macro.save_series(name, frame, macro_dir=root)
            entry["status"] = "guncellendi"
        except Exception as exc:  # bir serinin hatası diğerlerini durdurmaz
            entry["message"] = f"{type(exc).__name__}: {exc}"
    return report


def main() -> int:
    report = update_all()
    for entry in report:
        detail = entry["message"] or f"{entry['rows']} satır, son dönem {entry['last_period']}"
        print(f"{entry['name']}: {entry['status']} ({detail})")
    return 1 if report and all(entry["status"] == "hata" for entry in report) else 0


if __name__ == "__main__":
    sys.exit(main())
