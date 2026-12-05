import csv
import io
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
try:
    from .config import get_config_dir
    from .logger import logger
except (ImportError, ValueError):
    from config import get_config_dir
    from logger import logger

class HistoryLogger:
    @property
    def log_file(self) -> Path:
        return get_config_dir() / "activity_log.jsonl"

    def record_action(
        self,
        action_type: str,
        file_name: str,
        src_path: str,
        dest_path: str = "",
        slot_index: Optional[int] = None,
        ext: str = "",
        undone_action: str = ""
    ):
        """Record an operation to structured activity log."""
        try:
            entry = {
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "action": action_type, # "sort", "trash", "undo", "skip"
                "file_name": file_name,
                "src_path": src_path,
                "dest_path": dest_path,
                "slot_index": slot_index,
                "ext": ext.lower() or Path(file_name).suffix.lower(),
                "undone_action": undone_action
            }
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.error(f"Error recording activity log: {e}")

    def read_entries(self) -> List[Dict[str, Any]]:
        """Read all activity log entries."""
        if not self.log_file.exists():
            return []
        entries = []
        try:
            with open(self.log_file, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            entries.append(json.loads(line))
                        except Exception:
                            pass
        except Exception as e:
            logger.error(f"Error reading activity log: {e}")
        return entries

    def get_analytics(self) -> Dict[str, Any]:
        """Aggregate statistics from activity log with Undo adjustments."""
        entries = self.read_entries()
        total_actions = len(entries)
        total_moved = 0
        total_copied = 0
        total_trashed = 0
        total_undone = 0
        total_skipped = 0

        dest_counts: Dict[str, int] = {}
        ext_counts: Dict[str, int] = {}
        today_str = datetime.now().strftime("%Y-%m-%d")
        today_count = 0

        for item in entries:
            act = item.get("action")
            ts = item.get("timestamp", "")
            is_today = ts.startswith(today_str)
            if is_today and act != "undo":
                today_count += 1

            if act in ("sort", "copy"):
                if act == "copy":
                    total_copied += 1
                else:
                    total_moved += 1
                dest = item.get("dest_path", "Unknown")
                dest_name = Path(dest).name if dest else "Unknown"
                dest_counts[dest_name] = dest_counts.get(dest_name, 0) + 1
                ext = item.get("ext", "other")
                ext_counts[ext] = ext_counts.get(ext, 0) + 1
            elif act == "trash":
                total_trashed += 1
            elif act == "undo":
                total_undone += 1
                undone_act = item.get("undone_action", "")
                if is_today:
                    today_count = max(0, today_count - 1)

                if undone_act in ("sort", "copy"):
                    if undone_act == "copy":
                        total_copied = max(0, total_copied - 1)
                    else:
                        total_moved = max(0, total_moved - 1)
                    dest = item.get("dest_path", "Unknown")
                    dest_name = Path(dest).name if dest else "Unknown"
                    if dest_name in dest_counts:
                        dest_counts[dest_name] = max(0, dest_counts[dest_name] - 1)
                    ext = item.get("ext", "other")
                    if ext in ext_counts:
                        ext_counts[ext] = max(0, ext_counts[ext] - 1)
                elif undone_act == "trash":
                    total_trashed = max(0, total_trashed - 1)
            elif act == "skip":
                total_skipped += 1

        total_sorted = total_moved + total_copied

        # Clean zero counts
        dest_counts = {k: v for k, v in dest_counts.items() if v > 0}
        ext_counts = {k: v for k, v in ext_counts.items() if v > 0}

        # Sort top destinations
        sorted_dests = sorted(dest_counts.items(), key=lambda x: x[1], reverse=True)
        top_destinations = [{"name": k, "count": v} for k, v in sorted_dests]

        # Sort top extensions
        sorted_exts = sorted(ext_counts.items(), key=lambda x: x[1], reverse=True)
        top_extensions = [{"ext": k, "count": v} for k, v in sorted_exts]

        # Recent 50 entries in reverse chronological order
        recent_entries = list(reversed(entries[-50:]))

        return {
            "total_actions": total_actions,
            "total_sorted": total_sorted,
            "total_moved": total_moved,
            "total_copied": total_copied,
            "total_trashed": total_trashed,
            "total_undone": total_undone,
            "total_skipped": total_skipped,
            "today_count": today_count,
            "top_destinations": top_destinations,
            "top_extensions": top_extensions,
            "recent_entries": recent_entries
        }

    def export_csv(self) -> str:
        """Export log as CSV string."""
        entries = self.read_entries()
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["日時", "操作", "ファイル名", "仕分け先フォルダ", "スロット", "拡張子", "元パス", "取消対象"])
        for e in entries:
            writer.writerow([
                e.get("timestamp", ""),
                e.get("action", ""),
                e.get("file_name", ""),
                e.get("dest_path", ""),
                e.get("slot_index", ""),
                e.get("ext", ""),
                e.get("src_path", ""),
                e.get("undone_action", "")
            ])
        return output.getvalue()

    def clear_logs(self) -> bool:
        """Clear the activity log file."""
        try:
            if self.log_file.exists():
                self.log_file.unlink()
            return True
        except Exception as e:
            logger.error(f"Error clearing activity log: {e}")
            return False

history_logger = HistoryLogger()
