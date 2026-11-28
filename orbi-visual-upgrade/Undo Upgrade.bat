@echo off
cd /d "%~dp0"
echo ===================================================
echo   Orbi Desktop Upgrade - Instant Rollback
echo ===================================================
echo.
python apply_upgrade.py --undo
echo.
pause
