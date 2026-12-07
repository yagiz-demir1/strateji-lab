"""Kaynak teşhisi (geçici; 07.12 ekonomik takvim): resmi takvim ve veri kaynakları GitHub sunucusundan okunuyor mu,
sayfa biçimi ne? Ham cevaplar /tmp/takvim_teshis/ altına yazılır (iş akışı dala işler); okuyucular buna göre yazılır.
"""

import pathlib
import urllib.request

OUT = pathlib.Path("/tmp/takvim_teshis")
UA = {"User-Agent": "Mozilla/5.0 (compatible; vela/1.0; +https://github.com/yagiz-demir1/vela)",
      "Accept": "text/html,application/xhtml+xml,application/json,text/calendar,text/csv,*/*"}

URLS = {
    "fed_fomc": "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm",
    "ecb_takvim": "https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html",
    "ecb_kararlar": "https://www.ecb.europa.eu/press/govcdec/mopo/html/index.en.html",
    "ecb_faiz": "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV?format=csvdata&lastNObservations=5",
    "boe_mpc": "https://www.bankofengland.co.uk/monetary-policy/upcoming-mpc-dates",
    "boj_mpm": "https://www.boj.or.jp/en/mopo/mpmsche_minu/index.htm",
    "tcmb_takvim": "https://www.tcmb.gov.tr/wps/wcm/connect/tr/tcmb+tr/main+menu/duyurular/takvim",
    "tcmb_ppk": "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Temel+Faaliyetler/Para+Politikasi/PPK",
    "bls_ics": "https://www.bls.gov/schedule/news_release/bls.ics",
    "bls_2026": "https://www.bls.gov/schedule/2026/home.htm",
    "bea_ics": "https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics",
    "bea_takvim": "https://www.bea.gov/news/schedule/full",
    "fred_cpi_takvim": "https://fred.stlouisfed.org/releases/calendar?rid=10&y=2026",
    "alfred_cpi": "https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=CPIAUCSL",
    "alfred_payems_ilk": "https://alfred.stlouisfed.org/graph/alfredgraph.csv?id=PAYEMS&vintage_date=2026-11-07",
    "eurostat_takvim": "https://ec.europa.eu/eurostat/web/main/news/release-calendar",
    "eurostat_ical": "https://ec.europa.eu/eurostat/o/calendars/eventsIcal?theme=0&category=0",
    "eurostat_hicp": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_manr?geo=EA&coicop=CP00&lastTimePeriod=3",
    "destatis_takvim": "https://www.destatis.de/EN/Press/Calendar/_node.html",
    "destatis_takvim_de": "https://www.destatis.de/DE/Presse/Terminvorschau/_inhalt.html",
    "ons_takvim": "https://www.ons.gov.uk/releasecalendar?query=consumer+price+inflation&view=upcoming",
    "ons_api": "https://api.beta.ons.gov.uk/v1/search/releases?query=consumer%20price%20inflation&limit=10",
    "japonya_cpi_takvim": "https://www.stat.go.jp/english/data/cpi/1581-z.html",
    "japonya_takvim": "https://www.stat.go.jp/english/info/guide/2026cal.html",
    "tuik_ana": "https://data.tuik.gov.tr/",
    "tuik_takvim": "https://data.tuik.gov.tr/Bulten/Takvim",
    "tuik_enflasyon": "https://data.tuik.gov.tr/Kategori/GetKategori?p=enflasyon-ve-fiyat-106",
    "evds_ana": "https://evds2.tcmb.gov.tr/",
    "ff_hafta": "https://nfs.faireconomy.media/ff_calendar_thisweek.json",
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
