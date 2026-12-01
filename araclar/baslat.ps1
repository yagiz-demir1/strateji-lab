# Strateji Laboratuvarı başlatıcısı (Windows). baslat.bat bu dosyayı çalıştırır.
#
# Yaptıkları, sırayla:
#   1. Arayüz zaten açıksa sadece uygulama penceresini açar.
#   2. Çalışan bir Python bulur (önce 3.12 / 3.13).
#   3. Depo Git ile indirildiyse kodu günceller (git pull).
#   4. requirements.txt ya da pyproject.toml değiştiyse paketleri kurar.
#   5. Sonuç veritabanı yoksa (ya da -SonuclariGuncelle verildiyse) toplu çalıştırmayı yapar.
#   6. Arayüzü başlatır ve Chrome'da (yoksa Edge'de) uygulama penceresi olarak açar.
# Pencere kapatılınca arayüz de kapanır.
# -Web: eski Streamlit arayüzü yerine yeni web arayüzünü açar (python -m stratlab.web, G-075).
# -SadeceKur: kurulum (kur.bat): 2–4. adımlardan sonra uygulamayı bir kez dener ve ekran açmadan çıkar.

param(
    [switch]$SonuclariGuncelle,
    [switch]$SadecePencere,
    [switch]$SadeceKur,
    [switch]$Web
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
if ($Web) {
    $Url = "http://127.0.0.1:8000"
    $Health = "$Url/api/symbols"
} else {
    $Url = "http://localhost:8501"
    $Health = "$Url/_stcore/health"
}

function Test-Arayuz {
    try { Invoke-WebRequest -UseBasicParsing $Health -TimeoutSec 2 | Out-Null; return $true } catch { return $false }
}

function Open-UygulamaPenceresi {
    $adaylar = @(
        "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
        "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
        "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe",
        "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
        "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe"
    )
    $tarayici = $adaylar | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
    if ($tarayici) { Start-Process $tarayici "--app=$Url" } else { Start-Process $Url }
}

# Arka planda: arayüz hazır olunca pencereyi aç (en çok 3 dakika bekler).
if ($SadecePencere) {
    for ($i = 0; $i -lt 180; $i++) {
        if (Test-Arayuz) { Open-UygulamaPenceresi; exit 0 }
        Start-Sleep -Seconds 1
    }
    exit 1
}

if (-not $SonuclariGuncelle -and -not $SadeceKur -and (Test-Arayuz)) {
    Write-Host "Arayüz zaten açık; pencere açılıyor."
    Open-UygulamaPenceresi
    exit 0
}

# 2. Python
$Py = $null
foreach ($aday in @(@("py", "-3.12"), @("py", "-3.13"), @("py", "-3.11"), @("python"), @("py"))) {
    $exe = $aday[0]
    $argumanlar = @($aday | Select-Object -Skip 1)
    if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { continue }
    try {
        & $exe @argumanlar -c "import sys; assert sys.version_info >= (3, 11)" 2>$null
        if ($LASTEXITCODE -eq 0) { $Py = $aday; break }
    } catch { }
}
if (-not $Py) {
    Write-Host "Python 3.11 veya daha yenisi bulunamadı. python.org'dan Python 3.12 kurun ('Add python.exe to PATH' işaretli)." -ForegroundColor Red
    Read-Host "Kapatmak için Enter"
    exit 1
}
$PyExe = $Py[0]
$PyArgs = @($Py | Select-Object -Skip 1)
Write-Host "Python: $($Py -join ' ')"

# 3. Güncelleme (sadece Git ile indirildiyse)
if ((Test-Path ".git") -and (Get-Command git -ErrorAction SilentlyContinue)) {
    Write-Host "Kod güncelleniyor (git pull)..."
    try { git pull --ff-only } catch { Write-Host "Güncelleme yapılamadı; mevcut sürümle devam ediliyor." -ForegroundColor Yellow }
}

# Buradan sonra python ve pip uyarılarını stderr'e yazabilir; Windows PowerShell bunu (çıktı yönlendirilmişken,
# ör. GitHub'da) hata sayıp durmasın. Her komutun sonucu $LASTEXITCODE ile denetlenir.
$ErrorActionPreference = "Continue"

# 4. Paketler (dosyalar değiştiyse ya da ilk çalışmada)
New-Item -ItemType Directory -Force -Path ".cache" | Out-Null
$damga = ".cache\kurulum_damgasi.txt"
$parmakIzi = ((Get-FileHash requirements.txt).Hash + (Get-FileHash pyproject.toml).Hash + ($Py -join ' '))
$eski = if (Test-Path $damga) { Get-Content $damga -Raw } else { "" }
if ($eski.Trim() -ne $parmakIzi) {
    Write-Host "Paketler kuruluyor (ilk çalışmada birkaç dakika sürebilir)..."
    & $PyExe @PyArgs -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { Write-Host "Paket kurulumu başarısız." -ForegroundColor Red; Read-Host "Kapatmak için Enter"; exit 1 }
    & $PyExe @PyArgs -m pip install -e .
    if ($LASTEXITCODE -ne 0) { Write-Host "Proje kurulumu başarısız." -ForegroundColor Red; Read-Host "Kapatmak için Enter"; exit 1 }
    Set-Content -Path $damga -Value $parmakIzi -Encoding ascii
}

# Sadece kurulum (kur.bat): uygulama bir kez başlatılıp denenir (sayfa ve API), ekran açılmaz.
if ($SadeceKur) {
    Write-Host "Kurulum deneniyor..."
    $eskiYer = $env:LOCALAPPDATA
    # Deneme verisi kullanıcının klasörüne değil bu klasöre yazılır (kaldir.bat bu klasörü siler).
    $env:LOCALAPPDATA = Join-Path $Root ".cache\kurulum_denemesi"
    try { & $PyExe @PyArgs -m stratlab.web.masaustu --test } finally { $env:LOCALAPPDATA = $eskiYer }
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Kurulum denemesi başarısız." -ForegroundColor Red
        Read-Host "Kapatmak için Enter"
        exit 1
    }
    Write-Host "Paketler kuruldu, uygulama denendi."
    exit 0
}

# 5. Karşılaştırma sayfası için sonuç veritabanı (yeni web arayüzü bunu henüz kullanmıyor)
if (-not $Web -and ($SonuclariGuncelle -or -not (Test-Path "results\sonuclar.sqlite"))) {
    Write-Host "Karşılaştırma sonuçları hesaplanıyor (fiyatlar indirilir; birkaç dakika sürebilir)..."
    & $PyExe @PyArgs -m stratlab.batch --start 2015-01-01
    if ($SonuclariGuncelle) { Write-Host "Sonuçlar güncellendi."; Read-Host "Kapatmak için Enter"; exit 0 }
}

# 6. Arayüz: pencere arka planda, sunucu bu pencerede
Write-Host ""
Write-Host "Strateji Laboratuvarı açılıyor: $Url" -ForegroundColor Green
Write-Host "Kapatmak için bu pencereyi kapatın."
$pencere = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$PSCommandPath`"", "-SadecePencere")
if ($Web) { $pencere += "-Web" }
Start-Process powershell -WindowStyle Hidden -ArgumentList $pencere
if ($Web) {
    & $PyExe @PyArgs -m stratlab.web --tarayici-acma
} else {
    & $PyExe @PyArgs -m streamlit run src\stratlab\ui\app.py --server.headless true --server.port 8501 --browser.gatherUsageStats false
}
