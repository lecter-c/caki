# Çakı Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build **Çakı**, a CopyQ-style lightweight Windows system-tray utility with a hybrid radial wheel (hold-flick-release / click-to-select) and right-click integration for 100% offline conversion across CAD (DXF/DWG + AutoCAD CTB plotting), Images/PSD, PDF/Documents, Video/Audio (including WhatsApp MP4), and 3D Meshes.

**Architecture:** Single-instance Python 3.13 + PySide6 (Qt6) desktop application. A unified `ConversionRegistry` maps selected file(s) to up to 7 primary wheel slices plus an 8th `"Diğer..."` searchable quick-picker, dispatches jobs onto a `QThreadPool` worker queue so the UI never blocks, and integrates with Windows Explorer via COM selection lookup, foreground-guarded global hotkey hook, HKCU context menu, and `QLocalServer` IPC with 150 ms multi-select debounce.

**Tech Stack:** Python 3.13, PySide6 (Qt6), PyMuPDF (`fitz`), Pillow, `pillow-heif`, `psd-tools`, `pytoshop`, `ezdxf`, `trimesh`, `pywin32`, `pytest`, `pytest-qt`, plus external CLI integrations for FFmpeg, ODA File Converter, AutoCAD `accoreconsole.exe`, and LibreOffice/Word COM.

**Spec:** `C:\Users\cebba\.gemini\antigravity\scratch\caki\docs\superpowers\specs\2026-12-05-caki-design.md`

## Global Constraints

- **Platform:** Windows 10/11 only; project root is `C:\Users\cebba\.gemini\antigravity\scratch\caki`.
- **100% Offline:** No user files are ever uploaded or transmitted over the network.
- **Non-destructive outputs:** Outputs are written next to the source file (never overwriting existing files; collisions get `_1`, `_2` suffixes). Multi-output conversions (PDF → PNG/JPG, PDF page split) write into `<stem>_sayfalar/` next to the source.
- **Wheel cap:** Maximum 7 primary slices + optional 8th `"Diğer..."` slice opening a searchable quick-picker.
- **Hybrid trigger:** `< 250 ms` press opens persistent click-to-select wheel; `≥ 250 ms` hold opens flick-and-release wheel; `Esc` or center-circle release cancels.
- **Foreground safety:** Global hotkey (default `Alt+Q`) only triggers when Windows Explorer or Desktop (`CabinetWClass`, `Progman`, `WorkerW`) is the foreground window.
- **UI Language:** Turkish (`tr`).

## Review Focus

1. **Turkish characters & spaces in file paths** (e.g., `İzmir Villa\Kat Planı (Son).dxf`) — must round-trip cleanly across Python, CLI wrappers, and IPC without encoding errors or arg splitting. *(Pinned in Task 1, Task 6, Task 8)*
2. **Output filename/folder collisions** — converting the same file twice must never overwrite; must produce `_1`, `_2` suffixes for both files and `_sayfalar` folders. *(Pinned in Task 1)*
3. **Missing external engines (ODA, AutoCAD, FFmpeg, LibreOffice)** — must never crash or leave orphan temp dirs; must return a clear Turkish error message. *(Pinned in Task 5, Task 6)*
4. **Hotkey pressed while 3ds Max / AutoCAD / Photoshop is focused** — must pass the key through and never steal focus or open Çakı. *(Pinned in Task 7)*
5. **Multi-file right-click storm** (Windows launching N separate processes for N selected files) — IPC 150 ms debounce must coalesce all N paths into one wheel invocation. *(Pinned in Task 8)*

---

### Task 1: Project Scaffolding, Config, Output Paths & External Tool Discovery

**Files:**
- Create: `pyproject.toml`
- Create: `caki/__init__.py`
- Create: `caki/paths.py`
- Create: `caki/config.py`
- Create: `caki/tools.py`
- Test: `tests/test_config_and_tools.py`

**Interfaces:**
- Consumes: standard library (`pathlib`, `json`, `shutil`, `dataclasses`, `os`).
- Produces:
  - `unique_output_path(source: Path, new_ext: str, suffix: str = "") -> Path` in `caki/paths.py`
  - `unique_output_dir(source: Path, folder_suffix: str = "_sayfalar") -> Path` in `caki/paths.py`
  - `HistoryEntry` dataclass & `AppConfig` dataclass + `load_config(path: Path | None = None) -> AppConfig`, `save_config(cfg: AppConfig, path: Path | None = None) -> None` in `caki/config.py`
  - `ToolStatus` dataclass & `detect_external_tools(overrides: dict[str, str] | None = None) -> dict[str, ToolStatus]` in `caki/tools.py` (keys: `"ffmpeg"`, `"oda"`, `"autocad"`, `"libreoffice"`, `"word"`).

