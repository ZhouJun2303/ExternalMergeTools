# -*- mode: python ; coding: utf-8 -*-

a = Analysis(
    ['Scripts\\external_merge_tools.py'],
    pathex=[],
    binaries=[],
    datas=[('Assets', 'Assets')],
    hiddenimports=[],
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
    a.binaries,
    a.datas,
    [],
    name='ExternalMergeTools',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon=['Assets\\ExternalMergeTools.ico'],
)
