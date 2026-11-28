@echo off
rem Rebuilds Orbi.exe (the launcher) in the folder above this one.
cd /d "%~dp0.."
"%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /target:winexe /win32icon:icon.ico /out:Orbi.exe /reference:System.Windows.Forms.dll launcher_src\launcher.cs
