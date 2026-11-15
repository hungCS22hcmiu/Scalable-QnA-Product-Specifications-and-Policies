"""Counterfactual judge pass, step 1 (no model): write the rows `make judge-sanity` reads.
One row per MISS that had a judged candidate: the NEW question's qa_id with the CANDIDATE's stored answer,
i.e. "what the judge would have said if the candidate had been served". Plus one control row per real hit
(its own served answer), which must reproduce the verdict already in records.jsonl.
`expected` is CORRECT on every row, so a line marked WRONG in the judge's log only means "judged INCORRECT".
Usage: python3 -I export_sanity.py REQUESTS.jsonl RECORDS.jsonl ANSWERS_DIR OUT.jsonl     (read-only on inputs)"""
import json, os, sys
REQ, REC, ANS, OUT = sys.argv[1:5]
rq = [json.loads(l) for l in open(REQ)]
qa = {r["request_id"]: r["qa_id"] for r in map(json.loads, open(REC))}
def ans(sha): return open(os.path.join(ANS, sha + ".txt")).read()
maker = {r["entry_id"]: r for r in rq if r["cache"] == "MISS" and r["entry_id"]}
n = {"candidate": 0, "control": 0}
with open(OUT, "w") as out:
    for r in rq:
        if r["cache"] == "MISS" and r.get("candidate_entry_id"):
            sha, kind = maker[r["candidate_entry_id"]]["answer_sha256"], "candidate"
        elif r["cache"] == "TIER2_HIT":
            sha, kind = r["answer_sha256"], "control"
        else:
            continue
        out.write(json.dumps({"qa_id": qa[r["request_id"]], "answer": ans(sha), "expected": "CORRECT", "kind": r["request_id"]}) + "\n")
        n[kind] += 1
print(n)
