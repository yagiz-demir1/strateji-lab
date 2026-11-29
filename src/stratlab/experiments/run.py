"""Deney komut satırı arayüzü (G-049).

Kullanım: python -m stratlab.experiments.run --spec deney.json --db results/sonuclar.sqlite
Sonuç standart çıktıya geçerli JSON olarak yazılır; hata olursa {"hata": ...} standart hataya yazılır.
"""

import argparse
import json
import sys
from pathlib import Path

from stratlab.experiments.runner import run_experiment


def main(argv: list[str] | None = None, source=None) -> int:
    """JSON deney tanımını okur, çalıştırır ve sonucu JSON olarak yazar. Döner: çıkış kodu (0 başarılı)."""
    parser = argparse.ArgumentParser(description="Strateji Laboratuvarı deney çalıştırıcısı")
    parser.add_argument("--spec", required=True, help="Deney tanımı JSON dosyası")
    parser.add_argument("--db", default="results/sonuclar.sqlite", help="Sonuç veritabanı yolu")
    parser.add_argument("--cache-dir", default=".cache/prices", help="Fiyat önbelleği klasörü")
    parser.add_argument("--allow-final", action="store_true", help="Final dönemine izin ver (insan onayı)")
    args = parser.parse_args(argv)

    try:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        result = run_experiment(
            spec, args.db, source=source, cache_dir=args.cache_dir, allow_final=args.allow_final
        )
    except (OSError, ValueError) as exc:
        print(json.dumps({"hata": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
