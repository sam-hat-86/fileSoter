import os
import sys
import tempfile
from pathlib import Path

# Ensure project root and src directory are in sys.path
_src_dir = Path(__file__).resolve().parent
_project_root = _src_dir.parent
for _p in [str(_project_root), str(_src_dir)]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

import webview

try:
    from .constants import APP_TITLE, APP_NAME
    from .api import AppAPI
    from .mutex import SingleInstanceMutex
    from .logger import logger
except (ImportError, ValueError):
    from constants import APP_TITLE, APP_NAME
    from api import AppAPI
    from mutex import SingleInstanceMutex
    from logger import logger

def find_frontend_html() -> Path | None:
    """Find frontend entry HTML across all runtime environments (source, Nuitka onefile, standalone)."""
    candidates: list[Path] = []

    # 1. Nuitka onefile extracted directory
    if "NUITKA_ONEFILE_DIRECTORY" in os.environ:
        candidates.append(Path(os.environ["NUITKA_ONEFILE_DIRECTORY"]))

    # 2. PyInstaller onefile temporary directory
    if hasattr(sys, "_MEIPASS"):
        candidates.append(Path(getattr(sys, "_MEIPASS")))

    # 3. Directory of __file__ and its parents
    cur = Path(__file__).resolve()
    candidates.append(cur.parent)  # e.g. <onefile>/src or <onefile>
    candidates.append(cur.parent.parent)  # e.g. <onefile> or project_root

    # 4. Directory next to executable
    exe_dir = Path(sys.executable).parent
    candidates.append(exe_dir)

    subpaths = [
        Path("frontend") / "dist" / "index.html",
        Path("dist") / "index.html",
        Path("index.html"),
        Path("frontend") / "index.html",
    ]

    for base in candidates:
        for sub in subpaths:
            candidate_file = base / sub
            if candidate_file.is_file():
                logger.info(f"Frontend entry HTML found: {candidate_file}")
                return candidate_file

    logger.error(f"Frontend entry HTML not found! Searched base dirs: {candidates}")
    return None


def main():
    # 1. Single Instance Mutex check
    single_instance = SingleInstanceMutex()
    if not single_instance.acquire():
        sys.exit(0)

    logger.info(f"Starting {APP_NAME}...")

    entry_html_path = find_frontend_html()
    if entry_html_path:
        entry_html = str(entry_html_path.resolve())
    else:
        fallback_file = Path(tempfile.gettempdir()) / "datasorter_fallback.html"
        fallback_file.write_text(
            "<!DOCTYPE html><html><body><h2>Frontend not built yet. Run npm run build.</h2></body></html>",
            encoding="utf-8",
        )
        entry_html = str(fallback_file.resolve())

    api = AppAPI()

    window = webview.create_window(
        title=APP_TITLE,
        url=entry_html,
        js_api=api,
        width=1320,
        height=860,
        min_size=(960, 600),
        maximized=True,
        background_color="#0f172a"
    )
    if window:
        api.set_window(window)

        def on_closing():
            try:
                logger.info("Application closing. Flushing pending trash...")
                api.sorter.flush_pending_trash()
            except Exception as e:
                logger.error(f"Error on closing: {e}")
            finally:
                single_instance.release()

        window.events.closing += on_closing

    # Start pywebview
    webview.start(debug=False, http_server=True)

if __name__ == "__main__":
    main()
