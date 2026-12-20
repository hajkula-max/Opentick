#!/usr/bin/env python3
"""Builds the terminal page: inlines web/engine.js into web/terminal.src.html and writes
crates/server/src/assets/terminal.html (compiled into the binary) and docs/index.html
(the GitHub Pages demo). Run it after editing anything in web/."""
from pathlib import Path

root = Path(__file__).resolve().parent.parent
src = (root / "web" / "terminal.src.html").read_text()
engine = (root / "web" / "engine.js").read_text()
marker = "<script>/*ENGINE*/</script>"
assert src.count(marker) == 1, "terminal.src.html must contain the engine marker once"
page = src.replace(marker, "<script>\n" + engine + "</script>")

# Rattle's theorem checker limits one embedded string to 65,536 scalars.
asset_dir = root / "crates" / "server" / "src" / "assets"
part_size = 61_000
parts = [page[i : i + part_size] for i in range(0, len(page), part_size)]
if len(parts) > 2:
    raise ValueError("terminal page exceeds the two embedded chunks; update terminal_html() in main.rt")
parts.extend([""] * (2 - len(parts)))
part_paths = [asset_dir / f"terminal.part-{i:02}.html" for i in range(len(parts))]

for out in (root / "crates" / "server" / "src" / "assets" / "terminal.html", root / "docs" / "index.html"):
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page)
    print(f"wrote {out.relative_to(root)} ({len(page.encode()) / 1024:.1f} KB)")

for stale in asset_dir.glob("terminal.part-*.html"):
    if stale not in part_paths:
        stale.unlink()
for path, part in zip(part_paths, parts):
    path.write_text(part)
    print(f"wrote {path.relative_to(root)} ({len(part)} scalars)")
