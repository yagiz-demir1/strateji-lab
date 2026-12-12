# Masaüstüne tek kısayol ekler: "Adiutorius" (yeni web ekranını açar). kur.bat çalıştırır (araclar\kur.ps1).
$Root = Split-Path -Parent $PSScriptRoot
$Masaustu = [Environment]::GetFolderPath("Desktop")
if (-not $Masaustu) { throw "Masaüstü klasörü bulunamadı." }
New-Item -ItemType Directory -Force -Path $Masaustu | Out-Null
$Shell = New-Object -ComObject WScript.Shell

function New-Kisayol($ad, $hedef, $aciklama, $ikon) {
    # WScript.Shell dosya adındaki Türkçe harfleri Windows'un dil ayarına göre bozabilir ("ı" → "i"):
    # kısayol önce Türkçe harfsiz geçici adla kaydedilir, sonra asıl adına taşınır.
    $gecici = Join-Path $Masaustu "strateji-lab-kisayol.lnk"
    $lnk = $Shell.CreateShortcut($gecici)
    $lnk.TargetPath = $hedef
    $lnk.WorkingDirectory = $Root
    $lnk.Description = $aciklama
    $lnk.IconLocation = $ikon
    $lnk.WindowStyle = 7  # komut penceresi simge durumunda açılır
    $lnk.Save()
    $yol = Join-Path $Masaustu "$ad.lnk"
    if (Test-Path -LiteralPath $yol) { Remove-Item -LiteralPath $yol }
    Move-Item -LiteralPath $gecici -Destination $yol
    Write-Host "Oluşturuldu: $ad"
}

# Önce eski kurulumlardan kalanlar silinir: ikinci kısayol ve "ı"sı "i" olmuş adlar.
# (Windows büyük-küçük harf ayırmadığı için "i"li ad yenisini de gösterebilir; bu yüzden yenisi en son eklenir.)
foreach ($eskiAd in @("Strateji Laboratuvarı - Sonuçları güncelle", "Strateji Laboratuvari - Sonuçlari güncelle", "Strateji Laboratuvari", "Strateji Laboratuvarı", "Vela")) {
    $eski = Join-Path $Masaustu "$eskiAd.lnk"
    if (Test-Path -LiteralPath $eski) {
        Remove-Item -LiteralPath $eski
        Write-Host "Eski kısayol kaldırıldı: $eskiAd"
    }
}

# Program 06.12'de Vela, 12.12'de Adiutorius adını aldı (G-414): eski adlı kısayollar yukarıda silinir.
New-Kisayol "Adiutorius" (Join-Path $Root "baslat_web.bat") "Adiutorius'u açar" (Join-Path $Root "araclar\vela.ico")
