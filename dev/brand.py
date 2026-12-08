#!/usr/bin/env python3
"""Zeichen der Integration: Gehäuse mit Ventilator (Luft) und drei Wärmewellen.

Erzeugt docs/logo.svg, docs/logo-dark.svg und die PNG in custom_components/dimplex_wpm/brand/
(icon, dark_icon, je 256 und 512 px). Aufruf: python3 dev/brand.py  (Playwright + Chrome)
"""

from __future__ import annotations

from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright

LIGHT = {"ink": "#1c1c1c", "air": "#2a78d6", "heat": "#eb6834"}
DARK = {"ink": "#e8e8e8", "air": "#4a93e8", "heat": "#e8693a"}


def svg(c: dict[str, str], size: int = 256) -> str:
    """Gehäuse (Tinte), Ventilator links (blau), Wärmewellen rechts (orange)."""
    blade = "M0 0 C-14 -16 -10 -44 14 -46 C26 -30 16 -10 0 0 Z"
    blades = "".join(
        f'<path d="{blade}" fill="{c["air"]}" transform="rotate({a})"/>' for a in (0, 90, 180, 270)
    )
    wave = "M0 0 c12 -14 24 -14 36 0 s24 14 36 0"
    waves = "".join(
        f'<path d="{wave}" transform="translate(150 {y})" fill="none" stroke="{c["heat"]}" '
        f'stroke-width="14" stroke-linecap="round"/>'
        for y in (92, 128, 164)
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="{size}" height="{size}">'
        f'<rect x="12" y="28" width="232" height="200" rx="28" fill="none" stroke="{c["ink"]}" '
        f'stroke-width="16"/>'
        f'<g transform="translate(84 128)">{blades}'
        f'<circle r="10" fill="{c["ink"]}"/></g>'
        f"{waves}</svg>"
    )


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    out = root / "custom_components" / "dimplex_wpm" / "brand"
    out.mkdir(parents=True, exist_ok=True)
    docs = root / "docs"
    (docs / "logo.svg").write_text(svg(LIGHT) + "\n")
    (docs / "logo-dark.svg").write_text(svg(DARK) + "\n")
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chrome) if chrome else pw.chromium.launch()
        for name, palette in (("icon", LIGHT), ("dark_icon", DARK)):
            for px, suffix in ((256, ""), (512, "@2x")):
                page = browser.new_page(viewport={"width": px, "height": px})
                page.set_content(
                    f'<html><body style="margin:0;background:transparent">{svg(palette, px)}</body></html>'
                )
                page.screenshot(
                    path=str(out / f"{name}{suffix}.png"),
                    omit_background=True,
                    clip={"x": 0, "y": 0, "width": px, "height": px},
                )
                page.close()
        browser.close()
    print("ok")


if __name__ == "__main__":
    main()
