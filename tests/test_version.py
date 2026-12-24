from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
FIVE_PART = "0.13.0.0.1"
ISO_NAME = f"aetheros-live-{FIVE_PART}-amd64.iso"


def test_project_version_is_exactly_five_parts() -> None:
    version = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert version == FIVE_PART
    parts = version.split(".")
    assert parts == ["0", "13", "0", "0", "1"]
    assert version.count(".") == 4


def test_iso_name_and_manifest_keep_five_part_version() -> None:
    version = (REPO_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    iso_name = f"aetheros-live-{version}-amd64.iso"
    assert iso_name == ISO_NAME
    assert iso_name.endswith("-amd64.iso")
    # ISO 9660 volume id stays short; the version lives in the file name.
    assert len("AETHEROS_LIVE") <= 32
    build = (REPO_ROOT / "iso" / "build-iso.sh").read_text(encoding="utf-8")
    assert 'ISO_NAME="aetheros-live-${VERSION}-${ARCH}.iso"' in build
    workflow = (REPO_ROOT / ".github" / "workflows" / "iso.yml").read_text(encoding="utf-8")
    assert 'iso_name="aetheros-live-${version}-amd64.iso"' in workflow
    sums_line = f"{'a' * 64}  {ISO_NAME}"
    match = re.match(r"^\s*([0-9a-fA-F]{64})\s+\*?(.+?)\s*$", sums_line)
    assert match is not None
    assert match.group(2) == ISO_NAME


def test_packaging_and_docs_use_five_part_version() -> None:
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert f'version = "{FIVE_PART}"' in pyproject
    config = (REPO_ROOT / "config" / "aether.yaml").read_text(encoding="utf-8")
    assert f'version: "{FIVE_PART}"' in config
    api = (REPO_ROOT / "lib" / "aether_api_app.py").read_text(encoding="utf-8")
    assert "VERSION" in api
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    live = (REPO_ROOT / "docs" / "LIVE_ISO.md").read_text(encoding="utf-8")
    assert ISO_NAME in readme
    assert ISO_NAME in live
    changelog = (REPO_ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert "## [0.13.0.0.1]" in changelog
    assert "## [0.13.0]" in changelog
    assert "not Semantic Versioning" in changelog
