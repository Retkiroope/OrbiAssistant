@echo off
rem Orbi - double-click this file to remove Orbi from this computer.
rem Tuplaklikkaa tätä tiedostoa poistaaksesi Orbin tältä koneelta.
chcp 65001 >nul
title Orbi - poisto / uninstall
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0files\installer\uninstall.ps1" %*
if errorlevel 1 pause
