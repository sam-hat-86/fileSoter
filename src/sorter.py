import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Set, Tuple
import send2trash

try:
    from .constants import DEFAULT_TRASH_DIR_NAME
    from .config import get_config_dir
    from .logger import logger
except (ImportError, ValueError):
    from constants import DEFAULT_TRASH_DIR_NAME
    from config import get_config_dir
    from logger import logger

IMAGE_EXTENSIONS: Set[str] = {
    ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif",
    ".tif", ".tiff", ".heic", ".heif"
}

SUPPORTED_EXTENSIONS: Set[str] = IMAGE_EXTENSIONS | {".pdf"}

INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

def natural_sort_key(path: Path) -> List:
    """Natural sort key (e.g. file1, file2, file10)."""
    return [int(text) if text.isdigit() else text.lower() for text in re.split(r'(\d+)', path.name)]

def _safe_mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except Exception:
        return 0.0

def _safe_size(path: Path) -> int:
    try:
        return path.stat().st_size
    except Exception:
        return 0

@dataclass
class SortHistoryItem:
    action: str  # "move", "copy", "trash", or "rename"
    src_path: Path
    actual_dest_path: Path
    index: int
    dest_dir: str = ""
    slot_index: Optional[int] = None

class DataSorter:
    def __init__(self):
        self.source_dir: Optional[Path] = None
        self.recursive: bool = False
        self.sort_by: str = "name_asc"
        self.filter_type: str = "all"
        self._all_files: List[Path] = []
        self.files: List[Path] = []
        self.current_index: int = 0
        self.history: List[SortHistoryItem] = []
        self.trash_pending_dir = get_config_dir() / DEFAULT_TRASH_DIR_NAME
        try:
            self.trash_pending_dir.mkdir(parents=True, exist_ok=True)
            # Flush any leftover pending trash from previous sessions on startup
            self.flush_pending_trash()
        except Exception as e:
            logger.error(f"Error initializing pending trash directory: {e}")

    def _matches_filter(self, path: Path, filter_type: str) -> bool:
        ext = path.suffix.lower()
        if filter_type == "pdf":
            return ext == ".pdf"
        elif filter_type == "image":
            return ext in IMAGE_EXTENSIONS
        return ext in SUPPORTED_EXTENSIONS

    def _sort_file_list(self, file_list: List[Path], sort_by: str) -> List[Path]:
        if sort_by == "name_desc":
            return sorted(file_list, key=natural_sort_key, reverse=True)
        elif sort_by == "mtime_desc":
            return sorted(file_list, key=lambda p: (_safe_mtime(p), natural_sort_key(p)), reverse=True)
        elif sort_by == "mtime_asc":
            return sorted(file_list, key=lambda p: (_safe_mtime(p), natural_sort_key(p)))
        elif sort_by == "size_desc":
            return sorted(file_list, key=lambda p: (_safe_size(p), natural_sort_key(p)), reverse=True)
        elif sort_by == "size_asc":
            return sorted(file_list, key=lambda p: (_safe_size(p), natural_sort_key(p)))
        else:  # "name_asc" default
            return sorted(file_list, key=natural_sort_key)

    def apply_sort_and_filter(self, sort_by: str = "name_asc", filter_type: str = "all") -> int:
        """Re-apply sort order and extension filter without losing undo history."""
        curr = self.current_file()
        self.sort_by = sort_by
        self.filter_type = filter_type

        filtered = [p for p in self._all_files if p.exists() and self._matches_filter(p, filter_type)]
        self.files = self._sort_file_list(filtered, sort_by)

        if not self.files:
            self.current_index = -1
        elif curr and curr in self.files:
            self.current_index = self.files.index(curr)
        else:
            self.current_index = min(max(0, self.current_index), len(self.files) - 1)
        return len(self.files)

    def scan_directory(
        self,
        source_dir: str,
        recursive: bool = False,
        exclude_dirs: Optional[List[str]] = None,
        sort_by: Optional[str] = None,
        filter_type: Optional[str] = None
    ) -> int:
        """Scan directory for supported image and PDF files."""
        # Flush pending trash before resetting state and history
        self.flush_pending_trash()
        self.history.clear()

        if sort_by is not None:
            self.sort_by = sort_by
        if filter_type is not None:
            self.filter_type = filter_type

        src = Path(source_dir).resolve()
        if not src.exists() or not src.is_dir():
            self.source_dir = None
            self._all_files = []
            self.files = []
            self.current_index = 0
            return 0

        self.source_dir = src
        self.recursive = recursive

        # Normalize exclude directories
        norm_excludes = []
        if exclude_dirs:
            for d in exclude_dirs:
                if d and d.strip():
                    p = Path(d).resolve()
                    if p.exists():
                        norm_excludes.append(p)

        found_files: List[Path] = []

        if recursive:
            for root, dirs, filenames in os.walk(src):
                root_path = Path(root).resolve()
                # Check if root is in exclude_dirs or sub-path of exclude_dirs
                skip_dir = False
                for exc in norm_excludes:
                    try:
                        if root_path == exc or root_path.is_relative_to(exc):
                            skip_dir = True
                            break
                    except ValueError:
                        pass
                if skip_dir:
                    continue

                for fn in filenames:
                    p = root_path / fn
                    if p.suffix.lower() in SUPPORTED_EXTENSIONS:
                        found_files.append(p)
        else:
            try:
                for entry in src.iterdir():
                    if entry.is_file() and entry.suffix.lower() in SUPPORTED_EXTENSIONS:
                        found_files.append(entry)
            except Exception as e:
                logger.error(f"Error scanning dir: {e}")

        self._all_files = found_files
        filtered = [p for p in self._all_files if self._matches_filter(p, self.filter_type)]
        self.files = self._sort_file_list(filtered, self.sort_by)
        self.current_index = 0 if self.files else -1
        return len(self.files)

    def current_file(self) -> Optional[Path]:
        if 0 <= self.current_index < len(self.files):
            return self.files[self.current_index]
        return None

    def resolve_unique_path(self, dest_dir: Path, filename: str) -> Path:
        """Resolve collisions with 'filename (1).ext' numbering."""
        target = dest_dir / filename
        if not target.exists():
            return target

        stem = target.stem
        suffix = target.suffix
        counter = 1
        while True:
            candidate = dest_dir / f"{stem} ({counter}){suffix}"
            if not candidate.exists():
                return candidate
            counter += 1

    def sort_current(self, dest_dir_str: str, slot_index: Optional[int] = None, mode: str = "move") -> Tuple[bool, str]:
        """Move or copy the current file to dest_dir with auto-rename and push to history."""
        curr = self.current_file()
        if not curr:
            return False, "仕分け対象のファイルがありません。"

        sort_mode = "copy" if mode == "copy" else "move"
        dest_dir = Path(dest_dir_str).resolve()
        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
            target_path = self.resolve_unique_path(dest_dir, curr.name)
            if sort_mode == "copy":
                shutil.copy2(str(curr), str(target_path))
                msg = f"{target_path.name} へコピー保存しました"
            else:
                shutil.move(str(curr), str(target_path))
                msg = f"{target_path.name} へ移動しました"

            # Record history
            hist = SortHistoryItem(
                action=sort_mode,
                src_path=curr,
                actual_dest_path=target_path,
                index=self.current_index,
                dest_dir=dest_dir_str,
                slot_index=slot_index
            )
            self.history.append(hist)

            # Remove from files list
            if curr in self._all_files:
                self._all_files.remove(curr)
            del self.files[self.current_index]
            if self.current_index >= len(self.files):
                self.current_index = len(self.files) - 1

            return True, msg
        except Exception as e:
            action_label = "コピー" if sort_mode == "copy" else "移動"
            logger.error(f"Error sorting ({sort_mode}) file {curr.name} to {dest_dir_str}: {e}")
            return False, f"ファイル{action_label}エラー: {e}"

    def trash_current(self) -> Tuple[bool, str]:
        """Move current file to pending trash (can be safely undone) and record to history."""
        curr = self.current_file()
        if not curr:
            return False, "対象ファイルがありません。"

        try:
            target_path = self.resolve_unique_path(self.trash_pending_dir, curr.name)
            shutil.move(str(curr), str(target_path))

            hist = SortHistoryItem(
                action="trash",
                src_path=curr,
                actual_dest_path=target_path,
                index=self.current_index
            )
            self.history.append(hist)

            if curr in self._all_files:
                self._all_files.remove(curr)
            del self.files[self.current_index]
            if self.current_index >= len(self.files):
                self.current_index = len(self.files) - 1

            return True, f"{curr.name} をごみ箱へ送りました"
        except Exception as e:
            logger.error(f"Error moving file {curr.name} to pending trash: {e}")
            return False, f"ごみ箱移動エラー: {e}"

    def rename_current(self, new_stem: str) -> Tuple[bool, str, Optional[Path]]:
        """Rename current file keeping its original extension fixed."""
        curr = self.current_file()
        if not curr:
            return False, "対象ファイルがありません。", None

        clean_stem = new_stem.strip()
        if not clean_stem:
            return False, "ファイル名を入力してください。", None
        if INVALID_FILENAME_CHARS.search(clean_stem):
            return False, 'ファイル名に使用できない文字（<>:"/\\|?*）が含まれています。', None

        target_path = curr.parent / f"{clean_stem}{curr.suffix}"
        if target_path == curr:
            return True, "ファイル名は変更されていません", curr
        if target_path.exists():
            return False, f"同名のファイルが既に存在します: {target_path.name}", None

        try:
            curr.rename(target_path)
            hist = SortHistoryItem(
                action="rename",
                src_path=curr,
                actual_dest_path=target_path,
                index=self.current_index
            )
            self.history.append(hist)

            self.files[self.current_index] = target_path
            if curr in self._all_files:
                idx = self._all_files.index(curr)
                self._all_files[idx] = target_path

            return True, f"{target_path.name} に名前を変更しました", target_path
        except Exception as e:
            logger.error(f"Error renaming file {curr.name} to {target_path.name}: {e}")
            return False, f"リネームエラー: {e}", None

    def undo(self) -> Tuple[bool, str, Optional[SortHistoryItem]]:
        """Undo the last sort (move/copy), trash, or rename operation."""
        if not self.history:
            return False, "取り消す操作がありません。", None

        hist = self.history.pop()
        try:
            if hist.action == "copy":
                dest_removed = False
                if hist.actual_dest_path.exists():
                    if hist.actual_dest_path.resolve() != hist.src_path.resolve():
                        hist.actual_dest_path.unlink()
                        dest_removed = True

                if not hist.src_path.exists():
                    return False, f"元ファイルが見つかりません: {hist.src_path}", None

                if hist.src_path not in self._all_files:
                    self._all_files.append(hist.src_path)

                insert_idx = min(max(0, hist.index), len(self.files))
                self.files.insert(insert_idx, hist.src_path)
                self.current_index = insert_idx

                if dest_removed:
                    return True, f"{hist.actual_dest_path.name} のコピーを取り消しました", hist
                return True, f"{hist.src_path.name} を一覧へ戻しました（コピー先は既に存在しません）", hist

            if not hist.actual_dest_path.exists():
                return False, f"復元対象のファイルが見つかりません: {hist.actual_dest_path}", None

            if hist.action == "rename":
                hist.actual_dest_path.rename(hist.src_path)
                if hist.actual_dest_path in self._all_files:
                    idx = self._all_files.index(hist.actual_dest_path)
                    self._all_files[idx] = hist.src_path
                if hist.actual_dest_path in self.files:
                    f_idx = self.files.index(hist.actual_dest_path)
                    self.files[f_idx] = hist.src_path
                    self.current_index = f_idx
                return True, f"ファイル名を {hist.src_path.name} に戻しました", hist

            # Ensure parent of src_path exists
            hist.src_path.parent.mkdir(parents=True, exist_ok=True)
            # Restore to original src_path
            shutil.move(str(hist.actual_dest_path), str(hist.src_path))

            if hist.src_path not in self._all_files:
                self._all_files.append(hist.src_path)

            # Re-insert into files list at the original index
            insert_idx = min(max(0, hist.index), len(self.files))
            self.files.insert(insert_idx, hist.src_path)
            self.current_index = insert_idx

            return True, f"{hist.src_path.name} を復元しました", hist
        except Exception as e:
            logger.error(f"Error undoing operation for {hist.src_path.name}: {e}")
            return False, f"取り消しエラー: {e}", None

    def skip_file(self) -> bool:
        """Skip current file and move to next."""
        if self.current_index < len(self.files) - 1:
            self.current_index += 1
            return True
        return False

    def prev_file(self) -> bool:
        """Move to previous file."""
        if self.current_index > 0:
            self.current_index -= 1
            return True
        return False

    def next_file(self) -> bool:
        """Move to next file."""
        if self.current_index < len(self.files) - 1:
            self.current_index += 1
            return True
        return False

    def jump_to(self, index: int) -> bool:
        """Jump to specific file index."""
        if 0 <= index < len(self.files):
            self.current_index = index
            return True
        return False

    def flush_pending_trash(self):
        """Send all files in pending trash to OS Recycle Bin on shutdown or flush."""
        try:
            for item in self.trash_pending_dir.iterdir():
                if item.is_file():
                    send2trash.send2trash(str(item))
        except Exception as e:
            logger.error(f"Error flushing pending trash: {e}")

# Backward compatibility alias
FileSorter = DataSorter

