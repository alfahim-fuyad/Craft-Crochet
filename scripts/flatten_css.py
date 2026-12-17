"""Regenerate static/css/main.css from the module files.

main.css is a single flattened file (one HTTP request, no @import chains —
faster page loads on low-bandwidth connections). Module order matters:

  base/variables.css → base/reset.css → base/typography.css → base/global.css
  → core.css → store.css → extras.css

dashboard.css is NOT part of the bundle — the dashboard shell loads it
separately (templates/dashboard/base.html), keeping storefront pages light.

Run after editing any module:  python3 scripts/flatten_css.py
"""
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "static" / "css"

MODULES = [
    BASE / "base" / "variables.css",
    BASE / "base" / "reset.css",
    BASE / "base" / "typography.css",
    BASE / "base" / "global.css",
    BASE / "core.css",
    BASE / "store.css",
    BASE / "extras.css",
]


def main():
    parts = [
        "/* Crafts with Emma — main CSS (single flattened file for speed).\n"
        "   Generated from base/variables, base/reset, base/typography, base/global,\n"
        "   core, store and extras by scripts/flatten_css.py — do not add @import here. */\n"
    ]
    for module in MODULES:
        rel = module.relative_to(BASE)
        css = module.read_text(encoding="utf-8").strip()
        parts.append(f"\n\n/* ===== {rel} ===== */\n\n{css}")
    out = BASE / "main.css"
    out.write_text("\n".join(parts) + "\n", encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size // 1024} KB) from {len(MODULES)} modules")


if __name__ == "__main__":
    main()