- [ ] **Step 1: Create `pyproject.toml` and `caki/__init__.py`**
  Define project metadata (`name = "caki"`, `requires-python = ">=3.11"`), dependencies (`PySide6`, `PyMuPDF`, `Pillow`, `pillow-heif`, `psd-tools`, `pytoshop`, `ezdxf`, `trimesh`, `pywin32`, `markdown`), dev dependencies (`pytest`, `pytest-qt`), and create virtual environment / install dependencies.

- [ ] **Step 2: Write failing tests in `tests/test_config_and_tools.py`**
  ```python
  from pathlib import Path
  from caki.paths import unique_output_path, unique_output_dir
  from caki.config import AppConfig, HistoryEntry, load_config, save_config
  from caki.tools import detect_external_tools

  def test_unique_output_path_avoids_overwrite_and_preserves_turkish(tmp_path):
      src = tmp_path / "Kat Planı Şema.dxf"
      src.write_text("x", encoding="utf-8")
      p1 = unique_output_path(src, ".dwg")
      assert p1 == tmp_path / "Kat Planı Şema.dwg"
      p1.write_text("existing", encoding="utf-8")
      p2 = unique_output_path(src, ".dwg")
      assert p2 == tmp_path / "Kat Planı Şema_1.dwg"

  def test_unique_output_dir_avoids_collision(tmp_path):
      src = tmp_path / "Pafta 01.pdf"
      d1 = unique_output_dir(src)
      assert d1 == tmp_path / "Pafta 01_sayfalar"
      d1.mkdir()
      d2 = unique_output_dir(src)
      assert d2 == tmp_path / "Pafta 01_sayfalar_1"

  def test_config_roundtrip_and_defaults(tmp_path):
      cfg_path = tmp_path / "config.json"
      cfg = load_config(cfg_path)
      assert cfg.hotkey == "Alt+Q"
      assert cfg.dwg_version == "ACAD2018"
      assert cfg.auto_copy_clipboard is False
      cfg.add_history(HistoryEntry(source="a.dxf", outputs=["a.dwg"], action="DWG", timestamp="2026-12-05T16:00:00"))
      save_config(cfg, cfg_path)
      reloaded = load_config(cfg_path)
      assert len(reloaded.recent_history) == 1
      assert reloaded.recent_history[0].action == "DWG"

  def test_detect_external_tools_returns_all_keys(tmp_path):
      fake_exe = tmp_path / "ODAFileConverter.exe"
      fake_exe.write_bytes(b"")
      status = detect_external_tools(overrides={"oda": str(fake_exe)})
      assert set(status.keys()) == {"ffmpeg", "oda", "autocad", "libreoffice", "word"}
      assert status["oda"].available is True
      assert status["oda"].path == str(fake_exe)
  ```

- [ ] **Step 3: Run tests to verify they fail**
  Run: `pytest tests/test_config_and_tools.py -v`
  Expected: FAIL (`ModuleNotFoundError`)

- [ ] **Step 4: Implement `caki/paths.py`, `caki/config.py`, and `caki/tools.py`**
  - `caki/paths.py`: non-destructive path & directory collision resolvers preserving UTF-8 filenames.
  - `caki/config.py`: JSON persistence under `%APPDATA%\Caki\config.json` (with `add_history` capped at 10 entries, `tool_paths: dict[str, str]`, `favorite_slices: dict[str, list[str]]`, `compression_quality: str = "balanced"`).
  - `caki/tools.py`: checks `overrides` first, then `shutil.which`, then standard Windows install locations (`Program Files\ODA\**`, `Program Files\Autodesk\AutoCAD*\accoreconsole.exe`, `Program Files\LibreOffice\program\soffice.exe`, and `win32com` ProgID check for `Word.Application`).

- [ ] **Step 5: Run tests to verify they pass & commit**
  Run: `pytest tests/test_config_and_tools.py -v`
  Expected: PASS (4 passed)

