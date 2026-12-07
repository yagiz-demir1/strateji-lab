"""Kaynak teşhisi (geçici; 07.12 ekonomik takvim): resmi takvim ve veri kaynakları GitHub sunucusundan okunuyor mu,
sayfa biçimi ne? Ham cevaplar /tmp/takvim_teshis/ altına yazılır (iş akışı dala işler); okuyucular buna göre yazılır.
"""

import pathlib
import urllib.request

OUT = pathlib.Path("/tmp/takvim_teshis")
UA = {"User-Agent": "Mozilla/5.0 (compatible; vela/1.0; +https://github.com/yagiz-demir1/vela)",
      "Accept": "text/html,application/xhtml+xml,application/json,text/calendar,text/csv,*/*"}

URLS = {
    "bis_us": "https://stats.bis.org/api/v1/data/WS_CBPOL/D.US?format=csv&startPeriod=2020-01-01&detail=dataonly",
    "bis_xm": "https://stats.bis.org/api/v1/data/WS_CBPOL/D.XM?format=csv&startPeriod=2020-01-01&detail=dataonly",
    "bis_gb": "https://stats.bis.org/api/v1/data/WS_CBPOL/D.GB?format=csv&startPeriod=2020-01-01&detail=dataonly",
    "bis_jp": "https://stats.bis.org/api/v1/data/WS_CBPOL/D.JP?format=csv&startPeriod=2020-01-01&detail=dataonly",
    "bis_tr": "https://stats.bis.org/api/v1/data/WS_CBPOL/D.TR?format=csv&startPeriod=2020-01-01&detail=dataonly",
    "fred_cpiaucns": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=CPIAUCNS",
    "fred_payems": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=PAYEMS",
    "fred_unrate": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=UNRATE",
    "fred_cpi_2027": "https://fred.stlouisfed.org/releases/calendar?rid=10&y=2027",
    "fred_cpi_2025": "https://fred.stlouisfed.org/releases/calendar?rid=10&y=2025",
    "fred_istihdam_2026": "https://fred.stlouisfed.org/releases/calendar?rid=50&y=2026",
    "eurostat_hicp_uzun": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_manr?geo=EA&geo=DE&coicop=CP00&sinceTimePeriod=2024-01",
    "eurostat_flash": "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_fp?geo=EA&coicop=CP00&unit=RCH_A&sinceTimePeriod=2025-06",
    "ons_d7g7": "https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/d7g7/mm23/data",
    "ons_api_yakin": "https://api.beta.ons.gov.uk/v1/search/releases?query=UK%20consumer%20price%20inflation&release-type=type-upcoming&limit=20",
    "ons_api_gecmis": "https://api.beta.ons.gov.uk/v1/search/releases?query=UK%20consumer%20price%20inflation&release-type=type-published&sort=release_date_desc&limit=30",
    "ecb_karar_2026": "https://www.ecb.europa.eu/press/govcdec/mopo/2026/html/index.include.en.html",
    "ecb_karar_2025": "https://www.ecb.europa.eu/press/govcdec/mopo/2025/html/index.include.en.html",
    "boj_2025": "https://www.boj.or.jp/en/mopo/mpmsche_minu/past.htm",
    "tuik_js": "https://veriportali.tuik.gov.tr/assets/index-DHVaePSb.js",
    "tcmb_veri_takvimi": "https://www.tcmb.gov.tr/wps/wcm/connect/TR/TCMB+TR/Main+Menu/Istatistikler/Veri+Yayimlama+Takvimi",
    "japonya_cpi_takvim2": "https://www.stat.go.jp/english/data/cpi/1585.html",
    "japonya_takvim2": "https://www.stat.go.jp/english/info/guide/index.html",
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
