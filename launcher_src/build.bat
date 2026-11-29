@echo off
rem Rebuilds Orbi.exe (with icon.ico) in the folder above this one,
rem and removes legacy loose root files if engine\orbi_web.py is present.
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

if exist "OrbiWeb.exe" del /f /q "OrbiWeb.exe"
if exist "OrbiWeb.pyw" del /f /q "OrbiWeb.pyw"
if exist "OrbiWeb.lnk" del /f /q "OrbiWeb.lnk"

if exist "engine\orbi_web.py" (
    echo Cleaning up old loose root .py files now moved to engine\...
    for %%F in (
        agy_steps.py ai_errors.py ai_setup.py app.py apply_upgrade.py
        brain_antigravity.py brain_claude_pro.py brain_gemini.py brain_opencode.py brain_openrouter.py brain_smart.py
        chats.py core.py edition.py fast_commands.py file_tools.py fix_utf8_mojibake.py folder_access.py
        gui_control.py home_fast.py keystore.py lang.py locks.py mac_keys.py
        orbi_combos.py orbi_engine.py orbi_log.py orbi_mcp.py orbi_motion.py orbi_shell.py orbi_web.py
        pause_key.py project_rules.py recorder.py remote_server.py remote_server_sse.py
        skills.py startup.py steps.py theme.py theme_modern_patch.py thinking.py tool_table.py tradfri_lights.py
        ui_chat_upgrade.py ui_chats.py ui_dialogs.py ui_home.py ui_orb.py ui_popup.py ui_popup_upgrade.py
        ui_quick_bar.py ui_settings.py ui_settings_tabs.py ui_settings_upgrade.py ui_side_panel.py
        ui_steps_upgrade.py ui_usage.py ui_usage_upgrade.py ui_widgets.py
        uia_control.py usage.py voice.py wake_word.py watch.py win_menus.py win_models.py win_talk.py words.py
        README_UPGRADE.md
    ) do (
        if exist "%%F" del /f /q "%%F"
    )
    if exist "orbi-visual-upgrade" rmdir /s /q "orbi-visual-upgrade"
)

echo Done! Built Orbi.exe with icon.ico (OrbiWeb is now Orbi.exe).
if /i "%1" neq "--nopause" pause
