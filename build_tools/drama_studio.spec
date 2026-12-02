# PyInstaller spec for 드라마 집필실 (onedir, no console, no UPX).
# Run from this folder:  pyinstaller --clean --noconfirm drama_studio.spec
# Verified on Linux only (2026-12-02). Windows build must be run and checked on Windows.
import os
from pathlib import Path
SRC = Path(SPECPATH).resolve().parent / 'src'
EXCLUDES = [
    # network / web / unused Qt modules: never bundled
    'PySide6.QtNetwork', 'PySide6.QtWebEngineCore', 'PySide6.QtWebEngineWidgets', 'PySide6.QtWebChannel',
    'PySide6.QtWebSockets', 'PySide6.QtQml', 'PySide6.QtQuick', 'PySide6.QtMultimedia', 'PySide6.Qt3DCore',
    'PySide6.QtBluetooth', 'PySide6.QtNfc', 'PySide6.QtPositioning', 'PySide6.QtSerialPort', 'PySide6.QtSql',
    'tkinter', 'unittest', 'pydoc', 'http', 'urllib3', 'requests', 'xmlrpc', 'ftplib', 'smtplib',
]
a = Analysis([str(SRC / 'app_main.py')], pathex=[str(SRC)],
             datas=[(str(SRC / 'assets'), 'assets')],
             hiddenimports=[], excludes=EXCLUDES, noarchive=False)
pyz = PYZ(a.pure)
icon = str(SRC / 'assets' / 'app_icon' / 'app_icon_main.ico')
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='DramaStudio', console=False, upx=False,
          icon=icon if os.name == 'nt' else None, version=None)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name='DramaStudio')