---

### Task 2: Conversion Core, Registry & Context-Aware Wheel Mapping

**Files:**
- Create: `caki/converters/__init__.py`
- Create: `caki/converters/base.py`
- Create: `caki/converters/registry.py`
- Test: `tests/test_registry.py`

**Interfaces:**
- Consumes: `caki/config.py` (`AppConfig`), `caki/tools.py` (`ToolStatus`).
- Produces:
  - `ConversionAction(id: str, label: str, category: str, target_ext: str | None, multi_merge: bool = False, priority: int = 50, requires_tool: str | None = None)`
  - `ConversionRequest(sources: list[Path], action_id: str, config: AppConfig, tools: dict[str, ToolStatus])`
  - `ConversionResult(success: bool, outputs: list[Path], message: str, output_dir: Path | None = None)`
  - `Converter` ABC (`supported_extensions: set[str]`, `actions_for(sources: list[Path]) -> list[ConversionAction]`, `convert(req: ConversionRequest) -> ConversionResult`)
  - `WheelMenuPlan(primary: list[ConversionAction], overflow: list[ConversionAction], summary: str)`
  - `ConversionRegistry` (`register(converter)`, `plan_wheel(sources: list[Path], favorites: dict[str, list[str]] | None = None) -> WheelMenuPlan`, `execute(req: ConversionRequest) -> ConversionResult`).

- [ ] **Step 1: Write failing tests in `tests/test_registry.py`**
  Test:
  - `test_wheel_caps_primary_at_7_and_moves_rest_to_overflow`: registering 10 actions for `.png` yields `len(plan.primary) == 7` and `len(plan.overflow) == 3`.
  - `test_mixed_file_types_only_expose_common_merge_actions`: passing `[Path("a.pdf"), Path("b.jpg")]` returns only actions supporting mixed/merge (e.g., `merge_pdf`) and excludes single-type-only actions.
  - `test_favorites_reorder_primary_slices`: passing `favorites={"image": ["to_ico", "to_psd"]}` puts those first in `plan.primary`.

- [ ] **Step 2: Run tests to verify they fail**
  Run: `pytest tests/test_registry.py -v`
  Expected: FAIL

- [ ] **Step 3: Implement `caki/converters/base.py` and `caki/converters/registry.py`**
  Clean base dataclasses, ABC, and `ConversionRegistry` implementing intersection for homogeneous/mixed multi-select, favorite pinning, and 7-primary + overflow splitting.

- [ ] **Step 4: Run tests to verify they pass & commit**
  Run: `pytest tests/test_registry.py -v`
  Expected: PASS

---

### Task 3: Image & Photoshop (PSD) Converter

**Files:**
- Create: `caki/converters/image.py`
- Test: `tests/test_image_converter.py`

**Interfaces:**
- Consumes: `caki/converters/base.py`, `caki/paths.py`.
- Produces: `ImageConverter(Converter)` handling `.jpg`, `.jpeg`, `.png`, `.webp`, `.tiff`, `.tif`, `.bmp`, `.heic`, `.ico`, `.psd`.
  - Actions: `to_psd` (`PSD`), `to_png` (`PNG`), `to_jpg` (`JPG`), `to_webp` (`WEBP`), `compress_image` (`Küçült`), `to_pdf` (`PDF` — single or multi-merge `Tek PDF`), `to_tiff` (`TIFF`), `to_bmp` (`BMP`), `to_ico` (`ICO`).

- [ ] **Step 1: Write failing tests in `tests/test_image_converter.py`**
  Test using real Pillow-generated test images in `tmp_path`:
  - `test_jpg_to_psd_and_psd_back_to_png`: converts a real RGB `.jpg` → `.psd` (verifies PSD header `8BPS`), then converts that `.psd` → `.png` (verifies readable PNG with matching dimensions).
  - `test_compress_heavy_png_to_light_jpg`: converts a 2000×1500 PNG with `compress_image`, verifies output `.jpg` exists, max edge ≤ 1920px, smaller size.
  - `test_multi_images_merge_to_single_pdf`: converts 3 PNGs with `to_pdf` (`multi_merge=True`), verifies 1 output `.pdf` with 3 pages via `fitz.open`.

- [ ] **Step 2: Run tests to verify they fail**
  Run: `pytest tests/test_image_converter.py -v`
  Expected: FAIL

