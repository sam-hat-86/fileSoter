import copy
import json
import os
import shutil
from pathlib import Path
from typing import Any, Dict, List

try:
    from .constants import (
        DEFAULT_CONFIG,
        CONFIG_DIR_NAME,
        LEGACY_CONFIG_DIR_NAME,
        ENV_DATA_DIR,
        LEGACY_ENV_DATA_DIR,
    )
except (ImportError, ValueError):
    from constants import (
        DEFAULT_CONFIG,
        CONFIG_DIR_NAME,
        LEGACY_CONFIG_DIR_NAME,
        ENV_DATA_DIR,
        LEGACY_ENV_DATA_DIR,
    )

def _normalize_destinations(dests: Any) -> List[str]:
    if not isinstance(dests, list):
        dests = ["", "", "", ""]
    norm = [str(d) for d in dests][:10]
    while len(norm) < 4:
        norm.append("")
    return norm

def _normalize_sort_mode(mode: Any) -> str:
    return "copy" if mode == "copy" else "move"

def get_config_dir() -> Path:
    # 1. Custom env var for testing / portability
    env_dir = os.getenv(ENV_DATA_DIR) or os.getenv(LEGACY_ENV_DATA_DIR)
    if env_dir:
        p = Path(env_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    # 2. Try APPDATA
    appdata = os.getenv("APPDATA")
    if appdata:
        try:
            config_dir = Path(appdata) / CONFIG_DIR_NAME
            legacy_dir = Path(appdata) / LEGACY_CONFIG_DIR_NAME

            # 自動引き継ぎ: 新フォルダが存在せず旧フォルダがある場合、旧フォルダから設定を引き継ぐ
            if not config_dir.exists() and legacy_dir.exists():
                try:
                    shutil.copytree(legacy_dir, config_dir, dirs_exist_ok=True)
                except Exception:
                    pass

            config_dir.mkdir(parents=True, exist_ok=True)
            return config_dir
        except Exception:
            pass

    # 3. Fallback to local directory
    local_dir = Path(__file__).resolve().parent.parent / f".{CONFIG_DIR_NAME.lower()}"
    legacy_local = Path(__file__).resolve().parent.parent / f".{LEGACY_CONFIG_DIR_NAME.lower()}"
    if not local_dir.exists() and legacy_local.exists():
        try:
            shutil.copytree(legacy_local, local_dir, dirs_exist_ok=True)
        except Exception:
            pass
    local_dir.mkdir(parents=True, exist_ok=True)
    return local_dir

def get_config_file_path() -> Path:
    return get_config_dir() / "config.json"

def load_config() -> Dict[str, Any]:
    file_path = get_config_file_path()
    if not file_path.exists():
        return copy.deepcopy(DEFAULT_CONFIG)
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            config = copy.deepcopy(DEFAULT_CONFIG)
            config.update(data)
            config["destinations"] = _normalize_destinations(config.get("destinations"))
            config["sort_mode"] = _normalize_sort_mode(config.get("sort_mode"))

            # Ensure presets dict is valid
            presets = config.get("presets")
            if not isinstance(presets, dict) or not presets:
                config["presets"] = {
                    "default": {
                        "name": "デフォルト",
                        "destinations": copy.deepcopy(config["destinations"])
                    }
                }
            else:
                for k, v in list(presets.items()):
                    if isinstance(v, dict):
                        v["destinations"] = _normalize_destinations(v.get("destinations"))
            
            if config.get("active_preset") not in config["presets"]:
                config["active_preset"] = list(config["presets"].keys())[0]

            return config
    except Exception as e:
        print(f"Error loading config: {e}")
        return copy.deepcopy(DEFAULT_CONFIG)

def save_config(config_data: Dict[str, Any]) -> bool:
    try:
        file_path = get_config_file_path()
        file_path.parent.mkdir(parents=True, exist_ok=True)

        current = load_config()
        current.update(config_data)
        if "destinations" in current:
            current["destinations"] = _normalize_destinations(current["destinations"])
        current["sort_mode"] = _normalize_sort_mode(current.get("sort_mode"))

        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(current, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        print(f"Error saving config: {e}")
        return False
