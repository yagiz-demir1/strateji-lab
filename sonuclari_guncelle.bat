@echo off
rem Karsilastirma sonuclarini gercek fiyatlarla yeniden hesaplar (bkz. araclar\baslat.ps1).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0araclar\baslat.ps1" -SonuclariGuncelle
