#!/usr/bin/env python3
"""Offline Marketplace/hassfest-oriented checks for the standalone integration payload."""

from __future__ import annotations

import ast
import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "custom_components" / "powerwalker_ups"
# Native Home Assistant Marketplace still reads its repository manifest from hacs.json.
REPOSITORY_KEYS = {
    "content_in_root",
    "country",
    "filename",
    "hacs",
    "hide_default_branch",
    "homeassistant",
    "persistent_directory",
    "render_readme",
    "zip_release",
    "name",
}
MANIFEST_REQUIRED = {
    "codeowners",
    "documentation",
    "domain",
    "issue_tracker",
    "name",
    "version",
}
RELEASE = json.loads(
    (ROOT / "docs" / "release-metadata.json").read_text(encoding="utf-8")
)


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


manifest = load(PACKAGE / "manifest.json")
hacs = load(ROOT / "hacs.json")
assert MANIFEST_REQUIRED <= set(manifest), "manifest required keys"
assert manifest["domain"] == "powerwalker_ups"
expected_manifest_keys = ["domain", "name", *sorted(set(manifest) - {"domain", "name"})]
assert list(manifest) == expected_manifest_keys, "hassfest manifest key order"
assert manifest["version"] == RELEASE["version"] == "2.1.0"
assert manifest["config_flow"] is True
assert manifest["integration_type"] == "device"
assert manifest["iot_class"] == "local_polling"
assert manifest["requirements"] == ["pymodbus>=3.13.1"], "follow HA dependency updates"
assert manifest["dependencies"] == [], "no dependency on native modbus integration"
assert "modbus" not in manifest["dependencies"]
assert manifest["documentation"].startswith("https://github.com/")
assert manifest["issue_tracker"].startswith("https://github.com/")
assert set(hacs) <= REPOSITORY_KEYS and "name" in hacs
assert RELEASE["tag"] == "v" + manifest["version"]
assert (ROOT / "README.md").is_file() and (ROOT / "LICENSE").is_file()
assert (ROOT / "CHANGELOG.md").is_file() and (
    ROOT / "docs" / "RELEASE_NOTES_2.1.0.md"
).is_file()

components = [
    p for p in (ROOT / "custom_components").iterdir() if not p.name.startswith(".")
]
assert len(components) == 1 and components[0].name == "powerwalker_ups"
assert list((ROOT / "custom_components").iterdir()) == [PACKAGE]

brand = PACKAGE / "brand" / "icon.png"
assert brand.is_file()
data = brand.read_bytes()
assert data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR"
width, height = struct.unpack(">II", data[16:24])
assert (width, height) == (256, 256), "Marketplace local brand icon"

strings = load(PACKAGE / "strings.json")
for lang in ("en", "pl"):
    translation = load(PACKAGE / "translations" / f"{lang}.json")
    assert translation.keys() == strings.keys()
    if lang == "en":
        assert translation == strings
    assert {"host", "port", "unit_id"} == set(
        translation["config"]["step"]["user"]["data"]
    )
    assert set(translation["options"]["step"]["init"]["data"]) == {"scan_interval"}
    errors = set(translation["config"]["error"])
    assert {
        "cannot_connect",
        "timeout",
        "invalid_unit_id",
        "invalid_response",
        "unsupported_device",
        "missing_registers",
        "invalid_host",
        "already_configured",
        "unknown",
    } <= errors
assert strings == load(PACKAGE / "translations" / "en.json")

const_tree = ast.parse((PACKAGE / "const.py").read_text(encoding="utf-8"))
version = next(
    ast.literal_eval(node.value)
    for node in const_tree.body
    if isinstance(node, ast.Assign)
    and any(isinstance(t, ast.Name) and t.id == "VERSION" for t in node.targets)
)
assert version == manifest["version"]

runtime = [p for p in PACKAGE.rglob("*.py") if "__pycache__" not in p.parts]
write_methods = re.compile(
    r"(?:\.|\b)(?:write_register|write_registers|write_coil|write_coils|mask_write_register|read_coil|read_discrete_inputs)\s*\("
)
for path in runtime:
    source = path.read_text(encoding="utf-8")
    ast.parse(source, filename=str(path))
    assert not write_methods.search(source), f"non-FC3/Modbus write path in {path.name}"
    assert "pymodbus.client.sync" not in source
    assert not re.search(r"(?<!Async)ModbusTcpClient\(", source)
client_source = (PACKAGE / "modbus_client.py").read_text(encoding="utf-8")
assert "AsyncModbusTcpClient(" in client_source
assert "client.read_holding_registers(" in client_source
print(
    f"OK integration {manifest['version']}: Marketplace repository structure, manifest, EN/PL strings, "
    f"brand icon {width}x{height}, release docs, {len(runtime)} Python modules, read-only FC3 path"
)
