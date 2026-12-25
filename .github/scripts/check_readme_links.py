#!/usr/bin/env python3
"""Check that local links in the root README point to existing files."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
README = ROOT / "README.md"
LINK_PATTERN = re.compile(r"\[[^\]]*\]\((<[^>]+>|[^)\s]+)(?:\s+[^)]*)?\)")


def main() -> int:
    content = README.read_text(encoding="utf-8")
    missing: list[tuple[str, int]] = []

    for line_number, line in enumerate(content.splitlines(), start=1):
        for match in LINK_PATTERN.finditer(line):
            target = match.group(1).strip("<>")
            parsed = urlsplit(target)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue

            path = (ROOT / unquote(parsed.path)).resolve()
            try:
                path.relative_to(ROOT)
            except ValueError:
                missing.append((target, line_number))
                continue
            if not path.exists():
                missing.append((target, line_number))

    if missing:
        for target, line_number in missing:
            print(f"{README.relative_to(ROOT)}:{line_number}: missing local link: {target}")
        return 1

    print("All local README links point to existing paths.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
