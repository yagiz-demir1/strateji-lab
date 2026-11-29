"""Sanal portföy günlüğü komut satırı arayüzü (G-053)."""
import argparse
import sys
from datetime import date
from stratlab.forward.journal import record_signals


def main(argv: list[str] | None = None) -> int:
    """Sinyalleri kaydetmek için komut satırı arayüzü."""
    parser = argparse.ArgumentParser(description="Strateji Laboratuvarı Sanal Portföy Günlüğü")
    parser.add_argument(
        "--asof", default=date.today().strftime("%Y-%m-%d"), help="Sinyal tarihi (YYYY-AA-GG), varsayılan bugün"
    )
    parser.add_argument("--journal", default="veri/ileri/gunluk.csv", help="Günlük CSV dosyası yolu")

    args = parser.parse_args(argv)

    try:
        count = record_signals(args.asof, args.journal)
        print(f"Kayıt tamamlandı. Eklenen sinyal sayısı: {count}")
        return 0
    except Exception as e:
        print(f"Hata oluştu: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
