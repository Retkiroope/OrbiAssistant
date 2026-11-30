@echo off
setlocal
cd /d "%~dp0"

if exist "C:\Program Files\Android\Android Studio\jbr" (
    set "JAVA_HOME=C:\Program Files\Android\Android Studio\jbr"
    set "PATH=%JAVA_HOME%\bin;%PATH%"
)

for %%D in ("%~dp0.") do set "ORBI_DIR=%%~fD"
for %%I in ("%~dp0..\orbi-android") do set "ORBI_ANDROID_DIR=%%~fI"

if not exist "%ORBI_ANDROID_DIR%\gradlew.bat" (
    echo Error: Could not find "%ORBI_ANDROID_DIR%\gradlew.bat"
    exit /b 1
)

if "%~1"=="" goto :run_no_args

set "ORBI_ARGS=%*"
set "ORBI_SAFE_ARGS=%ORBI_ARGS:"='%"
call "%ORBI_ANDROID_DIR%\gradlew.bat" -p "%ORBI_ANDROID_DIR%" :desktop:run "--args=%ORBI_SAFE_ARGS%"
exit /b %ERRORLEVEL%

:run_no_args
call "%ORBI_ANDROID_DIR%\gradlew.bat" -p "%ORBI_ANDROID_DIR%" :desktop:run
exit /b %ERRORLEVEL%
