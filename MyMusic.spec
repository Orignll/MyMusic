# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for building standalone MyMusic.exe."""

import shutil
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_submodules

project_root = Path(SPECPATH)
binaries = []
datas = []

ffmpeg_bin = shutil.which("ffmpeg")
if ffmpeg_bin:
    binaries.append((ffmpeg_bin, "."))

assets_dir = project_root / "assets"
if assets_dir.is_dir():
    datas.append((str(assets_dir), "assets"))

icon_path = assets_dir / "app.ico"

ejs_datas, ejs_binaries, ejs_hidden = collect_all("yt_dlp_ejs")
datas.extend(ejs_datas)
binaries.extend(ejs_binaries)

hiddenimports = [
    *collect_submodules("mutagen"),
    *collect_submodules("spotipy"),
    *collect_submodules("yt_dlp"),
    *ejs_hidden,
]

a = Analysis(
    [str(project_root / "main.py")],
    pathex=[str(project_root / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "numpy", "pandas", "scipy", "IPython"],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="MyMusic",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(icon_path) if icon_path.is_file() else None,
)
