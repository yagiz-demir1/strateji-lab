"""`python -m stratlab.web`: web uygulamasını bu bilgisayarda başlatır ve tarayıcıda açar (G-074).

Sunucu sadece 127.0.0.1'i dinler: aynı ağdaki başka bir cihaz bağlanamaz.
Giriş ve kod yalıtımı gelmeden siteyi ağa açmak güvenli değildir (KARARLAR, yeni hedef).
"""

import argparse
import threading
import webbrowser

import uvicorn

from stratlab.web.app import create_app

HOST = "127.0.0.1"


def main() -> None:
    parser = argparse.ArgumentParser(description="strateji-lab web uygulaması")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--tarayici-acma", action="store_true", help="Tarayıcıyı kendiliğinden açma")
    args = parser.parse_args()
    url = f"http://{HOST}:{args.port}/"
    if not args.tarayici_acma:
        threading.Timer(1.5, webbrowser.open, args=(url,)).start()
    print(f"strateji-lab: {url} (kapatmak için Ctrl+C)")
    uvicorn.run(create_app(), host=HOST, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
