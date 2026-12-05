import os
import sys
import shutil
import tempfile
from pathlib import Path

_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from PIL import Image
import pypdfium2 as pdfium
from src.api import AppAPI

def run_integration_test():
    test_dir = tempfile.mkdtemp()
    print(f"Integration test dir: {test_dir}")
    os.environ["DATASORTER_DATA_DIR"] = os.path.join(test_dir, "data")

    try:
        source_dir = Path(test_dir) / "source"
        source_dir.mkdir()
        dest_dir1 = Path(test_dir) / "dest1"
        dest_dir1.mkdir()

        # 1. Create a PNG
        img_png = Image.new("RGB", (200, 200), (255, 100, 50))
        img_png.save(source_dir / "photo1.png")

        # 2. Create a multi-page TIFF
        f1 = Image.new("RGB", (300, 300), (0, 150, 255))
        f2 = Image.new("RGB", (300, 300), (50, 200, 50))
        f1.save(source_dir / "document_multi.tiff", save_all=True, append_images=[f2])

        # 3. Create a simple PDF using pypdfium2 / reportlab or Pillow
        pdf_img = Image.new("RGB", (400, 600), (255, 255, 255))
        pdf_img.save(source_dir / "invoice.pdf", "PDF")

        # Initialize API
        api = AppAPI()
        
        # Test get_init_data (initially empty)
        init_data = api.get_init_data()
        assert "config" in init_data, "Init data must contain config"
        print("✓ get_init_data passed")

        # Set slot 0 to dest_dir1
        api.set_slot_destination(0, str(dest_dir1))
        assert api.config["destinations"][0] == str(dest_dir1)
        print("✓ set_slot_destination passed")

        # Load source
        load_res = api.load_source(str(source_dir), recursive=False)
        assert load_res["success"], "load_source must succeed"
        assert load_res["total"] == 3, f"Expected 3 files, got {load_res['total']}"
        file_state = load_res["file_state"]
        assert file_state["has_files"], "Should have files"
        assert file_state["preview_url"] is not None, "Preview URL must not be None"
        print(f"✓ load_source loaded 3 files, current: {file_state['file_info']['name']}")

        # Jump to document_multi.tiff
        jump_idx = None
        for i, f in enumerate(api.sorter.files):
            if f.name == "document_multi.tiff":
                jump_idx = i
                break
        assert jump_idx is not None
        jump_res = api.jump_to(jump_idx)
        assert jump_res["file_state"]["total_pages"] == 2, "TIFF should have 2 pages"
        print("✓ jump_to multi-page TIFF passed, pages = 2")

        # Test change_page
        page_res = api.change_page(1)
        assert page_res["success"], "change_page(+1) should succeed"
        assert page_res["current_page"] == 2
        print("✓ change_page(+1) passed")

        # Sort current file to slot 0
        sort_res = api.sort_to(0)
        assert sort_res["success"], f"sort_to(0) failed: {sort_res.get('message')}"
        assert (dest_dir1 / "document_multi.tiff").exists()
        print("✓ sort_to(0) moved file successfully")

        # Undo sort
        undo_res = api.undo()
        assert undo_res["success"], "undo should succeed"
        assert (source_dir / "document_multi.tiff").exists()
        print("✓ undo restored file successfully")

        # Switch to copy mode, sort_to(0), verify source remains + dest exists, then undo
        mode_res = api.set_sort_mode("copy")
        assert mode_res["success"] and mode_res["sort_mode"] == "copy"
        assert api.get_init_data()["config"]["sort_mode"] == "copy"
        copy_res = api.sort_to(0)
        assert copy_res["success"], f"copy sort_to(0) failed: {copy_res.get('message')}"
        assert (source_dir / "document_multi.tiff").exists(), "source file must remain in copy mode"
        assert (dest_dir1 / "document_multi.tiff").exists(), "copied file must exist in dest"
        undo_copy_res = api.undo()
        assert undo_copy_res["success"], "undo copy should succeed"
        assert (source_dir / "document_multi.tiff").exists()
        assert not (dest_dir1 / "document_multi.tiff").exists()
        api.set_sort_mode("move")
        assert api.config["sort_mode"] == "move"
        print("✓ copy mode sort_to / undo / mode persistence passed")

        # Trash current file
        trash_res = api.trash_current()
        assert trash_res["success"], "trash_current should succeed"
        assert not (source_dir / "document_multi.tiff").exists()
        print("✓ trash_current moved to pending trash")

        # Undo trash
        undo_trash_res = api.undo()
        assert undo_trash_res["success"], "undo trash should succeed"
        assert (source_dir / "document_multi.tiff").exists()
        print("✓ undo trash restored file successfully")

        # Test Phase 2: Preset save / select / delete
        save_p = api.save_preset("", "講義資料セット")
        assert save_p["success"], "save_preset should succeed"
        new_pid = save_p["active_preset"]
        assert new_pid != "default"
        sel_p = api.select_preset("default")
        assert sel_p["success"] and sel_p["active_preset"] == "default"
        del_p = api.delete_preset(new_pid)
        assert del_p["success"]
        api.set_slot_destination(0, str(dest_dir1))
        print("✓ preset save / select / delete passed")

        # Test Phase 2: In-place rename + undo
        ren_res = api.rename_current_file("renamed_multi")
        assert ren_res["success"], f"rename failed: {ren_res.get('message')}"
        assert (source_dir / "renamed_multi.tiff").exists()
        api.undo()
        assert (source_dir / "document_multi.tiff").exists()
        print("✓ rename_current_file and undo passed")

        # Stress & Speed Test: Create 25 mixed valid PDFs, corrupted PDFs, HTML-as-PDF, and JPEGs
        import time
        for idx in range(20):
            if idx % 5 == 0:
                # Corrupted / HTML disguised as PDF (reproducing user's crash scenario)
                (source_dir / f"通信理論_{idx}_教材.pdf").write_text("<html>Error</html>", encoding="utf-8")
            elif idx % 7 == 0:
                # Zero byte PDF
                (source_dir / f"空ファイル_{idx}.pdf").write_bytes(b"")
            else:
                pdf_img.save(source_dir / f"練習問題MC{idx:02d}_解答.pdf", "PDF")

        api.load_source(str(source_dir), recursive=False)
        total_loaded = len(api.sorter.files)
        assert total_loaded >= 20

        # Fetch thumbnails chunk asynchronously
        chunk_res = api.fetch_thumbnails_chunk([0, 1, 2])
        assert chunk_res["success"] and "thumbnails" in chunk_res

        # Rapid fire sorting (simulating fast key repeat 1-9)
        t0 = time.perf_counter()
        sorted_count = 0
        while api.sorter.current_file() is not None:
            res = api.sort_to(0)
            assert res["success"]
            sorted_count += 1
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        avg_ms = elapsed_ms / max(1, sorted_count)
        print(f"✓ Rapid-fire sorted {sorted_count} files (including corrupted PDFs) in {elapsed_ms:.1f}ms (avg {avg_ms:.2f}ms/file) with ZERO crashes!")

        print("ALL INTEGRATION & STRESS TESTS PASSED PERFECTLY!")

    finally:
        shutil.rmtree(test_dir, ignore_errors=True)

if __name__ == "__main__":
    run_integration_test()
