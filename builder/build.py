import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import List

from .config import (
    PROJECT_ROOT,
    FRONTEND_DIR,
    FRONTEND_DIST_DIR,
    DIST_DIR,
    INSTALLER_OUT_DIR,
    ICON_FILE,
    ICON_GENERATOR,
    INSTALLER_ISS,
    EXE_FILENAME,
    SETUP_FILENAME,
    MANIFEST_FILENAME,
    SHA256_FILENAME,
    APP_NAME,
    APP_DISPLAY_NAME,
    APP_TITLE,
    APP_AUTHOR,
    APP_COMPANY,
    APP_COPYRIGHT,
    NUITKA_NOFOLLOW_MODULES,
    find_iscc_executable,
    get_python_executable,
)
from .version import (
    get_current_version,
    get_all_file_versions,
    verify_version_sync,
    bump_semver,
    sync_version_across_files,
    to_windows_four_part_version,
)
from .quality import run_all_quality_gates
from .menu import BuildPlan, run_interactive_menu


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_dist_directory() -> bool:
    """Clean dist/ directory and Nuitka intermediate build folders."""
    print("[Clean] dist/ および中間ビルドキャッシュをクリーンアップしています...")
    try:
        if DIST_DIR.exists():
            shutil.rmtree(DIST_DIR, ignore_errors=True)
        DIST_DIR.mkdir(parents=True, exist_ok=True)

        cache_dir = PROJECT_ROOT / ".datasorter" / "nuitka_cache"
        if cache_dir.exists():
            for item in os.listdir(cache_dir):
                if item != "downloads":
                    target = cache_dir / item
                    if target.is_dir():
                        shutil.rmtree(target, ignore_errors=True)
                    else:
                        target.unlink(missing_ok=True)

        zig_cache = PROJECT_ROOT / ".datasorter" / "zig_cache"
        if zig_cache.exists():
            shutil.rmtree(zig_cache, ignore_errors=True)

        print("  [✓] dist/ および中間キャッシュを初期化しました。")
        return True
    except Exception as e:
        print(f"  [✗] クリーンアップエラー (Exeが起動中でないか確認してください): {e}")
        return False


def build_frontend() -> bool:
    """Run TypeScript typecheck and Vite production bundle."""
    print("\n[Frontend] フロントエンド (TypeScript + Vite) をビルド中...")
    npm_cmd = "npm.cmd" if sys.platform == "win32" else "npm"
    res = subprocess.run(
        [npm_cmd, "--prefix", str(FRONTEND_DIR), "run", "build"],
        cwd=str(PROJECT_ROOT),
    )
    if res.returncode != 0:
        print("  [✗] フロントエンドのビルドに失敗しました。")
        return False
    print("  [✓] フロントエンドのバンドルが完了しました (frontend/dist/)。")
    return True


def ensure_icon_exists() -> bool:
    """Ensure assets/icon.ico exists, generating it if necessary."""
    if ICON_FILE.exists():
        print(f"\n[Assets] アイコン確認完了: {ICON_FILE.relative_to(PROJECT_ROOT)}")
        return True
    print("\n[Assets] アイコンが見つからないため自動生成します...")
    py_exe = get_python_executable()
    res = subprocess.run([py_exe, str(ICON_GENERATOR)], cwd=str(PROJECT_ROOT))
    return res.returncode == 0 and ICON_FILE.exists()


