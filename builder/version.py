import json
import re
from typing import Dict, Tuple

from .config import (
    CONSTANTS_PY,
    CONSTANTS_TS,
    PACKAGE_JSON,
    INSTALLER_ISS,
    INDEX_HTML,
)

SEMVER_REGEX = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def validate_semver(version_str: str) -> bool:
    """Validate that version string follows X.Y.Z semantic versioning."""
    return bool(SEMVER_REGEX.match(version_str.strip()))


def parse_semver(version_str: str) -> Tuple[int, int, int]:
    """Parse X.Y.Z into (major, minor, patch) integers."""
    m = SEMVER_REGEX.match(version_str.strip())
    if not m:
        raise ValueError(f"不正なバージョン形式です (X.Y.Z 形式で指定してください): {version_str}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def bump_semver(current_version: str, bump_type: str) -> str:
    """Increment version by 'patch', 'minor', or 'major'."""
    major, minor, patch = parse_semver(current_version)
    b_type = bump_type.lower().strip()
    if b_type == "patch":
        return f"{major}.{minor}.{patch + 1}"
    elif b_type == "minor":
        return f"{major}.{minor + 1}.0"
    elif b_type == "major":
        return f"{major + 1}.0.0"
    else:
        raise ValueError(f"未対応のバンプ種別です: {bump_type}")


def to_windows_four_part_version(version_str: str) -> str:
    """Convert X.Y.Z to Windows 4-part version X.Y.Z.0 for Nuitka metadata."""
    major, minor, patch = parse_semver(version_str)
    return f"{major}.{minor}.{patch}.0"


def get_all_file_versions() -> Dict[str, str]:
    """Read current version string from all 4 version-tracked files."""
    versions: Dict[str, str] = {}

    # 1. src/constants.py
    if CONSTANTS_PY.exists():
        text = CONSTANTS_PY.read_text(encoding="utf-8")
        m = re.search(r'^APP_VERSION\s*=\s*["\']([^"\']+)["\']', text, re.MULTILINE)
        versions["src/constants.py"] = m.group(1) if m else "MISSING"

    # 2. frontend/src/constants.ts
    if CONSTANTS_TS.exists():
        text = CONSTANTS_TS.read_text(encoding="utf-8")
        m = re.search(r'BUILD_VERSION:\s*["\']([^"\']+)["\']', text)
        versions["frontend/src/constants.ts"] = m.group(1) if m else "MISSING"

    # 3. frontend/package.json
    if PACKAGE_JSON.exists():
        data = json.loads(PACKAGE_JSON.read_text(encoding="utf-8"))
        versions["frontend/package.json"] = str(data.get("version", "MISSING"))

    # 4. installer.iss
    if INSTALLER_ISS.exists():
        text = INSTALLER_ISS.read_text(encoding="utf-8")
        m = re.search(r'^#define\s+MyAppVersion\s+"([^"]+)"', text, re.MULTILINE)
        versions["installer.iss"] = m.group(1) if m else "MISSING"

    return versions


def get_current_version() -> str:
    """Return authoritative version from src/constants.py."""
    versions = get_all_file_versions()
    ver = versions.get("src/constants.py", "2.0.0")
    return ver if validate_semver(ver) else "2.0.0"


def verify_version_sync() -> Tuple[bool, Dict[str, str]]:
    """Verify all tracked files share the exact same semantic version."""
    versions = get_all_file_versions()
    unique_vals = set(versions.values())
    is_synced = (len(unique_vals) == 1) and ("MISSING" not in unique_vals)
    return is_synced, versions


def sync_version_across_files(new_version: str) -> Dict[str, str]:
    """Update version string across all tracked files atomically."""
    clean_ver = new_version.strip().lstrip("vV")
    if not validate_semver(clean_ver):
        raise ValueError(f"不正なバージョン番号です: {new_version} (例: 2.0.1)")

    # 1. Update src/constants.py
    if CONSTANTS_PY.exists():
        content = CONSTANTS_PY.read_text(encoding="utf-8")
        content = re.sub(
            r'^(APP_VERSION\s*=\s*)["\'][^"\']+["\']',
            rf'\g<1>"{clean_ver}"',
            content,
            flags=re.MULTILINE,
        )
        CONSTANTS_PY.write_text(content, encoding="utf-8")

    # 2. Update frontend/src/constants.ts
    if CONSTANTS_TS.exists():
        content = CONSTANTS_TS.read_text(encoding="utf-8")
        content = re.sub(
            r"(BUILD_VERSION:\s*)['\"][^'\"]+['\"]",
            rf"\g<1>'{clean_ver}'",
            content,
        )
        CONSTANTS_TS.write_text(content, encoding="utf-8")

    # 3. Update frontend/package.json
    if PACKAGE_JSON.exists():
        data = json.loads(PACKAGE_JSON.read_text(encoding="utf-8"))
        data["version"] = clean_ver
        PACKAGE_JSON.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    # 4. Update installer.iss
    if INSTALLER_ISS.exists():
        content = INSTALLER_ISS.read_text(encoding="utf-8")
        content = re.sub(
            r'^(#define\s+MyAppVersion\s+)"[^"]+"',
            rf'\g<1>"{clean_ver}"',
            content,
            flags=re.MULTILINE,
        )
        INSTALLER_ISS.write_text(content, encoding="utf-8")

    # 5. Update frontend/index.html (badge and about modal placeholder)
    if INDEX_HTML.exists():
        content = INDEX_HTML.read_text(encoding="utf-8")
        content = re.sub(
            r'(<span id="app-version-badge">)v[^<]+(</span>)',
            rf'\g<1>v{clean_ver}\g<2>',
            content,
        )
        content = re.sub(
            r'(<span id="about-version-text" class="about-version-pill">)Version [^<]+(</span>)',
            rf'\g<1>Version {clean_ver}\g<2>',
            content,
        )
        INDEX_HTML.write_text(content, encoding="utf-8")

    return get_all_file_versions()
