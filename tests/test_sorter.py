import os
import shutil
import tempfile
import unittest
from pathlib import Path
from src.sorter import FileSorter, natural_sort_key

class TestFileSorter(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        os.environ["FILESORTER_DATA_DIR"] = os.path.join(self.test_dir, "data")
        self.src_dir = Path(self.test_dir) / "source"
        self.src_dir.mkdir()
        self.dest1 = Path(self.test_dir) / "dest1"
        self.dest1.mkdir()
        self.dest2 = Path(self.test_dir) / "dest2"
        self.dest2.mkdir()

        # Create dummy test files
        (self.src_dir / "img10.png").write_text("dummy")
        (self.src_dir / "img2.jpg").write_text("dummy")
        (self.src_dir / "img1.jpeg").write_text("dummy")
        (self.src_dir / "document.pdf").write_text("dummy")
        (self.src_dir / "notes.txt").write_text("ignore me") # Non-image/pdf

        # Subdirectory
        sub = self.src_dir / "subdir"
        sub.mkdir()
        (sub / "sub_img.webp").write_text("dummy")

        self.sorter = FileSorter()

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_natural_sort(self):
        paths = [Path("file10.jpg"), Path("file1.jpg"), Path("file2.jpg")]
        sorted_paths = sorted(paths, key=natural_sort_key)
        self.assertEqual([p.name for p in sorted_paths], ["file1.jpg", "file2.jpg", "file10.jpg"])

    def test_scan_flat(self):
        count = self.sorter.scan_directory(str(self.src_dir), recursive=False)
        self.assertEqual(count, 4)
        names = [f.name for f in self.sorter.files]
        self.assertEqual(names, ["document.pdf", "img1.jpeg", "img2.jpg", "img10.png"])

    def test_scan_recursive(self):
        count = self.sorter.scan_directory(str(self.src_dir), recursive=True)
        self.assertEqual(count, 5) # Includes sub_img.webp
        names = [f.name for f in self.sorter.files]
        self.assertIn("sub_img.webp", names)

    def test_scan_exclude_dest(self):
        # Place a destination folder INSIDE source directory
        inner_dest = self.src_dir / "classified"
        inner_dest.mkdir()
        (inner_dest / "inside.png").write_text("dummy")

        count = self.sorter.scan_directory(
            str(self.src_dir),
            recursive=True,
            exclude_dirs=[str(inner_dest)]
        )
        names = [f.name for f in self.sorter.files]
        self.assertNotIn("inside.png", names)

    def test_sort_and_undo(self):
        self.sorter.scan_directory(str(self.src_dir), recursive=False)
        self.assertEqual(self.sorter.current_index, 0)
        first_file = self.sorter.current_file()
        assert first_file is not None
        self.assertEqual(first_file.name, "document.pdf")

        # Sort to dest1
        ok, msg = self.sorter.sort_current(str(self.dest1))
        self.assertTrue(ok)
        self.assertTrue((self.dest1 / "document.pdf").exists())
        self.assertFalse((self.src_dir / "document.pdf").exists())
        self.assertEqual(len(self.sorter.files), 3)

        # Undo
        ok, msg, hist = self.sorter.undo()
        self.assertTrue(ok)
        self.assertIsNotNone(hist)
        assert hist is not None
        self.assertEqual(hist.action, "move")
        self.assertTrue((self.src_dir / "document.pdf").exists())
        self.assertFalse((self.dest1 / "document.pdf").exists())
        self.assertEqual(len(self.sorter.files), 4)
        curr = self.sorter.current_file()
        assert curr is not None
        self.assertEqual(curr.name, "document.pdf")

    def test_duplicate_collision_rename(self):
        # Pre-create conflicting file in dest1
        (self.dest1 / "img1.jpeg").write_text("existing")

        self.sorter.scan_directory(str(self.src_dir), recursive=False)
        # Jump to img1.jpeg
        self.sorter.jump_to(1)
        curr = self.sorter.current_file()
        assert curr is not None
        self.assertEqual(curr.name, "img1.jpeg")

        ok, msg = self.sorter.sort_current(str(self.dest1))
        self.assertTrue(ok)
        # Should be renamed to img1 (1).jpeg
        self.assertTrue((self.dest1 / "img1 (1).jpeg").exists())
        self.assertEqual((self.dest1 / "img1.jpeg").read_text(), "existing")

        # Undo should restore as original img1.jpeg
        ok, msg, hist = self.sorter.undo()
        self.assertTrue(ok)
        self.assertTrue((self.src_dir / "img1.jpeg").exists())
        self.assertFalse((self.dest1 / "img1 (1).jpeg").exists())

    def test_trash_and_undo(self):
        self.sorter.scan_directory(str(self.src_dir), recursive=False)
        curr = self.sorter.current_file()
        assert curr is not None
        curr_name = curr.name

        ok, msg = self.sorter.trash_current()
        self.assertTrue(ok)
        self.assertFalse(curr.exists())

        ok, msg, hist = self.sorter.undo()
        self.assertTrue(ok)
        self.assertIsNotNone(hist)
        assert hist is not None
        self.assertEqual(hist.action, "trash")
        self.assertTrue(curr.exists())
        restored = self.sorter.current_file()
        assert restored is not None
        self.assertEqual(restored.name, curr_name)

    def test_navigation_bounds(self):
        self.sorter.scan_directory(str(self.src_dir), recursive=False)
        self.assertEqual(self.sorter.current_index, 0)
        self.assertFalse(self.sorter.prev_file()) # Already at 0

        self.assertTrue(self.sorter.next_file())
        self.assertEqual(self.sorter.current_index, 1)

        # Skip to end
        self.assertTrue(self.sorter.skip_file()) # 2
        self.assertTrue(self.sorter.skip_file()) # 3
        self.assertFalse(self.sorter.skip_file()) # already at end (3)
        self.assertEqual(self.sorter.current_index, 3)

    def test_sort_and_filter(self):
        self.sorter.scan_directory(str(self.src_dir), recursive=False)
        # Filter PDF only
        pdf_count = self.sorter.apply_sort_and_filter(sort_by="name_asc", filter_type="pdf")
        self.assertEqual(pdf_count, 1)
        self.assertEqual(self.sorter.current_file().name, "document.pdf")

        # Filter Image only, descending name
        img_count = self.sorter.apply_sort_and_filter(sort_by="name_desc", filter_type="image")
        self.assertEqual(img_count, 3)
        self.assertEqual([f.name for f in self.sorter.files], ["img10.png", "img2.jpg", "img1.jpeg"])

    def test_rename_and_undo(self):
        self.sorter.scan_directory(str(self.src_dir), recursive=False)
        self.assertEqual(self.sorter.current_file().name, "document.pdf")

        # Invalid character check
        ok, msg, _ = self.sorter.rename_current("bad/name")
        self.assertFalse(ok)

        # Rename keeping .pdf extension
        ok, msg, new_path = self.sorter.rename_current("renamed_doc")
        self.assertTrue(ok)
        self.assertEqual(new_path.name, "renamed_doc.pdf")
        self.assertTrue((self.src_dir / "renamed_doc.pdf").exists())
        self.assertFalse((self.src_dir / "document.pdf").exists())

        # Undo rename restores original document.pdf
        ok, msg, hist = self.sorter.undo()
        self.assertTrue(ok)
        self.assertEqual(hist.action, "rename")
        self.assertTrue((self.src_dir / "document.pdf").exists())
        self.assertFalse((self.src_dir / "renamed_doc.pdf").exists())
        self.assertEqual(self.sorter.current_file().name, "document.pdf")

    def test_copy_and_undo(self):
        self.sorter.scan_directory(str(self.src_dir), recursive=False)
        first_file = self.sorter.current_file()
        assert first_file is not None
        self.assertEqual(first_file.name, "document.pdf")

        # Copy to dest1
        ok, msg = self.sorter.sort_current(str(self.dest1), mode="copy")
        self.assertTrue(ok)
        self.assertTrue((self.dest1 / "document.pdf").exists())
        # Source file must remain on disk
        self.assertTrue((self.src_dir / "document.pdf").exists())
        # Removed from working queue
        self.assertEqual(len(self.sorter.files), 3)

        # Undo copy deletes dest copy and restores to working queue
        ok, msg, hist = self.sorter.undo()
        self.assertTrue(ok)
        assert hist is not None
        self.assertEqual(hist.action, "copy")
        self.assertTrue((self.src_dir / "document.pdf").exists())
        self.assertFalse((self.dest1 / "document.pdf").exists())
        self.assertEqual(len(self.sorter.files), 4)
        curr = self.sorter.current_file()
        assert curr is not None
        self.assertEqual(curr.name, "document.pdf")

    def test_copy_undo_when_dest_missing(self):
        self.sorter.scan_directory(str(self.src_dir), recursive=False)
        ok, _ = self.sorter.sort_current(str(self.dest1), mode="copy")
        self.assertTrue(ok)
        # Simulate external deletion of copied file
        (self.dest1 / "document.pdf").unlink()

        ok, msg, hist = self.sorter.undo()
        self.assertTrue(ok)
        assert hist is not None
        self.assertEqual(hist.action, "copy")
        self.assertTrue((self.src_dir / "document.pdf").exists())
        self.assertEqual(len(self.sorter.files), 4)

    def test_copy_duplicate_collision_and_same_dir(self):
        self.sorter.scan_directory(str(self.src_dir), recursive=False)
        # Copy document.pdf into the SAME source directory
        ok, _ = self.sorter.sort_current(str(self.src_dir), mode="copy")
        self.assertTrue(ok)
        self.assertTrue((self.src_dir / "document.pdf").exists())
        self.assertTrue((self.src_dir / "document (1).pdf").exists())

        # Undo removes only document (1).pdf and preserves original document.pdf
        ok, _, _ = self.sorter.undo()
        self.assertTrue(ok)
        self.assertTrue((self.src_dir / "document.pdf").exists())
        self.assertFalse((self.src_dir / "document (1).pdf").exists())

if __name__ == "__main__":
    unittest.main()
