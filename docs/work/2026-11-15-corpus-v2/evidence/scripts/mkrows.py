"""Turn my compact notes for one label sheet into <sheet>.rows.jsonl (formatting only).

Usage: python3 -I mkrows.py <sheet.md> <notes.txt>

Notes format (one product block per `@ <doc_id>`):
  name: <short name>
  L <line>: n                                  label, unanswerable
  L <line>: y | <answer> | <evidence>          label, answerable
  R <line>: ...                                relabel, same as L
  P <line>: not_policy | not_covered
  P <line>: <doc_id> <shape> [fee]
  P <line>: ambiguous <shape> <kind>
  T <a>:<b>: u                                 natural, unanswerable
  T <a>:<b>: s|d | a_ans | a_ev | b_ans | b_ev natural, same / different

The script only formats and reports; it never changes a value. It reports: sheet keys with no
note, notes with no sheet key, and evidence that is not a verbatim part of one record field.
"""

import json
import re
import sys
from pathlib import Path

sheet = Path(sys.argv[1])
notes = Path(sys.argv[2])
text = sheet.read_text()

# sheet keys, in order, and each product's fields
keys = re.findall(r'^\{"key": "([^"]+)", "type": "([a-z]+)"', text, re.MULTILINE)
sheet_types = dict(keys)
fields: dict[str, list[str]] = {}
cur = None
for line in text.splitlines():
    m = re.match(r"^## `([^`]+)`", line)
    if m:
        cur = m.group(1)
        fields[cur] = []
        continue
    m = re.match(r"^- \*\*([^*]+)\*\*: (.*)$", line)
    if m and cur:
        fields[cur].append(" ".join(m.group(2).split()))


def collapse(s: str) -> str:
    return " ".join(s.split())


def nwords(s: str) -> int:
    return len(s.split())


problems: list[str] = []
rows: dict[str, dict] = {}


def ans(doc, key, prefix, a, e):
    if not a.strip() or nwords(a) > 30:
        problems.append(f"{key}: {prefix}answer empty or over 30 words")
    if not 3 <= nwords(e) <= 30:
        problems.append(f"{key}: {prefix}evidence {nwords(e)} words")
    if not any(collapse(e) in f for f in fields.get(doc, [])):
        problems.append(f"{key}: {prefix}evidence not verbatim in one field: {e!r}")


doc = None
for n, raw in enumerate(notes.read_text().splitlines(), 1):
    line = raw.strip()
    if not line or line.startswith("#"):
        continue
    if line.startswith("@ "):
        doc = line[2:].strip()
        if doc not in fields:
            problems.append(f"line {n}: unknown product {doc}")
        continue
    if line.startswith("name:"):
        key = f"name:{doc}"
        rows[key] = {"key": key, "type": "name", "name": line[5:].strip()}
        continue
    m = re.match(r"^([LRPT]) ([0-9:]+): (.*)$", line)
    if not m:
        problems.append(f"line {n}: cannot read: {line}")
        continue
    kind, ref, rest = m.groups()
    parts = [p.strip() for p in rest.split(" | ")]
    if kind in "LR":
        t = "label" if kind == "L" else "relabel"
        key = f"{t}:{doc}:{ref}"
        if parts[0] == "n" and len(parts) == 1:
            rows[key] = {
                "key": key,
                "type": t,
                "answerable": False,
                "answer": "",
                "evidence": "",
            }
        elif parts[0] == "y" and len(parts) == 3:
            rows[key] = {
                "key": key,
                "type": t,
                "answerable": True,
                "answer": parts[1],
                "evidence": parts[2],
            }
            ans(doc, key, "", parts[1], parts[2])
        else:
            problems.append(f"line {n}: bad label: {line}")
    elif kind == "P":
        key = f"policy:{doc}:{ref}"
        w = rest.split()
        row = {
            "key": key,
            "type": "policy",
            "assign": w[0],
            "shape": None,
            "variant": "",
            "kind": None,
        }
        if w[0] in ("not_policy", "not_covered") and len(w) == 1:
            pass
        elif w[0] == "ambiguous" and len(w) == 3:
            row["shape"], row["kind"] = w[1], w[2]
        elif w[0].startswith("policy-") and len(w) in (2, 3):
            row["shape"] = w[1]
            if len(w) == 3:
                row["variant"] = w[2]
        else:
            problems.append(f"line {n}: bad policy: {line}")
        rows[key] = row
    elif kind == "T":
        key = f"natural:{doc}:{ref}"
        if parts[0] == "u" and len(parts) == 1:
            rows[key] = {
                "key": key,
                "type": "natural",
                "mark": "unanswerable",
                "a_answer": "",
                "a_evidence": "",
                "b_answer": "",
                "b_evidence": "",
            }
        elif parts[0] in ("s", "d") and len(parts) == 5:
            mark = "same" if parts[0] == "s" else "different"
            rows[key] = {
                "key": key,
                "type": "natural",
                "mark": mark,
                "a_answer": parts[1],
                "a_evidence": parts[2],
                "b_answer": parts[3],
                "b_evidence": parts[4],
            }
            ans(doc, key, "a_", parts[1], parts[2])
            ans(doc, key, "b_", parts[3], parts[4])
        else:
            problems.append(f"line {n}: bad natural: {line}")

for key, t in keys:
    if key not in rows:
        problems.append(f"no note for {key}")
    elif rows[key]["type"] != t:
        problems.append(f"{key}: type {rows[key]['type']} but sheet says {t}")
for key in rows:
    if key not in sheet_types:
        problems.append(f"note for a key not on the sheet: {key}")
for key, r in rows.items():
    for f in ("name", "answer", "a_answer", "b_answer"):
        if isinstance(r.get(f), str) and not r[f].isascii():
            problems.append(f"{key}: {f} not ASCII")

if problems:
    print("\n".join(problems))
    sys.exit(1)
out = sheet.with_name(sheet.stem + ".rows.jsonl")
with out.open("w") as f:
    for key, _ in keys:
        f.write(json.dumps(rows[key]) + "\n")
print(f"{len(keys)} rows -> {out}")
