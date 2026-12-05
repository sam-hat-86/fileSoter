from dataclasses import dataclass
from typing import Optional

from .config import APP_NAME, APP_DISPLAY_NAME, APP_AUTHOR
from .version import (
    get_current_version,
    bump_semver,
    validate_semver,
)


@dataclass
class BuildPlan:
    target_version: str
    version_changed: bool
    profile: (
        str  # "release", "dev", "fast_exe", "frontend_only", "installer_only", "clean"
    )
    run_quality_gate: bool
    build_frontend: bool
    build_exe: bool
    enable_lto: bool
    build_installer: bool
    clean_before_build: bool
    open_explorer_after: bool = True
    jobs: Optional[int] = None


def _prompt_choice(
    prompt_text: str, valid_choices: list[str], default: str = "1"
) -> str:
    while True:
        try:
            raw = input(f"{prompt_text} [デフォルト: {default}]: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nキャンセルされました。")
            return "0"
        if not raw:
            return default
        if raw in valid_choices:
            return raw
        print(
            f"  [!] 無効な選択です ({', '.join(valid_choices)} のいずれかを入力してください)"
        )


def run_interactive_menu() -> Optional[BuildPlan]:
    """Display interactive CLI menu and return chosen BuildPlan (or None if cancelled)."""
    curr_ver = get_current_version()
    patch_ver = bump_semver(curr_ver, "patch")
    minor_ver = bump_semver(curr_ver, "minor")
    major_ver = bump_semver(curr_ver, "major")

    print("\n" + "=" * 66)
    print(f"  {APP_DISPLAY_NAME} ({APP_NAME}) ― 商用ビルド＆リリースマネージャー")
    print(f"  Publisher: {APP_AUTHOR} | 現在のバージョン: v{curr_ver}")
    print("=" * 66)

    # Step 1: Select Build Profile first (so clean/cancel don't unnecessarily ask version)
    print("\n【ステップ 1/2】ビルドモード（プロファイル）を選択してください:")
    print(
        "  [1] ★ 商用リリースビルド(品質検査,Frontend,Nuitka LTO最高最適化,インストーラ,SHA256)"
    )
    print("  [2] 開発確認ビルド       (品質検査,Frontend,単体Exe[コンパイル時間優先])")
    print("  [3] 高速Exeビルド        (Frontendスキップ,単体Exe[Python変更のみの時])")
    print("  [4] 品質検査＆Frontend   (全テスト実行,Viteバンドルのみ)")
    print("  [5] インストーラのみ生成 (既存のdist/DataSorter.exeからSetup.exeを作成)")
    print("  [6] クリーンアップ       (dist/フォルダと中間キャッシュを初期化)")
    print("  [0] キャンセルして終了")

    profile_choice = _prompt_choice(
        "番号を選択してください", ["0", "1", "2", "3", "4", "5", "6"], default="1"
    )
    if profile_choice == "0":
        print("ビルドをキャンセルしました。")
        return None

    if profile_choice == "6":
        return BuildPlan(
            target_version=curr_ver,
            version_changed=False,
            profile="clean",
            run_quality_gate=False,
            build_frontend=False,
            build_exe=False,
            enable_lto=False,
            build_installer=False,
            clean_before_build=True,
            open_explorer_after=False,
        )

    # Step 2: Select Version Update Strategy
    print("\n【ステップ 2/2】バージョンの更新方法を選択してください:")
    print(f"  [1] 現在のバージョンを維持 (v{curr_ver})")
    print(f"  [2] パッチ更新   (v{curr_ver} -> v{patch_ver})  [バグ修正・微調整]")
    print(f"  [3] マイナー更新 (v{curr_ver} -> v{minor_ver})  [新機能・UI改善]")
    print(f"  [4] メジャー更新 (v{curr_ver} -> v{major_ver})  [大型アップデート]")
    print("  [5] バージョン番号を直接入力 (X.Y.Z)")
    print("  [0] キャンセル")

    ver_choice = _prompt_choice(
        "番号を選択してください", ["0", "1", "2", "3", "4", "5"], default="1"
    )
    if ver_choice == "0":
        print("ビルドをキャンセルしました。")
        return None

    target_ver = curr_ver
    if ver_choice == "2":
        target_ver = patch_ver
    elif ver_choice == "3":
        target_ver = minor_ver
    elif ver_choice == "4":
        target_ver = major_ver
    elif ver_choice == "5":
        while True:
            custom = (
                input("  新しいバージョン番号を入力してください (例: 2.1.0): ")
                .strip()
                .lstrip("vV")
            )
            if validate_semver(custom):
                target_ver = custom
                break
            print("  [!] X.Y.Z 形式（半角数字とドット、例: 2.1.0）で入力してください。")

    version_changed = target_ver != curr_ver

    # Map profile choice to BuildPlan
    profile_map = {
        "1": BuildPlan(
            target_version=target_ver,
            version_changed=version_changed,
            profile="release",
            run_quality_gate=True,
            build_frontend=True,
            build_exe=True,
            enable_lto=True,
            build_installer=True,
            clean_before_build=False,
            open_explorer_after=True,
        ),
        "2": BuildPlan(
            target_version=target_ver,
            version_changed=version_changed,
            profile="dev",
            run_quality_gate=True,
            build_frontend=True,
            build_exe=True,
            enable_lto=False,
            build_installer=False,
            clean_before_build=False,
            open_explorer_after=True,
        ),
        "3": BuildPlan(
            target_version=target_ver,
            version_changed=version_changed,
            profile="fast_exe",
            run_quality_gate=False,
            build_frontend=False,
            build_exe=True,
            enable_lto=False,
            build_installer=False,
            open_explorer_after=True,
            clean_before_build=False,
        ),
        "4": BuildPlan(
            target_version=target_ver,
            version_changed=version_changed,
            profile="frontend_only",
            run_quality_gate=True,
            build_frontend=True,
            build_exe=False,
            enable_lto=False,
            build_installer=False,
            clean_before_build=False,
            open_explorer_after=False,
        ),
        "5": BuildPlan(
            target_version=target_ver,
            version_changed=version_changed,
            profile="installer_only",
            run_quality_gate=True,
            build_frontend=False,
            build_exe=False,
            enable_lto=False,
            build_installer=True,
            clean_before_build=False,
            open_explorer_after=True,
        ),
    }

    plan = profile_map[profile_choice]

    print("\n" + "-" * 66)
    print("  【ビルド実行プランの確認】")
    print(
        f"  ・対象バージョン : v{plan.target_version}"
        + (" (全4ファイルを自動更新)" if plan.version_changed else " (維持)")
    )
    print(f"  ・ビルドモード   : {plan.profile.upper()}")
    print(f"  ・品質検査ゲート : {'実行する' if plan.run_quality_gate else 'スキップ'}")
    print(f"  ・Frontendビルド : {'実行する' if plan.build_frontend else 'スキップ'}")
    print(
        f"  ・Nuitka Exe化   : {'実行する (LTO=' + ('ON [商用最高最適化]' if plan.enable_lto else 'OFF [高速コンパイル]') + ')' if plan.build_exe else 'スキップ'}"
    )
    print(
        f"  ・インストーラ化 : {'実行する (sam-hat-86 / Inno Setup)' if plan.build_installer else 'スキップ'}"
    )
    print("-" * 66)

    try:
        confirm = input("この設定でビルドを開始しますか？ [Y/n]: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print("\nキャンセルされました。")
        return None

    if confirm in ("n", "no", "0"):
        print("ビルドをキャンセルしました。")
        return None

    return plan
