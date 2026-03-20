# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

ROOT = Path(globals().get('SPEC', '.')).resolve().parent

block_cipher = None

a = Analysis(
    [str(ROOT / 'run.py')],
    pathex=[str(ROOT), str(ROOT / 'src')],
    binaries=[],
    datas=[
        (str(ROOT / 'config.example.yaml'), '.'),
        (str(ROOT / 'favicon.ico'), '.'),
        (str(ROOT / 'logo.svg'), '.'),
        (str(ROOT / 'scripts' / 'install_agent_task.ps1'), 'scripts'),
        (str(ROOT / 'scripts' / 'uninstall_agent_task.ps1'), 'scripts'),
    ],
    hiddenimports=[
        'win32print',
        'pystray._win32',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='agent_printer',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon=str(ROOT / 'favicon.ico'),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='agent_printer',
)
