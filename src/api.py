import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
import webview

try:
    from webview.dom import _dnd_state
except Exception:
    _dnd_state = {"num_listeners": 0, "paths": []}

try:
    from .constants import (
        APP_NAME,
        APP_DISPLAY_NAME,
        APP_TITLE,
        APP_VERSION,
        APP_AUTHOR,
        APP_COPYRIGHT,
    )
    from .config import load_config, save_config, get_config_dir
    from .sorter import DataSorter, FileSorter
    from .preview import PreviewManager
    from .logger import logger
    from .history_log import history_logger
except (ImportError, ValueError):
    from constants import (
        APP_NAME,
        APP_DISPLAY_NAME,
        APP_TITLE,
        APP_VERSION,
        APP_AUTHOR,
        APP_COPYRIGHT,
    )
    from config import load_config, save_config, get_config_dir
    from sorter import DataSorter, FileSorter
    from preview import PreviewManager
    from logger import logger
    from history_log import history_logger


class AppAPI:
    def __init__(self):
        self._window: Optional[webview.Window] = None
        self.sorter = DataSorter()
        self.preview_mgr = PreviewManager()
        self.config = load_config()
        self.current_page: int = 0

    def set_window(self, window: Optional[webview.Window]):
        self._window = window
        try:
            # Enable WebView2 native file path capture on Drag & Drop
            _dnd_state["num_listeners"] = max(1, _dnd_state.get("num_listeners", 0))
        except Exception:
            pass

    def get_app_info(self) -> Dict[str, Any]:
        """Return commercial product metadata and active paths."""
        return {
            "app_name": APP_NAME,
            "display_name": APP_DISPLAY_NAME,
            "title": APP_TITLE,
            "version": APP_VERSION,
            "author": APP_AUTHOR,
            "copyright": APP_COPYRIGHT,
            "config_dir": str(get_config_dir()),
        }

    def open_config_folder(self) -> Dict[str, Any]:
        """Open configuration and log directory in Windows Explorer."""
        try:
            cfg_dir = get_config_dir()
            cfg_dir.mkdir(parents=True, exist_ok=True)
            if hasattr(os, "startfile"):
                os.startfile(str(cfg_dir))  # type: ignore
            else:
                subprocess.Popen(["explorer", str(cfg_dir)])
            return {"success": True, "message": "設定・ログフォルダを開きました", "path": str(cfg_dir)}
        except Exception as e:
            logger.error(f"Error opening config folder: {e}")
            return {"success": False, "message": f"設定フォルダを開けませんでした: {e}"}

    def get_log_analytics(self) -> Dict[str, Any]:
        """Get aggregated analytics from history log."""
        return history_logger.get_analytics()

    def export_csv_log(self) -> Dict[str, Any]:
        """Export activity log to CSV string."""
        csv_data = history_logger.export_csv()
        return {"success": True, "csv": csv_data}

    def clear_activity_log(self) -> Dict[str, Any]:
        """Clear all recorded activity logs."""
        ok = history_logger.clear_logs()
        return {"success": ok}

    def select_folder(self, title: str = "フォルダを選択") -> Optional[str]:
        """Open Windows native folder selection dialog."""
        if not self._window:
            return None
        folder_dialog_type = getattr(webview.FileDialog, "FOLDER", getattr(webview, "FOLDER_DIALOG", 20))
        result = self._window.create_file_dialog(
            folder_dialog_type,  # type: ignore
            directory=self.config.get("source_dir", "") or str(Path.home())
        )
        if result and len(result) > 0:
            return result[0]
        return None

    def get_init_data(self) -> Dict[str, Any]:
        """Return initial settings and auto-load if previous folder exists."""
        cfg = self.config
        source_dir = cfg.get("source_dir", "")
        recursive = cfg.get("recursive", False)
        destinations = cfg.get("destinations", ["", "", "", ""])
        sort_by = cfg.get("sort_by", "name_asc")
        filter_type = cfg.get("filter_type", "all")
        sort_mode = cfg.get("sort_mode", "move")

        state = {
            "config": {
                "source_dir": source_dir,
                "recursive": recursive,
                "destinations": destinations,
                "sort_by": sort_by,
                "filter_type": filter_type,
                "sort_mode": sort_mode,
                "active_preset": cfg.get("active_preset", "default"),
                "presets": cfg.get("presets", {})
            },
            "file_state": None,
            "message": ""
        }

        # Auto-load previous directory if it exists
        if source_dir and Path(source_dir).exists():
            self.sorter.scan_directory(
                source_dir,
                recursive=recursive,
                exclude_dirs=destinations,
                sort_by=sort_by,
                filter_type=filter_type
            )
            state["file_state"] = self._build_current_state(fast_preview=False)
            state["message"] = f"前回のフォルダから {len(self.sorter.files)} 件を読み込みました"
            self.preview_mgr.prefetch_around(self.sorter.files, self.sorter.current_index)

        return state

    def load_source(self, source_dir: str, recursive: bool) -> Dict[str, Any]:
        """Scan directory and update config."""
        self.config["source_dir"] = source_dir
        self.config["recursive"] = recursive
        save_config(self.config)

        self.preview_mgr.clear_cache()
        self.current_page = 0
        total = self.sorter.scan_directory(
            source_dir,
            recursive=recursive,
            exclude_dirs=self.config.get("destinations", []),
            sort_by=self.config.get("sort_by", "name_asc"),
            filter_type=self.config.get("filter_type", "all")
        )
        logger.info(f"Loaded source directory: {source_dir} (recursive={recursive}, total={total})")
        state = self._build_current_state(fast_preview=False)
        self.preview_mgr.prefetch_around(self.sorter.files, self.sorter.current_index)
        return {
            "success": True,
            "total": total,
            "file_state": state,
            "message": f"{total} 件のファイルを読み込みました"
        }

    def toggle_recursive(self, recursive: bool) -> Dict[str, Any]:
        """Toggle recursive mode and re-scan current source directory."""
        source_dir = self.config.get("source_dir", "")
        if not source_dir:
            return {"success": False, "message": "元フォルダが選択されていません"}
        return self.load_source(source_dir, recursive)

    def set_sort_and_filter(self, sort_by: str, filter_type: str) -> Dict[str, Any]:
        """Update sort order and extension filter without clearing undo history."""
        self.config["sort_by"] = sort_by
        self.config["filter_type"] = filter_type
        save_config(self.config)

        self.current_page = 0
        total = self.sorter.apply_sort_and_filter(sort_by=sort_by, filter_type=filter_type)
        state = self._build_current_state(fast_preview=True)
        self.preview_mgr.prefetch_around(self.sorter.files, self.sorter.current_index)
        return {
            "success": True,
            "total": total,
            "file_state": state,
            "message": f"表示順・フィルタを更新しました ({total} 件)"
        }

    def set_sort_mode(self, sort_mode: str) -> Dict[str, Any]:
        """Switch sort mode between 'move' and 'copy' and persist in config."""
        normalized = "copy" if sort_mode == "copy" else "move"
        self.config["sort_mode"] = normalized
        save_config(self.config)
        label = "コピー保存" if normalized == "copy" else "移動"
        logger.info(f"Sort mode changed to: {normalized}")
        return {
            "success": True,
            "sort_mode": normalized,
            "message": f"仕分け方式を「{label}」に切り替えました"
        }

    # --- Preset Management (Manual Save as specified) ---
    def select_preset(self, preset_id: str) -> Dict[str, Any]:
        """Load destinations from a saved preset into active slots."""
        presets = self.config.get("presets", {})
        if preset_id not in presets:
            return {"success": False, "message": "指定されたプリセットが見つかりません"}

        preset_data = presets[preset_id]
        dests = list(preset_data.get("destinations", ["", "", "", ""]))
        self.config["active_preset"] = preset_id
        self.config["destinations"] = dests
        save_config(self.config)
        return {
            "success": True,
            "active_preset": preset_id,
            "destinations": dests,
            "presets": presets,
            "message": f"プリセット「{preset_data.get('name', preset_id)}」を読み込みました"
        }

    def save_preset(self, preset_id: str, name: str) -> Dict[str, Any]:
        """Explicitly save current destination slots to an existing or new preset."""
        clean_name = name.strip()
        if not clean_name:
            return {"success": False, "message": "プリセット名を入力してください"}

        presets = self.config.get("presets", {})
        if not preset_id:
            # Generate a unique key for new preset
            preset_id = f"preset_{int(time.time() * 1000)}"

        dests = list(self.config.get("destinations", ["", "", "", ""]))
        presets[preset_id] = {
            "name": clean_name,
            "destinations": dests
        }
        self.config["presets"] = presets
        self.config["active_preset"] = preset_id
        save_config(self.config)
        return {
            "success": True,
            "active_preset": preset_id,
            "presets": presets,
            "destinations": dests,
            "message": f"プリセット「{clean_name}」を保存しました"
        }

    def delete_preset(self, preset_id: str) -> Dict[str, Any]:
        """Delete a saved preset (except 'default')."""
        if preset_id == "default":
            return {"success": False, "message": "デフォルトプリセットは削除できません"}

        presets = self.config.get("presets", {})
        if preset_id not in presets:
            return {"success": False, "message": "プリセットが見つかりません"}

        deleted_name = presets[preset_id].get("name", preset_id)
        del presets[preset_id]
        self.config["presets"] = presets
        self.config["active_preset"] = "default"
        self.config["destinations"] = list(presets["default"]["destinations"])
        save_config(self.config)
        return {
            "success": True,
            "active_preset": "default",
            "presets": presets,
            "destinations": self.config["destinations"],
            "message": f"プリセット「{deleted_name}」を削除しました"
        }

    # --- Destination Slots ---
    def set_slot_destination(self, slot_index: int, dest_dir: str) -> Dict[str, Any]:
        """Set folder path for a specific slot (does not auto-overwrite preset)."""
        dests = list(self.config.get("destinations", []))
        while len(dests) <= slot_index:
            dests.append("")
        dests[slot_index] = dest_dir
        self.config["destinations"] = dests
        save_config(self.config)
        return {
            "success": True,
            "destinations": dests,
            "message": f"スロット {self._slot_display_name(slot_index)} の仕分け先を設定しました"
        }

    def pick_and_set_slot(self, slot_index: int) -> Dict[str, Any]:
        """Open folder dialog and set slot destination."""
        folder = self.select_folder(f"スロット {self._slot_display_name(slot_index)} の仕分け先を選択")
        if folder:
            return self.set_slot_destination(slot_index, folder)
        return {"success": False, "destinations": self.config.get("destinations", [])}

    def add_slot(self) -> Dict[str, Any]:
        """Add a new destination slot (up to 10)."""
        dests = list(self.config.get("destinations", []))
        if len(dests) >= 10:
            return {"success": False, "message": "スロットは最大10個までです", "destinations": dests}
        dests.append("")
        self.config["destinations"] = dests
        save_config(self.config)
        return {"success": True, "destinations": dests}

    def remove_slot(self, slot_index: int) -> Dict[str, Any]:
        """Remove a slot (keep at least 4)."""
        dests = list(self.config.get("destinations", []))
        if len(dests) <= 4:
            return {"success": False, "message": "スロットは最低4個必要です", "destinations": dests}
        if 0 <= slot_index < len(dests):
            del dests[slot_index]
            self.config["destinations"] = dests
            save_config(self.config)
        return {"success": True, "destinations": dests}

    # --- File Operations ---
    def sort_to(self, slot_index: int) -> Dict[str, Any]:
        """Sort current file to the given slot."""
        dests = self.config.get("destinations", [])
        if slot_index < 0 or slot_index >= len(dests) or not dests[slot_index]:
            return {
                "success": False,
                "needs_dest": True,
                "slot_index": slot_index,
                "message": f"スロット {self._slot_display_name(slot_index)} に仕分け先フォルダが設定されていません。"
            }

        curr = self.sorter.current_file()
        curr_name = curr.name if curr else ""
        curr_path = str(curr.resolve()) if curr else ""

        dest_dir = dests[slot_index]
        sort_mode = self.config.get("sort_mode", "move")
        success, msg = self.sorter.sort_current(dest_dir, slot_index=slot_index, mode=sort_mode)
        self.current_page = 0
        if success:
            action_type = "copy" if sort_mode == "copy" else "sort"
            logger.info(f"Sorted ({action_type}) file to slot {slot_index + 1}: {msg}")
            history_logger.record_action(
                action_type=action_type,
                file_name=curr_name,
                src_path=curr_path,
                dest_path=dest_dir,
                slot_index=slot_index
            )
        else:
            logger.warning(f"Failed to sort file: {msg}")

        state = self._build_current_state(fast_preview=True)
        self.preview_mgr.prefetch_around(self.sorter.files, self.sorter.current_index)
        return {
            "success": success,
            "message": msg,
            "file_state": state
        }

    def trash_current(self) -> Dict[str, Any]:
        """Send current file to trash with undo support."""
        curr = self.sorter.current_file()
        curr_name = curr.name if curr else ""
        curr_path = str(curr.resolve()) if curr else ""

        success, msg = self.sorter.trash_current()
        self.current_page = 0
        if success:
            logger.info(f"Trashed file: {msg}")
            history_logger.record_action(
                action_type="trash",
                file_name=curr_name,
                src_path=curr_path
            )
        else:
            logger.warning(f"Failed to trash file: {msg}")

        state = self._build_current_state(fast_preview=True)
        self.preview_mgr.prefetch_around(self.sorter.files, self.sorter.current_index)
        return {
            "success": success,
            "message": msg,
            "file_state": state
        }

    def rename_current_file(self, new_stem: str) -> Dict[str, Any]:
        """Rename current file keeping its extension fixed."""
        ok, msg, new_path = self.sorter.rename_current(new_stem)
        state = self._build_current_state(fast_preview=True)
        return {
            "success": ok,
            "message": msg,
            "file_state": state
        }

    def reveal_in_explorer(self) -> Dict[str, Any]:
        """Reveal current file in Windows Explorer."""
        curr = self.sorter.current_file()
        if not curr or not curr.exists():
            return {"success": False, "message": "対象ファイルが見つかりません"}
        try:
            subprocess.Popen(["explorer", f"/select,{str(curr.resolve())}"])
            return {"success": True, "message": "エクスプローラーで表示しました"}
        except Exception as e:
            logger.error(f"Error revealing in explorer: {e}")
            return {"success": False, "message": f"エクスプローラー起動エラー: {e}"}

    def open_external(self) -> Dict[str, Any]:
        """Open current file in OS default application."""
        curr = self.sorter.current_file()
        if not curr or not curr.exists():
            return {"success": False, "message": "対象ファイルが見つかりません"}
        try:
            if hasattr(os, "startfile"):
                os.startfile(str(curr.resolve()))
            return {"success": True, "message": f"{curr.name} を外部アプリで開きました"}
        except Exception as e:
            logger.error(f"Error opening external app: {e}")
            return {"success": False, "message": f"外部アプリ起動エラー: {e}"}

    def consume_dropped_paths(self, target_type: str = "source", slot_index: int = -1, fallback_path: str = "") -> Dict[str, Any]:
        """Consume dropped file/folder paths captured by WebView2 Drag & Drop."""
        dropped_list = list(_dnd_state.get("paths", []))
        _dnd_state["paths"] = []

        chosen_path: Optional[Path] = None
        if dropped_list:
            # Each entry is (basename, full_path)
            raw_path = dropped_list[-1][1]
            if raw_path:
                chosen_path = Path(raw_path)
        elif fallback_path:
            chosen_path = Path(fallback_path)

        if not chosen_path or not chosen_path.exists():
            return {
                "success": False,
                "message": "ドロップされたフォルダのパスを取得できませんでした"
            }

        # If a file was dropped, use its parent directory
        target_dir = chosen_path if chosen_path.is_dir() else chosen_path.parent
        target_dir_str = str(target_dir.resolve())

        if target_type == "slot" and slot_index >= 0:
            return self.set_slot_destination(slot_index, target_dir_str)
        else:
            res = self.load_source(target_dir_str, self.config.get("recursive", False))
            res["source_dir"] = target_dir_str
            return res

    def undo(self) -> Dict[str, Any]:
        """Undo last sort, trash, or rename operation."""
        undo_res = self.sorter.undo()
        success = undo_res[0]
        msg = undo_res[1]
        undone_item = undo_res[2] if len(undo_res) > 2 else None

        self.current_page = 0
        if success and undone_item:
            logger.info(f"Undo operation: {msg}")
            if undone_item.action in ("move", "copy", "trash"):
                undone_action = "sort" if undone_item.action == "move" else undone_item.action
                history_logger.record_action(
                    action_type="undo",
                    file_name=undone_item.src_path.name,
                    src_path=str(undone_item.src_path),
                    dest_path=str(undone_item.actual_dest_path.parent) if undone_item.actual_dest_path else "",
                    slot_index=undone_item.slot_index,
                    undone_action=undone_action
                )
        else:
            logger.info(f"Undo not performed: {msg}")

        state = self._build_current_state(fast_preview=True)
        self.preview_mgr.prefetch_around(self.sorter.files, self.sorter.current_index)
        return {
            "success": success,
            "message": msg,
            "file_state": state
        }

    def skip_file(self) -> Dict[str, Any]:
        """Skip current file and move to next."""
        curr = self.sorter.current_file()
        if curr:
            history_logger.record_action(
                action_type="skip",
                file_name=curr.name,
                src_path=str(curr.resolve())
            )
        success = self.sorter.skip_file()
        self.current_page = 0
        state = self._build_current_state(fast_preview=True)
        self.preview_mgr.prefetch_around(self.sorter.files, self.sorter.current_index)
        return {
            "success": success,
            "message": "次のファイルへスキップしました" if success else "末尾のファイルです",
            "file_state": state
        }

    def next_file(self) -> Dict[str, Any]:
        """Move to next file."""
        success = self.sorter.next_file()
        self.current_page = 0
        state = self._build_current_state(fast_preview=True)
        self.preview_mgr.prefetch_around(self.sorter.files, self.sorter.current_index)
        return {
            "success": success,
            "message": "" if success else "末尾のファイルです",
            "file_state": state
        }

    def prev_file(self) -> Dict[str, Any]:
        """Move to previous file."""
        success = self.sorter.prev_file()
        self.current_page = 0
        state = self._build_current_state(fast_preview=True)
        self.preview_mgr.prefetch_around(self.sorter.files, self.sorter.current_index)
        return {
            "success": success,
            "message": "" if success else "先頭のファイルです",
            "file_state": state
        }

    def jump_to(self, index: int) -> Dict[str, Any]:
        """Jump to specific file index."""
        success = self.sorter.jump_to(index)
        self.current_page = 0
        state = self._build_current_state(fast_preview=True)
        self.preview_mgr.prefetch_around(self.sorter.files, self.sorter.current_index)
        return {
            "success": success,
            "file_state": state
        }

    def change_page(self, delta: int) -> Dict[str, Any]:
        """Change preview page for multi-page document."""
        curr = self.sorter.current_file()
        if not curr:
            return {"success": False, "message": "ファイルがありません"}

        total_pages = self.preview_mgr.get_page_count(curr)
        new_page = self.current_page + delta
        if 0 <= new_page < total_pages:
            self.current_page = new_page
            preview_url = self.preview_mgr.get_preview_data_url(curr, self.current_page, fast_only=False)
            return {
                "success": True,
                "current_page": self.current_page + 1,
                "total_pages": total_pages,
                "preview_url": preview_url,
                "preview_error": self.preview_mgr.get_last_error(curr)
            }
        return {"success": False, "current_page": self.current_page + 1, "total_pages": total_pages}

    # --- Async Non-Blocking Preview & Thumbnail Fetchers ---
    def fetch_current_preview(self) -> Dict[str, Any]:
        """Asynchronously render and return the main preview for the current file if not yet cached."""
        curr = self.sorter.current_file()
        if not curr:
            return {"success": False, "preview_url": None, "preview_error": None}

        total_pages = self.preview_mgr.get_page_count(curr, fast_only=False)
        self.current_page = max(0, min(self.current_page, total_pages - 1))
        preview_url = self.preview_mgr.get_preview_data_url(curr, self.current_page, max_dim=1600, fast_only=False)
        preview_error = self.preview_mgr.get_last_error(curr)

        return {
            "success": preview_url is not None,
            "file_path": str(curr.resolve()),
            "preview_url": preview_url,
            "preview_error": preview_error,
            "current_page": self.current_page + 1,
            "total_pages": total_pages
        }

    def fetch_thumbnails_chunk(self, indices: List[int]) -> Dict[str, Any]:
        """Render a small batch of thumbnails in memory and return {index: thumb_url}."""
        files = self.sorter.files
        total = len(files)
        result: Dict[str, Optional[str]] = {}
        for idx in indices[:6]:
            if 0 <= idx < total:
                fpath = files[idx]
                url = self.preview_mgr.get_thumbnail_data_url(fpath, size=140, fast_only=False)
                result[str(idx)] = url
        return {
            "success": True,
            "thumbnails": result
        }

    def _slot_display_name(self, index: int) -> str:
        if 0 <= index < 9:
            return str(index + 1)
        elif index == 9:
            return "0"
        return str(index + 1)

    def _build_current_state(self, fast_preview: bool = False) -> Dict[str, Any]:
        """Build state dict for frontend rendering without blocking on uncached thumbnails."""
        files = self.sorter.files
        total_files = len(files)
        curr_idx = self.sorter.current_index
        curr_file = self.sorter.current_file()

        if not curr_file or curr_idx < 0:
            return {
                "has_files": False,
                "total_files": total_files,
                "current_index": 0,
                "file_info": None,
                "preview_url": None,
                "preview_error": None,
                "current_page": 1,
                "total_pages": 1,
                "thumbnails": [],
                "can_undo": len(self.sorter.history) > 0
            }

        total_pages = self.preview_mgr.get_page_count(curr_file, fast_only=False)
        self.current_page = max(0, min(self.current_page, total_pages - 1))
        # When fast_preview=True, returns immediately if in cache or None if not yet cached
        preview_url = self.preview_mgr.get_preview_data_url(
            curr_file,
            self.current_page,
            max_dim=1600,
            fast_only=fast_preview
        )
        preview_error = self.preview_mgr.get_last_error(curr_file)

        # File metadata
        try:
            stat = curr_file.stat()
            file_size_kb = (
                f"{stat.st_size / 1024:.1f} KB"
                if stat.st_size < 1024 * 1024
                else f"{stat.st_size / (1024 * 1024):.2f} MB"
            )
        except Exception:
            file_size_kb = "0.0 KB"

        file_info = {
            "name": curr_file.name,
            "stem": curr_file.stem,
            "path": str(curr_file.resolve()),
            "size": file_size_kb,
            "ext": curr_file.suffix.lower()
        }

        # Build thumbnail strip list (up to 15 around current index)
        # Always fast_only=True so we NEVER block UI navigation on uncached thumbnails!
        start_idx = max(0, curr_idx - 7)
        end_idx = min(total_files, start_idx + 15)
        thumbnails = []
        for i in range(start_idx, end_idx):
            fpath = files[i]
            thumb_url = self.preview_mgr.get_thumbnail_data_url(fpath, size=140, fast_only=True)
            thumbnails.append({
                "index": i,
                "name": fpath.name,
                "thumb_url": thumb_url,
                "is_current": (i == curr_idx)
            })

        return {
            "has_files": True,
            "total_files": total_files,
            "current_index": curr_idx + 1,  # 1-based for UI
            "file_info": file_info,
            "preview_url": preview_url,
            "preview_error": preview_error,
            "current_page": self.current_page + 1,
            "total_pages": total_pages,
            "thumbnails": thumbnails,
            "can_undo": len(self.sorter.history) > 0
        }
