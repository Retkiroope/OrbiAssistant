@echo off
cd /d "%~dp0"
echo ===================================================
echo   Orbi Desktop Visual & Motion Upgrade Installer
echo ===================================================
echo.
python apply_upgrade.py
echo.
echo Restart Orbi.exe now to see the upgrades!
echo (To undo anytime, double-click "Undo Upgrade.bat")
echo.
pause