- [ ] **Step 3: Implement `caki/converters/image.py`**
  Register `pillow_heif.register_heif_opener()`, use `pytoshop` to write valid RGB/RGBA `.psd` files from Pillow images, `psd_tools.PSDImage.open().composite()` to read `.psd`, Pillow for raster conversions & compression, and `PyMuPDF` for multi-image → single PDF.

- [ ] **Step 4: Run tests to verify they pass & commit**
  Run: `pytest tests/test_image_converter.py -v`
  Expected: PASS

---

### Task 4: PDF & Document Converter

**Files:**
- Create: `caki/converters/pdf_doc.py`
- Test: `tests/test_pdf_doc_converter.py`

**Interfaces:**
- Consumes: `caki/converters/base.py`, `caki/paths.py`, `caki/tools.py`.
- Produces: `PdfDocConverter(Converter)` handling `.pdf`, `.docx`, `.xlsx`, `.pptx`, `.txt`, `.md`, `.html`, `.htm`.
  - PDF Actions: `pdf_compress` (`Sıkıştır`), `pdf_to_png` (`PNG`), `pdf_to_jpg` (`JPG`), `pdf_split` (`Sayfa Ayır`), `pdf_merge` (`Tek PDF` when >1 PDF selected), `pdf_to_txt` (`TXT`), `pdf_to_svg` (`SVG`).
  - Document Actions: `doc_to_pdf` (`PDF`), `md_to_html` (`HTML`), `doc_to_txt` (`TXT`).

- [ ] **Step 1: Write failing tests in `tests/test_pdf_doc_converter.py`**
  Create a real 3-page PDF in `tmp_path` via `fitz`:
  - `test_pdf_to_png_writes_into_sayfalar_subfolder`: verifies outputs land in `<stem>_sayfalar/` with 3 PNG files and `result.output_dir == <stem>_sayfalar`.
  - `test_pdf_split_writes_individual_pdfs_into_subfolder`: verifies 3 separate 1-page PDFs in `<stem>_sayfalar/`.
  - `test_pdf_merge_combines_multiple_pdfs`: merges two 2-page PDFs into one 4-page PDF.
  - `test_pdf_compress_produces_valid_pdf`: verifies compressed PDF is readable and non-empty.
  - `test_markdown_to_pdf_offline`: converts a `.md` file with Turkish text to `.pdf` using `PyMuPDF` Story API without external tools.

- [ ] **Step 2: Run tests to verify they fail**
  Run: `pytest tests/test_pdf_doc_converter.py -v`
  Expected: FAIL

- [ ] **Step 3: Implement `caki/converters/pdf_doc.py`**
  Use `fitz` (PyMuPDF) for all PDF operations (150 DPI JPEG re-encoding + deflate/garbage=4 for `pdf_compress`, Story API for MD/HTML/TXT → PDF), and MS Word COM / LibreOffice headless subprocess for Office → PDF (returning a clear Turkish message if neither is installed).

- [ ] **Step 4: Run tests to verify they pass & commit**
  Run: `pytest tests/test_pdf_doc_converter.py -v`
  Expected: PASS

---

### Task 5: Media (Video/Audio + WhatsApp MP4) & 3D Mesh Converters

**Files:**
- Create: `caki/converters/media.py`
- Create: `caki/converters/mesh3d.py`
- Test: `tests/test_media_and_mesh.py`

**Interfaces:**
- Consumes: `caki/converters/base.py`, `caki/paths.py`, `caki/tools.py`.
- Produces:
  - `MediaConverter(Converter)` handling video (`.mp4`, `.mov`, `.mkv`, `.webm`, `.avi`, `.gif`) and audio (`.mp3`, `.wav`, `.flac`, `.ogg`, `.m4a`) with actions including `whatsapp_mp4` (`WhatsApp MP4`), `to_mp4`, `to_gif`, `to_mp3`, `to_wav`, `to_webm`, `to_mov`, `to_mkv`, `to_flac`, `to_m4a`, `to_ogg`.
  - `Mesh3DConverter(Converter)` handling `.obj`, `.stl`, `.glb`, `.gltf`, `.ply`, `.dae`, `.3mf`.