def build_nuitka_exe(
    version_str: str, enable_lto: bool = True, jobs: int | None = None
) -> bool:
    """Compile Python backend + bundled frontend into standalone Windows Exe via Nuitka."""
    if jobs is None:
        total_cpus = os.cpu_count() or 4
        # Leave 2 cores free for system/user responsiveness (e.g. 12 cores -> 10 cores)
        jobs = max(1, total_cpus - 2)

    print(f"\n[Nuitka] 単体 Exe ({EXE_FILENAME} v{version_str}) をコンパイル中...")
    print(
        f"         最適化モード: {'商用リリース LTO=YES (最高最適化)' if enable_lto else '開発ビルド LTO=NO (高速コンパイル)'}"
    )
    print(f"         並列コンパイルジョブ数: {jobs} コア")

    # Ensure previous interrupted build directory is cleaned to avoid source generation collisions
    main_build_dir = DIST_DIR / "main.build"
    if main_build_dir.exists():
        shutil.rmtree(main_build_dir, ignore_errors=True)

    py_exe = get_python_executable()
    win_ver = to_windows_four_part_version(version_str)
    lto_flag = "yes" if enable_lto else "no"

    cmd: List[str] = [
        py_exe,
        "-m",
        "nuitka",
        "--standalone",
        "--onefile",
        f"--lto={lto_flag}",
        f"--jobs={jobs}",
        "--windows-console-mode=disable",
        f"--windows-icon-from-ico={ICON_FILE}",
        f"--windows-company-name={APP_COMPANY}",
        f"--windows-product-name={APP_NAME}",
        f"--windows-file-description={APP_TITLE}",
        f"--windows-file-version={win_ver}",
        f"--windows-product-version={win_ver}",
        "--assume-yes-for-downloads",
        "--update-check=never",
        # Anti-bloat automatic exclusions
        "--noinclude-pytest-mode=nofollow",
        "--noinclude-unittest-mode=nofollow",
        "--noinclude-setuptools-mode=nofollow",
        "--noinclude-pydoc-mode=nofollow",
        "--noinclude-IPython-mode=nofollow",
        "--noinclude-dask-mode=nofollow",
        "--noinclude-numba-mode=nofollow",
    ]

    # Explicit exclusions of bloat and unused modules
    for mod in NUITKA_NOFOLLOW_MODULES:
        cmd.append(f"--nofollow-import-to={mod}")

    # Bundled data files (Frontend Vite distribution + single icon.ico)
    cmd.extend(
        [
            f"--include-data-dir={FRONTEND_DIST_DIR}=frontend/dist",
            f"--include-data-files={ICON_FILE}=assets/icon.ico",
            f"--output-dir={DIST_DIR}",
            f"--output-filename={EXE_FILENAME}",
            "src/main.py",
        ]
    )

    res = subprocess.run(cmd, cwd=str(PROJECT_ROOT))
    exe_path = DIST_DIR / EXE_FILENAME
    if res.returncode != 0 or not exe_path.exists():
        print("  [✗] Nuitka ビルドに失敗しました。")
        return False

    size_mb = exe_path.stat().st_size / (1024 * 1024)
    print(f"  [✓] 単体 Exe 生成完了: {exe_path} ({size_mb:.2f} MB)")
    return True


def build_inno_installer() -> bool:
    """Compile Japanese Windows installer using Inno Setup 6 (ISCC.exe)."""
    print(f"\n[Installer] 日本語インストーラ ({SETUP_FILENAME}) を作成中...")
    exe_path = DIST_DIR / EXE_FILENAME
    if not exe_path.exists():
        print(f"  [✗] {exe_path} が存在しません。先に Exe ビルドを実行してください。")
        return False

    iscc = find_iscc_executable()
    if not iscc:
        print("  [!] Inno Setup 6 (ISCC.exe) が見つかりませんでした。")
        print(
            "      インストーラを作成するには Inno Setup 6 をインストールしてください:"
        )
        print(
            "      winget install JRSoftware.InnoSetup または https://jrsoftware.org/isdl.php"
        )
        return False

    res = subprocess.run([str(iscc), str(INSTALLER_ISS)], cwd=str(PROJECT_ROOT))
    setup_path = INSTALLER_OUT_DIR / SETUP_FILENAME
    if res.returncode != 0 or not setup_path.exists():
        print("  [✗] Inno Setup インストーラの生成に失敗しました。")
        return False

    size_mb = setup_path.stat().st_size / (1024 * 1024)
    print(f"  [✓] インストーラ生成完了: {setup_path} ({size_mb:.2f} MB)")
    return True


