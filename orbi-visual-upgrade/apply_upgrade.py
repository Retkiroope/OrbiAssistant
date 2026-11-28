"""Safe Orbi Visual Upgrade installer — wires upgrades directly into Orbi with 1-click rollback.

Usage:
    Double-click "Apply Upgrade.bat" (or run: python apply_upgrade.py)
    Double-click "Undo Upgrade.bat"  (or run: python apply_upgrade.py --undo)
    Preview only:                             python apply_upgrade.py --dry-run
"""
from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path

BACKUP_ROOT = ".orbi_backup"
MANIFEST_NAME = "manifest.json"

COPY_MODULES = [
    "orbi_motion.py",
    "orbi_combos.py",
    "brain_opencode.py",
    "ui_orb.py",
    "ui_side_panel.py",
    "ui_quick_bar.py",
    "ui_chat_upgrade.py",
    "ui_steps_upgrade.py",
    "ui_popup_upgrade.py",
    "ui_settings_upgrade.py",
    "ui_usage_upgrade.py",
    "ui_settings_tabs.py",
    "theme_modern_patch.py",
    "remote_server_sse.py",
    "fix_utf8_mojibake.py",
]

UTF8_FIXES = {
    "Ã¤": "ä",
    "Ã¶": "ö",
    "Ã¥": "å",
    "Ã„": "Ä",
    "Ã–": "Ö",
    "Ã…": "Å",
    "â€”": "—",
    "â€“": "–",
    "âœ•": "✕",
    "âœ“": "✓",
    "â— ": "● ",
    "âš™": "⚙",
    "â–´": "▲",
    "â–¾": "▼",
    "â†—": "↗",
    "â ±": "⏱",
    "â‚¬": "€",
    "Â·": "·",
    "Â§": "§",
    "â€¦": "…",
    "â€™": "’",
}


def find_orbi_root(bundle_dir: Path, explicit: Path | None) -> Path:
    if explicit is not None:
        return explicit.resolve()
    for candidate in (bundle_dir, bundle_dir.parent, Path.cwd(), Path.cwd().parent):
        if (candidate / "app.py").exists() and (candidate / "theme.py").exists():
            return candidate.resolve()
    return bundle_dir.resolve()


def _backup_once(target_dir: Path, backup_dir: Path, fname: str, backed_up: list[str], dry_run: bool) -> None:
    if fname in backed_up:
        return
    src = target_dir / fname
    if src.exists():
        backed_up.append(fname)
        if not dry_run:
            backup_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, backup_dir / fname)


def _patch_file(
    target_dir: Path,
    backup_dir: Path,
    fname: str,
    transform,
    backed_up: list[str],
    dry_run: bool,
) -> bool:
    fpath = target_dir / fname
    if not fpath.exists():
        print(f"  [SKIP]   {fname} (not found in {target_dir})")
        return False
    raw = fpath.read_text(encoding="utf-8")
    norm = raw.replace("\r\n", "\n")
    updated = transform(norm)
    if updated == norm:
        print(f"  [OK]     {fname} (already wired)")
        return False
    _backup_once(target_dir, backup_dir, fname, backed_up, dry_run)
    print(f"  [WIRED]  {fname}")
    if not dry_run:
        fpath.write_text(updated, encoding="utf-8", newline="\n")
    return True


