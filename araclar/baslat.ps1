# Adiutorius başlatıcısı (Windows). baslat_web.bat (masaüstü kısayolu) bu dosyayı çalıştırır.
#
# Yaptıkları, sırayla:
#   1. Arayüz zaten açıksa sadece uygulama penceresini açar.
#   2. Çalışan bir Python bulur (önce 3.12 / 3.13).
#   3. Güncelleme: Git ile indirildiyse git pull, ZIP ile indirildiyse araclar\guncelle.py (GitHub'daki son sürüm).
#   4. requirements.txt ya da pyproject.toml değiştiyse ya da kurulum bozuksa paketleri kurar.
#   5. Arayüzü başlatır ve Chrome'da (yoksa Edge'de) uygulama penceresi olarak açar.
# Pencere kapatılınca arayüz de kapanır.
# Arayüz web uygulamasıdır (python -m vela.web). Eski Streamlit ekranı kaldırıldı (G-107).
# -Web: eski kısayollar ve kur.ps1 bu anahtarı verir; artık bir şey değiştirmez.
# -SadeceKur: kurulum (kur.bat): 2–4. adımlardan sonra uygulamayı bir kez dener ve ekran açmadan çıkar.

param(
    [switch]$SadecePencere,
    [switch]$SadeceKur,
    [switch]$Web
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
# Adiutorius.exe ilk açılışta bu kurulumun verilerini (izleme listeleri, çizimler, anahtar) taşısın diye yer notu (06.12).
try {
    $veriKlasoru = Join-Path $env:LOCALAPPDATA "Adiutorius"
    New-Item -ItemType Directory -Force -Path $veriKlasoru | Out-Null
    Set-Content -Path (Join-Path $veriKlasoru "kaynak_klasoru.txt") -Value $Root -Encoding utf8
} catch { }
$Url = "http://127.0.0.1:8000"
$Health = "$Url/api/symbols"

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

if (-not $SadeceKur -and (Test-Arayuz)) {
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

# 3. Güncelleme: Git ile indirildiyse git pull; ZIP ile indirildiyse GitHub'daki son sürüm indirilir (06.12).
if (Test-Path ".git") {
    if (Get-Command git -ErrorAction SilentlyContinue) {
        Write-Host "Kod güncelleniyor (git pull)..."
        try { git pull --ff-only } catch { Write-Host "Güncelleme yapılamadı; mevcut sürümle devam ediliyor." -ForegroundColor Yellow }
    }
} else {
    try { & $PyExe @PyArgs araclar\guncelle.py } catch { Write-Host "Güncelleme yapılamadı; mevcut sürümle devam ediliyor." -ForegroundColor Yellow }
}

# Buradan sonra python ve pip uyarılarını stderr'e yazabilir; Windows PowerShell bunu (çıktı yönlendirilmişken,
# ör. GitHub'da) hata sayıp durmasın. Her komutun sonucu $LASTEXITCODE ile denetlenir.
$ErrorActionPreference = "Continue"

# 4. Paketler (dosyalar değiştiyse ya da ilk çalışmada)
New-Item -ItemType Directory -Force -Path ".cache" | Out-Null
$damga = ".cache\kurulum_damgasi.txt"
$parmakIzi = ((Get-FileHash requirements.txt).Hash + (Get-FileHash pyproject.toml).Hash + ($Py -join ' '))
$eski = if (Test-Path $damga) { Get-Content $damga -Raw } else { "" }
# Bozuk kurulum (06.12): damga aynı olsa da paket açılamıyorsa (silinmiş, yarım kalmış kurulum) yeniden kurulur.
$acilabiliyor = $false
if ($eski.Trim() -eq $parmakIzi) {
    & $PyExe @PyArgs -c "import vela.web" 2>$null
    if ($LASTEXITCODE -eq 0) { $acilabiliyor = $true } else { Write-Host "Kurulum bozuk görünüyor; paketler yeniden kuruluyor." -ForegroundColor Yellow }
}
if (-not $acilabiliyor) {
    Write-Host "Paketler kuruluyor (ilk çalışmada birkaç dakika sürebilir)..."
    # Tek pip çağrısı: paketler ve projenin kendisi (paketler bir kez çözülür).
    & $PyExe @PyArgs -m pip install --disable-pip-version-check -r requirements.txt -e .
    if ($LASTEXITCODE -ne 0) { Write-Host "Paket kurulumu başarısız." -ForegroundColor Red; Read-Host "Kapatmak için Enter"; exit 1 }
    Set-Content -Path $damga -Value $parmakIzi -Encoding ascii
}

# Sadece kurulum (kur.bat): uygulama bir kez başlatılıp denenir (sayfa ve API), ekran açılmaz.
if ($SadeceKur) {
    Write-Host "Kurulum deneniyor..."
    $eskiYer = $env:LOCALAPPDATA
    # Deneme verisi kullanıcının klasörüne değil bu klasöre yazılır (kaldir.bat bu klasörü siler).
    $env:LOCALAPPDATA = Join-Path $Root ".cache\kurulum_denemesi"
    try { & $PyExe @PyArgs -m vela.web.masaustu --test } finally { $env:LOCALAPPDATA = $eskiYer }
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Kurulum denemesi başarısız." -ForegroundColor Red
        Read-Host "Kapatmak için Enter"
        exit 1
    }
    Write-Host "Paketler kuruldu, uygulama denendi."
    exit 0
}

# 5. Arayüz: pencere arka planda, sunucu bu pencerede
Write-Host ""
Write-Host "Adiutorius açılıyor: $Url" -ForegroundColor Green
Write-Host "Kapatmak için bu pencereyi kapatın."
$pencere = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$PSCommandPath`"", "-SadecePencere")
Start-Process powershell -WindowStyle Hidden -ArgumentList $pencere
& $PyExe @PyArgs -m vela.web --tarayici-acma
