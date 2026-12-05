import os
import re
import subprocess
from typing import List, Tuple

from .config import (
    PROJECT_ROOT,
    FRONTEND_DIR,
    INSTALLER_ISS,
    get_python_executable,
)
from .version import verify_version_sync


def check_dom_id_integrity() -> Tuple[bool, List[str]]:
    """Verify every static getElementById('...') in main.ts exists in index.html."""
    index_html = FRONTEND_DIR / "index.html"
    main_ts = FRONTEND_DIR / "src" / "main.ts"

    if not index_html.exists() or not main_ts.exists():
        return False, ["index.html または main.ts が見つかりません"]

    html_content = index_html.read_text(encoding="utf-8")
    ts_content = main_ts.read_text(encoding="utf-8")

    # Extract all id="..." from index.html
    html_ids = set(re.findall(r'\bid=["\']([^"\']+)["\']', html_content))

    # Extract all static getElementById('...') from main.ts
    referenced_ids = set(re.findall(r'getElementById\(\s*["\']([^"\'$]+)["\']\s*\)', ts_content))

    missing_ids = sorted(referenced_ids - html_ids)
    return len(missing_ids) == 0, missing_ids


def check_brand_and_installer_integrity() -> Tuple[bool, List[str]]:
    """Verify commercial publisher 'sam-hat-86' and installer paths are properly configured."""
    errors: List[str] = []
    from src import constants

    if getattr(constants, "APP_AUTHOR", "") != "sam-hat-86":
        errors.append(f"constants.APP_AUTHOR が 'sam-hat-86' ではありません: {getattr(constants, 'APP_AUTHOR', None)}")
    if getattr(constants, "APP_COMPANY", "") != "sam-hat-86":
        errors.append(f"constants.APP_COMPANY が 'sam-hat-86' ではありません: {getattr(constants, 'APP_COMPANY', None)}")

    if INSTALLER_ISS.exists():
        iss_text = INSTALLER_ISS.read_text(encoding="utf-8")
        if '#define MyAppPublisher "sam-hat-86"' not in iss_text:
            errors.append("installer.iss の MyAppPublisher が 'sam-hat-86' ではありません")
        if (
            "DefaultDirName={localappdata}\\{#MyAppPublisher}\\{#MyAppName}" not in iss_text
            and "DefaultDirName={userpf}\\{#MyAppPublisher}\\{#MyAppName}" not in iss_text
            and "DefaultDirName={localappdata}\\sam-hat-86\\" not in iss_text
        ):
            errors.append("installer.iss の DefaultDirName が {localappdata}\\sam-hat-86/* に設定されていません")
    else:
        errors.append("installer.iss が見つかりません")

    return len(errors) == 0, errors


def run_unit_tests() -> Tuple[bool, str]:
    """Run all Python unit tests in tests/ directory."""
    py_exe = get_python_executable()
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    res = subprocess.run(
        [py_exe, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    output = (res.stdout or "") + "\n" + (res.stderr or "")
    return res.returncode == 0, output.strip()


def run_all_quality_gates(verbose: bool = True) -> bool:
    """Execute all commercial pre-build quality gates. Return True if all pass."""
    if verbose:
        print("\n" + "=" * 62)
        print("  [Quality Gate] 商用ビルド前 品質検証ゲートを実行中...")
        print("=" * 62)

    # Gate 1: Version synchronization across all 4 files
    synced, ver_map = verify_version_sync()
    if not synced:
        print("  [✗] Gate 1 失敗: バージョン番号がファイル間で不一致です:")
        for fname, ver in ver_map.items():
            print(f"      - {fname}: {ver}")
        return False
    if verbose:
        ver_val = next(iter(ver_map.values()))
        print(f"  [✓] Gate 1 通過: 全4ファイルのバージョン完全一致 (v{ver_val})")

    # Gate 2: Brand & Installer Metadata (sam-hat-86)
    brand_ok, brand_errors = check_brand_and_installer_integrity()
    if not brand_ok:
        print("  [✗] Gate 2 失敗: ブランド・インストーラ設定エラー:")
        for err in brand_errors:
            print(f"      - {err}")
        return False
    if verbose:
        print("  [✓] Gate 2 通過: 発行元 (sam-hat-86) ＆ インストール先構成 正常")

    # Gate 3: HTML / TypeScript DOM ID Binding Integrity
    dom_ok, missing_ids = check_dom_id_integrity()
    if not dom_ok:
        print("  [✗] Gate 3 失敗: index.html に不足している DOM ID があります:")
        for mid in missing_ids:
            print(f"      - #{mid}")
        return False
    if verbose:
        print("  [✓] Gate 3 通過: HTML / TypeScript DOM ID 整合性 100% 一致")

    # Gate 4: Python Unit Test Suite
    if verbose:
        print("  [...] Gate 4 実行中: Python 単体テストスイート (unittest)...")
    tests_ok, test_output = run_unit_tests()
    if not tests_ok:
        print("  [✗] Gate 4 失敗: 単体テストでエラーが発生しました:")
        print(test_output)
        return False
    if verbose:
        print("  [✓] Gate 4 通過: Python 全単体テスト パス")
        print("=" * 62 + "\n")

    return True
