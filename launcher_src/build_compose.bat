@echo off
setlocal
cd /d "%~dp0.."

if exist "C:\Program Files\Android\Android Studio\jbr" (
    set "JAVA_HOME=C:\Program Files\Android\Android Studio\jbr"
)

echo Building Orbi Compose Desktop UberJar...
call "%~dp0..\..\orbi-android\gradlew.bat" -p "%~dp0..\..\orbi-android" :desktop:packageUberJarForCurrentOS
if errorlevel 1 (
    echo Failed to package Orbi Compose UberJar.
    if /i "%1" neq "--nopause" pause
    exit /b 1
)

set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" set "CSC=%WINDIR%\Microsoft.NET\Framework\v4.0.30319\csc.exe"
if not exist "%CSC%" (
    echo Could not find .NET csc.exe on this PC.
    if /i "%1" neq "--nopause" pause
    exit /b 1
)

echo Building OrbiCompose.exe (windowless Win32 launcher with icon.ico)...
"%CSC%" /nologo /target:winexe /win32icon:icon.ico /out:OrbiCompose.exe /reference:System.Windows.Forms.dll launcher_src\compose_launcher.cs
if errorlevel 1 (
    echo Failed to build OrbiCompose.exe
    if /i "%1" neq "--nopause" pause
    exit /b 1
)

echo Done! Built OrbiCompose.exe (zero console windows).
if /i "%1" neq "--nopause" pause
