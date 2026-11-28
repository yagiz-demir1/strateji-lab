# Masaüstüne "Strateji Laboratuvarı" ve "Sonuçları güncelle" kısayollarını oluşturur (bir kez çalıştırılır).
$Root = Split-Path -Parent $PSScriptRoot
$Masaustu = [Environment]::GetFolderPath("Desktop")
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

New-Kisayol "Strateji Laboratuvarı" (Join-Path $Root "baslat.bat") "Strateji Laboratuvarı arayüzünü açar" "$env:SystemRoot\System32\imageres.dll,144"
New-Kisayol "Strateji Laboratuvarı - Sonuçları güncelle" (Join-Path $Root "sonuclari_guncelle.bat") "Karşılaştırma sonuçlarını gerçek fiyatlarla yeniden hesaplar" "$env:SystemRoot\System32\imageres.dll,228"
