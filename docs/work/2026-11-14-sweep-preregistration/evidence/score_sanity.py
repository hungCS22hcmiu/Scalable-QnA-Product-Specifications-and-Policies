"""Counterfactual judge pass, step 3 (no model): read the log of `make judge-sanity` and print the tables.
Usage: python3 -I score_sanity.py SANITY_LOG.txt REQUESTS.jsonl RECORDS.jsonl WORKLOAD_VALIDATION.json"""
import collections, json, re, sys
LOG, REQ, REC, WL = sys.argv[1:5]
C = collections.Counter
got = {}
for line in open(LOG):
    m = re.match(r"^\s*(ok|WRONG)\s+(\S+)\s+(.+): expected (\w+), got (\w+)\s*$", line)
    if m: got[m.group(2)] = m.group(5)
rq = [json.loads(l) for l in open(REQ)]
rec = {r["request_id"]: r for r in map(json.loads, open(REC))}
wl = {q["qa_id"]: q for q in json.load(open(WL))}
for r in rq:
    r["verdict"] = rec[r["request_id"]]["verdict"]; r["cluster"] = wl[rec[r["request_id"]]["qa_id"]]["cluster_id"]
maker = {r["entry_id"]: r for r in rq if r["cache"] == "MISS" and r["entry_id"]}
def e_of(r): return maker[r["candidate_entry_id"]]
def xprod(r): return (r.get("product_id") or "") != (e_of(r).get("product_id") or "")
def lab(r): return "other question" if r["cluster"] != e_of(r)["cluster"] else "same question" if e_of(r)["verdict"] == "CORRECT" else "wrong entry"
def wil(k, n, z=1.96):
    if n == 0: return "n=0"
    p = k / n; c = (p + z*z/(2*n)) / (1 + z*z/n); h = z * ((p*(1-p)/n + z*z/(4*n*n)) ** 0.5) / (1 + z*z/n)
    return f"{k}/{n} = {p:.3f} [{c-h:.3f}, {c+h:.3f}]"
hits = [r for r in rq if r["cache"] == "TIER2_HIT"]
cand = [r for r in rq if r["cache"] == "MISS" and r.get("candidate_entry_id")]
missing = [r["request_id"] for r in hits + cand if r["request_id"] not in got]
print(f"rows read: {len(got)}; expected {len(hits) + len(cand)}; missing {len(missing)}; UNPARSED {sum(v == 'UNPARSED' for v in got.values())}")
if missing: sys.exit("the log is incomplete: stop, do not read the tables")
flip = [r for r in hits if got[r["request_id"]] != r["verdict"]]
print(f"\n## C0 control: {len(hits) - len(flip)} of {len(hits)} real hits get the verdict that records.jsonl holds")
if flip: print("   The sanity path does not reproduce the run's verdicts. Do not use the tables below.")
for r in cand: r["cf"] = got[r["request_id"]]              # the verdict the candidate would have got
for r in hits: r["cf"] = r["verdict"]
def wrong(r): return r["cf"] == "INCORRECT"
def added(r): return wrong(r) and e_of(r)["verdict"] == "CORRECT"      # form a'
same = [r for r in hits + cand if not xprod(r)]
band = [r for r in same if r["similarity"] >= 0.85]
passed = [r for r in band if r["cache"] == "TIER2_HIT"]; refused = [r for r in band if r["cache"] == "MISS"]
print("\n## C1 the decisive table: same-product candidates with sim >= 0.85, gate passed (served) against gate refused")
for name, f in (("absolute (judged INCORRECT)", wrong), ("cache-added a' (entry right, would-be hit wrong)", added)):
    print(f"  {name}: passed {wil(sum(map(f, passed)), len(passed))}   refused {wil(sum(map(f, refused)), len(refused))}")
    print(f"      difference refused - passed: {sum(map(f, refused))/len(refused) - sum(map(f, passed))/len(passed):+.3f}")
print("\n## C2 the same, by label (checks the label-rate assumption of block S19)")
for L in ("same question", "wrong entry", "other question"):
    p = [r for r in passed if lab(r) == L]; q = [r for r in refused if lab(r) == L]
    print(f"  {L}: passed {wil(sum(map(wrong, p)), len(p))}   refused {wil(sum(map(wrong, q)), len(q))}")
print("\n## C3 gate-off frontier with verdicts (same-product nearest candidates; cache history ignored)")
for t in (0.80, 0.83, 0.85, 0.87, 0.90, 0.92, 0.94, 0.96, 0.98):
    s = [r for r in same if r["similarity"] >= t]; g = [r for r in s if r["cache"] == "TIER2_HIT"]
    print(f"  tau {t:.2f}: gate off absolute {wil(sum(map(wrong, s)), len(s))}, a' {wil(sum(map(added, s)), len(s))}" + (f" | gate on absolute {wil(sum(map(wrong, g)), len(g))}, a' {wil(sum(map(added, g)), len(g))}" if t >= 0.85 else ""))
print("\n## C4 candidates from another product (what configuration 3 would serve and configuration 4 does not)")
for t in (0.85, 0.87, 0.90, 0.92):
    s = [r for r in hits + cand if xprod(r) and r["similarity"] >= t]
    print(f"  tau {t:.2f}: {wil(sum(map(wrong, s)), len(s))} judged INCORRECT; labels {dict(C(lab(r) for r in s))}")
print("\n## C5 label-based false misses, now with verdicts: refused or below-tau candidates that would have been judged CORRECT")
print(" ", dict(C((r["refusal_cause"], "other product" if xprod(r) else "same product", r["cf"]) for r in cand)))
