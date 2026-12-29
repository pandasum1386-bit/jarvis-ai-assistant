# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for building K.A.U.L. AI Windows executable (KAUL.exe)

from pathlib import Path
from PyInstaller.utils.hooks import collect_all

block_cipher = None
icon_file = Path("assets/kaul.ico") if Path("assets/kaul.ico").exists() else Path("assets/jarvis.ico")
datas = [("assets", "assets")] if Path("assets").exists() else []
if Path("jarvis/assets").exists():
    datas.append(("jarvis/assets", "jarvis/assets"))
if Path("guides").exists():
    datas.append(("guides", "guides"))
binaries = []
hiddenimports = [
    "pyttsx3.drivers",
    "pyttsx3.drivers.sapi5",
    "edge_tts",
    "sounddevice",
    "numpy",
    "faster_whisper",
    "ctranslate2",
    "piper",
    "piper_phonemize",
    "onnxruntime",
    "kokoro_onnx",
    "espeakng_loader",
    "sherpa_onnx",
    "speech_recognition",
    "sqlite3",
    "mss",
    "PIL.Image",
    "PIL.ImageGrab",
    "pypdf",
]

# Bundle RapidOCR, sounddevice, faster-whisper, ctranslate2, piper, kokoro_onnx, sherpa_onnx if installed
for pkg in (
    "rapidocr_onnxruntime",
    "_sounddevice_data",
    "faster_whisper",
    "ctranslate2",
    "piper",
    "piper_phonemize",
    "onnxruntime",
    "kokoro_onnx",
    "espeakng_loader",
    "sherpa_onnx",
    "speech_recognition",
):
    try:
        pkg_datas, pkg_binaries, pkg_hidden = collect_all(pkg)
        datas += pkg_datas
        binaries += pkg_binaries
        hiddenimports += pkg_hidden
    except Exception:
        pass

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy", "pandas"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="KAUL",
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
    icon=str(icon_file) if icon_file.exists() else None,
)
