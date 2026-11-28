"""theme_modern_patch.py — Extra QSS rules for upgraded Orbi widgets (Windows + macOS).
Import and append EXTRA_STYLE to theme.STYLE in theme.py.
"""
import sys

UI_FONT = "'SF Pro Text', 'Helvetica Neue'" if sys.platform == "darwin" else "'Segoe UI Variable Text', 'Segoe UI'"
MONO_FONT = "'SF Mono', 'JetBrains Mono', 'Cascadia Code', Consolas"

EXTRA_STYLE = f"""
/* Orbi v4.1 Studio Dark Cockpit — Native PySide6 Polish */
QWidget {{ font-family: {UI_FONT}; color: #F1F3F5; }}
QWidget#mainWindow, QDialog {{ background: #0F1115; }}
QLabel {{ background: transparent; }}

/* Sleek 6px Translucent Scrollbars Everywhere */
QScrollBar:vertical {{
    background: transparent;
    width: 6px;
    margin: 4px 1px 4px 1px;
}}
QScrollBar::handle:vertical {{
    background: #282E3B;
    border-radius: 3px;
    min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{
    background: #3B4457;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
    height: 0px;
}}

/* Unified Crisp Buttons & Primary Acid-Lime CTA */
QPushButton {{
    background: #181C25;
    border: 1px solid #262C3A;
    border-radius: 9px;
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 600;
    color: #E2E7EF;
}}
QPushButton:hover {{
    background: #1F2532;
    border-color: #364054;
    color: #FFFFFF;
}}
QPushButton:pressed {{
    background: #141820;
}}
QPushButton:disabled {{
    background: #13161D;
    border-color: #1E232E;
    color: #555D6E;
}}
QPushButton#primary {{
    background: #A3E635;
    color: #0B0D10;
    border: 1px solid #A3E635;
    border-radius: 10px;
    padding: 7px 16px;
    font-size: 12px;
    font-weight: 800;
}}
QPushButton#primary:hover {{
    background: #B8F255;
    border-color: #B8F255;
    color: #0B0D10;
}}
QPushButton#primary:pressed {{
    background: #8FD124;
    border-color: #8FD124;
}}
QPushButton#danger {{
    background: #2A1418;
    color: #FCA5A5;
    border: 1px solid rgba(239, 68, 68, 0.55);
    border-radius: 9px;
    padding: 6px 14px;
    font-weight: 700;
}}
QPushButton#danger:hover {{
    background: #3B1A20;
    border-color: #EF4444;
    color: #FFFFFF;
}}
QPushButton#delete {{
    background: #181C25;
    border: 1px solid #262C3A;
    border-radius: 8px;
    color: #8B919D;
    padding: 4px 8px;
}}
QPushButton#delete:hover {{
    background: #2A1418;
    border-color: rgba(239, 68, 68, 0.55);
    color: #FCA5A5;
}}
QMenu {{
    background: #141821;
    border: 1px solid #2A3140;
    border-radius: 11px;
    padding: 5px;
    color: #F1F3F5;
}}
QMenu::item {{
    padding: 7px 20px 7px 22px;
    border-radius: 7px;
    font-size: 12px;
}}
QMenu::item:selected {{
    background: #1D2617;
    color: #A3E635;
}}
QMenu::separator {{
    height: 1px;
    background: #222734;
    margin: 4px 8px;
}}
QToolTip {{
    background: #161A22;
    color: #E2E7EF;
    border: 1px solid #2C3342;
    border-radius: 8px;
    padding: 5px 9px;
    font-size: 11px;
}}

/* Custom Acid-Lime Sliders (replaces default Windows blue slider!) */
QSlider::groove:horizontal {{
    height: 6px;
    background: #202530;
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{
    background: #A3E635;
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: #F1F3F5;
    border: 2px solid #A3E635;
    width: 14px;
    height: 14px;
    margin: -5px 0;
    border-radius: 8px;
}}
QSlider::handle:horizontal:hover {{
    background: #A3E635;
}}

/* Crisp Dark ComboBoxes & Inputs */
QComboBox, QLineEdit {{
    background: #161A22;
    border: 1px solid #262C38;
    border-radius: 9px;
    padding: 6px 10px;
    color: #F1F3F5;
    font-size: 12px;
}}
QComboBox:hover, QLineEdit:focus {{
    border-color: rgba(163, 230, 53, 0.6);
}}
QComboBox::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox QAbstractItemView {{
    background: #161A22;
    border: 1px solid #2C3342;
    selection-background-color: #1D2617;
    selection-color: #A3E635;
    color: #F1F3F5;
    outline: 0;
}}

/* Studio Top Header Bar */
QFrame#studioTopBar {{
    background: #12151C;
    border: 1px solid #222734;
    border-radius: 13px;
}}
QFrame#studioTopBar QLabel, QFrame#studioTopBar QLabel#title {{
    background: transparent;
    border: none;
    color: #E2E7EF;
    font-weight: 800;
    letter-spacing: 1.5px;
    padding: 0 3px;
}}
QLabel#clockLabel {{
    background: transparent;
    border: none;
    color: #959BA6;
    font-family: {MONO_FONT};
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.4px;
    padding: 0 2px;
}}

/* Sleek Horizontal Hero Orb Stage */
QFrame#heroStrip {{
    background: #13161E;
    border: 1px solid #222734;
    border-radius: 14px;
}}
QLabel#heroTitle {{
    color: #FFFFFF;
    background: transparent;
}}
QLabel#heroSub {{
    color: #959BA6;
    background: transparent;
}}
QPushButton#heroWakeBtn {{
    color: #A3E635;
    background: rgba(163, 230, 53, 0.08);
    border: 1px solid rgba(163, 230, 53, 0.28);
    border-radius: 7px;
    padding: 2px 9px;
    margin-top: 2px;
}}
QPushButton#heroWakeBtn:hover {{
    background: rgba(163, 230, 53, 0.16);
    border-color: rgba(163, 230, 53, 0.55);
}}
QPushButton#compactOrbBtn {{
    background: #181C25;
    border: 1px solid #262C38;
    border-radius: 8px;
    padding: 4px 10px;
    font-size: 11px;
    font-weight: 600;
    color: #959BA6;
}}
QPushButton#compactOrbBtn:hover {{
    color: #F1F3F5;
    border-color: #3A4254;
    background: #1F2532;
}}

/* Refined Top Header Controls */
QPushButton#modelBtn {{
    background: #161A22;
    border: 1px solid #262C38;
    border-radius: 9px;
    padding: 0 11px;
    min-height: 27px;
    max-height: 27px;
    font-size: 12px;
    font-weight: 700;
}}
QPushButton#modelBtn:hover {{
    background: #1C212C;
    border-color: rgba(163, 230, 53, 0.5);
}}
QPushButton#costChip {{
    background: #161A22;
    border: 1px solid #242936;
    border-radius: 9px;
    padding: 0 10px;
    min-height: 27px;
    max-height: 27px;
    font-family: {MONO_FONT};
    font-size: 11px;
    font-weight: 600;
    color: #959BA6;
}}
QPushButton#costChip:hover {{
    background: #1C212C;
    border-color: #364054;
    color: #F1F3F5;
}}
QFrame#topBarGroup {{
    background: #161A22;
    border: 1px solid #242936;
    border-radius: 9px;
}}
QFrame#topBarGroup QPushButton {{
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 0 7px;
    min-height: 23px;
    max-height: 23px;
    font-size: 11px;
    font-weight: 600;
    color: #959BA6;
}}
QFrame#topBarGroup QPushButton:hover {{
    background: #202634;
    color: #F1F3F5;
}}
QFrame#topBarGroup QPushButton#talkKey {{
    background: #1D222E;
    border: 1px solid #2E3545;
    border-radius: 6px;
    padding: 0 8px;
    font-family: {MONO_FONT};
    font-size: 10px;
    font-weight: 700;
    color: #E2E7EF;
}}
QFrame#topBarGroup QPushButton#talkKey:hover {{
    border-color: rgba(163, 230, 53, 0.55);
    color: #A3E635;
}}

/* Side Panel Studio Segmented Tabs + Settings Segmented Tabs */
QFrame#sidePanel {{
    background: #12151C;
    border: 1px solid #242936;
    border-radius: 14px;
}}
QFrame#panelHead {{
    background: #12151C;
    border-bottom: 1px solid #222734;
    border-top-left-radius: 14px;
    border-top-right-radius: 14px;
}}
QPushButton#panelTabBtn {{
    background: transparent;
    border: none;
    border-radius: 7px;
    padding: 5px 10px;
    font-size: 11px;
    font-weight: 600;
    color: #8b919d;
}}
QPushButton#panelTabBtn:hover {{
    background: #1a1e28;
    color: #f1f3f5;
}}
QPushButton#panelTabBtn[active="true"] {{
    background: #1A2215;
    border: 1px solid rgba(163, 230, 53, 0.45);
    color: #A3E635;
}}
QFrame#settingsSegBar {{
    background: #141821;
    border: 1px solid #262C3A;
    border-radius: 10px;
}}
QPushButton#settingsSegBtn {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 6px 8px;
    font-size: 11px;
    font-weight: 600;
    color: #8b919d;
}}
QPushButton#settingsSegBtn:hover {{
    background: #1C212D;
    color: #f1f3f5;
}}
QPushButton#settingsSegBtn[active="true"] {{
    background: #1A2215;
    border: 1px solid rgba(163, 230, 53, 0.5);
    color: #A3E635;
}}

/* Studio-Styled Customizable Quick Commands Container & Chips */
QFrame#quickBarContainer {{
    background: #12151C;
    border: 1px solid #232936;
    border-radius: 13px;
}}
QPushButton#quickCmdBtn {{
    background: #181C25;
    border: 1px solid #282F3D;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 11px;
    font-weight: 600;
    color: #d6dbe3;
}}
QPushButton#quickCmdBtn:hover {{
    background: #1f2430;
    border-color: rgba(163, 230, 53, 0.5);
    color: #A3E635;
}}
QPushButton#quickCmdAmber {{
    background: #221C11;
    border: 1px solid rgba(245, 158, 11, 0.5);
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 11px;
    font-weight: 600;
    color: #FCD34D;
}}
QPushButton#quickCmdAmber:hover {{
    background: #2c2314;
    border-color: #F59E0B;
}}
QPushButton#quickCmdLime {{
    background: #172013;
    border: 1px solid rgba(163, 230, 53, 0.45);
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 11px;
    font-weight: 600;
    color: #A3E635;
}}
QPushButton#quickCmdLime:hover {{
    background: #1f2b19;
    border-color: #A3E635;
}}
QPushButton#quickCmdCyan {{
    background: #112026;
    border: 1px solid rgba(34, 175, 196, 0.45);
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 11px;
    font-weight: 600;
    color: #5EEAD4;
}}
QPushButton#quickCmdCyan:hover {{
    background: #162b33;
    border-color: #22AFC4;
}}
QPushButton#quickEditBtn {{
    background: transparent;
    border: 1px solid #262C38;
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 12px;
    color: #8b919d;
}}
QPushButton#quickEditBtn:hover {{
    border-color: #A3E635;
    color: #A3E635;
    background: #181D15;
}}
QPushButton#comboParamChip {{
    background: #122127;
    border: 1px solid rgba(34, 175, 196, 0.4);
    border-radius: 7px;
    padding: 4px 8px;
    font-size: 11px;
    font-weight: 600;
    color: #67E8F9;
}}
QPushButton#comboParamChip:hover {{
    background: #182d35;
    border-color: #22AFC4;
}}
QPushButton#comboInstantChip {{
    background: #181C25;
    border: 1px solid #272D3B;
    border-radius: 7px;
    padding: 4px 7px;
    font-size: 11px;
    font-weight: 600;
    color: #cfd5df;
}}
QPushButton#comboInstantChip:hover {{
    border-color: rgba(163, 230, 53, 0.55);
    color: #A3E635;
}}
QFrame#comboPickerBox {{
    background: #11141B;
    border: 1px solid rgba(34, 175, 196, 0.35);
    border-radius: 9px;
}}
QLabel#comboPreviewPill {{
    background: #141D12;
    border: 1px solid rgba(163, 230, 53, 0.35);
    border-radius: 8px;
    padding: 6px 10px;
    color: #A3E635;
    font-family: {MONO_FONT};
    font-size: 11px;
    font-weight: 600;
}}

QFrame#timerChip {{
    background: #151820;
    border: 1px solid #262C38;
    border-radius: 9px;
}}
QLabel#timerName {{
    color: #E2E7EF;
    font-size: 11px;
    font-weight: 600;
    background: transparent;
}}
QLabel#timerClock {{
    font-family: {MONO_FONT};
    font-size: 12px;
    font-weight: 700;
    color: #A3E635;
    background: transparent;
}}
QPushButton#timerMiniBtn {{
    background: transparent;
    border: none;
    color: #959ba6;
    padding: 2px 5px;
    font-size: 11px;
}}
QPushButton#timerMiniBtn:hover {{
    color: #f1f3f5;
    background: #232834;
    border-radius: 5px;
}}

/* Chat Surface, Elevated Assistant Cards & Crisp User Bubbles */
QFrame#card {{
    background: #11141B;
    border: 1px solid #222734;
    border-radius: 14px;
}}
QFrame#assistantCard {{
    background: #161A22;
    border: 1px solid #242A37;
    border-radius: 13px;
}}
QFrame#assistantCard[hasSteps="true"]:hover {{
    border-color: rgba(163, 230, 53, 0.42);
}}
QPushButton#answerStepsChip {{
    background: #141D12;
    border: 1px solid rgba(163, 230, 53, 0.36);
    border-radius: 7px;
    padding: 2px 8px;
    font-family: {MONO_FONT};
    font-size: 10px;
    font-weight: 700;
    color: #A3E635;
}}
QPushButton#answerStepsChip:hover {{
    background: #1C2918;
    border-color: #A3E635;
    color: #D9FF85;
}}
QLabel#userBubble {{
    background: #1E2430;
    color: #F3F5F8;
    border: 1px solid #2E3646;
    border-radius: 14px;
    border-bottom-right-radius: 4px;
    padding: 8px 14px;
}}
QLabel#systemNote {{
    color: #8b919d;
    background: #141821;
    border: 1px solid #202532;
    border-radius: 10px;
    padding: 4px 12px;
}}

/* Sleek Bottom Composer Dock */
QFrame#composerDock {{
    background: #12151C;
    border: 1px solid #222734;
    border-radius: 14px;
}}

/* Collapsible Thinking & Fenced Markdown CodeBlock Cards */
QFrame#thinkingCard {{
    background: transparent;
    border: none;
}}
QPushButton#thinkingToggle {{
    background: transparent;
    border: none;
    color: #8b919d;
    font-size: 11px;
    font-weight: 600;
    padding: 2px 0;
}}
QPushButton#thinkingToggle:hover {{
    color: #f1f3f5;
}}
QLabel#thinkingBody {{
    background: #101218;
    color: #959ba6;
    border: 1px solid #20242d;
    border-radius: 8px;
    padding: 8px 10px;
    font-size: 11px;
}}
QFrame#codeBlockCard {{
    background: #0b0d10;
    border: 1px solid #252a34;
    border-radius: 10px;
    margin-top: 4px;
}}
QFrame#codeBlockHead {{
    background: #13161c;
    border-bottom: 1px solid #232833;
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
}}
QLabel#codeLangLabel {{
    font-family: {MONO_FONT};
    font-size: 11px;
    font-weight: 600;
    color: #959ba6;
    background: transparent;
}}
QLabel#codeBlockBody {{
    font-family: {MONO_FONT};
    font-size: 12px;
    color: #e6ebf2;
    padding: 10px 12px;
    background: transparent;
}}
QPushButton#codeCopyBtn {{
    background: #1c2029;
    border: 1px solid #2d3340;
    border-radius: 6px;
    padding: 2px 9px;
    font-size: 11px;
    font-weight: 600;
    color: #f1f3f5;
}}
QPushButton#codeCopyBtn:hover {{
    border-color: #b6ff00;
    color: #b6ff00;
}}

/* Sleek Bottom Composer Dock */
QPlainTextEdit {{
    background: #13161c;
    border: 1px solid #252a34;
    border-radius: 14px;
    padding: 8px 12px;
}}
QPlainTextEdit:focus {{
    border-color: rgba(182, 255, 0, 0.6);
    background: #151921;
}}

QProgressBar#quotaBar {{
    background: #1e2126;
    border: none;
    border-radius: 3px;
}}
QProgressBar#quotaBar::chunk {{
    background: #b6ff00;
    border-radius: 3px;
}}
QProgressBar#quotaBarWarn::chunk {{
    background: #ffb020;
    border-radius: 3px;
}}

/* Upgraded Live Steps Panel & Inline Activity Drawer (v3) */
QDialog#stepsWindow {{
    background: #0d0f14;
}}
QLabel#stepsSectionTitle {{
    color: #f1f3f5;
    font-size: 12px;
    font-weight: 700;
    background: transparent;
}}
QLabel#stepsMetaCount {{
    color: #959ba6;
    font-family: {MONO_FONT};
    font-size: 11px;
    font-weight: 600;
    background: transparent;
}}
QLabel#stepsEmptyBox {{
    background: #14171e;
    border: 1px solid #232833;
    border-radius: 10px;
    color: #959ba6;
    padding: 14px;
    font-size: 12px;
}}
QFrame#savedTraceBanner {{
    background: #121B20;
    border: 1px solid rgba(34, 175, 196, 0.42);
    border-radius: 9px;
}}
QLabel#savedTraceMeta {{
    color: #7DD3FC;
    font-size: 11px;
    font-weight: 600;
    background: transparent;
}}
QPushButton#savedNavBtn {{
    background: #18232A;
    border: 1px solid #273742;
    border-radius: 6px;
    padding: 2px 7px;
    font-size: 12px;
    font-weight: 700;
    color: #cbd5e1;
}}
QPushButton#savedNavBtn:hover {{
    border-color: #22AFC4;
    color: #ffffff;
}}
QPushButton#savedNavBtn:disabled {{
    color: #4b5563;
    border-color: #1f2730;
}}
QPushButton#backToLiveBtn {{
    background: #172013;
    border: 1px solid rgba(163, 230, 53, 0.45);
    border-radius: 6px;
    padding: 3px 8px;
    font-size: 10px;
    font-weight: 700;
    color: #A3E635;
}}
QPushButton#backToLiveBtn:hover {{
    background: #1f2c1a;
    border-color: #A3E635;
}}
QFrame#stepTraceCard {{
    background: #14171e;
    border: 1px solid #232833;
    border-radius: 10px;
}}
QFrame#stepTraceCardRunning {{
    background: #191610;
    border: 1px solid rgba(255, 176, 32, 0.45);
    border-radius: 10px;
}}
QLabel#stepTraceDur {{
    color: #8b919d;
    font-family: {MONO_FONT};
    font-size: 11px;
    font-weight: 600;
    background: transparent;
}}
QLabel#stepTraceDurRunning {{
    color: #ffb020;
    font-family: {MONO_FONT};
    font-size: 11px;
    font-weight: 700;
    background: transparent;
}}
QLabel#stepTraceToolTag {{
    color: #737985;
    font-family: {MONO_FONT};
    font-size: 10px;
    background: transparent;
}}
QLabel#stepTraceCmd {{
    color: #b7beca;
    background: #0d1016;
    border: 1px solid #202530;
    border-radius: 6px;
    padding: 5px 8px;
    font-family: {MONO_FONT};
    font-size: 11px;
}}
QPushButton#stepTraceCopyBtn, QPushButton#stepsCopyAllBtn {{
    background: #181c24;
    border: 1px solid #282e3b;
    border-radius: 7px;
    color: #c7cdd6;
    font-size: 11px;
    font-weight: 600;
    padding: 4px 10px;
}}
QPushButton#stepTraceCopyBtn:hover, QPushButton#stepsCopyAllBtn:hover {{
    border-color: rgba(182, 255, 0, 0.55);
    color: #b6ff00;
    background: #1d222c;
}}
QFrame#stepsPill {{
    background: #14171e;
    border: 1px solid #252b37;
    border-radius: 10px;
}}
QFrame#stepsPill[running="true"] {{
    background: #191610;
    border-color: rgba(255, 176, 32, 0.45);
}}
QFrame#activityCard {{
    background: #12151c;
    border: 1px solid #222732;
    border-radius: 12px;
}}

/* Upgraded Floating VoicePopup & TimerPopup (v3) */
QFrame#popupCard {{
    background: #111318;
    border: 1px solid #272d38;
    border-radius: 18px;
}}
QFrame#popupCard QLabel {{
    background: transparent;
    border: none;
}}
QLabel#popupBrand {{
    color: #f1f3f5;
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 1px;
}}
QLabel#popupModelChip {{
    color: #959ba6;
    background: #181c24;
    border: 1px solid #262c38;
    border-radius: 7px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}}
QFrame#popupDivider {{
    background: #1e232d;
    border: none;
}}
QLabel#popupAnswerBox {{
    background: #151821;
    border: 1px solid #222733;
    border-radius: 12px;
    padding: 10px 12px;
}}
QPushButton#popupGhostBtn {{
    background: #181c24;
    border: 1px solid #282e3b;
    border-radius: 8px;
    color: #d6dbe3;
    font-size: 11px;
    font-weight: 600;
    padding: 4px 10px;
}}
QPushButton#popupGhostBtn:hover {{
    border-color: rgba(182, 255, 0, 0.55);
    color: #b6ff00;
    background: #1e232d;
}}
QPushButton#popupCloseBtn {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    color: #8b919d;
    font-size: 12px;
    font-weight: 700;
    padding: 3px 8px;
}}
QPushButton#popupCloseBtn:hover {{
    background: #222630;
    color: #ffffff;
}}
"""
