@echo off
rem Strateji Laboratuvarini bilgisayardan kaldirir: kisayollar, paket kaydi ve bu klasorun tamami (bkz. araclar\kaldir.py).
rem Silinmeden once liste gosterilir ve "SIL" yazmaniz istenir.
rem Klasor silinebilsin diye once baska bir klasore gecilir; her komut tek satirda, cunku bu dosya da silinecek.
set "KALDIR=%~dp0araclar\kaldir.py"
cd /d "%TEMP%"
for %%V in (3.12 3.13 3.11) do py -%%V -c "import sys" >/dev/null 2>&1 && (py -%%V "%KALDIR%" & exit /b)
python -c "import sys" >/dev/null 2>&1 && (python "%KALDIR%" & exit /b)
py -c "import sys" >/dev/null 2>&1 && (py "%KALDIR%" & exit /b)
echo Python bulunamadi. Masaustu kisayollarini ve bu klasoru elle silebilirsiniz.
pause
