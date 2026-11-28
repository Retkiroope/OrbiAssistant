@echo off
rem Rebuilds Orbi.exe and OrbiWeb.exe (launchers with icon.ico) in the folder above this one.
cd /d "%~dp0.."
set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
if not exist "%CSC%" (
    echo Could not find .NET csc.exe on this PC.
    pause
    exit /b 1
)

echo Building Orbi.exe...
"%CSC%" /nologo /target:winexe /win32icon:icon.ico /out:Orbi.exe /reference:System.Windows.Forms.dll launcher_src\launcher.cs
if errorlevel 1 (
    echo Failed to build Orbi.exe
    pause
    exit /b 1
)

echo Building OrbiWeb.exe...
"%CSC%" /nologo /target:winexe /win32icon:icon.ico /out:OrbiWeb.exe /reference:System.Windows.Forms.dll launcher_src\launcher_web.cs
if errorlevel 1 (
    echo Failed to build OrbiWeb.exe
    pause
    exit /b 1
)

echo Done! Built Orbi.exe and OrbiWeb.exe with icon.ico.
if /i "%1" neq "--nopause" pause

