#!/usr/bin/env python3
"""Minimal release integrity checks for the Home Assistant integration payload."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "custom_components" / "powerwalker_ups"
REQUIRED_FILES = ("README.md", "LICENSE", "CHANGELOG.md", "hacs.json")
REQUIRED_MANIFEST = {"codeowners", "documentation", "domain", "issue_tracker", "name", "version"}
ALLOWED_REPOSITORY_KEYS = {
    "content_in_root", "country", "filename", "hacs", "hide_default_branch",
    "homeassistant", "persistent_directory", "render_readme", "zip_release", "name",
}


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    for name in REQUIRED_FILES:
        assert (ROOT / name).is_file(), f"missing {name}"
    manifest = load(PACKAGE / "manifest.json")
    hacs = load(ROOT / "hacs.json")
    assert REQUIRED_MANIFEST <= set(manifest), "manifest required keys"
    assert manifest["domain"] == "powerwalker_ups"
    assert manifest["config_flow"] is True
    assert manifest["documentation"].startswith("https://github.com/")
    assert manifest["issue_tracker"].startswith("https://github.com/")
    assert isinstance(manifest["requirements"], list) and manifest["requirements"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"]), "manifest SemVer"
    assert hacs.get("name") == "PowerWalker UPS" and set(hacs) <= ALLOWED_REPOSITORY_KEYS

    components = [entry.name for entry in (ROOT / "custom_components").iterdir() if not entry.name.startswith(".")]
    assert components == ["powerwalker_ups"], "one integration package"
    const_source = (PACKAGE / "const.py").read_text(encoding="utf-8")
    version = re.search(r'^VERSION\s*=\s*"([^"]+)"', const_source, re.MULTILINE)
    assert version and version.group(1) == manifest["version"], "runtime version matches manifest"

    strings = load(PACKAGE / "strings.json")
    for language in ("en", "pl"):
        assert load(PACKAGE / "translations" / f"{language}.json").keys() == strings.keys()
    icon = (PACKAGE / "brand" / "icon.png").read_bytes()
    assert icon[:8] == b"\x89PNG\r\n\x1a\n" and icon[12:16] == b"IHDR"
    for module in PACKAGE.rglob("*.py"):
        compile(module.read_text(encoding="utf-8"), str(module), "exec")
    print(f"OK integration {manifest['version']}: manifest, metadata, translations, brand icon and Python syntax")


if __name__ == "__main__":
    main()
