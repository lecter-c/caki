# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for building standalone Caki.exe."""

block_cipher = None

a = Analysis(
    ["caki/__main__.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=[
        "pillow_heif",
        "psd_tools",
        "pytoshop",
        "ezdxf",
        "matplotlib.backends.backend_agg",
        "trimesh",
        "collada",
        "docx",
        "markdown",
        "win32com.client",
        "pythoncom",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "PySide6.QtWebEngine",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.Qt3DCore",
        "PySide6.Qt3DRender",
        "PySide6.QtQml",
        "PySide6.QtQuick",
        "PySide6.QtMultimedia",
        "PySide6.QtSql",
        "PySide6.QtCharts",
        "PySide6.QtDataVisualization",
        "onnxruntime",
        "tkinter",
        "pytest",
    ],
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
    name="Caki",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="assets/caki.ico",
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="Caki",
)
