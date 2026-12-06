#!/usr/bin/env bash
# Ortamı kurar: Python paketlerini yükler.
# Sadece geliştirme ortamı (Mac/Linux, GitHub ve ajan); Windows kurulumu kur.bat.
# Kullanım (depo kökünden): bash araclar/gelistirme_kurulum.sh
set -euo pipefail

python -m pip install --upgrade pip --disable-pip-version-check -q
# Tek pip çağrısı (paketler bir kez çözülür): uygulama paketleri, test araçları (tarayıcı testleri, G-079;
# Windows başlatıcısı bunları kurmaz) ve projenin kendisi (src/stratlab) düzenlenebilir modda; böylece
# 'python -m stratlab.run' ve 'python -m stratlab.web' her klasörden çalışır.
python -m pip install --disable-pip-version-check -r requirements.txt -r requirements-test.txt -e .

echo "Kurulum tamam. Testler için: python -m pytest"