def generate_release_manifest_and_hashes(plan: BuildPlan) -> None:
    """Write SHA256SUMS.txt and build_manifest.json in dist/ for commercial traceability."""
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    artifacts = []
    sha_lines = []

    candidates = [
        DIST_DIR / EXE_FILENAME,
        INSTALLER_OUT_DIR / SETUP_FILENAME,
    ]

    for fpath in candidates:
        if fpath.exists():
            digest = compute_sha256(fpath)
            rel_name = fpath.relative_to(DIST_DIR).as_posix()
            sha_lines.append(f"{digest}  {rel_name}")
            artifacts.append(
                {
                    "file": rel_name,
                    "size_bytes": fpath.stat().st_size,
                    "sha256": digest,
                }
            )

    if sha_lines:
        sha_file = DIST_DIR / SHA256_FILENAME
        sha_file.write_text("\n".join(sha_lines) + "\n", encoding="utf-8")

    manifest = {
        "product": APP_NAME,
        "display_name": APP_DISPLAY_NAME,
        "version": plan.target_version,
        "publisher": APP_AUTHOR,
        "copyright": APP_COPYRIGHT,
        "profile": plan.profile,
        "lto_enabled": plan.enable_lto,
        "built_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "artifacts": artifacts,
    }
    manifest_file = DIST_DIR / MANIFEST_FILENAME
    manifest_file.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"\n[Manifest] 商用ビルド証明・ハッシュを生成しました: {MANIFEST_FILENAME}, {SHA256_FILENAME}"
    )


def open_output_in_explorer(target_dir: Path) -> None:
    """Open the output folder in Windows Explorer."""
    if sys.platform != "win32" or not target_dir.exists():
        return
    try:
        print(f"[Explorer] 出力先フォルダを開いています: {target_dir}")
        os.startfile(str(target_dir))  # type: ignore
    except Exception as e:
        print(f"  [!] フォルダの自動表示に失敗しました: {e}")


def execute_build_plan(plan: BuildPlan) -> int:
    """Execute all steps specified in a BuildPlan. Return 0 on success, non-zero on failure."""
    start_time = time.time()

    # 1. Optional Clean
    if plan.clean_before_build:
        if not clean_dist_directory():
            return 1
        if plan.profile == "clean":
            return 0

    # 2. Version Sync (Always ensure all 4 files match target_version)
    if plan.version_changed:
        print(
            f"\n[Version] バージョンを v{plan.target_version} に更新し、全4ファイルを同期しています..."
        )
    sync_map = sync_version_across_files(plan.target_version)
    if plan.version_changed:
        for fname, ver in sync_map.items():
            print(f"  [✓] {fname} -> v{ver}")

    # 3. Pre-build Commercial Quality Gate
    if plan.run_quality_gate:
        if not run_all_quality_gates(verbose=True):
            print(
                "\n[ABORT] 品質検証ゲートを通過できなかったため、ビルドを中止しました。"
            )
            return 1

    # 4. Frontend Build
    if plan.build_frontend:
        if not build_frontend():
            return 1

    # 5. Icon & Nuitka Exe Build
    if plan.build_exe:
        if not ensure_icon_exists():
            print("  [✗] アイコンの準備に失敗しました。")
            return 1
        if not build_nuitka_exe(
            plan.target_version, enable_lto=plan.enable_lto, jobs=plan.jobs
        ):
            return 1

    # 6. Inno Setup Installer Build
    if plan.build_installer:
        if not build_inno_installer():
            return 1

    # 7. Generate SHA256 & Build Manifest if Exe or Installer was built
    if plan.build_exe or plan.build_installer:
        generate_release_manifest_and_hashes(plan)

    elapsed = time.time() - start_time
    print("\n" + "=" * 66)
    print(
        f"  ★ ビルド完了! ({APP_DISPLAY_NAME} v{plan.target_version} | 所要時間: {elapsed:.1f}秒)"
    )
    if (DIST_DIR / EXE_FILENAME).exists():
        print(f"  ・単体 Exe     : {DIST_DIR / EXE_FILENAME}")
    if (INSTALLER_OUT_DIR / SETUP_FILENAME).exists():
        print(f"  ・インストーラ : {INSTALLER_OUT_DIR / SETUP_FILENAME}")
    print("=" * 66)

    # 8. Open Explorer automatically if enabled
    if plan.open_explorer_after:
        if plan.build_installer and INSTALLER_OUT_DIR.exists():
            open_output_in_explorer(INSTALLER_OUT_DIR)
        elif DIST_DIR.exists():
            open_output_in_explorer(DIST_DIR)

    return 0


