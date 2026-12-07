import sys
from pathlib import Path
from typing import List, Optional

# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.constants import (
    APP_NAME,
    APP_DISPLAY_NAME,
    APP_TITLE,
    APP_VERSION,
    APP_AUTHOR,
    APP_COMPANY,
    APP_COPYRIGHT,
)

# Directories & Key Files
SRC_DIR = PROJECT_ROOT / "src"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
FRONTEND_DIST_DIR = FRONTEND_DIR / "dist"
ASSETS_DIR = PROJECT_ROOT / "assets"
DIST_DIR = PROJECT_ROOT / "dist"
INSTALLER_OUT_DIR = DIST_DIR / "installer"

MAIN_ENTRY = SRC_DIR / "main.py"
ICON_FILE = ASSETS_DIR / "icon.ico"
ICON_GENERATOR = PROJECT_ROOT / "scripts" / "make_icon.py"
INSTALLER_ISS = PROJECT_ROOT / "installer.iss"

# Version-Tracked Files
CONSTANTS_PY = SRC_DIR / "constants.py"
CONSTANTS_TS = FRONTEND_DIR / "src" / "constants.ts"
PACKAGE_JSON = FRONTEND_DIR / "package.json"
INDEX_HTML = FRONTEND_DIR / "index.html"

# Output Artifact Names
EXE_FILENAME = f"{APP_NAME}.exe"
SETUP_FILENAME = f"{APP_NAME}_Setup.exe"
MANIFEST_FILENAME = "build_manifest.json"
SHA256_FILENAME = "SHA256SUMS.txt"

# Common Inno Setup (ISCC.exe) Search Paths on Windows
ISCC_SEARCH_PATHS: List[Path] = [
    Path(r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe"),
    Path(r"C:\Program Files\Inno Setup 6\ISCC.exe"),
    Path.home() / "AppData" / "Local" / "Programs" / "Inno Setup 6" / "ISCC.exe",
]


# Nuitka Optimization & Exclusion Lists
NUITKA_NOFOLLOW_MODULES: List[str] = [
    # Heavy external libraries not used by DataSorter
    "pandas",
    "numpy",
    "openpyxl",
    "et_xmlfile",
    "fastapi",
    "starlette",
    "uvicorn",
    "anyio",
    "httpx",
    "httpcore",
    "pydantic",
    "pydantic_core",
    "customtkinter",
    "darkdetect",
    "reportlab",
    "qrcode",
    "jinja2",
    "markupsafe",
    "opentelemetry",
    # Bloat PDF library (pypdfium2 is used instead for fast & compact PDF rendering)
    "pymupdf",
    "fitz",
    # Unused GUI platforms & toolkit bindings
    "tkinter",
    "_tkinter",
    "Tkinter",
    "PyQt5",
    "PyQt6",
    "PySide2",
    "PySide6",
    "wx",
    # Standard library bloat
    "unittest",
    "test",
    "tests",
    "pydoc",
    "doctest",
    "sqlite3",
    "_sqlite3",
    "turtle",
    "idlelib",
    "distutils",
    "venv",
    "curses",
    "xmlrpc",
    "lib2to3",
]


def find_iscc_executable() -> Optional[Path]:
    """Locate Inno Setup 6 compiler (ISCC.exe) on Windows."""
    import shutil
    in_path = shutil.which("ISCC") or shutil.which("ISCC.exe")
    if in_path:
        return Path(in_path)
    for candidate in ISCC_SEARCH_PATHS:
        if candidate.exists():
            return candidate
    return None


def get_python_executable() -> str:
    """Return virtualenv python executable if present, else current sys.executable."""
    for venv_dir in ("venv", ".venv"):
        venv_py = PROJECT_ROOT / venv_dir / "Scripts" / "python.exe"
        if venv_py.exists():
            return str(venv_py)
    return sys.executable
