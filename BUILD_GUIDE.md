# Building the SmartGallery Desktop App

SmartGallery normally runs as a web app (`python smartgallery.py`). This guide
covers the optional **standalone desktop build** — a native window (PyWebView)
wrapping the same Flask app, packaged into a single executable so end users
don't need Python installed.

The desktop entry point is [`main.py`](main.py). It reads a
[`config.json`](config.json.example) instead of requiring the user to set
environment variables or edit the source.

---

## 1. Run the desktop app from source (no build)

```bash
# From the project root, in your virtualenv:
pip install -r requirements.txt          # includes pywebview + appdirs
cp config.json.example config.json       # then edit the paths
python main.py
```

`main.py` looks for `config.json` in this order:

1. `%LOCALAPPDATA%\SmartGallery\config.json` (Windows)
2. the per-user data dir from `appdirs` (cross-platform)
3. `config.json` next to the executable / `main.py`

See [CONFIGURATION.md](CONFIGURATION.md) for all keys and the precedence rules.

---

## 2. Build a standalone executable (PyInstaller)

### Prerequisites

```bash
pip install -r requirements.txt
pip install pyinstaller
```

Optional but recommended — bundle `ffprobe` so video metadata / `.mp4`
workflow extraction works in the build:

- Create a `bin/` folder next to `smartgallery.spec`.
- Put `ffprobe.exe` (Windows) or `ffprobe` (Linux/Mac) inside it.

Optional — add an icon at `assets/icon.ico` (the spec uses it automatically if
present).

### Build

```bash
pyinstaller smartgallery.spec
```

The one-file executable lands in `dist/SmartGallery` (or `dist/SmartGallery.exe`
on Windows). Ship it alongside a `config.json`, or let the app create/guide the
user to one on first launch.

### What the spec bundles

- `main.py` as the entry point.
- The `templates/` folder (Flask serves all assets from here —
  `app = Flask(static_folder='templates')`; there is no separate `static/` dir).
- Hidden imports for `smartgallery`, Flask, waitress, pywebview, appdirs, PIL,
  cv2, numpy, tqdm, and cryptography.
- `ffprobe` from `bin/` if present.

---

## 3. Alternative: Nuitka

Nuitka can produce a faster, harder-to-decompile binary:

```bash
pip install nuitka
python -m nuitka --standalone --onefile ^
  --include-data-dir=templates=templates ^
  --enable-plugin=multiprocessing ^
  --windows-console-mode=disable ^
  main.py
```

Adjust `^` line continuations to `\` on Linux/Mac.

---

## Troubleshooting

- **App spawns many processes / high memory in the build.** This is the classic
  frozen-multiprocessing bug. It's already guarded: `multiprocessing.freeze_support()`
  runs first in both `main.py` and `smartgallery.py`. Don't remove it.
- **Window opens but stays on "Starting server…".** The server thread failed —
  temporarily set `console=True` in `smartgallery.spec`, rebuild, and read the
  console output. Usually a bad path in `config.json`.
- **Video thumbnails / workflow extraction missing.** `ffprobe` wasn't bundled;
  add it to `bin/` (see above) or set `ffprobe_manual_path` in `config.json`.
- **`ModuleNotFoundError` at runtime.** Add the missing module to
  `hiddenimports` in `smartgallery.spec` and rebuild.
