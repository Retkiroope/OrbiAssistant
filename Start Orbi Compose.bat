@echo off
setlocal
if exist "%~dp0OrbiCompose.exe" (
    start "" "%~dp0OrbiCompose.exe" %*
    exit /b 0
)
call "%~dp0launcher_src\build_compose.bat" --nopause
if exist "%~dp0OrbiCompose.exe" (
    start "" "%~dp0OrbiCompose.exe" %*
)