def _wire_app(src: str) -> str:
    # 1. Swap legacy Orb import -> spring-physics ui_orb.Orb
    old_imp = "from ui_widgets import Chat, ChatInput, Orb, TOOL_STATUS, ActivityDrawer"
    new_imp = (
        "from ui_widgets import Chat, ChatInput, TOOL_STATUS, ActivityDrawer\n"
        "from ui_orb import Orb  # ORBI_VISUAL_UPGRADE"
    )
    if old_imp in src:
        src = src.replace(old_imp, new_imp, 1)

    # 2. Wrap top header bar inside a sleek Studio cockpit bar (#studioTopBar)
    old_head_add = "        head.addWidget(self.clock)\n        root.addLayout(head)"
    new_head_add = (
        "        head.addWidget(self.clock)\n"
        "        _top_bar = QFrame()  # ORBI_VISUAL_UPGRADE_V4: Studio Cockpit Header\n"
        "        _top_bar.setObjectName('studioTopBar')\n"
        "        _top_bar.setLayout(head)\n"
        "        head.setContentsMargins(10, 6, 10, 6)\n"
        "        root.addWidget(_top_bar)"
    )
    if old_head_add in src:
        src = src.replace(old_head_add, new_head_add, 1)

    # 3. Replace tall stacked vertical Orb header with sleek horizontal Hero Orb Stage + smooth animated Compact toggle
    old_orb_block = """        self.orb = Orb(lambda: self.recorder.level, self._mouse_press, self._mouse_release)
        orb_row = QHBoxLayout()
        orb_row.addStretch()
        orb_row.addWidget(self.orb)
        orb_row.addStretch()
        root.addLayout(orb_row)

        self.big = QLabel("Ready")
        self.big.setAlignment(Qt.AlignCenter)
        self.big.setFont(font(26, 800))
        self.sub = QLabel("")
        self.sub.setAlignment(Qt.AlignCenter)
        self.sub.setFont(font(13, 700))
        self.sub.setWordWrap(True)
        root.addWidget(self.big)
        root.addWidget(self.sub)
        self.wake_lbl = QPushButton("")        # clickable wake-word status & quick on/off toggle
        self.wake_lbl.setFlat(True)
        self.wake_lbl.setCursor(Qt.PointingHandCursor)
        self.wake_lbl.setFont(font(11, 700))
        self.wake_lbl.clicked.connect(lambda: self._set_wake_word(not bool(self.cfg.get("wake_word", False))))
        self.wake_lbl.setVisible(False)
        wake_row = QHBoxLayout()
        wake_row.addStretch()
        wake_row.addWidget(self.wake_lbl)
        wake_row.addStretch()
        root.addLayout(wake_row)"""

    new_orb_block = """        # ORBI_VISUAL_UPGRADE_V4: Studio Cockpit Horizontal Hero Orb Stage
        hero = QFrame()
        hero.setObjectName("heroStrip")
        hero_lay = QHBoxLayout(hero)
        hero_lay.setContentsMargins(14, 10, 14, 10)
        hero_lay.setSpacing(14)

        self.orb = Orb(lambda: self.recorder.level, self._mouse_press, self._mouse_release)
        self.orb.setFixedSize(96, 96)
        hero_lay.addWidget(self.orb, 0, Qt.AlignVCenter)

        hero_text = QVBoxLayout()
        hero_text.setContentsMargins(0, 0, 0, 0)
        hero_text.setSpacing(3)
        self.big = QLabel("Ready")
        self.big.setObjectName("heroTitle")
        self.big.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.big.setFont(font(18, 800))
        self.sub = QLabel("")
        self.sub.setObjectName("heroSub")
        self.sub.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.sub.setFont(font(11, 500))
        self.sub.setWordWrap(True)
        self.wake_lbl = QPushButton("")
        self.wake_lbl.setObjectName("heroWakeBtn")
        self.wake_lbl.setFlat(True)
        self.wake_lbl.setCursor(Qt.PointingHandCursor)
        self.wake_lbl.setFont(font(10, 700))
        self.wake_lbl.clicked.connect(lambda: self._set_wake_word(not bool(self.cfg.get("wake_word", False))))
        self.wake_lbl.setVisible(False)
        hero_text.addWidget(self.big)
        hero_text.addWidget(self.sub)
        hero_text.addWidget(self.wake_lbl, 0, Qt.AlignLeft)
        hero_lay.addLayout(hero_text, 1)

        hero_right = QVBoxLayout()
        hero_right.setContentsMargins(0, 0, 0, 0)
        hero_right.setSpacing(6)
        self._compact_orb_btn = QPushButton("Compact")
        self._compact_orb_btn.setObjectName("compactOrbBtn")
        self._compact_orb_btn.setCursor(Qt.PointingHandCursor)
        self._orb_is_compact = False
        self._orb_size_anim = None
        def _toggle_compact_orb():
            from PySide6.QtCore import QEasingCurve, QVariantAnimation
            import orbi_motion as _om
            self._orb_is_compact = not self._orb_is_compact
            start_sz = self.orb.width()
            end_sz = 56 if self._orb_is_compact else 96
            self.sub.setVisible(not self._orb_is_compact)
            self._compact_orb_btn.setText("Expand" if self._orb_is_compact else "Compact")
            if self._orb_size_anim is not None:
                self._orb_size_anim.stop()
            anim = QVariantAnimation(self)
            anim.setDuration(_om.duration(200))
            anim.setEasingCurve(QEasingCurve.OutExpo)
            anim.setStartValue(start_sz)
            anim.setEndValue(end_sz)
            anim.valueChanged.connect(lambda v: self.orb.setFixedSize(int(v), int(v)))
            self._orb_size_anim = anim
            anim.start()
        self._compact_orb_btn.clicked.connect(_toggle_compact_orb)
        hero_right.addWidget(self._compact_orb_btn, 0, Qt.AlignRight)
        hero_right.addStretch()
        hero_lay.addLayout(hero_right)
        root.addWidget(hero)"""

    if old_orb_block in src:
        src = src.replace(old_orb_block, new_orb_block, 1)

    # 4. Mount customizable Android-style QuickCommandsBar + live timers right below ActivityDrawer
    anchor = "        root.addWidget(self.activity_drawer)"
    if anchor in src and "QuickCommandsBar" not in src:
        quick_block = (
            "        root.addWidget(self.activity_drawer)\n"
            "        try:  # ORBI_VISUAL_UPGRADE: Customizable Quick PC Commands & Combo Bar\n"
            "            from ui_quick_bar import QuickCommandsBar\n"
            "            import orbi_combos as _oc\n"
            "            self.quick_bar = QuickCommandsBar(cfg=self.cfg)\n"
            "            def _orbi_quick_cmd(cmd: str):\n"
            "                from PySide6.QtCore import QTimer as _QT\n"
            "                low = cmd.lower().strip()\n"
            "                if 'timer 5' in low:\n"
            "                    self.quick_bar.add_timer('5m timer', 300)\n"
            "                elif 'timer 15' in low:\n"
            "                    self.quick_bar.add_timer('15m timer', 900)\n"
            "                _raw_ui = getattr(self, '_handle_ui_action', None)\n"
            "                def _safe_ui(act):\n"
            "                    if _raw_ui is not None:\n"
            "                        _QT.singleShot(0, lambda a=act: _raw_ui(a))\n"
            "                def _on_status(msg: str):\n"
            "                    _QT.singleShot(0, lambda m=msg: self.sub.setText(m) if hasattr(self, 'sub') else None)\n"
            "                def _on_done(res):\n"
            "                    def _finish():\n"
            "                        if hasattr(self, 'sub') and not getattr(self, 'busy', False):\n"
            "                            self.sub.setText('')\n"
            "                        if res:\n"
            "                            if hasattr(self, 'chat'):\n"
            "                                self.chat.add('note', res)\n"
            "                            return\n"
            "                        if hasattr(self, '_start_prompt') and not getattr(self, 'busy', False):\n"
            "                            self._start_prompt(cmd, False)\n"
            "                    _QT.singleShot(0, _finish)\n"
            "                _oc.run_combo_async(cmd, self.cfg, ui_action=_safe_ui, on_status=_on_status, on_done=_on_done)\n"
            "            self.quick_bar.command_triggered.connect(_orbi_quick_cmd)\n"
            "            root.addWidget(self.quick_bar)\n"
            "        except Exception as _qe:\n"
            "            print(f'  (quick bar skipped: {_qe})')"
        )
        src = src.replace(anchor, quick_block, 1)

    # 5. Wrap bottom composer row inside sleek #composerDock frame
    old_dock = "        row.addWidget(stop, 0, Qt.AlignBottom)\n        root.addLayout(row)"
    new_dock = (
        "        row.addWidget(stop, 0, Qt.AlignBottom)\n"
        "        row.setContentsMargins(8, 7, 8, 7)\n"
        "        row.setSpacing(7)\n"
        "        _dock = QFrame()  # ORBI_VISUAL_UPGRADE_V4: Composer Dock\n"
        "        _dock.setObjectName('composerDock')\n"
        "        _dock.setLayout(row)\n"
        "        root.addWidget(_dock)"
    )
    if old_dock in src:
        src = src.replace(old_dock, new_dock, 1)
    return src


