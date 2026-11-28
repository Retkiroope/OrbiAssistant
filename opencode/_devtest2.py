import os, sys, traceback
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.chdir(r"C:\Users\timih\OneDrive\Desktop\AHK\orbi")
sys.path.insert(0, os.getcwd())

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication(sys.argv)

try:
    import app as appmod
    w = appmod.JarvisWindow()
    print("window built; dev_btn:", getattr(w, "dev_btn", None))
    print("side visible before:", w.side.isVisible(), "key:", w.side.key)
    if hasattr(w, "dev_btn"):
        w.dev_btn.click()
        app.processEvents()
        print("after click -> side key:", w.side.key)
        print("page:", w.side.page)
        print("side visible:", w.side.isVisible(), "width:", w.side.width())
        if w.side.page is not None:
            print("page visible:", w.side.page.isVisible(), "class:", type(w.side.page).__name__)
except Exception:
    traceback.print_exc()
