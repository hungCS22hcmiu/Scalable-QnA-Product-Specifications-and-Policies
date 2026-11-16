"""Turn my notes for one write-round sheet into <sheet>.rows.jsonl (formatting only).

Usage: python3 -I mkwrite.py <sheet.md> <notes.txt> [<earlier rows files>...]

Notes format (one product block per `@ <doc_id>`):
  S <line>: <question>                                   seed
  P <line> <kind>: <question>                            para (close, far, far2, far3)
  K <line>: <question> | <attribute> | <answer> | <evidence>   lookalike
  D: <question> | <answer> | <evidence>                  d:<doc_id>
  D2: <question> | <answer> | <evidence>                 d2:<doc_id>
  X <qa_id>: <question>                                  retarget:<qa_id>
  {...}                                                  a JSON row, passed through (cells)

The script only formats and reports; it never changes a value. Its pre-checks mirror the
import's mechanical checks where the sheet holds what they need (the import stays the authority):
question shape, names the product, digits, record tokens a paraphrase adds, evidence verbatim,
lookalike overlap and polarity, D terms and condition words, Tier-1 forms inside my own files.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, "/Users/hung/Desktop/Sem1/thesis/experiments/scripts")
import corpus_gate

STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "but",
        "by",
        "for",
        "if",
        "in",
        "into",
        "is",
        "it",
        "no",
        "not",
        "of",
        "on",
        "or",
        "such",
        "that",
        "the",
        "their",
        "then",
        "there",
        "these",
        "they",
        "this",
        "to",
        "was",
        "will",
        "with",
    ]
)


def raw_tokens(t):
    return re.findall(r"[a-z0-9]+", t.lower())


def tokens(t):
    return [x for x in raw_tokens(t) if x not in STOP]


def digits(t):
    return frozenset(re.findall(r"\d+", t))


def dbes(t, name):
    return digits(t) - digits(name)


def collapse(s):
    return " ".join(s.split())


def nw(s):
    return len(s.split())


def names_product(q, name):
    a, n = raw_tokens(q), raw_tokens(name)
    return bool(n) and any(a[i : i + len(n)] == n for i in range(len(a) - len(n) + 1))


def polarity(ans):
    f = raw_tokens(ans)[:1]
    return f[0] if f and f[0] in ("yes", "no") else None


sheet = Path(sys.argv[1])
notes = Path(sys.argv[2])
earlier = [Path(p) for p in sys.argv[3:]]
lines = sheet.read_text().splitlines()

# --- parse the sheet -----------------------------------------------------------------------------
keys = re.findall(
    r'^\{"key": "([^"]+)", "type": "([a-z0-9]+)"', sheet.read_text(), re.MULTILINE
)
sheet_types = dict(keys)
fields: dict[str, list[str]] = {}
names: dict[str, str] = {}
info: dict[str, dict] = {}  # key -> context read from the sheet
cur = None
key = None
for i, line in enumerate(lines):
    m = re.match(r"^## `([^`]+)` · (.*)$", line)
    if m:
        cur = m.group(1)
        fields[cur] = []
        nm = re.search(r"short name \*\*(.+)\*\*", m.group(2))
        if nm:
            names[cur] = nm.group(1)
        key = None
        continue
    m = re.match(r"^- \*\*([^*]+)\*\*: (.*)$", line)
    if m and cur and key is None:
        fields[cur].append(collapse(m.group(2)))
        continue
    m = re.match(r"^### `([^`]+)`$", line)
    if m:
        key = m.group(1)
        info[key] = {"doc": cur}
        continue
    if key is None:
        continue
    if line.startswith("Original question: "):
        info[key]["orig"] = line[len("Original question: ") :]
    elif line.startswith(("Your pass-1 answer: ", "Seed answer: ")):
        rest = line.split(": ", 1)[1]
        a, e = rest.rsplit(" | evidence: ", 1)
        info[key]["ans"], info[key]["ev"] = a, e
    elif line.startswith("Policy document: "):
        mm = re.match(r"Policy document: (\S+) \(terms: (.*)\)$", line)
        info[key]["policy"] = mm.group(1)
        info[key]["terms"] = [t.strip() for t in mm.group(2).split(", ")]
    elif line.startswith("Name its condition: "):
        ax, val = line[len("Name its condition: ") :].split(" = ")
        info[key]["cond"] = (ax.strip(), val.strip())
    elif line.startswith("Document: "):
        info[key]["policy"] = line.split()[1]
    elif line.startswith("Wording to rewrite (R3), naming the product: "):
        info[key]["wording"] = line.split(": ", 1)[1]

# --- earlier Tier-1 forms (my own rows files) --------------------------------------------------
forms: dict[str, str] = {}
for p in earlier:
    for raw in p.read_text().splitlines():
        if raw.strip():
            r = json.loads(raw)
            if r.get("type") in ("seed", "para", "lookalike", "d", "retarget"):
                forms[corpus_gate.normalize_t1(r["question"])] = f"{p.name}:{r['key']}"

problems: list[str] = []
rows: dict[str, dict] = {}


def locate(doc, ev):
    ev = collapse(ev)
    for idx, f in enumerate(fields.get(doc, [])):
        at = f.find(ev)
        if at >= 0:
            return (idx, at, at + len(ev))
    return None


def check_q(k, q, name):
    if not q.isascii():
        problems.append(f"{k}: not ASCII")
    if nw(q) > 30:
        problems.append(f"{k}: over 30 words")
    if q.count("?") != 1 or not q.rstrip().endswith("?"):
        problems.append(f"{k}: one '?' at the end")
    if name is not None and not names_product(q, name):
        problems.append(f"{k}: does not name {name!r}")
    f = corpus_gate.normalize_t1(q)
    if f in forms:
        problems.append(f"{k}: Tier-1 form already used by {forms[f]}")
    forms[f] = k


def check_ans(k, doc, a, e):
    if not a.strip() or nw(a) > 30 or not a.isascii():
        problems.append(f"{k}: answer empty, non-ASCII or over 30 words")
    if not 3 <= nw(e) <= 30:
        problems.append(f"{k}: evidence {nw(e)} words")
    if locate(doc, e) is None:
        problems.append(f"{k}: evidence not verbatim in one field: {e!r}")


def cond_check(k, q, policy, cond):
    kind = "return" if policy.startswith("policy-return") else "warranty"
    allowed = {("kind", kind)}
    if cond:
        allowed.add(cond)
    grade_family = cond is not None and cond[0] == "grade"
    named = set()
    for axis, values in corpus_gate.condition_hits(q).items():
        for value, words in values.items():
            if axis == "grade" and not grade_family:
                words = [w for w in words if w not in corpus_gate.GRADE_PLAIN_WORDS]
            if not words:
                continue
            named.add((axis, value))
            if (axis, value) not in allowed:
                problems.append(f"{k}: names {axis}={value} ({words})")
    if cond and cond not in named:
        problems.append(f"{k}: does not name its condition {cond}")


def record_tokens(doc):
    return frozenset(t for f in fields.get(doc, []) for t in tokens(f))


doc = None
for n, raw in enumerate(notes.read_text().splitlines(), 1):
    line = raw.strip()
    if not line or line.startswith("#"):
        continue
    if line.startswith("{"):
        r = json.loads(line)
        rows[r["key"]] = r
        continue
    if line.startswith("@ "):
        doc = line[2:].strip()
        if doc not in fields:
            problems.append(f"line {n}: unknown product {doc}")
        continue
    m = re.match(r"^(S|K|X) ([0-9A-Za-z:_-]+): (.*)$", line)
    m2 = re.match(r"^P ([0-9]+) (close|far|far2|far3): (.*)$", line)
    m3 = re.match(r"^(D|D2): (.*)$", line)
    name = names.get(doc)
    if m2:
        ref, kind, q = m2.groups()
        k = f"para:{doc}:{ref}:{kind}"
        rows[k] = {"key": k, "type": "para", "question": q.strip()}
        continue
    if m3:
        t, rest = m3.groups()
        parts = [p.strip() for p in rest.split(" | ")]
        k = f"{'d' if t == 'D' else 'd2'}:{doc}"
        if len(parts) != 3:
            problems.append(f"line {n}: D needs 3 parts")
            continue
        rows[k] = {
            "key": k,
            "type": "d",
            "question": parts[0],
            "answer": parts[1],
            "evidence": parts[2],
        }
        continue
    if m:
        t, ref, rest = m.groups()
        if t == "S":
            k = f"seed:{doc}:{ref}"
            rows[k] = {"key": k, "type": "seed", "question": rest.strip()}
        elif t == "X":
            k = f"retarget:{ref}"
            rows[k] = {"key": k, "type": "retarget", "question": rest.strip()}
        else:
            parts = [p.strip() for p in rest.split(" | ")]
            k = f"lookalike:{doc}:{ref}"
            if len(parts) != 4:
                problems.append(f"line {n}: K needs 4 parts")
                continue
            rows[k] = {
                "key": k,
                "type": "lookalike",
                "question": parts[0],
                "attribute": parts[1],
                "answer": parts[2],
                "evidence": parts[3],
            }
        continue
    problems.append(f"line {n}: cannot read: {line}")

# --- pre-checks ------------------------------------------------------------------------------------
for k, r in rows.items():
    t = r["type"]
    inf = info.get(k, {})
    d = inf.get("doc")
    name = names.get(d)
    if t == "seed":
        check_q(k, r["question"], name)
        if dbes(r["question"], name) != dbes(inf["orig"], name):
            problems.append(
                f"{k}: digits {sorted(dbes(r['question'], name))} vs original "
                f"{sorted(dbes(inf['orig'], name))}"
            )
    elif t == "para":
        check_q(k, r["question"], name)
        ref = k.split(":")[2]
        seed = rows.get(f"seed:{d}:{ref}")
        if seed is None:
            problems.append(f"{k}: its seed is not in these notes")
            continue
        if dbes(r["question"], name) != dbes(seed["question"], name):
            problems.append(f"{k}: digits differ from the seed's")
        added = (frozenset(tokens(r["question"])) & record_tokens(d)) - frozenset(
            tokens(seed["question"])
        )
        if added:
            problems.append(f"{k}: record words the seed lacks: {sorted(added)}")
    elif t == "lookalike":
        check_q(k, r["question"], name)
        if not 1 <= nw(r["attribute"]) <= 6:
            problems.append(f"{k}: attribute 1-6 words")
        check_ans(k, d, r["answer"], r["evidence"])
        a, b = locate(d, r["evidence"]), locate(d, inf["ev"])
        if a and b and a[0] == b[0] and a[1] < b[2] and b[1] < a[2]:
            problems.append(f"{k}: evidence overlaps the seed's")
        pa, pb = polarity(r["answer"]), polarity(inf["ans"])
        if pa and pb and pa == pb:
            problems.append(f"{k}: same polarity as the seed ({pa})")
    elif t == "d":
        check_q(k, r["question"], name)
        check_ans(k, d, r["answer"], r["evidence"])
        if not any(term in r["answer"] for term in inf["terms"]):
            problems.append(f"{k}: answer holds none of {inf['terms']}")
        cond_check(k, r["question"], inf["policy"], inf.get("cond"))
    elif t == "retarget":
        check_q(k, r["question"], name)
        if dbes(r["question"], name) != dbes(inf["wording"], name):
            problems.append(f"{k}: digits differ from the wording's")
        cond_check(k, r["question"], inf["policy"], inf.get("cond"))

for key_, t in keys:
    if key_ not in rows:
        problems.append(f"no note for {key_}")
    elif rows[key_]["type"] != t:
        problems.append(f"{key_}: type {rows[key_]['type']} but the sheet says {t}")
for key_ in rows:
    if key_ not in sheet_types:
        problems.append(f"a note for a key not on the sheet: {key_}")

out = sheet.with_name(sheet.stem + ".rows.jsonl")
if problems:
    print("\n".join(problems))
    print(f"{len(problems)} problem(s); nothing written")
    sys.exit(1)
with out.open("w") as f:
    for key_, _ in keys:
        f.write(json.dumps(rows[key_]) + "\n")
print(f"{len(keys)} rows -> {out}")
