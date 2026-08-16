# SmartGallery Configuration

SmartGallery can be configured three ways. From **highest to lowest priority**:

1. **Command-line arguments** (a few runtime flags — see below)
2. **Environment variables** (`BASE_OUTPUT_PATH`, `SERVER_PORT`, …)
3. **`config.json`** (used by the desktop app, `main.py`)
4. Built-in defaults in `smartgallery.py`

> The desktop app bridges `config.json` into environment variables using
> `setdefault`, which is why an explicitly-set environment variable always wins
> over `config.json`. On a clean machine with no env vars set, `config.json`
> drives everything.

There are two ways to run SmartGallery, and they read configuration slightly
differently:

| | Web app — `python smartgallery.py` | Desktop app — `python main.py` / built exe |
|---|---|---|
| Primary config source | Environment variables (or edit the defaults in `smartgallery.py`) | `config.json` |
| Server binding | `0.0.0.0` on `SERVER_PORT` (LAN-accessible) | `127.0.0.1` on a private free port (local only) |
| Best for | Servers, Docker, LAN sharing | Single-user desktop, standalone builds |

---

## config.json

Copy [`config.json.example`](config.json.example) to `config.json` and edit it.
`main.py` searches these locations in order:

1. `%LOCALAPPDATA%\SmartGallery\config.json` (Windows)
2. the per-user data directory from `appdirs` (cross-platform)
3. `config.json` next to the executable (frozen build) or next to `main.py`

Every key maps 1:1 to the matching upper-case environment variable
(`base_output_path` → `BASE_OUTPUT_PATH`, and so on).

### Keys

| config.json key | Env var | Required | Meaning |
|---|---|:--:|---|
| `base_output_path` | `BASE_OUTPUT_PATH` | ✅ | ComfyUI `output` folder (the gallery's main source). |
| `base_input_path` | `BASE_INPUT_PATH` | | ComfyUI `input` folder (source media in Node Summary). |
| `base_smartgallery_path` | `BASE_SMARTGALLERY_PATH` | | Where the DB/cache/zip service folders live. Defaults to the output path. |
| `ffprobe_manual_path` | `FFPROBE_MANUAL_PATH` | | Full path to `ffprobe` for `.mp4` workflow/metadata extraction. |
| `server_port` | `SERVER_PORT` | | Web-app port (default `8189`). The desktop app ignores this and uses a private free port. |
| `thumbnail_width` | `THUMBNAIL_WIDTH` | | Thumbnail width in px (default `300`). |
| `page_size` | `PAGE_SIZE` | | Items loaded before "Load more" (default `100`). |
| `batch_size` | `BATCH_SIZE` | | Files processed per DB-sync batch (default `500`). |
| `stream_threshold_mb` | `STREAM_THRESHOLD_MB` | | Videos above this size are streamed/transcoded (default `20`). |
| `webp_animated_fps` | `WEBP_ANIMATED_FPS` | | Assumed FPS for animated WebP (default `16.0`). |
| `max_parallel_workers` | `MAX_PARALLEL_WORKERS` | | Worker processes for thumbnails; `""` = all cores. |
| `enable_ai_search` | `ENABLE_AI_SEARCH` | | Keep `false` unless the optional AI service is installed. |
| `generate_waveforms` | `GENERATE_WAVEFORMS` | | Generate audio waveform thumbnails. |

> Use forward slashes in paths, even on Windows. Only `base_output_path` is
> strictly required; everything else has a sensible default.

### Minimal example

```json
{
    "base_output_path": "C:/ComfyUI/output",
    "base_input_path": "C:/ComfyUI/input",
    "server_port": 8189
}
```

---

## Command-line flags (web app)

These are parsed by `smartgallery.py` and are independent of `config.json`:

| Flag | Effect |
|---|---|
| `--port N` | Override the server port. |
| `--exhibition` | Start in restricted Exhibition Mode (requires an admin password). |
| `--force-login` | Require login for the standard interface. |
| `--admin-pass PASS` | Set/reset the admin password (min 8 chars). |
| `--enable-guest-login` | Allow guest login without a password. |
| `--blind-rating` | Hide global average ratings to reduce bias. |

The full, authoritative list of environment variables (with inline examples for
Windows CMD, PowerShell, and Linux/Mac) lives in the configuration header at the
top of [`smartgallery.py`](smartgallery.py).
