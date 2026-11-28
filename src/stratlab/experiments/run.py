"""Deney komut satırı arayüzü (G-049)."""

import argparse
import json
import sys

from stratlab.experiments.runner import run_experiment


def main(argv: list[str] | None = None) -> int:
    """JSON deney tanımı dosyasını okur, çalıştırır ve sonucu JSON olarak basar."""
    parser = argparse.ArgumentParser(description="Strateji Laboratuvarı Deney CLI")
    parser.add_argument("--spec", required=True, help="Deney tanımı JSON dosyası")
    parser.add_argument("--db", default="results/sonuclar.sqlite", help="Veritabanı yolu")
    parser.add_argument("--allow-final", action="store_true", help="Final dönemine izin ver")

    try:
        args = parser.parse_args(argv)
    except SystemExit:
        return 2

    try:
        spec_path = args.spec
        spec_content = open(spec_path, "r", encoding="utf-8").read()
        spec = json.loads(spec_content)

        result = run_experiment(
            spec=spec,
            db_path=args.db,
            allow_final=args.allow_final,
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
