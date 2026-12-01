"""Deney komut satırı (G-049).

    python -m stratlab.experiments.run --spec deney.json --db results/sonuclar.sqlite [--allow-final]

Sonuç standart çıktıya geçerli JSON olarak yazılır; hata mesajı standart hataya, çıkış kodu 1.
"""

import argparse
import json
import sys

from stratlab.experiments.runner import run_experiment


def main(argv: list[str] | None = None, source=None) -> int:
    """Deney tanımı dosyasını okur, çalıştırır ve sonucu JSON olarak yazar."""
    parser = argparse.ArgumentParser(description="Strateji Laboratuvarı – deney çalıştırma")
    parser.add_argument("--spec", required=True, help="Deney tanımı JSON dosyası")
    parser.add_argument("--db", default="results/sonuclar.sqlite", help="Sonuç veritabanı")
    parser.add_argument("--cache-dir", default=".cache/prices", help="Fiyat önbelleği klasörü")
    parser.add_argument("--allow-final", action="store_true", help="Final dönemine erişime izin ver")
    args = parser.parse_args(argv)

    try:
        with open(args.spec, encoding="utf-8") as handle:
            spec = json.load(handle)
        result = run_experiment(spec, args.db, source=source, cache_dir=args.cache_dir,
                                allow_final=args.allow_final)
    except (OSError, ValueError) as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