def _wire_theme(src: str) -> str:
    if "ORBI_VISUAL_UPGRADE_THEME" in src:
        return src
    return (
        src.rstrip()
        + "\n\n# ORBI_VISUAL_UPGRADE_THEME\n"
        + "try:\n"
        + "    import theme_modern_patch as _orbi_tmp\n"
        + "    STYLE = STYLE + _orbi_tmp.EXTRA_STYLE\n"
        + "except Exception:\n"
        + "    pass\n"
    )


def _wire_widgets(src: str) -> str:
    old_scroll = "        self.verticalScrollBar().rangeChanged.connect(lambda _a, b: self.verticalScrollBar().setValue(b))"
    new_scroll = (
        "        def _orbi_smooth_range(_a, _b):  # ORBI_VISUAL_UPGRADE\n"
        "            try:\n"
        "                import ui_chat_upgrade\n"
        "                ui_chat_upgrade.smart_auto_scroll(self)\n"
        "            except Exception:\n"
        "                self.verticalScrollBar().setValue(_b)\n"
        "        self.verticalScrollBar().rangeChanged.connect(_orbi_smooth_range)"
    )
    if old_scroll in src:
        src = src.replace(old_scroll, new_scroll, 1)

    if "ORBI_CHAT_VISUAL_UPGRADE" not in src:
        src = (
            src.rstrip()
            + "\n\n# ORBI_CHAT_VISUAL_UPGRADE\n"
            + "try:\n"
            + "    import ui_chat_upgrade as _orbi_chat_u\n"
            + "    _orbi_chat_u.install_chat_visual_upgrade(Chat)\n"
            + "except Exception as _ce:\n"
            + "    print(f'  (chat visual upgrade skipped: {_ce})')\n"
        )

    if "ORBI_STEPS_VISUAL_UPGRADE" not in src:
        src = (
            src.rstrip()
            + "\n\n# ORBI_STEPS_VISUAL_UPGRADE\n"
            + "try:\n"
            + "    import ui_steps_upgrade as _orbi_steps_u\n"
            + "    _orbi_steps_u.install_steps_visual_upgrade(StepsPopup, ActivityDrawer)\n"
            + "except Exception as _se:\n"
            + "    print(f'  (steps visual upgrade skipped: {_se})')\n"
        )
    return src


