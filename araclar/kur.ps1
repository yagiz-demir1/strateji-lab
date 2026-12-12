# Adiutorius kurulumu (eski adı Vela) (Windows). kur.bat bu dosyayı çalıştırır; bir kez yapılır.
#   1. Python'u bulur, paketleri kurar ve uygulamayı bir kez dener (araclar\baslat.ps1 -Web -SadeceKur).
#   2. Sadece bunlar başarılıysa masaüstüne tek kısayol ekler: "Adiutorius" (araclar\kisayol_olustur.ps1).
# Sonra her açılış kısayolla: baslat_web.bat → araclar\baslat.ps1 -Web (gerekirse günceller ve paketleri kurar).

$ErrorActionPreference = "Stop"
& (Join-Path $PSScriptRoot "baslat.ps1") -Web -SadeceKur
if ($LASTEXITCODE -ne 0) {
    Write-Host "Kurulum tamamlanamadı; kısayol eklenmedi." -ForegroundColor Red
    exit 1
}
& (Join-Path $PSScriptRoot "kisayol_olustur.ps1")
Write-Host ""
Write-Host "Kurulum tamam. Açmak için masaüstündeki 'Adiutorius' kısayoluna çift tıklayın." -ForegroundColor Green
exit 0
