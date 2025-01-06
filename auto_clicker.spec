# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('icon.ico', '.')  # Only include the icon
    ],
    hiddenimports=[
        'PIL._tkinter_finder',
        'PIL.Image',
        'pystray._win32',
        'keyboard',
        'pyautogui',
        'win32gui',
        'win32con',
        'win32api'
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib', 
        'scipy', 
        'pandas', 
        'notebook',
        'PIL.ImageQt',
        'PyQt5',
        'PyQt6',
        'PySide2',
        'PySide6',
        'IPython',
        'tkinter.test',
        'lib2to3',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

# Clean up unnecessary files to reduce memory usage
for d in a.datas:
    if d[0].startswith('numpy'):
        if not any(x in d[0] for x in ['core', 'random']):
            a.datas.remove(d)
    elif d[0].startswith('PIL'):
        if any(x in d[0] for x in ['ImageQt', 'ImageTk']):
            a.datas.remove(d)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],  # Don't include binaries in the exe
    exclude_binaries=True,  # Create a directory instead of single file
    name='AutoClicker',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico'
)

# Create directory structure
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AutoClicker'
)
