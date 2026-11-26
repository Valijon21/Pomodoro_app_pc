# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [
    ('data/translations.json', 'data'),
    ('data/quotes.json', 'data'),
    ('assets/sounds/lofi_bg.mp3', 'assets/sounds'),
    ('assets/sounds/alarm.wav', 'assets/sounds'),
    ('assets/icons/app.ico', 'assets/icons'),
]
datas += collect_data_files('customtkinter')
datas += collect_data_files('babel')
datas += collect_data_files('tkcalendar')

hiddenimports = [
    'babel.numbers',
    'matplotlib.backends.backend_tkagg',
    'tkcalendar',
    'winotify',
    'pystray',
    'uiautomation',
    'comtypes',
    'pygetwindow',
    'pyautogui',
    'pygame',
    'sqlite3',
]
hiddenimports += collect_submodules('views')
hiddenimports += collect_submodules('controllers')

a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='PomodoroPro',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon='assets/icons/app.ico',
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='PomodoroPro',
)