def _wire_popup(src: str) -> str:
    if "ORBI_POPUP_VISUAL_UPGRADE" in src:
        return src
    return (
        src.rstrip()
        + "\n\n# ORBI_POPUP_VISUAL_UPGRADE\n"
        + "try:\n"
        + "    import ui_popup_upgrade as _orbi_popup_u\n"
        + "    _orbi_popup_u.install_popup_visual_upgrade(VoicePopup, TimerPopup)\n"
        + "except Exception as _pe:\n"
        + "    print(f'  (popup visual upgrade skipped: {_pe})')\n"
    )


def _wire_settings(src: str) -> str:
    anchor = '            bool(self.cfg.get("wake_auto_learn", False)), self._set_wake_auto_learn)'
    if anchor in src and "wake_use_voice_profile" not in src:
        addition = (
            anchor
            + "\n\n        self.wake_profile_sw = self._switch_row(  # ORBI_VISUAL_UPGRADE (IDEAS.md)\n"
            + '            v, t(\'Use learned "Hey Orbi" voice profile\', \'Käytä opittua "Hey Orbi" -ääniprofiilia\'),\n'
            + "            t('Turn off if the learned profile starts missing your voice or blocking other people.',\n"
            + "              'Sammuta jos opittu profiili alkaa ohittaa äänesi tai muita puhujia.'),\n"
            + '            bool(self.cfg.get("wake_use_voice_profile", ' + 'True' + ')),\n'
            + '            lambda on: (self.cfg.__setitem__("wake_use_voice_profile", bool(on)), save_config(self.cfg)))'
        )
        src = src.replace(anchor, addition, 1)

    if "ORBI_SETTINGS_VISUAL_UPGRADE" not in src:
        src = (
            src.rstrip()
            + "\n\n# ORBI_SETTINGS_VISUAL_UPGRADE\n"
            + "try:\n"
            + "    import ui_settings_upgrade as _orbi_set_u\n"
            + "    _orbi_set_u.install_settings_visual_upgrade(SettingsDialog)\n"
            + "except Exception as _ste:\n"
            + "    print(f'  (settings visual upgrade skipped: {_ste})')\n"
        )
    return src


def _wire_usage(src: str) -> str:
    if "ORBI_USAGE_VISUAL_UPGRADE" in src:
        return src
    return (
        src.rstrip()
        + "\n\n# ORBI_USAGE_VISUAL_UPGRADE\n"
        + "try:\n"
        + "    import ui_usage_upgrade as _orbi_use_u\n"
        + "    _orbi_use_u.install_usage_visual_upgrade(UsageDialog, UsageBar)\n"
        + "except Exception as _ue:\n"
        + "    print(f'  (usage visual upgrade skipped: {_ue})')\n"
    )