- [ ] **Step 1: Write failing tests in `tests/test_media_and_mesh.py`**
  - `test_whatsapp_mp4_builds_valid_ffmpeg_command_and_runs` (using the locally installed FFmpeg on a generated 1-second synthetic testsrc clip in `tmp_path` to verify real end-to-end MP4 + `yuv420p` output).
  - `test_media_converter_missing_ffmpeg_returns_turkish_error`: passes `tools={"ffmpeg": ToolStatus(False, None)}` and asserts `result.success is False` and `"FFmpeg"` in `result.message`.
  - `test_mesh3d_obj_to_stl_and_glb`: creates a valid cube `.obj` in `tmp_path`, converts to `.stl` and `.glb`, verifies both reload cleanly via `trimesh.load`.

- [ ] **Step 2: Run tests to verify they fail**
  Run: `pytest tests/test_media_and_mesh.py -v`
  Expected: FAIL

- [ ] **Step 3: Implement `caki/converters/media.py` and `caki/converters/mesh3d.py`**
  - `media.py`: runs `ffmpeg` with `CREATE_NO_WINDOW` flag on Windows, UTF-8 safe args, WhatsApp MP4 preset (`-vf scale='min(1920,iw)':-2 -c:v libx264 -pix_fmt yuv420p -crf 28 -movflags +faststart -c:a aac -b:a 128k`).
  - `mesh3d.py`: loads with `trimesh.load(force="mesh")` / scene export, writes target format cleanly.

- [ ] **Step 4: Run tests to verify they pass & commit**
  Run: `pytest tests/test_media_and_mesh.py -v`
  Expected: PASS

---

### Task 6: CAD Converter (DXF ↔ DWG, DWG Downgrade, AutoCAD `accoreconsole.exe` + `ezdxf` Fallback)

**Files:**
- Create: `caki/converters/cad.py`
- Test: `tests/test_cad_converter.py`

**Interfaces:**
- Consumes: `caki/converters/base.py`, `caki/paths.py`, `caki/tools.py`.
- Produces: `CadConverter(Converter)` handling `.dxf` and `.dwg`.
  - Actions for `.dxf`: `to_dwg` (`DWG`), `cad_to_pdf` (`PDF`), `cad_to_png` (`PNG`), `cad_to_svg` (`SVG`), `to_dwg_2013` (`DWG 2013`), `to_dwg_2010` (`DWG 2010`).
  - Actions for `.dwg`: `to_dxf` (`DXF`), `cad_to_pdf` (`PDF`), `cad_to_png` (`PNG`), `to_dwg_2013` (`DWG 2013`), `to_dwg_2010` (`DWG 2010`), `cad_to_svg` (`SVG`).

- [ ] **Step 1: Write failing tests in `tests/test_cad_converter.py`**
  - `test_dxf_to_pdf_and_svg_ezdxf_fallback_with_turkish_path`: creates a real `.dxf` with `ezdxf` at `tmp_path / "Kesit Şema.dxf"`, runs `cad_to_pdf` and `cad_to_svg` with AutoCAD unavailable, verifies non-empty PDF/SVG outputs.
  - `test_oda_missing_returns_clear_turkish_error_and_cleans_temp`: runs `to_dwg` with `oda` unavailable, verifies `result.success is False`, `"ODA File Converter"` in `result.message`, no temp dirs left behind.
  - `test_oda_command_invocation_mocked`: mocks subprocess for `ODAFileConverter`, verifies exact CLI args `[oda_path, src_dir, out_dir, "ACAD2018", "DWG", "0", "1", filename]` and output copy to unique path.
  - `test_autocad_accoreconsole_script_generation_mocked`: verifies generated `.scr` plot script targets active Paper Space / Layout with CTB plot styles preserved when `accoreconsole.exe` is available.

- [ ] **Step 2: Run tests to verify they fail**
  Run: `pytest tests/test_cad_converter.py -v`
  Expected: FAIL

- [ ] **Step 3: Implement `caki/converters/cad.py`**
  - `ODAFileConverter` wrapper using isolated `tempfile.TemporaryDirectory()` (always cleaned up in `finally:`) so only the target file is converted.
  - `accoreconsole.exe` wrapper generating a temporary `.scr` plot script (`-PLOT` with `DWG To PDF.pc3` / `PublishToWeb PNG.pc3`, preserving layout & CTB), falling back to `ezdxf` (`matplotlib` / `PyMuPDF` backend) when AutoCAD is absent.

