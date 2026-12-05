import os
import shutil
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from src.preview import PreviewManager

class TestPreviewManager(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.mgr = PreviewManager()

        # Create test single image
        self.img_path = Path(self.test_dir) / "test.png"
        img = Image.new("RGBA", (100, 100), (255, 0, 0, 255))
        img.save(self.img_path)

        # Create multi-frame TIFF
        self.tiff_path = Path(self.test_dir) / "multi.tiff"
        frames = [
            Image.new("RGB", (80, 80), (0, 255, 0)),
            Image.new("RGB", (80, 80), (0, 0, 255)),
            Image.new("RGB", (80, 80), (255, 255, 0))
        ]
        frames[0].save(self.tiff_path, save_all=True, append_images=frames[1:])

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_single_image(self):
        count = self.mgr.get_page_count(self.img_path)
        self.assertEqual(count, 1)

        url = self.mgr.get_preview_data_url(self.img_path, page_index=0)
        self.assertTrue(url.startswith("data:image/png;base64,"))

        thumb = self.mgr.get_thumbnail_data_url(self.img_path, size=50)
        self.assertTrue(thumb.startswith("data:image/png;base64,"))

    def test_multipage_tiff(self):
        count = self.mgr.get_page_count(self.tiff_path)
        self.assertEqual(count, 3)

        url0 = self.mgr.get_preview_data_url(self.tiff_path, page_index=0)
        url1 = self.mgr.get_preview_data_url(self.tiff_path, page_index=1)
        self.assertIsNotNone(url0)
        self.assertIsNotNone(url1)
        self.assertNotEqual(url0, url1)

    def test_fast_only_in_memory_cache(self):
        # Initially uncached -> fast_only=True returns None immediately
        self.assertIsNone(self.mgr.get_thumbnail_data_url(self.img_path, size=140, fast_only=True))
        # Render into RAM cache
        full_thumb = self.mgr.get_thumbnail_data_url(self.img_path, size=140, fast_only=False)
        self.assertIsNotNone(full_thumb)
        # Subsequent fast_only=True hits RAM cache
        cached_thumb = self.mgr.get_thumbnail_data_url(self.img_path, size=140, fast_only=True)
        self.assertEqual(full_thumb, cached_thumb)

    def test_corrupted_and_fake_pdf_protection(self):
        # 1. Zero-byte PDF
        zero_pdf = Path(self.test_dir) / "empty.pdf"
        zero_pdf.write_bytes(b"")
        self.assertIsNone(self.mgr.get_preview_data_url(zero_pdf))
        self.assertIn("0 バイト", self.mgr.get_last_error(zero_pdf) or "")

        # 2. HTML page saved with .pdf extension
        html_pdf = Path(self.test_dir) / "login_error.pdf"
        html_pdf.write_text("<!DOCTYPE html><html><body>Session expired</body></html>", encoding="utf-8")
        self.assertIsNone(self.mgr.get_preview_data_url(html_pdf))
        self.assertIn("HTML", self.mgr.get_last_error(html_pdf) or "")

        # 3. Arbitrary corrupted binary without %PDF- header
        bad_pdf = Path(self.test_dir) / "corrupted.pdf"
        bad_pdf.write_bytes(b"\x00\x01\x02\x03NOT_A_PDF_HEADER")
        self.assertIsNone(self.mgr.get_preview_data_url(bad_pdf))
        self.assertIn("%PDF-", self.mgr.get_last_error(bad_pdf) or "")

if __name__ == "__main__":
    unittest.main()
