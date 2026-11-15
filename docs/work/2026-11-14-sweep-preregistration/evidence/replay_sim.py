"""Offline replay of the Tier-2 candidate search from stored question vectors. No model, read-only.
The vectors are data/v1-draft/workload/vectors.json ({qa_id: {question, vector}}, written by `make workload-embed`
with the frozen embedder). That file also holds TEST questions: this script keeps only the qa_ids of the
validation workload and drops the rest before any computation.

Default run = SELF-TEST only (prints no result about any configuration):
  T1  the cosine of each request to its logged candidate equals the logged `similarity`;
  T2  replaying the logged history (LRU, capacity 156, run-time namespaces) finds the logged candidate.
With --gap it ALSO prints the early read of section 2c: configuration 3 against configuration 4 (gate off),
each with its own simulated cache history, labelled by cluster. Read section 2c before running that.
Usage: python3 -I replay_sim.py REQUESTS.jsonl RECORDS.jsonl VECTORS.json WORKLOAD_VALIDATION.json [--gap]"""
import collections, json, math, sys
REQ, REC, VEC, WL = sys.argv[1:5]
GAP = "--gap" in sys.argv
CAP = 156
C = collections.Counter
wl = {q["qa_id"]: q for q in json.load(open(WL))}
allv = json.load(open(VEC))
vec = {k: v["vector"] for k, v in allv.items() if k in wl and v["question"] == wl[k]["question"]}   # validation only
del allv
rec = {r["request_id"]: r for r in map(json.loads, open(REC))}
rq = [json.loads(l) for l in open(REQ)]
for r in rq:
    r["qa_id"] = rec[r["request_id"]]["qa_id"]; r["cluster"] = wl[r["qa_id"]]["cluster_id"]
    v = vec[r["qa_id"]]; n = math.sqrt(sum(x * x for x in v)); r["v"] = [x / n for x in v]
print(f"validation questions with a vector: {len(vec)} of {len(wl)}")
def cos(a, b): return sum(x * y for x, y in zip(a["v"], b["v"]))
def doc(c): return c.split("#")[0]
def ns(r, adr024):
    ids = r["retrieved_chunk_ids"] or []; pol = [doc(c) for c in ids if c.startswith("policy-")]; pid = r.get("product_id") or ""
    if not ids: return ""
    if not pol: return pid or next((doc(c) for c in ids if c.startswith("product-")), "")
    return pol[0] + "@" + pid if (adr024 and pid) else pol[0]
maker = {r["entry_id"]: r for r in rq if r["cache"] == "MISS" and r["entry_id"]}

# T1
d = [abs(cos(r, maker[r["candidate_entry_id"]]) - r["similarity"]) for r in rq if r.get("candidate_entry_id")]
print(f"T1 logged similarity reproduced on {len(d)} candidates: max |difference| = {max(d):.5f}, above 0.005: {sum(x > 0.005 for x in d)}")
# T2
live, order, agree, total, diff = {}, 0, 0, 0, C()
for r in rq:
    order += 1
    q = ns(r, False)
    cands = [maker[e] for e in live if ns(maker[e], False) == q] if q else []
    best = max(cands, key=lambda e: cos(r, e))["entry_id"] if cands else None
    total += 1; agree += best == r.get("candidate_entry_id")
    if best != r.get("candidate_entry_id"): diff[(best is None, r.get("candidate_entry_id") is None)] += 1
    if r["cache"] == "TIER2_HIT": live[r["entry_id"]] = order
    elif r["entry_id"] and not r["writeback_discarded"]:
        live[r["entry_id"]] = order
        while len(live) > CAP: del live[min(live, key=live.get)]
print(f"T2 replay finds the logged candidate (or none, as logged) on {agree} of {total} requests; disagreements (replay none, log none): {dict(diff)}")
if not GAP: sys.exit(0)

# --- the early read (section 2c). Requests without a product_id are left out: the gateway now answers them 400.
reqs = [r for r in rq if r.get("product_id")]
def simulate(cfg, tau):
    live, order, out = {}, 0, C()         # live: index of the request that wrote the entry -> last access
    for i, r in enumerate(reqs):
        order += 1
        if cfg == 3: cands = list(live)
        else:
            q = ns(r, True); cands = [j for j in live if ns(reqs[j], True) == q] if q else []
        hit = None
        if cands:
            j = max(cands, key=lambda j: cos(r, reqs[j]))
            if cos(r, reqs[j]) >= tau: hit = j
        if hit is None:
            live[i] = order
            while len(live) > CAP: del live[min(live, key=live.get)]
            continue
        live[hit] = order; e = reqs[hit]
        out["hits"] += 1
        out[("other product, " if e["product_id"] != r["product_id"] else "same product, ") + ("same cluster" if e["cluster"] == r["cluster"] else "other cluster")] += 1
    return out
keys = ("same product, same cluster", "same product, other cluster", "other product, same cluster", "other product, other cluster")
print(f"\n## G1 simulated hits of {len(reqs)} requests (labels from cluster_id; no verdicts; gate off)")
print("  tau  | config | hits | " + " | ".join(keys) + " | share not (same product, same cluster)")
for tau in (0.85, 0.87, 0.90, 0.92, 0.94, 0.96, 0.98):
    for cfg in (3, 4):
        o = simulate(cfg, tau); h = max(o["hits"], 1)
        print(f"  {tau:.2f} |   {cfg}    | {o['hits']:4d} | " + " | ".join(f"{o[k]:4d}" for k in keys) + f" | {1 - o[keys[0]] / h:.3f}")
