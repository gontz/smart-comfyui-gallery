# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec for the SmartGallery desktop app (main.py).
# Build with:   pyinstaller smartgallery.spec
# See BUILD_GUIDE.md for prerequisites and troubleshooting.

import os

# Flask serves its assets out of the 'templates' folder
# (app = Flask(static_folder='templates')), so that single directory is all
# the web app needs at runtime. There is intentionally no 'static' folder.
datas = [('templates', 'templates')]

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    # smartgallery is imported lazily inside main.py, and cv2/cryptography are
    # pulled in dynamically — list them so PyInstaller definitely bundles them.
    hiddenimports=[
        'smartgallery',
        'flask', 'waitress', 'webview', 'appdirs',
        'PIL', 'cv2', 'numpy', 'tqdm',
        'cryptography', 'cryptography.fernet',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

# --- Optional: bundle ffprobe for video workflow/metadata extraction ---
# Place ffprobe.exe (Windows) or ffprobe (Linux/Mac) in a 'bin' folder next to
# this spec. Without it, the app still runs but .mp4 workflow extraction and
# some video metadata will be unavailable.
ffprobe_binary_name = 'ffprobe.exe' if os.name == 'nt' else 'ffprobe'
ffprobe_path = os.path.join('bin', ffprobe_binary_name)
if os.path.exists(ffprobe_path):
    a.binaries += [(ffprobe_binary_name, ffprobe_path, 'BINARY')]
    print(f"[spec] Including ffprobe binary: {ffprobe_path}")
else:
    print(f"[spec] WARNING: ffprobe not found at {ffprobe_path} — "
          f"video metadata/workflow extraction will be limited in the build.")

# Use an application icon if one is present (assets/icon.ico). Optional.
app_icon = 'assets/icon.ico' if os.path.exists('assets/icon.ico') else None

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='SmartGallery',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # windowed app; set True temporarily to see logs while debugging
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=app_icon,
)
