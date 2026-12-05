import os
from pathlib import Path

# ==========================================
# Application Identity & Brand Constants
# ==========================================
APP_ID = "DataSorter"
APP_NAME = "DataSorter"
APP_DISPLAY_NAME = "データ仕分け"
APP_TITLE = "データ仕分けツール - DataSorter"
WINDOW_TITLE = APP_TITLE

APP_VERSION = "1.0.0"
APP_AUTHOR = "sam-hat-86"
APP_COMPANY = "sam-hat-86"
APP_COPYRIGHT = "Copyright (C) 2026 sam-hat-86. All rights reserved."
START_MENU_GROUP = "sam-hat-86\\データ仕分け"

# ==========================================
# Windows Single Instance Mutex Constants
# ==========================================
MUTEX_NAME = "Global\\DataSorter_SingleInstance_Mutex_E6B5A18C"
MUTEX_ALERT_TITLE = "二重起動防止"
MUTEX_ALREADY_RUNNING_MSG = f"{APP_NAME} は既に起動しています。\n起動中のウィンドウを前面に表示しました。"

# ==========================================
# Logging Constants
# ==========================================
LOGGER_NAME = "DataSorter"

# ==========================================
# Storage & Configuration Paths
# ==========================================
CONFIG_DIR_NAME = "DataSorter"
LEGACY_CONFIG_DIR_NAME = "FileSorter"

ENV_DATA_DIR = "DATASORTER_DATA_DIR"
LEGACY_ENV_DATA_DIR = "FILESORTER_DATA_DIR"

# ==========================================
# File System & Sorter Defaults
# ==========================================
DEFAULT_TRASH_DIR_NAME = "DataSorter.trash"
LEGACY_TRASH_DIR_NAME = "FileSorter.trash"

# Default configuration dictionary
DEFAULT_CONFIG = {
    "source_dir": "",
    "recursive": False,
    "sort_by": "name_asc",      # name_asc, name_desc, mtime_desc, mtime_asc, size_desc, size_asc
    "filter_type": "all",       # all, pdf, image
    "sort_mode": "move",        # move, copy
    "active_preset": "default",
    "destinations": ["", "", "", ""],  # 初期4個
    "presets": {
        "default": {
            "name": "デフォルト",
            "destinations": ["", "", "", ""]
        }
    }
}
