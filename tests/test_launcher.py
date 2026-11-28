"""Windows başlatıcı dosyalarının tutarlılık testleri.

Başlatıcı PowerShell ile çalışır ve burada çalıştırılamaz; bu testler dosyaların var olduğunu ve
gösterdikleri yolların depoda gerçekten bulunduğunu kontrol eder (ör. arayüz dosyası taşınırsa yakalanır).
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_bat_files_call_existing_scripts():
    """.bat dosyaları var olan PowerShell betiklerini çağırır."""
    for bat, script in [("baslat.bat", "baslat.ps1"), ("sonuclari_guncelle.bat", "baslat.ps1"),
                        ("masaustu_kisayolu_olustur.bat", "kisayol_olustur.ps1")]:
        text = (ROOT / bat).read_text(encoding="ascii")
        assert f"araclar\\{script}" in text
        assert (ROOT / "araclar" / script).is_file()


def test_launcher_points_to_existing_app_and_files():
    """Başlatıcının kullandığı arayüz dosyası, paket dosyaları ve toplu çalıştırma modülü var."""
    text = (ROOT / "araclar" / "baslat.ps1").read_text(encoding="utf-8-sig")
    assert "src\\stratlab\\ui\\app.py" in text
    assert (ROOT / "src" / "stratlab" / "ui" / "app.py").is_file()
    assert "-m stratlab.batch" in text and (ROOT / "src" / "stratlab" / "batch.py").is_file()
    for name in ["requirements.txt", "pyproject.toml"]:
        assert name in text and (ROOT / name).is_file()


def test_powershell_scripts_have_bom_for_turkish_text():
    """PowerShell 5.1 Türkçe karakterleri doğru okusun diye betikler UTF-8 BOM ile kaydedilir."""
    for script in ["baslat.ps1", "kisayol_olustur.ps1"]:
        assert (ROOT / "araclar" / script).read_bytes().startswith(b"\xef\xbb\xbf")
