"""Kaynak teşhisi (geçici; 07.12 ekonomik takvim): resmi takvim ve veri kaynakları GitHub sunucusundan okunuyor mu,
sayfa biçimi ne? Ham cevaplar /tmp/takvim_teshis/ altına yazılır (iş akışı dala işler); okuyucular buna göre yazılır.
"""

import pathlib
import urllib.request

OUT = pathlib.Path("/tmp/takvim_teshis")
UA = {"User-Agent": "Mozilla/5.0 (compatible; vela/1.0; +https://github.com/yagiz-demir1/vela)",
      "Accept": "text/html,application/xhtml+xml,application/json,text/calendar,text/csv,*/*"}

URLS = {
    "eurostat_geo": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_manr?geo=EA&geo=EA19&geo=EA20&geo=EA21&coicop=CP00&sinceTimePeriod=2025-06",
    "ecb_hicp": "https://data-api.ecb.europa.eu/service/data/ICP/M.U2.N.000000.4.ANR?format=csvdata&startPeriod=2024-01",
    "ecb_rss": "https://www.ecb.europa.eu/rss/press.html",
    "ecb_pr_2026": "https://www.ecb.europa.eu/press/pr/date/2026/html/index.include.en.html",
    "ecb_mopo_include": "https://www.ecb.europa.eu/press/govcdec/mopo/html/index.include.en.html",
    "ons_q": "https://api.beta.ons.gov.uk/v1/search/releases?q=consumer+price+inflation&limit=50",
    "ons_bulten": "https://www.ons.gov.uk/economy/inflationandpriceindices/bulletins/consumerpriceinflation/latest",
    "ons_onceki": "https://www.ons.gov.uk/economy/inflationandpriceindices/bulletins/consumerpriceinflation/previousreleases",
    "ons_takvim_html": "https://www.ons.gov.uk/releasecalendar?query=consumer%20price%20inflation%2C%20UK&view=upcoming",
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, url in URLS.items():
        try:
            request = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(request, timeout=40) as response:  # noqa: S310
                body = response.read()
                final = response.geturl()
            (OUT / f"{name}.txt").write_bytes(body[:3_000_000])
            print(f"OK {name} {len(body)} bayt {final}")
        except Exception as error:  # teşhis: her hata yazılır
            print(f"HATA {name} {url}: {error}")


if __name__ == "__main__":
    main()
