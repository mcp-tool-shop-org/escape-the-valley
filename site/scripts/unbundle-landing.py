#!/usr/bin/env python3
"""Un-bundle a Claude Design "standalone HTML" export into a clean, static,
SEO-friendly landing page wired for the Astro site at base path /escape-the-valley.

Run:  python site/scripts/unbundle-landing.py
"""
from __future__ import annotations

import base64
import gzip
import html as html_mod
import json
import os
import re
import shutil
import tempfile
import tomllib
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths / config
# ---------------------------------------------------------------------------
EXPORT = Path(
    os.environ.get("EV_EXPORT", Path.home() / "Downloads" / "Escape the Valley.html")
)
SITE = Path(__file__).resolve().parents[1]          # site/
REPO_ROOT = SITE.parent
PUBLIC = SITE / "public"
FONTS_DIR = PUBLIC / "fonts"
SITE_ORIGIN = "https://mcp-tool-shop-org.github.io"
BASE = "/escape-the-valley"                          # astro.config.mjs base
OUT_HTML = PUBLIC / "index.html"
LOGO_NAME = "ev-logo.png"

with (REPO_ROOT / "pyproject.toml").open("rb") as _pf:
    VERSION = str(tomllib.load(_pf)["project"]["version"]).strip()
if not VERSION:
    raise RuntimeError("Missing project.version in pyproject.toml")

TVARS = {"ember": "#d97706", "cold": "#6fa6a0", "grain": "true"}

if not EXPORT.is_file():
    raise FileNotFoundError(
        f"Export HTML not found at {EXPORT} (override via EV_EXPORT env var)"
    )
raw = EXPORT.read_text(encoding="utf-8")

manifest_match = re.search(
    r'<script type="__bundler/manifest">(.*?)</script>', raw, re.DOTALL
)
if manifest_match is None:
    raise RuntimeError("Missing <script type='__bundler/manifest'> in export")
manifest = json.loads(manifest_match.group(1))

template_match = re.search(
    r'<script type="__bundler/template">(.*?)</script>', raw, re.DOTALL
)
if template_match is None:
    raise RuntimeError("Missing <script type='__bundler/template'> in export")
template = json.loads(template_match.group(1).strip())


def asset_bytes(uuid: str) -> bytes:
    """Decode a manifest asset to raw bytes (gunzip if flagged)."""
    if uuid not in manifest:
        raise KeyError(f"Asset UUID {uuid!r} missing from manifest")
    a = manifest[uuid]
    data = base64.b64decode(a["data"])
    if a.get("compressed"):
        data = gzip.decompress(data)
    return data


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


# ---------------------------------------------------------------------------
# 1. Self-host fonts via staging dir so existing fonts are never lost on failure
# ---------------------------------------------------------------------------
FONTS_DIR.mkdir(parents=True, exist_ok=True)
uuid_to_fontpath: dict[str, str] = {}
font_count = 0

with tempfile.TemporaryDirectory(dir=PUBLIC, prefix=".fonts-stage-") as stage_raw:
    stage_dir = Path(stage_raw)
    for blk in re.finditer(
        r"(?:/\*\s*([^*]+?)\s*\*/\s*)?@font-face\s*\{(.*?)\}", template, re.DOTALL
    ):
        subset = blk.group(1) or "default"
        body = blk.group(2)
        fam = re.search(r"font-family:\s*'([^']+)'", body)
        wt = re.search(r"font-weight:\s*(\d+)", body)
        style = re.search(r"font-style:\s*(\w+)", body)
        uuid = re.search(r'url\("([0-9a-f-]{30,})"\)', body)
        if not (fam and uuid):
            continue
        wt_s = wt.group(1) if wt else "400"
        st_s = style.group(1) if style else "normal"
        fname = f"{slug(fam.group(1))}-{wt_s}-{st_s}-{slug(subset)}.woff2"
        (stage_dir / fname).write_bytes(asset_bytes(uuid.group(1)))
        uuid_to_fontpath[uuid.group(1)] = f"{BASE}/fonts/{fname}"
        font_count += 1

    if font_count == 0:
        raise RuntimeError("Decoded zero @font-face subsets; aborting before font swap")

    for stale in FONTS_DIR.glob("*.woff2"):
        stale.unlink()
    for staged in stage_dir.glob("*.woff2"):
        shutil.move(str(staged), str(FONTS_DIR / staged.name))