- [ ] **Step 4: Run tests to verify they pass & commit**
  Run: `pytest tests/test_cad_converter.py -v`
  Expected: PASS

---

### Task 7: Windows Platform Layer (Explorer Selection, Foreground-Guarded Hybrid Hotkey, Clipboard, HKCU Context Menu)

**Files:**
- Create: `caki/platform/__init__.py`
- Create: `caki/platform/windows.py`
- Create: `caki/platform/hotkey.py`
- Test: `tests/test_platform_windows.py`

**Interfaces:**
- Consumes: `pywin32`, `ctypes`, `PySide6.QtCore`, `PySide6.QtGui`.
- Produces:
  - `is_explorer_or_desktop_foreground() -> bool` in `caki/platform/windows.py`
  - `get_selected_explorer_files() -> list[Path]` in `caki/platform/windows.py`
  - `copy_files_to_clipboard(paths: list[Path]) -> bool` and `copy_image_to_clipboard(path: Path) -> bool` in `caki/platform/windows.py`
  - `register_context_menu(command: str) -> None`, `unregister_context_menu() -> None`, `is_context_menu_registered() -> bool` in `caki/platform/windows.py`
  - `set_startup_enabled(enabled: bool, command: str) -> None`, `is_startup_enabled() -> bool` in `caki/platform/windows.py`
  - `HybridHotkeyListener(QObject)` in `caki/platform/hotkey.py` emitting `pressed_in_explorer()`, `released(hold_ms: int)` and parsing shortcuts like `"Alt+Q"`.

- [ ] **Step 1: Write failing tests in `tests/test_platform_windows.py`**
  - `test_foreground_guard_allows_only_explorer_and_desktop`: unit-tests class-name filter (`CabinetWClass`, `Progman`, `WorkerW` → `True`; `3DSMAX`, `AfxMDIFrame140u`, `Photoshop` → `False`).
  - `test_hotkey_parser_and_hold_threshold`: parses `"Alt+Q"` into modifier + VK code; verifies `< 250 ms` classifies as `"click"` mode and `>= 250 ms` classifies as `"hold"` mode.
  - `test_context_menu_command_format`: verifies registry command targets `HKCU\Software\Classes\*\shell\CakiConvert\command` with `"%1"`.

- [ ] **Step 2: Run tests to verify they fail**
  Run: `pytest tests/test_platform_windows.py -v`
  Expected: FAIL

- [ ] **Step 3: Implement `caki/platform/windows.py` and `caki/platform/hotkey.py`**
  - Foreground window class check via `user32.GetForegroundWindow` + `GetClassNameW`.
  - Explorer selection via `win32com.client.Dispatch("Shell.Application")` matching foreground HWND (plus Desktop shell view fallback).
  - Low-level keyboard hook (`WH_KEYBOARD_LL` via `ctypes`) that checks `is_explorer_or_desktop_foreground()` BEFORE consuming the hotkey, measures hold duration on key-up, and emits Qt signals safely onto the main thread.
  - `CF_HDROP` clipboard helper + `QImage` clipboard helper; `winreg` HKCU context menu & Run startup helpers.

- [ ] **Step 4: Run tests to verify they pass & commit**
  Run: `pytest tests/test_platform_windows.py -v`
  Expected: PASS

---

### Task 8: Background Worker Queue & Single-Instance IPC (with 150 ms Debounce)

**Files:**
- Create: `caki/worker.py`
- Create: `caki/ipc.py`
- Test: `tests/test_worker_and_ipc.py`

**Interfaces:**
- Consumes: `caki/converters/registry.py`, `caki/config.py`, `caki/tools.py`.
- Produces:
  - `ConversionWorkerManager(QObject)` in `caki/worker.py` with `submit(req: ConversionRequest)`, signals `job_started(str)`, `job_finished(ConversionResult, ConversionRequest)`.
  - `SingleInstanceIPC(QObject)` in `caki/ipc.py` with `try_send_to_running(paths: list[str]) -> bool`, `start_server() -> bool`, signal `files_received(list[Path])` (debounced by 150 ms).

- [ ] **Step 1: Write failing tests in `tests/test_worker_and_ipc.py`**
  - `test_ipc_debounces_multi_file_storm_into_single_signal` (using `qtbot`): starts server, sends 5 rapid client connections with Turkish file paths within 30 ms, asserts `files_received` fires **once** with all 5 `Path` objects.
  - `test_worker_manager_runs_conversion_off_main_thread` (using `qtbot`): submits a stub conversion, verifies `job_finished` emits with `success=True`.

