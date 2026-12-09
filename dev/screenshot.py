#!/usr/bin/env python3
"""Rendert dev/preview.html in mehreren Varianten und meldet Konsolenfehler.

Aufruf (im Hauptordner):  python3 dev/screenshot.py /tmp/shots
Braucht Playwright und einen installierten Chrome.
"""

from __future__ import annotations

import functools
import http.server
from pathlib import Path
import shutil
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).parents[1]
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/shots")
OUT.mkdir(parents=True, exist_ok=True)

PHONE = (390, 844)
TABLET = (820, 1180)

SHOTS = [
    ("handy-uebersicht", PHONE, "?tab=overview"),
    ("handy-uebersicht-dunkel", PHONE, "?tab=overview&theme=dark"),
    ("handy-regenerativ", PHONE, "?tab=overview&lage=regenerativ"),
    ("handy-stoerung", PHONE, "?tab=overview&lage=stoerung"),
    ("handy-diagnose", PHONE, "?tab=diagnose"),
    ("handy-fuehlersuche", PHONE, "?tab=diagnose&gesucht=1"),
    ("handy-eingrenzen", PHONE, "?tab=diagnose&eingrenzen=1"),
    ("handy-vergleich", PHONE, "?tab=diagnose&vergleich=1"),
    ("tablet-vergleich", TABLET, "?tab=diagnose&vergleich=1"),
    ("handy-aendern", PHONE, "?tab=diagnose&aendern=1"),
    ("tablet-uebersicht", TABLET, "?tab=overview"),
    ("tablet-diagnose", TABLET, "?tab=diagnose&gesucht=1"),
    ("tablet-warmwasser-dunkel", TABLET, "?tab=overview&lage=warmwasser&theme=dark"),
    ("handy-leser", PHONE, "?tab=diagnose&leser=1"),
    ("handy-einstellungen", PHONE, "?tab=settings"),
    ("handy-einstellungen-hilfe", PHONE, "?tab=settings&hilfe=1"),
    ("handy-einstellungen-frage", PHONE, "?tab=settings&frage=1"),
    ("handy-effizienz", PHONE, "?tab=efficiency"),
    ("handy-effizienz-dunkel", PHONE, "?tab=efficiency&theme=dark"),
    ("handy-effizienz-leer", PHONE, "?tab=efficiency&leer=1"),
    ("tablet-einstellungen", TABLET, "?tab=settings"),
    ("handy-effizienz-zaehler", PHONE, "?tab=efficiency&zaehler=1"),
    ("handy-diagnose-zaehler", PHONE, "?tab=diagnose&zaehler=1"),
    ("handy-diagnose-faktor", PHONE, "?tab=diagnose&zaehler=faktor"),
    ("tablet-diagnose-zaehler", TABLET, "?tab=diagnose&zaehler=1"),
    ("tablet-effizienz", TABLET, "?tab=efficiency"),
    ("handy-mitschnitt", PHONE, "?tab=diagnose&mitschnitt=1"),
    ("handy-mitschnitt-dunkel", PHONE, "?tab=diagnose&mitschnitt=1&theme=dark"),
    ("tablet-mitschnitt", TABLET, "?tab=diagnose&mitschnitt=1"),
    ("handy-ki", PHONE, "?tab=ai"),
    ("handy-ki-dunkel", PHONE, "?tab=ai&theme=dark"),
    ("tablet-ki", TABLET, "?tab=ai"),
]


def main() -> int:
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args: object) -> None:
            pass

    handler = functools.partial(Quiet, directory=str(ROOT))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/dev/preview.html"
    errors: list[str] = []
    with sync_playwright() as pw:
        chrome = shutil.which("google-chrome") or shutil.which("chromium")
        browser = pw.chromium.launch(executable_path=chrome) if chrome else pw.chromium.launch()
        for name, (w, h), query in SHOTS:
            page = browser.new_page(viewport={"width": w, "height": h}, device_scale_factor=2)
            page.on("console", lambda m, n=name: m.type == "error" and errors.append(f"{n}: {m.text}"))
            page.on("pageerror", lambda e, n=name: errors.append(f"{n}: {e}"))
            page.on("dialog", lambda d: d.accept())
            page.goto(base + query)
            page.wait_for_selector("body[data-ready='1']", timeout=10000)
            page.wait_for_timeout(250)
            page.screenshot(path=str(OUT / f"{name}.png"))
            page.close()
        browser.close()
    server.shutdown()
    for e in errors:
        print("FEHLER", e)
    print(f"{len(SHOTS)} Bilder in {OUT}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
