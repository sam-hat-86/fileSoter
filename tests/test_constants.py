import os
import unittest
from pathlib import Path
from src import constants
from src.config import get_config_dir
from src.sorter import DataSorter, FileSorter


class TestConstants(unittest.TestCase):
    def test_constants_defined(self):
        self.assertEqual(constants.APP_NAME, "DataSorter")
        self.assertEqual(constants.APP_ID, "DataSorter")
        self.assertEqual(constants.APP_DISPLAY_NAME, "データ仕分け")
        self.assertEqual(constants.APP_AUTHOR, "sam-hat-86")
        self.assertEqual(constants.APP_COMPANY, "sam-hat-86")
        self.assertIn("sam-hat-86", constants.APP_COPYRIGHT)
        self.assertIn("データ仕分け", constants.APP_TITLE)
        self.assertIn("DataSorter", constants.MUTEX_NAME)
        self.assertEqual(constants.LOGGER_NAME, "DataSorter")
        self.assertEqual(constants.CONFIG_DIR_NAME, "DataSorter")
        self.assertEqual(constants.ENV_DATA_DIR, "DATASORTER_DATA_DIR")
        self.assertEqual(constants.LEGACY_ENV_DATA_DIR, "FILESORTER_DATA_DIR")

    def test_sorter_class_alias(self):
        self.assertIs(FileSorter, DataSorter)
        test_dir = Path("test_custom_dir_alias")
        os.environ[constants.ENV_DATA_DIR] = str(test_dir.resolve())
        try:
            sorter = DataSorter()
            self.assertIn("DataSorter.trash", str(sorter.trash_pending_dir))
        finally:
            if constants.ENV_DATA_DIR in os.environ:
                del os.environ[constants.ENV_DATA_DIR]
            if test_dir.exists():
                import shutil
                shutil.rmtree(test_dir, ignore_errors=True)

    def test_env_data_dir_resolution(self):
        test_dir = Path("test_custom_dir_constants")
        os.environ[constants.ENV_DATA_DIR] = str(test_dir.resolve())
        try:
            resolved = get_config_dir()
            self.assertEqual(resolved, test_dir.resolve())
        finally:
            if constants.ENV_DATA_DIR in os.environ:
                del os.environ[constants.ENV_DATA_DIR]
            if test_dir.exists():
                try:
                    test_dir.rmdir()
                except Exception:
                    pass


if __name__ == "__main__":
    unittest.main()