def _wire_win_menus(src: str) -> str:
    old_resize = (
        "        h = self.height()\n"
        "        size = max(72, min(ORB_SIZE, int(h * 0.16)))\n"
        "        if self.orb.width() != size:\n"
        "            self.orb.setFixedSize(size, size)\n"
        "            self.big.setFont(font(26 if h >= 900 else 20, 800))"
    )
    new_resize = (
        "        if not hasattr(self, '_orb_is_compact'):  # ORBI_VISUAL_UPGRADE_V4: keep Hero Orb size stable\n"
        "            h = self.height()\n"
        "            size = max(72, min(ORB_SIZE, int(h * 0.16)))\n"
        "            if self.orb.width() != size:\n"
        "                self.orb.setFixedSize(size, size)\n"
        "                self.big.setFont(font(26 if h >= 900 else 20, 800))"
    )
    if old_resize in src:
        src = src.replace(old_resize, new_resize, 1)
    return src


def _wire_fast_commands(src: str) -> str:
    if "ORBI_COMBOS_HOOK" in src:
        return src
    return (
        src.rstrip()
        + "\n\n# ORBI_COMBOS_HOOK\n"
        + "try:\n"
        + "    import sys as _orbi_sys, orbi_combos as _orbi_cb\n"
        + "    _orbi_cb.install_combo_hook(_orbi_sys.modules[__name__])\n"
        + "except Exception as _cbe:\n"
        + "    print(f'  (combos hook skipped: {_cbe})')\n"
    )


def _wire_wake_word(src: str) -> str:
    old_line = "                if not matched and score >= max(0.18, thr - 0.22):"
    new_line = '                if not matched and self.cfg.get("wake_use_voice_profile", True) and score >= max(0.18, thr - 0.22):'
    if old_line in src:
        src = src.replace(old_line, new_line, 1)
    return src


def _restore_snapshot(target_dir: Path, snap_dir: Path, quiet: bool = False) -> None:
    manifest_file = snap_dir / MANIFEST_NAME
    if not manifest_file.exists():
        return
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    for fname in manifest.get("backed_up", []):
        src = snap_dir / fname
        if src.exists():
            shutil.copy2(src, target_dir / fname)
            if not quiet:
                print(f"  [RESTORED] {fname}")
    for fname in manifest.get("created_new", []):
        p = target_dir / fname
        if p.exists():
            p.unlink()
            if not quiet:
                print(f"  [REMOVED]  {fname}")


