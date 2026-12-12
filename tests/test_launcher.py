"""Windows başlatıcı dosyalarının tutarlılık testleri.

Başlatıcı PowerShell ile çalışır ve burada çalıştırılamaz; bu testler dosyaların var olduğunu ve
gösterdikleri yolların depoda gerçekten bulunduğunu kontrol eder (ör. arayüz dosyası taşınırsa yakalanır).
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_bat_files_call_existing_scripts():
    """.bat dosyaları var olan PowerShell betiklerini çağırır."""
    for bat, script in [("baslat_web.bat", "baslat.ps1"), ("kur.bat", "kur.ps1")]:
        text = (ROOT / bat).read_text(encoding="ascii")
        assert f"araclar\\{script}" in text
        assert (ROOT / "araclar" / script).is_file()


def test_launcher_points_to_existing_app_and_files():
    """Başlatıcının açtığı web uygulaması, paket dosyaları ve toplu çalıştırma modülü var; Streamlit yok (G-107)."""
    text = (ROOT / "araclar" / "baslat.ps1").read_text(encoding="utf-8-sig")
    assert "-m vela.web --tarayici-acma" in text
    assert (ROOT / "src" / "vela" / "web" / "__main__.py").is_file()
    assert "-m streamlit" not in text and "8501" not in text
    assert not (ROOT / "src" / "vela" / "ui" / "app.py").exists()
    assert "streamlit" not in (ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "[switch]$Web" in text  # eski kısayollar ve kur.ps1 -Web verir; anahtar kabul edilmeye devam eder
    # G-109: yerelde toplu sonuç hesaplama yolu kalktı (sonuçları gösteren ekran yok; GitHub'da gercek-veri.yml sürer).
    assert "vela.batch" not in text and "SonuclariGuncelle" not in text
    assert not (ROOT / "sonuclari_guncelle.bat").exists()
    for name in ["requirements.txt", "pyproject.toml"]:
        assert name in text and (ROOT / name).is_file()


def test_powershell_scripts_have_bom_for_turkish_text():
    """PowerShell 5.1 Türkçe karakterleri doğru okusun diye betikler UTF-8 BOM ile kaydedilir."""
    for script in ["baslat.ps1", "kisayol_olustur.ps1", "kur.ps1"]:
        assert (ROOT / "araclar" / script).read_bytes().startswith(b"\xef\xbb\xbf")


def test_installer_installs_tests_and_adds_exactly_one_shortcut():
    """kur.bat (tek kurulum): paketleri kurar, uygulamayı dener, masaüstüne tek kısayol ekler (01.12, Yağız).

    Kısayol yeni web ekranını açar; eski kurulumdan kalan "Sonuçları güncelle" kısayolu kaldırılır.
    Gerçek deneme GitHub'ın Windows makinesinde: .github/workflows/windows-kurulum.yml.
    """
    kur = (ROOT / "araclar" / "kur.ps1").read_text(encoding="utf-8-sig")
    assert "baslat.ps1" in kur and "-Web" in kur and "-SadeceKur" in kur
    assert "kisayol_olustur.ps1" in kur
    assert kur.index("-SadeceKur") < kur.index("kisayol_olustur.ps1")  # kısayol sadece kurulum başarılıysa
    assert "pause" in (ROOT / "kur.bat").read_text(encoding="ascii")
    assert not (ROOT / "masaustu_kisayolu_olustur.bat").exists()  # ikinci kurulum yolu yok

    shortcuts = (ROOT / "araclar" / "kisayol_olustur.ps1").read_text(encoding="utf-8-sig")
    calls = [line for line in shortcuts.splitlines() if line.startswith("New-Kisayol ")]
    assert len(calls) == 1 and '"Adiutorius"' in calls[0] and "baslat_web.bat" in calls[0]
    for old in ("Strateji Laboratuvarı - Sonuçları güncelle", "Strateji Laboratuvari - Sonuçlari güncelle",
                "Strateji Laboratuvari"):  # ikinci kısayol ve "ı"sı "i" olmuş eski adlar
        assert f'"{old}"' in shortcuts
    assert shortcuts.index("Remove-Item -LiteralPath $eski") < shortcuts.index(calls[0])  # eskiler önce silinir
    # WScript.Shell Türkçe harfi bozabilir: geçici Türkçe harfsiz adla kaydedilip taşınır.
    assert "Move-Item -LiteralPath $gecici" in shortcuts and "strateji-lab-kisayol.lnk" in shortcuts


def test_install_only_mode_stops_before_the_old_screen_and_tests_the_app():
    """baslat.ps1 -SadeceKur: Python ve paketlerden sonra uygulamayı dener ve çıkar; ekran açmaz."""
    text = (ROOT / "araclar" / "baslat.ps1").read_text(encoding="utf-8-sig")
    assert "[switch]$SadeceKur" in text
    only = text.index("if ($SadeceKur) {")
    assert text.index("-m pip install --disable-pip-version-check -r requirements.txt -e .") < only < text.index("# 5.")
    block = text[only:text.index("# 5.")]
    assert "-m vela.web.masaustu --test" in block and "exit 0" in block and "exit 1" in block
    assert "LOCALAPPDATA" in block  # deneme verisi kullanıcının klasörüne değil, bu klasöre yazılır


def test_uninstaller_removes_the_installer_shortcut():
    import importlib.util
    import sys

    spec = importlib.util.spec_from_file_location("kaldir", ROOT / "araclar" / "kaldir.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("kaldir", module)  # dataclass için gerekli
    spec.loader.exec_module(sys.modules["kaldir"])
    names = sys.modules["kaldir"].SHORTCUT_NAMES
    assert "Adiutorius.lnk" in names and "Vela.lnk" in names and "Strateji Laboratuvarı.lnk" in names  # yeni ad ve eski adlar (06.12, 12.12)
    assert "Strateji Laboratuvari.lnk" in names  # eski kurulumlarda "ı" → "i" olmuş ad


def test_readme_has_a_single_install_section():
    """README'de tek kurulum talimatı (kur.bat) ve kaldırma (kaldir.bat) var (01.12, Yağız)."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    headings = [line for line in readme.splitlines() if line.startswith("## ")]
    install = [h for h in headings if "Kurulum" in h]
    assert install == ["## Kurulum"], headings
    assert "## Kaldırma" in headings
    section = readme.split("## Kurulum", 1)[1].split("\n## ", 1)[0]
    assert "kur.bat" in section
    for old in ("Vela.exe", "Adiutorius.exe", "StratejiLab.exe", "Artifacts", "baslat_web.bat"):  # ikinci kurulum yolu talimatı yok
        assert old not in section, old
    for old in ("masaustu_kisayolu_olustur", "Sonuçları güncelle", "## Windows programı"):
        assert old not in readme, old


