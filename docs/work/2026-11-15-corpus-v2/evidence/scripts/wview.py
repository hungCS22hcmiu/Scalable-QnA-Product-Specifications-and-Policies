"""Print one write-round sheet compactly (formatting only): each product's record once, then its
tasks, without the repeated pass-1 lines and skeletons. Cell and retarget tasks are printed in full.

Usage: python3 -I wview.py <sheet.md>
"""

import re
import sys
from pathlib import Path

lines = Path(sys.argv[1]).read_text().splitlines()
i = 0
cur_key = None
buf: list[str] = []


def flush():
    global buf
    if buf:
        print("    " + " / ".join(buf))
    buf = []


while i < len(lines):
    line = lines[i]
    m = re.match(r"^## `([^`]+)` · (.*)$", line)
    if m:
        flush()
        name = re.search(r"short name \*\*(.+)\*\*", m.group(2))
        print(f"\n@ {m.group(1)}  NAME=[{name.group(1) if name else '-'}]")
        cur_key = None
        i += 1
        continue
    if line.startswith("- **"):
        mm = re.match(r"^- \*\*([^*]+)\*\*: (.*)$", line)
        if mm and cur_key is None:
            print(f"  {mm.group(1)}: {mm.group(2)}")
        elif mm:
            print(line)
        i += 1
        continue
    m = re.match(r"^### `([a-z0-9]+):(.+)`$", line)
    if m:
        t, rest = m.group(1), m.group(2)
        if t not in ("para", "lookalike"):
            flush()
        cur_key = f"{t}:{rest}"
        if t == "seed":
            ref = rest.split(":", 1)[1]
            orig = lines[i + 2][len("Original question: ") :]
            j = i + 3
            ans = ""
            if lines[j].startswith("Your pass-1 answer: "):
                ans = lines[j][len("Your pass-1 answer: ") :]
                j += 1
            role = lines[j][len("Role: ") :]
            print(f"  S {ref} ({role}): {orig}")
            if ans:
                print(f"      A: {ans}")
            i = j + 1
            continue
        if t == "para":
            kind = rest.rsplit(":", 1)[1]
            buf.append(f"P {kind}")
            i += 1
            continue
        if t == "lookalike":
            buf.append("K")
            i += 1
            continue
        if t in ("d", "d2"):
            pol = lines[i + 2]
            cond = lines[i + 3]
            print(f"  {t.upper()}: {pol[len('Policy document: ') :]} | {cond}")
            i += 4
            continue
        # cell, retarget: print everything up to the skeleton
        print(f"\n### {cur_key}")
        j = i + 1
        while j < len(lines) and not lines[j].startswith("```json"):
            if lines[j].strip():
                print(lines[j])
            j += 1
        i = j + 1
        continue
    i += 1
flush()
