@echo off
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Obsidia.ps1" -Action Diagnostiquer
pause
