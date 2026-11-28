# Orbi Desktop Visual & Motion Upgrade Bundle

## 2-Step Install (Windows) — 100% Undoable

1. Close Orbi completely (including any system tray icon).
2. Extract this zip into your Orbi folder (either right next to `Orbi.exe` / `app.py`, or inside a subfolder like `orbi-visual-upgrade\`).
3. **Double-click `Apply Upgrade.bat`** (or run `python apply_upgrade.py`).
   - It automatically backs up every original file into `.orbi_backup/<timestamp>/`.
   - It wires the upgraded spring Orb (`ui_orb.py`), Quick Commands & Timers bar (`ui_quick_bar.py`), flicker-free `OutExpo` SidePanel (`ui_side_panel.py`), smooth scroll, UTF-8 mojibake fixes, and your `IDEAS.md` learned voice profile toggle straight into `app.py`, `theme.py`, `ui_widgets.py`, `ui_settings.py`, and `wake_word.py`.
4. Launch **`Orbi.exe`** — no rebuild of `Orbi.exe` is needed!

## Instant 1-Click Rollback
If anything breaks or you want to go back to your exact original code:
- **Double-click `Undo Upgrade.bat`** (or run `python apply_upgrade.py --undo`).
- Every backed-up file is restored and all newly added modules are cleanly removed.

## Tuned Motion Profile Included in This Export
- Orb Spin Inertia: 0.14s
- Spring Stiffness: 240
- Press Scale: 0.93x
- Glow Intensity: 1.00x
- Drawer Slide Duration: 240ms (OutExpo)
- Smooth Scroll Duration: 200ms
- Learned "Hey Orbi" Voice Profile Default: True
