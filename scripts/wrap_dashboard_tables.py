"""Wrap dashboard admin-tables in .table-responsive so wide tables scroll
inside their card on mobile instead of stretching the page.

Idempotent: skips tables already wrapped. Run: python3 scripts/wrap_dashboard_tables.py
"""
import glob
import os
import re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DASH = os.path.join(BASE, "templates", "dashboard")

OPEN = '<table class="admin-table">'
WRAP_OPEN = '<div class="table-responsive"><table class="admin-table">'
CLOSE = "</table>"
WRAP_CLOSE = "</table></div>"

changed = 0
for path in sorted(glob.glob(os.path.join(DASH, "*.html"))):
    with open(path) as f:
        src = f.read()
    if WRAP_OPEN in src:
        print("skip (already wrapped):", os.path.basename(path))
        continue
    n_open = src.count(OPEN)
    n_close = src.count(CLOSE)
    if n_open == 0 or n_open != n_close:
        print("skip (no/mismatched tables):", os.path.basename(path), n_open, n_close)
        continue
    new = src.replace(OPEN, WRAP_OPEN).replace(CLOSE, WRAP_CLOSE)
    with open(path, "w") as f:
        f.write(new)
    changed += 1
    print(f"wrapped {n_open} table(s):", os.path.basename(path))

print("files changed:", changed)
