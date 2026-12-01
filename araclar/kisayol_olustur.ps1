# Masaüstüne tek kısayol ekler: "Strateji Laboratuvarı" (yeni web ekranını açar). kur.bat çalıştırır (araclar\kur.ps1).
$Root = Split-Path -Parent $PSScriptRoot
$Masaustu = [Environment]::GetFolderPath("Desktop")
if (-not $Masaustu) { throw "Masaüstü klasörü bulunamadı." }
New-Item -ItemType Directory -Force -Path $Masaustu | Out-Null
$Shell = New-Object -ComObject WScript.Shell

function New-Kisayol($ad, $hedef, $aciklama, $ikon) {
    $lnk = $Shell.CreateShortcut((Join-Path $Masaustu "$ad.lnk"))
    $lnk.TargetPath = $hedef
    $lnk.WorkingDirectory = $Root
    $lnk.Description = $aciklama
    $lnk.IconLocation = $ikon
    $lnk.WindowStyle = 7  # komut penceresi simge durumunda açılır
    $lnk.Save()
    Write-Host "Oluşturuldu: $ad"
}

New-Kisayol "Strateji Laboratuvarı" (Join-Path $Root "baslat_web.bat") "Strateji Laboratuvarı'nı açar" "$env:SystemRoot\System32\imageres.dll,144"

# Eski kurulumdan kalan ikinci kısayol artık yok (tek kısayol, 01.12).
$eski = Join-Path $Masaustu "Strateji Laboratuvarı - Sonuçları güncelle.lnk"
if (Test-Path -LiteralPath $eski) {
    Remove-Item -LiteralPath $eski
    Write-Host "Eski kısayol kaldırıldı: Strateji Laboratuvarı - Sonuçları güncelle"
}
