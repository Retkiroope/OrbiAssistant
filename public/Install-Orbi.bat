@echo off
rem Orbi - double-click this file to install Orbi.
rem Tuplaklikkaa tätä tiedostoa asentaaksesi Orbin.
chcp 65001 >nul
title Orbi - asennus / install
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0files\installer\install.ps1" %*
if errorlevel 1 pause
