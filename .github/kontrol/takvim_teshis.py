"""Kaynak teşhisi (geçici; 07.12 ekonomik takvim): resmi takvim ve veri kaynakları GitHub sunucusundan okunuyor mu,
sayfa biçimi ne? Ham cevaplar /tmp/takvim_teshis/ altına yazılır (iş akışı dala işler); okuyucular buna göre yazılır.
"""

import pathlib
import urllib.request

OUT = pathlib.Path("/tmp/takvim_teshis")
UA = {"User-Agent": "Mozilla/5.0 (compatible; vela/1.0; +https://github.com/yagiz-demir1/vela)",
      "Accept": "text/html,application/xhtml+xml,application/json,text/calendar,text/csv,*/*"}

URLS = {
    "ecb_mopo_2026": "https://www.ecb.europa.eu/press/govcdec/mopo/2026/html/index_include.en.html",
    "ecb_mopo_2025": "https://www.ecb.europa.eu/press/govcdec/mopo/2025/html/index_include.en.html",
    "ecb_pressconf_2026": "https://www.ecb.europa.eu/press/pressconf/2026/html/index_include.en.html",
    "ecb_hicp_anahtarlar": "https://data-api.ecb.europa.eu/service/data/HICP?lastNObservations=1&format=csvdata&detail=serieskeysonly",
    "eurostat_toc": "https://ec.europa.eu/eurostat/api/dissemination/catalogue/toc/txt?lang=en",
}
FILTER = {"eurostat_toc": "hicp", "ecb_hicp_anahtarlar": "U2"}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, url in URLS.items():
        try:
            request = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(request, timeout=40) as response:  # noqa: S310
                body = response.read()
                final = response.geturl()
            if name in FILTER:
                lines = body.decode("utf-8", "replace").splitlines()
                body = "\n".join(line for line in lines if FILTER[name].lower() in line.lower()).encode()
            (OUT / f"{name}.txt").write_bytes(body[:3_000_000])
            print(f"OK {name} {len(body)} bayt {final}")
        except Exception as error:  # teşhis: her hata yazılır
            print(f"HATA {name} {url}: {error}")


if __name__ == "__main__":
    main()
