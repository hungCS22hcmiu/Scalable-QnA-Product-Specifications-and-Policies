"""Maker counts (v1's amended rule, check_policies.maker_of) over v2's dry draw, new departments only.
Counts only; no PQA text printed beyond the maker word."""
import sys
from collections import Counter, defaultdict
sys.path.insert(0, "/Users/hung/Desktop/Sem1/thesis/experiments/scripts")
import build_pqa, dataset_profile, select_pqa, check_policies
prof = dataset_profile.profile("v2")
generic = select_pqa.generic_tokens(prof.pqa_manifest, prof.interim_dir)
tallies = select_pqa.tally(prof.pqa_manifest, prof.interim_dir, generic)
new = prof.leaves[len(build_pqa.LEAVES):]
eligible = {leaf: len(t.eligible) for leaf, t in tallies.items()}
quota, _ = select_pqa.fill_short_leaves(prof.quota, eligible, new)
chosen = select_pqa.draw({l: sorted(t.eligible) for l, t in tallies.items()}, quota, select_pqa.v2_seeds(new))
new_leaves = {s.leaf for s in new}
want = {(l, a) for l in new_leaves for a in chosen[l]}
dept = defaultdict(Counter); leaf = defaultdict(Counter); branded = Counter(); total = Counter()
for lf, line in build_pqa.iter_interim(prof.pqa_manifest, prof.interim_dir):
    if (lf, line["asin"]) not in want: continue
    p = select_pqa.product_record(line)
    m = check_policies.maker_of(p)
    dept[p["category"]][m.casefold()] += 1; leaf[lf][m.casefold()] += 1
    total[p["category"]] += 1; branded[p["category"]] += bool(p["specs"].get("Brand"))
for d in dept:
    print(f"{d}: {total[d]} products, {branded[d]} with Brand; top {dept[d].most_common(6)}")
for d in ("cameras","mattresses","gaming","tablets","home-security","monitors"):
    print(d, sorted(dept[d].items(), key=lambda kv:(-kv[1], kv[0])))
for l in []:
    print(f"  {l}: {leaf[l].most_common(5)}")
