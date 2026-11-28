import os, sys, traceback
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.chdir(r"C:\Users\timih\OneDrive\Desktop\AHK\orbi")
sys.path.insert(0, os.getcwd())

from PySide6.QtWidgets import QApplication, QWidget
app = QApplication.instance() or QApplication(sys.argv)

import core
cfg = core.load_config()

class Win(QWidget):
    def __init__(self):
        super().__init__()
        self.cfg = cfg
        self.chat = None

try:
    import ui_settings
    dlg = ui_settings.DevSettingsDialog(Win())
    print("OK constructed", dlg)
except Exception:
    traceback.print_exc()
