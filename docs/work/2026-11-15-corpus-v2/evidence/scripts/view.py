"""Print one sheet compactly: each product's record, then its tasks (no skeletons)."""

import re
import sys
from pathlib import Path

lines = Path(sys.argv[1]).read_text().splitlines()
i = 0
key = None
while i < len(lines):
    line = lines[i]
    m = re.match(r"^## `([^`]+)` · (.*)$", line)
    if m:
        print(f"\n@ {m.group(1)}  [{m.group(2)}]")
    elif line.startswith("- **"):
        print("  " + line[2:])
    else:
        m = re.match(r"^### `([a-z]+):([^`]+)`", line)
        if m:
            key = (
                m.group(1),
                m.group(2).split(":", 1)[1] if m.group(1) != "name" else "",
            )
            if m.group(1) == "name":
                print("  NAME?")
        elif line.startswith("Question: ") and key:
            tag = {"label": "L", "relabel": "R", "policy": "P"}[key[0]]
            print(f"{tag} {key[1]}: {line[10:]}")
        elif line.startswith("Question a: ") and key:
            qa = line[12:]
            qb = lines[i + 1][12:]
            print(f"T {key[1]}: a) {qa} || b) {qb}")
            i += 1
    i += 1
