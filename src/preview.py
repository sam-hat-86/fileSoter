import base64
import io
import threading
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from PIL import Image, ImageOps

try:
    import pymupdf as fitz  # PyMuPDF 2.x
    try:
        fitz.TOOLS.mupdf_display_errors(False)
    except Exception:
        pass
    HAS_FITZ = True
except ImportError:
    try:
        import fitz
        HAS_FITZ = True
    except ImportError:
        HAS_FITZ = False

try:
    import pypdfium2 as pdfium
    HAS_PDFIUM = True
except ImportError:
    HAS_PDFIUM = False

try:
    from .logger import logger
except (ImportError, ValueError):
    from logger import logger

# Register HEIF opener for Pillow (gracefully degrade if OS policy blocks unsigned DLL)
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HAS_HEIF = True
except (ImportError, OSError) as _heif_err:
    HAS_HEIF = False
    logger.warning(f"HEIF opener registration skipped: {_heif_err}")


class PreviewManager:
    def __init__(self):
        # Path -> (mtime, page_count)
        self._page_count_cache: Dict[str, Tuple[float, int]] = {}
        # Pure in-memory LRU caches: (Path_str, mtime, page, max_dim) -> base64_data_url
        self._preview_cache: OrderedDict[Tuple[str, float, int, int], str] = OrderedDict()
        self._thumb_cache: OrderedDict[Tuple[str, float, int, int], str] = OrderedDict()
        # (Path_str, mtime) -> diagnostic error string
        self._error_cache: Dict[Tuple[str, float], str] = {}

        self._max_preview_entries = 30
        self._max_thumb_entries = 1000

        # Lock for in-memory cache dictionary access
        self._cache_lock = threading.Lock()
        # Global re-entrant lock serializing all C++ image/PDF rendering to prevent thread-safety crashes
        self._render_lock = threading.RLock()

        # Generation counter to cancel stale prefetch tasks immediately on rapid key presses
        self._prefetch_gen = 0
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="PreviewPrefetch")

    def clear_cache(self):
        with self._cache_lock:
            self._prefetch_gen += 1
            self._preview_cache.clear()
            self._thumb_cache.clear()
            self._error_cache.clear()
            self._page_count_cache.clear()

    def _get_mtime(self, file_path: Path) -> Optional[float]:
        try:
            if not file_path.exists():
                return None
            return file_path.stat().st_mtime
        except Exception:
            return None

    def validate_file(self, file_path: Path) -> Tuple[bool, str]:
        """Validate file existence, non-zero size, and magic header before C++ parsing."""
        try:
            if not file_path.exists():
                return False, "ファイルが存在しません"
            stat = file_path.stat()
            if stat.st_size == 0:
                return False, "ファイルサイズが 0 バイト（空ファイル）です"

            suffix = file_path.suffix.lower()
            if suffix == ".pdf":
                with open(file_path, "rb") as f:
                    header = f.read(1024)
                if b"%PDF-" not in header:
                    lower_hdr = header.lower()
                    if b"<html" in lower_hdr or b"<!doctype html" in lower_hdr:
                        return False, "拡張子は .pdf ですが中身が Web ページ (HTML) です"
                    return False, "有効な PDF ヘッダー (%PDF-) が見つかりません（破損または別形式）"
            return True, ""
        except PermissionError:
            return False, "ファイルへのアクセス権限がないか、別プロセスで使用中です"
        except Exception as e:
            return False, f"ファイル検証エラー: {e}"

    def get_last_error(self, file_path: Path) -> Optional[str]:
        path_str = str(file_path.resolve())
        mtime = self._get_mtime(file_path)
        if mtime is None:
            return "ファイルが見つかりません"
        with self._cache_lock:
            return self._error_cache.get((path_str, mtime))

    def _record_error(self, path_str: str, mtime: float, reason: str):
        with self._cache_lock:
            self._error_cache[(path_str, mtime)] = reason

    def get_page_count(self, file_path: Path, fast_only: bool = False) -> int:
        """Return total page count for PDF or multi-page image (TIFF/GIF)."""
        mtime = self._get_mtime(file_path)
        if mtime is None:
            return 1

        path_str = str(file_path.resolve())
        with self._cache_lock:
            if path_str in self._page_count_cache:
                cached_mtime, count = self._page_count_cache[path_str]
                if cached_mtime == mtime:
                    return count
            if (path_str, mtime) in self._error_cache:
                return 1

        if fast_only:
            return 1

        is_valid, err_msg = self.validate_file(file_path)
        if not is_valid:
            self._record_error(path_str, mtime, err_msg)
            return 1

        suffix = file_path.suffix.lower()
        count = 1
        with self._render_lock:
            try:
                if suffix == ".pdf":
                    if HAS_FITZ:
                        with fitz.open(path_str) as doc:
                            if doc.needs_pass:
                                self._record_error(path_str, mtime, "パスワードで保護された PDF です")
                                return 1
                            count = max(1, len(doc))
                    elif HAS_PDFIUM:
                        pdf = pdfium.PdfDocument(path_str)
                        count = max(1, len(pdf))
                        pdf.close()
                elif suffix in (".heic", ".heif") and not HAS_HEIF:
                    self._record_error(path_str, mtime, "HEIC/HEIF レンダリングエンジンが利用できません")
                    return 1
                else:
                    with Image.open(path_str) as img:
                        count = max(1, getattr(img, "n_frames", 1))
            except Exception as e:
                logger.warning(f"Error getting page count for {file_path.name}: {e}")
                self._record_error(path_str, mtime, f"ページ情報の取得に失敗しました ({type(e).__name__})")
                count = 1

        with self._cache_lock:
            self._page_count_cache[path_str] = (mtime, count)
        return count

    def _render_pil_image(self, file_path: Path, page_index: int = 0, target_max_dim: int = 1600) -> Optional[Image.Image]:
        """Thread-safe rendering of a PDF page or image into a PIL Image optimized for target_max_dim."""
        mtime = self._get_mtime(file_path)
        if mtime is None:
            return None

        path_str = str(file_path.resolve())
        with self._cache_lock:
            if (path_str, mtime) in self._error_cache:
                return None

        is_valid, err_msg = self.validate_file(file_path)
        if not is_valid:
            self._record_error(path_str, mtime, err_msg)
            return None

        suffix = file_path.suffix.lower()
        is_thumb = target_max_dim <= 200

        with self._render_lock:
            try:
                if suffix == ".pdf":
                    if HAS_FITZ:
                        with fitz.open(path_str) as doc:
                            if doc.needs_pass:
                                self._record_error(path_str, mtime, "パスワードで保護された PDF です")
                                return None
                            page_count = len(doc)
                            if page_count == 0:
                                self._record_error(path_str, mtime, "ページが存在しない PDF です")
                                return None
                            with self._cache_lock:
                                self._page_count_cache[path_str] = (mtime, page_count)

                            idx = max(0, min(page_index, page_count - 1))
                            page = doc[idx]
                            rect = page.rect
                            max_page_side = max(rect.width, rect.height, 1.0)
                            # Directly rasterize at exact target dimension (huge speedup for thumbnails!)
                            scale = min(3.0, max(0.15, target_max_dim / max_page_side))
                            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                            return img
                    elif HAS_PDFIUM:
                        pdf = pdfium.PdfDocument(path_str)
                        page_count = len(pdf)
                        if page_count == 0:
                            pdf.close()
                            self._record_error(path_str, mtime, "ページが存在しない PDF です")
                            return None
                        with self._cache_lock:
                            self._page_count_cache[path_str] = (mtime, page_count)
                        idx = max(0, min(page_index, page_count - 1))
                        page = pdf[idx]
                        scale = 0.3 if is_thumb else 2.0
                        pil_image = page.render(scale=scale).to_pil()
                        pdf.close()
                        return pil_image
                    else:
                        self._record_error(path_str, mtime, "PDF レンダリングエンジンが利用できません")
                        return None
                elif suffix in (".heic", ".heif") and not HAS_HEIF:
                    self._record_error(path_str, mtime, "HEIC/HEIF レンダリングエンジンが利用できません")
                    return None
                else:
                    with Image.open(path_str) as orig_img:
                        n_frames = getattr(orig_img, "n_frames", 1)
                        with self._cache_lock:
                            self._page_count_cache[path_str] = (mtime, max(1, n_frames))

                        if n_frames > 1:
                            idx = max(0, min(page_index, n_frames - 1))
                            orig_img.seek(idx)
                        elif is_thumb and suffix in (".jpg", ".jpeg"):
                            # Fast DCT downscale decoding for JPEG thumbnails
                            try:
                                orig_img.draft("RGB", (target_max_dim * 2, target_max_dim * 2))
                            except Exception:
                                pass

                        img = ImageOps.exif_transpose(orig_img)
                        if img.mode not in ("RGB", "RGBA"):
                            img = img.convert("RGB")
                        else:
                            img = img.copy()
                    return img
            except Exception as e:
                logger.warning(f"Error rendering image for {file_path.name}: {e}")
                self._record_error(path_str, mtime, f"プレビューを描画できません ({type(e).__name__})")
                return None

    def get_preview_data_url(
        self,
        file_path: Path,
        page_index: int = 0,
        max_dim: int = 1600,
        fast_only: bool = False
    ) -> Optional[str]:
        """Generate or retrieve a Base64 data URL from in-memory LRU cache."""
        mtime = self._get_mtime(file_path)
        if mtime is None:
            return None

        path_str = str(file_path.resolve())
        cache_key = (path_str, mtime, page_index, max_dim)
        is_thumb = max_dim <= 200

        with self._cache_lock:
            cache = self._thumb_cache if is_thumb else self._preview_cache
            if cache_key in cache:
                cache.move_to_end(cache_key)
                return cache[cache_key]
            if (path_str, mtime) in self._error_cache:
                return None

        if fast_only:
            return None

        img = self._render_pil_image(file_path, page_index, target_max_dim=max_dim)
        if not img:
            return None

        w, h = img.size
        if max(w, h) > max_dim:
            resample_filter = Image.Resampling.BILINEAR if is_thumb else Image.Resampling.LANCZOS
            img.thumbnail((max_dim, max_dim), resample_filter)

        buffer = io.BytesIO()
        if img.mode == "RGBA":
            img.save(buffer, format="PNG", optimize=False)
            mime = "image/png"
        else:
            if img.mode != "RGB":
                img = img.convert("RGB")
            quality = 75 if is_thumb else 85
            img.save(buffer, format="JPEG", quality=quality)
            mime = "image/jpeg"

        b64 = base64.b64encode(buffer.getvalue()).decode("ascii")
        data_url = f"data:{mime};base64,{b64}"

        with self._cache_lock:
            cache = self._thumb_cache if is_thumb else self._preview_cache
            max_entries = self._max_thumb_entries if is_thumb else self._max_preview_entries
            cache[cache_key] = data_url
            cache.move_to_end(cache_key)
            while len(cache) > max_entries:
                cache.popitem(last=False)

        return data_url

    def get_thumbnail_data_url(
        self,
        file_path: Path,
        size: int = 140,
        fast_only: bool = False
    ) -> Optional[str]:
        """Generate or retrieve a small thumbnail Base64 data URL (first page)."""
        return self.get_preview_data_url(file_path, page_index=0, max_dim=size, fast_only=fast_only)

    def prefetch_around(self, files: List[Path], current_index: int):
        """Asynchronously prefetch adjacent main previews with generation cancellation."""
        if not files or current_index < 0:
            return

        with self._cache_lock:
            self._prefetch_gen += 1
            gen = self._prefetch_gen

        preview_indices = [current_index + 1, current_index + 2, current_index - 1]
        target_previews = [files[i] for i in preview_indices if 0 <= i < len(files)]

        def _task(expected_gen: int):
            for f in target_previews:
                with self._cache_lock:
                    if self._prefetch_gen != expected_gen:
                        return
                try:
                    if f.exists():
                        self.get_preview_data_url(f, page_index=0, max_dim=1600, fast_only=False)
                except Exception:
                    pass

        self._executor.submit(_task, gen)
