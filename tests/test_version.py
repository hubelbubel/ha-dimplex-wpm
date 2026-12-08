"""Die Version steht an vier Stellen und hat einen Eintrag im CHANGELOG."""

from __future__ import annotations

import json
from pathlib import Path
import re

from custom_components.dimplex_wpm.const import VERSION

ROOT = Path(__file__).parents[1]


def test_version_ueberall_gleich() -> None:
    manifest = json.loads((ROOT / "custom_components/dimplex_wpm/manifest.json").read_text())
    assert manifest["version"] == VERSION
    assert f'const VERSION = "{VERSION}"' in (ROOT / "dev/preview.html").read_text()
    assert f"Version {VERSION}" in (ROOT / "README.md").read_text()
    assert re.search(
        rf"^## {re.escape(VERSION)} – ", (ROOT / "CHANGELOG.md").read_text(), re.MULTILINE
    )