- [ ] **Step 2: Run tests to verify they fail**
  Run: `pytest tests/test_worker_and_ipc.py -v`
  Expected: FAIL

- [ ] **Step 3: Implement `caki/worker.py` and `caki/ipc.py`**
  - `QThreadPool` + `QRunnable` wrapper emitting thread-safe Qt signals.
  - `QLocalServer`/`QLocalSocket` using UTF-8 JSON payloads and a `QTimer(150ms, singleShot=True)` accumulator.

- [ ] **Step 4: Run tests to verify they pass & commit**
  Run: `pytest tests/test_worker_and_ipc.py -v`
  Expected: PASS

---

### Task 9: Radial Wheel UI, Overflow Quick-Picker, System Tray, Settings & App Entrypoint

**Files:**
- Create: `caki/ui/__init__.py`
- Create: `caki/ui/wheel.py`
- Create: `caki/ui/quick_picker.py`
- Create: `caki/ui/dropzone.py`
- Create: `caki/ui/tray.py`
- Create: `caki/ui/settings.py`
- Create: `caki/app.py`
- Create: `caki/__main__.py`
- Create: `caki.spec`
- Test: `tests/test_ui_wheel_and_tray.py`

**Interfaces:**
- Consumes: All previous tasks (`config`, `tools`, `registry`, `converters/*`, `platform/*`, `worker`, `ipc`).
- Produces: Complete runnable app (`python -m caki`) and PyInstaller build spec (`caki.spec`).

- [ ] **Step 1: Write failing tests in `tests/test_ui_wheel_and_tray.py`**
  - `test_radial_wheel_slice_geometry_and_center_cancel` (using `qtbot`): opens `RadialWheel` with 6 slices + overflow, verifies cursor in center circle returns `None` (cancel), cursor at each slice angle returns the matching `ConversionAction`, and `Esc` closes without emitting `action_selected`.
  - `test_quick_picker_filters_turkish_and_format_names` (using `qtbot`): opens `QuickPicker` with overflow actions, types `"wav"`, asserts only `WAV` remains visible and pressing Enter emits `action_selected`.
  - `test_app_registry_registers_all_5_converter_categories`: verifies `build_default_registry()` handles `.dxf`, `.dwg`, `.jpg`, `.psd`, `.pdf`, `.mp4`, `.mp3`, `.obj`, `.stl`, `.glb`.

- [ ] **Step 2: Run tests to verify they fail**
  Run: `pytest tests/test_ui_wheel_and_tray.py -v`
  Expected: FAIL

- [ ] **Step 3: Implement UI modules, `caki/app.py`, `caki/__main__.py`, and `caki.spec`**
  - `wheel.py`: Frameless, translucent, `WindowStaysOnTopHint | Tool`, dark glassmorphic ring with crisp hover sector highlight, center summary & cancel zone, supports both `mode="click"` and `mode="hold"` (with `complete_hold_selection()` on key release).
  - `quick_picker.py`: Compact dark searchable popup at cursor for the 8th `"Diğer..."` slice.
  - `dropzone.py`: Small floating drag-and-drop pocket window accessible from the tray.
  - `tray.py`: Programmatically drawn Çakı knife/wheel icon, recent 10 conversions submenu ("Klasörde Aç" + "Panoya Kopyala"), "Sürükle-Bırak Cebi", "Ayarlar", "Çıkış", and toast notifications.
  - `settings.py`: Turkish tabbed Settings dialog (Genel & Kısayol, CAD & Kalite, Harici Araçlar with live status badges + download links + browse buttons, Sağ Tık & Başlangıç).
  - `app.py` & `__main__.py`: Wires single-instance IPC, registry (all 5 converters), hotkey listener, wheel, worker, clipboard auto-copy, and tray.

- [ ] **Step 4: Run full test suite & smoke-test launch**
  Run: `pytest -v`
  Expected: All tests PASS.
  Run: `python -c "from caki.app import build_default_registry; r = build_default_registry(); print(len(r.converters))"`
  Expected: `5`

- [ ] **Step 5: Commit**
  Commit all files to git repo in `C:\Users\cebba\.gemini\antigravity\scratch\caki`.