def show_version_status() -> int:
    """Print version synchronization table across all tracked files."""
    synced, ver_map = verify_version_sync()
    print("\n" + "=" * 58)
    print(f"  {APP_DISPLAY_NAME} ({APP_NAME}) バージョン＆ブランド状態")
    print(
        f"  Publisher: {APP_AUTHOR} | Install Path: {{localappdata}}\\{APP_AUTHOR}\\{APP_NAME}"
    )
    print("=" * 58)
    for fname, ver in ver_map.items():
        print(f"  ・{fname:<28} : v{ver}")
    print("-" * 58)
    print(
        f"  同期ステータス: {'✓ 完全一致 (OK)' if synced else '✗ 不一致あり (要同期)'}"
    )
    print("=" * 58 + "\n")
    return 0 if synced else 1


def parse_cli_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=f"{APP_DISPLAY_NAME} ({APP_NAME}) 商用ビルド＆リリースマネージャー (Publisher: {APP_AUTHOR})"
    )
    parser.add_argument(
        "--profile",
        choices=[
            "release",
            "dev",
            "fast_exe",
            "frontend_only",
            "installer_only",
            "clean",
        ],
        help="ビルドプロファイル (引数なしで実行すると対話式メニューが起動します)",
    )
    parser.add_argument(
        "--bump",
        choices=["patch", "minor", "major"],
        help="セマンティックバージョンを自動インクリメントして全ファイルを同期 (patch / minor / major)",
    )
    parser.add_argument(
        "--set-version",
        metavar="X.Y.Z",
        help="バージョン番号を直接指定して全ファイルを同期 (例: 2.1.0)",
    )
    parser.add_argument(
        "--installer",
        action="store_true",
        help="Inno Setup で日本語インストーラ (DataSorter_Setup.exe) も生成する",
    )
    parser.add_argument(
        "--skip-frontend",
        action="store_true",
        help="フロントエンド (Vite) の再ビルドをスキップする",
    )
    parser.add_argument(
        "--skip-quality-gate",
        action="store_true",
        help="ビルド前の単体テスト・品質検査ゲートをスキップする",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="ビルド前に dist/ フォルダをクリーンアップする",
    )
    parser.add_argument(
        "--no-explorer",
        action="store_true",
        help="ビルド完了後にエクスプローラーを自動で開かない",
    )
    parser.add_argument(
        "--show-version",
        action="store_true",
        help="現在のバージョンと全ファイルの同期状態を表示して終了",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=None,
        help="Nuitka Cコンパイルの並列ジョブ数 (デフォルト: CPUコア数 - 2 コア)",
    )
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="品質検査ゲートとフロントエンドビルド検証のみを実行して終了",
    )
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    if argv is None:
        argv = sys.argv[1:]

    # 1. If no CLI arguments provided -> launch interactive console menu!
    if len(argv) == 0:
        plan = run_interactive_menu()
        if plan is None:
            return 0
        return execute_build_plan(plan)

    args = parse_cli_args(argv)

    if args.show_version:
        return show_version_status()

    curr_ver = get_current_version()
    target_ver = curr_ver
    if args.set_version:
        target_ver = args.set_version.strip().lstrip("vV")
    elif args.bump:
        target_ver = bump_semver(curr_ver, args.bump)

    version_changed = target_ver != curr_ver

    if args.check_only:
        if version_changed:
            sync_version_across_files(target_ver)
        ok = run_all_quality_gates(verbose=True) and build_frontend()
        return 0 if ok else 1

    # Determine profile from CLI flags
    profile = args.profile or ("release" if args.installer else "dev")

    if (
        args.clean
        and not args.profile
        and not args.installer
        and not args.bump
        and not args.set_version
    ):
        # Only --clean was passed
        return 0 if clean_dist_directory() else 1

    plan = BuildPlan(
        target_version=target_ver,
        version_changed=version_changed,
        profile=profile,
        run_quality_gate=not args.skip_quality_gate and profile != "fast_exe",
        build_frontend=(not args.skip_frontend)
        and profile in ("release", "dev", "frontend_only"),
        build_exe=profile in ("release", "dev", "fast_exe"),
        enable_lto=(profile == "release"),
        build_installer=args.installer or profile in ("release", "installer_only"),
        clean_before_build=args.clean or (profile == "clean"),
        open_explorer_after=not args.no_explorer,
        jobs=args.jobs,
    )

    return execute_build_plan(plan)


if __name__ == "__main__":
    sys.exit(main())
