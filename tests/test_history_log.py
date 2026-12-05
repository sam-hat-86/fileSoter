import os
import shutil
import tempfile
import unittest
from pathlib import Path
from src.history_log import HistoryLogger

class TestHistoryLogger(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        os.environ["FILESORTER_DATA_DIR"] = self.test_dir
        self.logger = HistoryLogger()

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_record_and_analytics(self):
        # Record operations
        self.logger.record_action("sort", "photo.jpg", "C:/src/photo.jpg", "C:/dest/Photos", 0)
        self.logger.record_action("sort", "invoice.pdf", "C:/src/invoice.pdf", "C:/dest/Documents", 1)
        self.logger.record_action("copy", "backup.png", "C:/src/backup.png", "C:/dest/Backups", 2)
        self.logger.record_action("trash", "junk.png", "C:/src/junk.png")
        self.logger.record_action("undo", "photo.jpg", "C:/src/photo.jpg", "C:/dest/Photos", 0, undone_action="sort")

        data = self.logger.get_analytics()
        self.assertEqual(data["total_actions"], 5)
        # 2 moved minus 1 undone sort = 1 net moved; 1 copied; total_sorted = 2
        self.assertEqual(data["total_moved"], 1)
        self.assertEqual(data["total_copied"], 1)
        self.assertEqual(data["total_sorted"], 2)
        self.assertEqual(data["total_trashed"], 1)
        self.assertEqual(data["total_undone"], 1)
        self.assertEqual(len(data["top_destinations"]), 2)
        dest_names = [d["name"] for d in data["top_destinations"]]
        self.assertIn("Documents", dest_names)
        self.assertIn("Backups", dest_names)
        self.assertEqual(len(data["recent_entries"]), 5)

        # Undo copy reduces total_copied
        self.logger.record_action("undo", "backup.png", "C:/src/backup.png", "C:/dest/Backups", 2, undone_action="copy")
        data2 = self.logger.get_analytics()
        self.assertEqual(data2["total_copied"], 0)
        self.assertEqual(data2["total_sorted"], 1)

        # Export CSV
        csv_str = self.logger.export_csv()
        self.assertIn("photo.jpg", csv_str)
        self.assertIn("invoice.pdf", csv_str)

        # Clear logs
        self.assertTrue(self.logger.clear_logs())
        self.assertEqual(len(self.logger.read_entries()), 0)

if __name__ == "__main__":
    unittest.main()
