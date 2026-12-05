import io
import unittest
from unittest.mock import patch

from builder.config import NUITKA_NOFOLLOW_MODULES
from builder.version import (
    validate_semver,
    bump_semver,
    to_windows_four_part_version,
    get_current_version,
    verify_version_sync,
    sync_version_across_files,
)
from builder.quality import (
    check_dom_id_integrity,
    check_brand_and_installer_integrity,
)
from builder.menu import run_interactive_menu
from builder.build import parse_cli_args


class TestCommercialBuilder(unittest.TestCase):
    def test_semver_operations(self):
        self.assertTrue(validate_semver("2.0.0"))
        self.assertTrue(validate_semver("10.15.3"))
        self.assertFalse(validate_semver("2.0"))
        self.assertFalse(validate_semver("v2.0.0"))

        self.assertEqual(bump_semver("2.0.0", "patch"), "2.0.1")
        self.assertEqual(bump_semver("2.0.9", "minor"), "2.1.0")
        self.assertEqual(bump_semver("2.4.1", "major"), "3.0.0")
        self.assertEqual(to_windows_four_part_version("2.1.3"), "2.1.3.0")

    def test_version_sync_across_all_files(self):
        original_ver = get_current_version()
        try:
            # Test updating to a temporary version and verifying sync across 4 files
            updated_map = sync_version_across_files("2.3.4")
            self.assertEqual(updated_map["src/constants.py"], "2.3.4")
            self.assertEqual(updated_map["frontend/src/constants.ts"], "2.3.4")
            self.assertEqual(updated_map["frontend/package.json"], "2.3.4")
            self.assertEqual(updated_map["installer.iss"], "2.3.4")

            synced, _ = verify_version_sync()
            self.assertTrue(synced)
        finally:
            # Restore original version
            sync_version_across_files(original_ver)
            synced_after, ver_map = verify_version_sync()
            self.assertTrue(synced_after)
            self.assertEqual(ver_map["src/constants.py"], original_ver)

    def test_dom_id_integrity_gate(self):
        ok, missing = check_dom_id_integrity()
        self.assertTrue(ok, f"Missing DOM IDs in index.html: {missing}")

    def test_brand_and_installer_gate(self):
        ok, errors = check_brand_and_installer_integrity()
        self.assertTrue(ok, f"Brand/Installer integrity errors: {errors}")

    def test_interactive_menu_flow(self):
        # Simulate user choosing:
        # Step 1: Profile [1] (Commercial Release)
        # Step 2: Version [2] (Patch bump)
        # Confirm: [y]
        with patch("builtins.input", side_effect=["1", "2", "y"]), patch("sys.stdout", new_callable=io.StringIO):
            plan = run_interactive_menu()
            self.assertIsNotNone(plan)
            if plan:
                self.assertEqual(plan.profile, "release")
                self.assertTrue(plan.enable_lto)
                self.assertTrue(plan.build_installer)
                self.assertTrue(plan.run_quality_gate)
                self.assertTrue(plan.version_changed)

    def test_cli_arg_parser(self):
        args = parse_cli_args(["--profile", "release", "--bump", "minor", "--no-explorer", "--jobs", "4"])
        self.assertEqual(args.profile, "release")
        self.assertEqual(args.bump, "minor")
        self.assertTrue(args.no_explorer)
        self.assertEqual(args.jobs, 4)

    def test_nuitka_exclusion_rules(self):
        # 1. Essential modules MUST NOT be excluded
        essential_modules = [
            "webview",
            "PIL",
            "pillow_heif",
            "send2trash",
            "pypdfium2",
            "bottle",
            "clr",
            "pythonnet",
        ]
        for mod in essential_modules:
            self.assertNotIn(
                mod,
                NUITKA_NOFOLLOW_MODULES,
                f"Essential module '{mod}' should NOT be in NUITKA_NOFOLLOW_MODULES",
            )

        # 2. Known heavy bloat MUST be excluded
        bloat_modules = [
            "pandas",
            "numpy",
            "fastapi",
            "tkinter",
            "unittest",
            "openpyxl",
            "customtkinter",
            "pymupdf",
            "fitz",
        ]
        for mod in bloat_modules:
            self.assertIn(
                mod,
                NUITKA_NOFOLLOW_MODULES,
                f"Bloat module '{mod}' must be excluded in NUITKA_NOFOLLOW_MODULES",
            )


if __name__ == "__main__":
    unittest.main()
