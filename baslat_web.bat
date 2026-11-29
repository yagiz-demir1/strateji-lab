@echo off
rem Yeni web arayuzunu acar (G-075). Ayrintilar: araclar\baslat.ps1 -Web
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0araclar\baslat.ps1" -Web