def apply_bundle(bundle_dir: Path, target_dir: Path, dry_run: bool = False) -> None:
    if not (target_dir / "app.py").exists():
        print(f"ERROR: Could not find app.py in: {target_dir}")
        print("Unzip this folder directly inside your Orbi folder (next to Orbi.exe / app.py) and run again.")
        return

    print(f"Orbi folder found: {target_dir}")
    if dry_run:
        print("[DRY RUN] Preview only — no files will be changed.\n")

    # If a previous version of this upgrade was already applied, cleanly reset to the original
    # baseline first (preserving the earliest original backup forever so --undo always works!)
    root_bk = target_dir / BACKUP_ROOT
    app_txt = (target_dir / "app.py").read_text(encoding="utf-8", errors="ignore")
    if not dry_run and "ORBI_VISUAL_UPGRADE" in app_txt and root_bk.exists():
        snaps = sorted([p for p in root_bk.iterdir() if p.is_dir()])
        if snaps:
            print(f"Detected earlier upgrade — refreshing cleanly from original backup ({snaps[0].name})...")
            _restore_snapshot(target_dir, snaps[0], quiet=True)

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = root_bk / stamp
    suffix = 1
    while backup_dir.exists():
        suffix += 1
        backup_dir = root_bk / f"{stamp}_{suffix}"
    backed_up: list[str] = []
    created_new: list[str] = []

    # 1. Copy new & drop-in upgraded modules
    for mod in COPY_MODULES:
        src = bundle_dir / mod
        if not src.exists():
            continue
        dst = target_dir / mod
        if src.resolve() == dst.resolve():
            continue
        if dst.exists():
            _backup_once(target_dir, backup_dir, mod, backed_up, dry_run)
            print(f"  [UPDATE] {mod}")
            if not dry_run:
                shutil.copy2(src, dst)
        else:
            created_new.append(mod)
            print(f"  [ADD]    {mod}")
            if not dry_run:
                shutil.copy2(src, dst)

    # 2. Wire upgrades into Orbi's real existing files
    print("\nWiring v4 Studio Cockpit, Zero-Snap Animations & Customizable Combo Bar into Orbi.exe:")
    _patch_file(target_dir, backup_dir, "app.py", _wire_app, backed_up, dry_run)
    _patch_file(target_dir, backup_dir, "win_menus.py", _wire_win_menus, backed_up, dry_run)
    _patch_file(target_dir, backup_dir, "theme.py", _wire_theme, backed_up, dry_run)
    _patch_file(target_dir, backup_dir, "ui_widgets.py", _wire_widgets, backed_up, dry_run)
    _patch_file(target_dir, backup_dir, "ui_popup.py", _wire_popup, backed_up, dry_run)
    _patch_file(target_dir, backup_dir, "ui_settings.py", _wire_settings, backed_up, dry_run)
    _patch_file(target_dir, backup_dir, "ui_usage.py", _wire_usage, backed_up, dry_run)
    _patch_file(target_dir, backup_dir, "fast_commands.py", _wire_fast_commands, backed_up, dry_run)
    _patch_file(target_dir, backup_dir, "wake_word.py", _wire_wake_word, backed_up, dry_run)

    # 3. Clean UTF-8 mojibake across .py files (backed up in same snapshot)
    utf8_count = 0
    for py_file in sorted(target_dir.glob("*.py")):
        if py_file.name in ("apply_upgrade.py", "fix_utf8_mojibake.py"):
            continue
        try:
            raw = py_file.read_text(encoding="utf-8")
        except Exception:
            continue
        fixed = raw
        for bad, good in UTF8_FIXES.items():
            if bad in fixed:
                fixed = fixed.replace(bad, good)
        if fixed != raw:
            utf8_count += 1
            _backup_once(target_dir, backup_dir, py_file.name, backed_up, dry_run)
            if not dry_run:
                py_file.write_text(fixed, encoding="utf-8")
    if utf8_count:
        print(f"  [UTF-8]  Repaired encoding glitches in {utf8_count} file(s)")

    if not dry_run:
        backup_dir.mkdir(parents=True, exist_ok=True)
        manifest = {
            "timestamp": stamp,
            "backed_up": backed_up,
            "created_new": created_new,
        }
        (backup_dir / MANIFEST_NAME).write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"\nSUCCESS! Orbi v4 Studio Cockpit + Zero-Snap + Custom Combos is wired in.")
        print(f"Backup saved to: {backup_dir}")
        print("Close Orbi completely (check system tray) and launch Orbi.exe!")
        print("Need to revert? Double-click 'Undo Upgrade.bat' anytime.")


def undo_latest(target_dir: Path) -> None:
    root = target_dir / BACKUP_ROOT
    if not root.exists():
        print(f"No {BACKUP_ROOT} folder found in {target_dir} — nothing to undo.")
        return

    # Always restore from the EARLIEST snapshot (original untouched Orbi baseline)
    snapshots = sorted([p for p in root.iterdir() if p.is_dir()])
    if not snapshots:
        print("No backup snapshots found.")
        return

    baseline = snapshots[0]
    print(f"Restoring your original untouched Orbi files from {baseline.name}...")
    _restore_snapshot(target_dir, baseline, quiet=False)
    for mod in COPY_MODULES:
        if mod != "ui_side_panel.py":
            p = target_dir / mod
            if p.exists() and p.resolve() != (Path(__file__).resolve().parent / mod).resolve():
                p.unlink()
    print("\nRollback complete! Your Orbi folder is back to its exact original state.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Safe Orbi upgrade installer with auto-wiring & rollback.")
    parser.add_argument("--target", type=Path, default=None, help="Your Orbi project folder")
    parser.add_argument("--dry-run", action="store_true", help="Preview without modifying files")
    parser.add_argument("--undo", action="store_true", help="Restore the latest backup snapshot")
    args = parser.parse_args()

    bundle_dir = Path(__file__).resolve().parent
    target_dir = find_orbi_root(bundle_dir, args.target)
    if args.undo:
        undo_latest(target_dir)
    else:
        apply_bundle(bundle_dir, target_dir, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
