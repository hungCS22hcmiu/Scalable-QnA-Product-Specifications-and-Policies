"""Turn my compact notes for one check sheet into <sheet>.rows.jsonl (formatting only).

Usage: python3 -I mkcheck.py <sheet.md> <notes.txt>

Notes: one line per task, numbered in sheet order (as cview.py prints them):
  <n> n                                   not answerable
  <n> y | <answer> | <evidence>           blind, answerable
  <n> y | <answer> | <evidence> | s|d     swap, answerable; s = same answer, d = different
Lines starting with '#' or '@' are ignored.

It only formats and pre-checks; it never changes a value. It reports: tasks with no note, notes
for no task, a swap without s/d, evidence that is not verbatim in one field of that task's product,
word counts, and (warning only) a swap whose s/d disagrees with the two answers' yes/no polarity.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from sheet import parse  # noqa: E402

sheet = Path(sys.argv[1])
products, tasks = parse(sheet)
notes = Path(sys.argv[2]).read_text().splitlines()


def nwords(s):
    return len(s.split())


def pol(a):
    w = re.findall(r"[a-z0-9]+", a.lower())[:1]
    return w[0] if w and w[0] in ("yes", "no") else None


problems, warnings, rows = [], [], {}
for ln, raw in enumerate(notes, 1):
    line = raw.strip()
    if not line or line[0] in "#@":
        continue
    m = re.match(r"^(\d+) (.*)$", line)
    if not m:
        problems.append(f"line {ln}: cannot read: {line}")
        continue
    n, rest = int(m.group(1)), m.group(2)
    if not 1 <= n <= len(tasks):
        problems.append(f"line {ln}: no task {n}")
        continue
    if n in rows:
        problems.append(f"line {ln}: task {n} twice")
        continue
    t = tasks[n - 1]
    parts = [p.strip() for p in rest.split(" | ")]
    row = {"key": t["key"], "type": t["type"], "answerable": None, "answer": "", "evidence": ""}
    if t["type"] == "swap":
        row["same_answer"] = None
    if parts == ["n"]:
        row["answerable"] = False
    elif parts[0] == "y" and len(parts) == (4 if t["type"] == "swap" else 3):
        row.update(answerable=True, answer=parts[1], evidence=parts[2])
        if not parts[1] or nwords(parts[1]) > 30 or not parts[1].isascii():
            problems.append(f"{n}: answer empty, over 30 words or not ASCII")
        if not 3 <= nwords(parts[2]) <= 30:
            problems.append(f"{n}: evidence {nwords(parts[2])} words")
        ev = " ".join(parts[2].split())
        if not any(ev in text for _, text in products[t["product"]]["fields"]):
            problems.append(f"{n}: evidence not verbatim in one field: {parts[2]!r}")
        if t["type"] == "swap":
            if parts[3] not in ("s", "d"):
                problems.append(f"{n}: swap needs s or d")
            else:
                row["same_answer"] = parts[3] == "s"
                pa, pb = pol(parts[1]), pol(t["other"] or "")
                if pa and pb and (pa == pb) != row["same_answer"]:
                    warnings.append(f"{n}: polarity {pa}/{pb} but marked {parts[3]}")
    else:
        problems.append(f"line {ln}: bad note: {line}")
        continue
    rows[n] = row

for t_n in range(1, len(tasks) + 1):
    if t_n not in rows:
        problems.append(f"no note for task {t_n} ({tasks[t_n - 1]['key']})")
for w in warnings:
    print("WARN", w)
if problems:
    print("\n".join(problems))
    sys.exit(1)
out = sheet.with_name(sheet.stem + ".rows.jsonl")
with out.open("w") as f:
    for n in range(1, len(tasks) + 1):
        f.write(json.dumps(rows[n]) + "\n")
yes = sum(r["answerable"] for r in rows.values())
print(f"{len(rows)} rows ({yes} answerable) -> {out}")