def test_root_has_one_installer_and_one_uninstaller():
    """Kök klasörde tek kurma (kur.bat) ve tek kaldırma (kaldir.bat) var; başlatıcı sadece kısayolun açtığı dosya (06.12, Yağız)."""
    scripts = sorted(p.name for p in ROOT.iterdir() if p.is_file() and p.suffix.lower() in {".bat", ".cmd", ".ps1", ".sh", ".exe"})
    assert scripts == ["baslat_web.bat", "kaldir.bat", "kur.bat"], scripts
    assert (ROOT / "araclar" / "gelistirme_kurulum.sh").is_file()  # geliştirme ortamı (GitHub, ajan) araçlarda


def test_chart_attribution_stays_in_the_page_footer():
    """Lightweight Charts lisansı: atıf metni ve tradingview.com bağlantısı sayfada kalmalı (grafikte logo yok, 06.12)."""
    static = ROOT / "src" / "vela" / "web" / "static"
    html = (static / "index.html").read_text(encoding="utf-8")
    assert 'href="https://www.tradingview.com/"' in html and "Copyright © TradingView, Inc." in html
    assert (static / "vendor" / "NOTICE.txt").is_file() and (static / "vendor" / "LIGHTWEIGHT-CHARTS-LICENSE.txt").is_file()


def test_launcher_reinstalls_when_the_package_cannot_be_imported():
    """Bozuk kurulum (06.12 gerçek veri denemesi): damga aynı olsa da 'import vela' başarısızsa paketler yeniden kurulur.

    Gerçek deneme: .github/workflows/windows-kurulum.yml (paket silinir, kur.bat yeniden çalışır).
    """
    text = (ROOT / "araclar" / "baslat.ps1").read_text(encoding="utf-8-sig")
    packages = text[text.index("# 4. Paketler"):text.index("if ($SadeceKur) {")]
    check = packages.index("import vela.web")
    assert check < packages.index("-m pip install")  # kontrol kurulumdan önce
    assert "$LASTEXITCODE" in packages[check:packages.index("-m pip install")]
    workflow = (ROOT / ".github" / "workflows" / "windows-kurulum.yml").read_text(encoding="utf-8")
    assert "pip uninstall -y vela" in workflow
    step = workflow[workflow.index("pip uninstall -y vela"):]
    assert "kur.bat" in step[:step.index("- name:")]  # paket silindikten sonra kurulum yeniden çalışır
