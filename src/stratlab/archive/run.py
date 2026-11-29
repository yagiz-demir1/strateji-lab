"""Zaman damgalı piyasa verisi arşivi komut satırı arayüzü (G-054)."""

import argparse
import sys

from stratlab.archive.snapshot import take_snapshot


def main(argv: list[str] | None = None) -> int:
    """Anlık görüntü almak için komut satırı arayüzü."""
    parser = argparse.ArgumentParser(
        description="Strateji Laboratuvarı zaman damgalı piyasa verisi arşivi"
    )
    parser.add_argument(
        "--asof", required=True, help="Anlık görüntü tarihi (YYYY-AA-GG)"
    )
    parser.add_argument("--dir", required=True, help="Arşiv klasörü")
    args = parser.parse_args(argv)

    errors: list[tuple[str, str]] = []
    try:
        written = take_snapshot(args.asof, args.dir, errors=errors)
    except Exception as exc:
        print(f"Hata oluştu: {exc}", file=sys.stderr)
        return 1

    print(f"Anlık görüntü tamamlandı. Yazılan dosya sayısı: {len(written)}")
    if errors:
        print(f"{len(errors)} seri alınamadı:", file=sys.stderr)
        for name, message in errors:
            print(f"- {name}: {message}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
