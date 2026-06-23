# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules

hiddenimports = ['paramiko', 'cryptography', 'requests', 'urllib3', 'charset_normalizer', 'idna']
hiddenimports += collect_submodules('paramiko')
hiddenimports += collect_submodules('cryptography')
hiddenimports += collect_submodules('requests')


a = Analysis(
    ['scripts\\gui_remote_access.py'],
    pathex=[],
    binaries=[],
    datas=[('scripts\\find_seb_users.ps1', '.')],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='HSB-RemoteAccess-Monitor',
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
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='HSB-RemoteAccess-Monitor',
)