# ---------------------------------------------------------------------------
# 2. Resolve logo asset (keep committed optimized PNG unless missing/forced)
# ---------------------------------------------------------------------------
logo_uuid = next(
    (u for u, a in manifest.items() if a.get("mime") == "image/png"), None
)
if logo_uuid is None:
    raise RuntimeError("No image/png logo asset found in export manifest")
logo_dest = PUBLIC / LOGO_NAME
if not logo_dest.exists() or os.environ.get("EV_OVERWRITE_LOGO") == "1":
    logo_dest.write_bytes(asset_bytes(logo_uuid))
logo_path = f"{BASE}/{LOGO_NAME}"

# ---------------------------------------------------------------------------
# 3. Reconstruct page HTML from template
# ---------------------------------------------------------------------------
page = template
for uuid, fp in uuid_to_fontpath.items():
    page = page.replace(f'url("{uuid}")', f'url("{fp}")')
page = page.replace(f'src="{logo_uuid}"', f'src="{logo_path}"')

js_uuid = next(
    (u for u, a in manifest.items() if a.get("mime") == "text/javascript"), None
)
if js_uuid is not None:
    page = re.sub(rf'<script src="{re.escape(js_uuid)}">\s*</script>\s*', "", page)

page = re.sub(r"<sc-if[^>]*>", "", page).replace("</sc-if>", "")

TOKENS = [
    ("The", False), ("fog", True), ("came", False), ("up", False), ("off", False),
    ("the", False), ("river", False), ("before", False), ("dusk", False), ("and", False),
    ("did", False), ("not", False), ("lift.", False), ("Wren", False), ("swears", False),
    ("she", False), ("heard", False), ("a", False), ("second", True), ("axe", True),
    ("in", False), ("the", False), ("treeline,", False), ("keeping", False), ("time", False),
    ("with", False), ("Samuel's.", False), ("He", False), ("says", False), ("it", False),
    ("was", False), ("the", False), ("echo.", True),
]
EMBER, COLD = TVARS["ember"], TVARS["cold"]
sr_sentence = html_mod.escape(" ".join(t for t, _ in TOKENS))
spans = [
    f'<span class="ev-tok" data-i="{i}" style="color: {COLD if cold else "#d8cbb2"};">'
    f"{html_mod.escape(t)} </span>"
    for i, (t, cold) in enumerate(TOKENS)
]
cursor = f'<span class="ev-cursor" style="color: {EMBER}; font-weight: 600;">▋</span>'
narration_html = (
    f'<span id="ev-narration"><span class="ev-sr">{sr_sentence}</span>'
    f'<span aria-hidden="true">{"".join(spans)}{cursor}</span></span>'
)
page = re.sub(r"\{\{\s*narrationEl\s*\}\}", narration_html, page)

for k, v in TVARS.items():
    page = re.sub(r"\{\{\s*" + re.escape(k) + r"\s*\}\}", v, page)

page = re.sub(r'<script type="text/x-dc"[^>]*>.*?</script>', "", page, flags=re.DOTALL)
for tag in ("x-dc", "helmet"):
    page = re.sub(rf"</?{tag}[^>]*>", "", page)

page = page.replace("LEDGER TRAIL \ufffd v1.1", f"LEDGER TRAIL · v{VERSION}")
page = re.sub(r"LEDGER TRAIL · v[0-9.]+", f"LEDGER TRAIL · v{VERSION}", page)
page = re.sub(r"v[0-9.]+ — the highlights", f"v{VERSION} — the highlights", page)
page = page.replace("\ufffd", "·")
for old_hex in ("#6f6553", "#7c7261", "#8a7f6c"):
    page = page.replace(old_hex, "#8f8470")
page = page.replace("min-width: 340px", "min-width: min(100%, 320px)")
page = page.replace("min-width: 320px", "min-width: min(100%, 320px)")
page = page.replace("minmax(320px, 1fr)", "minmax(min(100%, 300px), 1fr)")
page = page.replace("minmax(260px, 1fr)", "minmax(min(100%, 240px), 1fr)")
page = page.replace("overflow-x: hidden;", "overflow-x: clip;")
page = page.replace(
    '<span style="color: var(--ember);">$</span>',
    '<span class="ev-prompt" aria-hidden="true">$</span>',
)
page = re.sub(
    r'(<a [^>]*target="_blank"[^>]*>)(.*?)(</a>)',
    r'\1\2<span class="ev-sr"> (opens in new tab)</span>\3',
    page,
)
page = re.sub(r'\s*<link rel="preconnect" href="https://fonts\.[^"]+"[^>]*>', "", page)

