"""
Test Harness & Evals Suite for Drogaria Tefé Landing Page.
Validates sync, Vercel readiness, preset WhatsApp messages, UI/animations,
mobile responsiveness, accessibility, and local HTTP serving before deploy.
"""

from __future__ import annotations

import json
import re
import sys
import threading
import urllib.request
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
MAIN_HTML = ROOT / "index.html"
ALT_HTML = ROOT / "drogaria_tef_atendimento_24_horas_delivery.html"
VERCEL_JSON = ROOT / "vercel.json"
REPORT_PATH = ROOT / "harness" / "last-report.json"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


def eval_files_and_vercel() -> tuple[bool, str]:
    if not MAIN_HTML.exists():
        return False, "index.html missing"
    if not ALT_HTML.exists():
        return False, "drogaria_tef_atendimento_24_horas_delivery.html missing"
    if MAIN_HTML.read_text(encoding="utf-8") != ALT_HTML.read_text(encoding="utf-8"):
        return False, "index.html is out of sync with drogaria_tef_atendimento_24_horas_delivery.html"
    if not VERCEL_JSON.exists():
        return False, "vercel.json missing"
    try:
        json.loads(VERCEL_JSON.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return False, f"vercel.json invalid JSON: {exc}"
    return True, "index.html synced and vercel.json valid"


def eval_local_assets() -> tuple[bool, str]:
    html = MAIN_HTML.read_text(encoding="utf-8")
    refs = set(re.findall(r"""(?:src|href|url\()\s*[=:]?\s*['"]?(\./assets/[^'")\s]+)['"]?""", html))
    if not refs:
        return False, "No ./assets/ references found in index.html"
    missing = [ref for ref in sorted(refs) if not (ROOT / ref.lstrip("./")).exists()]
    if missing:
        return False, f"Missing asset(s): {', '.join(missing)}"
    return True, f"All {len(refs)} referenced asset(s) exist"


def eval_brand_and_links() -> tuple[bool, str]:
    html = MAIN_HTML.read_text(encoding="utf-8")
    required = [
        "Drogaria Tefé",
        "5597991831303",
        "(97) 99183-1303",
        "(97) 3343-6741",
        "https://share.google/lmX3XgCzFEmjxpTC5",
        "Sua saúde em",
    ]
    missing = [item for item in required if item not in html]
    if missing:
        return False, f"Missing brand/contact elements: {', '.join(missing)}"
    return True, "Brand, phones, slogan, and Google Reviews link verified"


def eval_whatsapp_presets() -> tuple[bool, str]:
    html = MAIN_HTML.read_text(encoding="utf-8")
    required_hooks = [
        "TEFE_CONFIG",
        "needsGuide",
        "openRecipeWhatsApp",
        "btn-send-order",
        "quick-fill-chip",
        "tefe-carousel-track",
    ]
    missing = [hook for hook in required_hooks if hook not in html]
    if missing:
        return False, f"Missing WhatsApp interactive hooks: {', '.join(missing)}"

    presets = re.findall(r'presetText:\s*"([^"]+)"', html)
    if len(presets) < 5:
        return False, f"Expected 5 category presetText entries, found {len(presets)}"
    redundant = [p for p in presets if "Olá!" in p]
    if redundant:
        return False, f"Redundant greeting inside presetText: {redundant}"
    forbidden = [term for term in ("delivery", "motoboy") if term in html.lower()]
    if forbidden:
        return False, f"Forbidden delivery terms found in HTML: {forbidden}"
    return True, f"{len(presets)} category presets + Balcão/Janelinha pickup handlers verified"


def eval_ui_and_animations() -> tuple[bool, str]:
    html = MAIN_HTML.read_text(encoding="utf-8")
    checks = [
        "Outfit",
        "Atkinson Hyperlegible",
        ".glass-header",
        ".glass-card",
        ".glass-card::before",
        ".tefe-marquee-wrapper",
        "initCardBorderGlow",
        "btn-animate",
        "btn-ripple",
    ]
    missing = [c for c in checks if c not in html]
    if missing:
        return False, f"Missing UI/animation classes or scripts: {', '.join(missing)}"
    return True, "Typography, glassmorphism, marquee, ripple, and border glow verified"


def eval_responsiveness_and_a11y() -> tuple[bool, str]:
    html = MAIN_HTML.read_text(encoding="utf-8")
    checks = [
        'name="viewport"',
        "font-size: 16px;",
        "font-size: 17px;",
        "font-size: 18px;",
        "overflow-x: clip;",
        "min-height: 52px;",
        "md:hidden",
        "bottom-[88px] md:bottom-6",
        "aria-label=",
    ]
    missing = [c for c in checks if c not in html]
    if missing:
        return False, f"Missing responsive/a11y rules: {', '.join(missing)}"
    return True, "Mobile-first typography, touch targets, overflow-x: clip, and a11y verified"


def eval_http_smoke() -> tuple[bool, str]:
    handler = partial(QuietHandler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    endpoints = [
        "/",
        "/index.html",
        "/drogaria_tef_atendimento_24_horas_delivery.html",
        "/assets/drogaria-tefe-fachada-16x9.jpg",
    ]
    try:
        for ep in endpoints:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}{ep}", timeout=5) as resp:
                if resp.status != 200:
                    return False, f"HTTP {resp.status} for {ep}"
                body = resp.read()
                if not body:
                    return False, f"Empty response for {ep}"
        return True, f"All {len(endpoints)} HTTP endpoints returned 200 OK"
    finally:
        server.shutdown()
        server.server_close()


EVALS: list[tuple[str, Callable[[], tuple[bool, str]]]] = [
    ("sync_and_vercel_config", eval_files_and_vercel),
    ("local_assets_integrity", eval_local_assets),
    ("brand_and_google_links", eval_brand_and_links),
    ("whatsapp_preset_messages", eval_whatsapp_presets),
    ("ui_glass_and_animations", eval_ui_and_animations),
    ("responsive_and_a11y", eval_responsiveness_and_a11y),
    ("http_smoke_test", eval_http_smoke),
]


def main() -> int:
    results = []
    passed = 0

    print("=== Drogaria Tefe LP — Harness & Evals ===")
    for name, fn in EVALS:
        ok, detail = fn()
        status = "PASS" if ok else "FAIL"
        if ok:
            passed += 1
        results.append({"eval": name, "status": status, "detail": detail})
        print(f"[{status}] {name}: {detail}")

    total = len(EVALS)
    score = round((passed / total) * 100, 1)
    report = {"passed": passed, "total": total, "score_pct": score, "results": results}
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"=== Score: {passed}/{total} ({score}%) ===")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
