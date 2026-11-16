import sys
from collections import defaultdict
sys.path.insert(0, "/Users/hung/Desktop/Sem1/thesis/experiments/scripts")
import build_pqa, dataset_profile, select_pqa
prof = dataset_profile.profile("v2")
generic = select_pqa.generic_tokens(prof.pqa_manifest, prof.interim_dir)
tallies = select_pqa.tally(prof.pqa_manifest, prof.interim_dir, generic)
new = prof.leaves[len(build_pqa.LEAVES):]
eligible = {leaf: len(t.eligible) for leaf, t in tallies.items()}
quota, _ = select_pqa.fill_short_leaves(prof.quota, eligible, new)
chosen = select_pqa.draw({l: sorted(t.eligible) for l, t in tallies.items()}, quota, select_pqa.v2_seeds(new))
where = defaultdict(list)
for leaf, asins in chosen.items():
    for a in asins: where[a].append(leaf)
dups_chosen = {a: l for a, l in where.items() if len(l) > 1}
elig_where = defaultdict(list)
for leaf, t in tallies.items():
    for a in t.eligible: elig_where[a].append(leaf)
dups_elig = sum(1 for l in elig_where.values() if len(l) > 1)
print("products drawn:", sum(len(a) for a in chosen.values()))
print("asins drawn in two leaves:", len(dups_chosen), "(leaf pairs only:", sorted(set(tuple(v) for v in dups_chosen.values())), ")")
print("asins eligible in two leaves:", dups_elig)