A11Y_CSS = (
    "<style>\n"
    "  .ev-skip { position: absolute; left: -9999px; top: 10px; z-index: 100; padding: 10px 16px;"
    " border-radius: 5px; background: #f3ac3c; color: #1a1208;"
    " font-family: 'Zilla Slab', serif; font-weight: 700; font-size: 14px;"
    " text-decoration: none; }\n"
    "  .ev-skip:focus { left: 16px; outline: 2px solid #fdf3e0; outline-offset: 2px; }\n"
    "  .ev-sr { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px;"
    " overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0; }\n"
    "  .ev-prompt { color: var(--ember); user-select: none; -webkit-user-select: none; }\n"
    "  a:focus-visible, button:focus-visible { outline: 2px solid #f3ac3c;"
    " outline-offset: 3px; border-radius: 4px; }\n"
    "  #main-content, #top, #features, #quickstart, #profiles { scroll-margin-top: 84px; }\n"
    "</style>"
)

body_match = re.search(r"<body>(.*)</body>", page, re.DOTALL)
if body_match is None:
    raise RuntimeError("Reconstructed template missing <body>...</body>")
body_inner = body_match.group(1).strip()
style_blocks = "\n".join(
    m.group(0) for m in re.finditer(r"<style>.*?</style>", body_inner, re.DOTALL)
)
if not style_blocks:
    raise RuntimeError("No <style> blocks extracted from reconstructed template")
body_inner = re.sub(r"<style>.*?</style>\s*", "", body_inner, flags=re.DOTALL).strip()

footer_marker = "<!-- ============ FOOTER ============ -->"
if "</header>" not in body_inner or footer_marker not in body_inner:
    raise RuntimeError("Expected </header> and FOOTER landmark markers in body HTML")
body_inner = body_inner.replace("</header>", '</header>\n\n  <main id="main-content">', 1)
body_inner = body_inner.replace(footer_marker, f"</main>\n\n  {footer_marker}", 1)

PE_SCRIPT = """
<script>
(function () {
  var wrap = document.getElementById('ev-narration');
  if (!wrap) return;
  var toks = Array.prototype.slice.call(wrap.querySelectorAll('.ev-tok'));
  var mq = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)');
  if ((mq && mq.matches) || !toks.length) return;
  toks.forEach(function (s) { s.style.opacity = '0'; });
  var i = 0;
  var iv = setInterval(function () {
    if (i >= toks.length) { clearInterval(iv); return; }
    toks[i].style.transition = 'opacity .18s ease';
    toks[i].style.opacity = '1';
    i++;
  }, 95);
})();
</script>
"""

DESCRIPTION = (
    "Escape the Valley: Ledger Trail — an Oregon Trail-style survival RPG "
    "where every supply is reconciled on an on-ledger proof harness. LLM-driven "
    "Game Master, terminal UI, multiplayer parcel trading over XRPL. "
    "pip install escape-the-valley."
)

doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Escape the Valley: Ledger Trail</title>
<meta name="description" content="{html_mod.escape(DESCRIPTION)}">
<meta property="og:title" content="Escape the Valley: Ledger Trail">
<meta property="og:description" content="{html_mod.escape(DESCRIPTION)}">
<meta property="og:type" content="website">
<meta property="og:image" content="{SITE_ORIGIN}{logo_path}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="{SITE_ORIGIN}{logo_path}">
<link rel="icon" type="image/svg+xml" href="{BASE}/favicon.svg">
<link rel="apple-touch-icon" href="{logo_path}">
{style_blocks}
{A11Y_CSS}
</head>
<body>
<a class="ev-skip" href="#main-content">Skip to main content</a>
{body_inner}
{PE_SCRIPT.strip()}
</body>
</html>
"""

OUT_HTML.write_text(doc, encoding="utf-8")

total_fonts_kb = sum(f.stat().st_size for f in FONTS_DIR.glob("*.woff2")) // 1024
logo_kb = logo_dest.stat().st_size // 1024
html_kb = OUT_HTML.stat().st_size // 1024
uuid_re = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
print(f"fonts self-hosted : {font_count} woff2 -> {FONTS_DIR}  ({total_fonts_kb} KB total)")
print(f"logo asset        : {logo_dest}  ({logo_kb} KB)")
print(f"landing page      : {OUT_HTML}  ({html_kb} KB)")
print(f"remaining UUID refs: {len(re.findall(uuid_re, doc))} (should be 0)")
