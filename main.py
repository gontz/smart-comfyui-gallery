# main.py
#
# SmartGallery — Desktop Application Entry Point
#
# A thin PyWebView wrapper around the existing Flask app in smartgallery.py.
# It reads a config.json (so end users never edit the .py), bridges those
# settings into the environment variables smartgallery.py already understands,
# then runs the normal server in a background thread and shows it in a native
# window. Building this file with PyInstaller/Nuitka produces a standalone,
# zero-configuration desktop app.
#
# Design note: smartgallery.py reads its configuration from environment
# variables at import time. So config MUST be applied to os.environ BEFORE
# `import smartgallery`. Everything below is ordered around that constraint.

import os
import sys
import json
import time
import socket
import atexit
import signal
import logging
import threading
import multiprocessing

try:
    import webview
except ImportError:
    print("ERROR: pywebview is required for the desktop app. Install it with:")
    print("       pip install pywebview")
    sys.exit(1)

try:
    import appdirs
    _HAVE_APPDIRS = True
except ImportError:
    _HAVE_APPDIRS = False

logging.basicConfig(level=logging.INFO,
                    format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger("smartgallery.desktop")

# ---------------------------------------------------------------------------
# Shutdown coordination
# ---------------------------------------------------------------------------
_server_thread = None
_server_shutdown_event = threading.Event()


def find_free_port():
    """Return an available localhost TCP port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def wait_for_server(host, port, timeout=15):
    """Poll until the server accepts connections, or timeout (seconds)."""
    start = time.time()
    while time.time() - start < timeout:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(0.5)
                s.connect((host, port))
                return True
        except (ConnectionRefusedError, OSError):
            time.sleep(0.2)
    return False


# ---------------------------------------------------------------------------
# Configuration: config.json -> environment variables
# ---------------------------------------------------------------------------
def _config_candidate_paths():
    """Ordered list of locations to look for config.json."""
    paths = []

    # 1. %LOCALAPPDATA%\SmartGallery\config.json (Windows preferred)
    if sys.platform == 'win32':
        local_app_data = os.environ.get('LOCALAPPDATA')
        if local_app_data:
            paths.append(os.path.join(local_app_data, 'SmartGallery', 'config.json'))

    # 2. appdirs user data dir (cross-platform fallback)
    if _HAVE_APPDIRS:
        try:
            paths.append(os.path.join(
                appdirs.user_data_dir('SmartGallery', appauthor=False),
                'config.json'))
        except Exception as e:
            logger.warning("appdirs failed: %s", e)

    # 3. config.json next to the executable (frozen) or in CWD (source)
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    paths.append(os.path.join(base_dir, 'config.json'))

    return paths


def load_config():
    """Load the first config.json found. Returns (dict, path) or (None, None)."""
    print("--- Loading SmartGallery configuration ---")
    for p in _config_candidate_paths():
        print(f"Checking: {p}")
        if os.path.exists(p):
            try:
                with open(p, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                print(f"[OK] Loaded config from: {p}")
                return data, p
            except Exception as e:
                print(f"[ERROR] Failed to parse {p}: {e}")
    print("[WARN] No config.json found in any standard location.")
    return None, None


def _env_value(value):
    """Render a config value the way smartgallery.py expects it in the env."""
    if isinstance(value, bool):
        return 'true' if value else 'false'
    return str(value)


def apply_config_to_env(config_data):
    """Bridge config.json keys into environment variables.

    smartgallery.py reads UPPER_CASE env vars (BASE_OUTPUT_PATH, SERVER_PORT,
    ...). We map each lower_case config key to its UPPER_CASE env var and use
    setdefault so a real, explicitly-set environment variable always wins.
    """
    for key, value in config_data.items():
        if value is None:
            continue
        os.environ.setdefault(key.upper(), _env_value(value))


def validate_paths():
    """Ensure the essential paths exist. Returns (ok, message)."""
    output_path = os.environ.get('BASE_OUTPUT_PATH')
    if not output_path:
        return False, "BASE_OUTPUT_PATH / base_output_path is not set."
    if not os.path.isdir(output_path):
        return False, f"Output path does not exist:\n{output_path}"

    input_path = os.environ.get('BASE_INPUT_PATH')
    # Input path is non-fatal in smartgallery.py, so only warn.
    if input_path and not os.path.isdir(input_path):
        logger.warning("Input path does not exist: %s", input_path)
    return True, ""


# ---------------------------------------------------------------------------
# HTML shown inside the window
# ---------------------------------------------------------------------------
def _loading_html():
    return """
    <html><head><style>
      body{margin:0;height:100vh;display:flex;justify-content:center;align-items:center;
        font-family:'Segoe UI',Tahoma,sans-serif;
        background:linear-gradient(135deg,#667eea 0%,#764ba2 100%);color:#fff}
      .spinner{border:4px solid rgba(255,255,255,.3);border-top:4px solid #fff;
        border-radius:50%;width:50px;height:50px;margin:0 auto 20px;
        animation:spin 1s linear infinite}
      @keyframes spin{to{transform:rotate(360deg)}}
      h2{margin:0 0 8px;font-size:28px} p{margin:0;opacity:.9}
    </style></head><body><div style="text-align:center">
      <div class="spinner"></div><h2>SmartGallery</h2><p>Starting server…</p>
    </div></body></html>
    """


def _error_html(title, message):
    return f"""
    <html><head><style>
      body{{font-family:'Segoe UI',Tahoma,sans-serif;padding:40px;background:#f5f5f5;margin:0}}
      .box{{background:#fff;padding:30px;border-radius:8px;border-left:4px solid #d32f2f;
        box-shadow:0 2px 8px rgba(0,0,0,.1);max-width:640px;margin:0 auto}}
      h1{{color:#d32f2f;margin:0 0 15px;font-size:22px}}
      pre{{background:#f5f5f5;padding:15px;border-radius:4px;overflow-x:auto;font-size:13px;white-space:pre-wrap}}
      p{{line-height:1.6;color:#333}}
    </style></head><body><div class="box">
      <h1>⚠️ {title}</h1><pre>{message}</pre>
      <p style="margin-top:20px;color:#666">Close this window to exit.</p>
    </div></body></html>
    """


_CONFIG_HELP = """SmartGallery needs a config.json to know where your media is.

Create config.json in one of these locations:
  • %LOCALAPPDATA%\\SmartGallery\\config.json
  • the same folder as the executable / this script

Minimal example:
{
    "base_output_path": "C:/ComfyUI/output",
    "base_input_path": "C:/ComfyUI/input",
    "server_port": 8189
}

See config.json.example and CONFIGURATION.md for all options."""


# ---------------------------------------------------------------------------
# Server thread + lifecycle
# ---------------------------------------------------------------------------
def _start_server(host, port):
    """Run the Flask/waitress server (blocking) — call in a background thread."""
    import smartgallery
    try:
        logger.info("Server thread starting on %s:%s", host, port)
        smartgallery.run_server(host=host, port=port)
    except Exception as e:
        logger.error("Server error: %s", e)
    finally:
        _server_shutdown_event.set()
        logger.info("Server thread exiting")


def on_startup(window):
    """PyWebView startup callback (runs in its own thread)."""
    host = '127.0.0.1'
    port = find_free_port()
    url = f"http://{host}:{port}/galleryout/"

    global _server_thread
    _server_shutdown_event.clear()
    _server_thread = threading.Thread(
        target=_start_server, args=(host, port),
        daemon=False, name="SmartGalleryServer")
    _server_thread.start()

    if wait_for_server(host, port, timeout=20):
        logger.info("Server ready at %s", url)
        window.load_url(url)
    else:
        logger.error("Server did not start within timeout")
        window.load_html(_error_html(
            "Server Startup Failed",
            "The gallery server did not start within 20 seconds.\n"
            "Check the console output for details, then reopen the app."))


def cleanup_and_exit():
    """Signal shutdown and wait briefly for the server thread."""
    _server_shutdown_event.set()
    if _server_thread and _server_thread.is_alive():
        _server_thread.join(timeout=2.0)


atexit.register(cleanup_and_exit)

if sys.platform == 'win32':
    def _signal_handler(signum, frame):
        cleanup_and_exit()
        sys.exit(0)
    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def main():
    config_data, config_path = load_config()

    if not config_data:
        window = webview.create_window(
            'SmartGallery — Configuration Needed',
            html=_error_html("No config.json found", _CONFIG_HELP),
            width=720, height=560, resizable=True)
        webview.start()
        return 1

    apply_config_to_env(config_data)
    ok, message = validate_paths()
    if not ok:
        window = webview.create_window(
            'SmartGallery — Configuration Error',
            html=_error_html("Invalid configuration", f"{message}\n\n{_CONFIG_HELP}"),
            width=720, height=560, resizable=True)
        webview.start()
        return 1

    window = webview.create_window(
        title='SmartGallery',
        html=_loading_html(),
        width=1600, height=900, resizable=True, min_size=(900, 600))
    window.events.closed += cleanup_and_exit

    webview.start(on_startup, window)
    cleanup_and_exit()
    return 0


if __name__ == '__main__':
    # MUST be first: prevents runaway process spawning in frozen one-file builds.
    multiprocessing.freeze_support()
    sys.exit(main())
