@echo off
rem Strateji Laboratuvarini kurar (bir kez): paketleri kurar, uygulamayi dener ve masaustune tek kisayol ekler.
rem Ayrintilar: araclar\kur.ps1. Kaldirmak icin: kaldir.bat
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0araclar\kur.ps1"
set "KOD=%ERRORLEVEL%"
if not defined CI pause
exit /b %KOD%
