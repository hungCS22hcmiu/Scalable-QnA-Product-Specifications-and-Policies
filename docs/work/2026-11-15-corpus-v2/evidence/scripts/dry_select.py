"""Dry check of the v2 selection plan (no write): pins against the real v2 interim, the quota after the fallback."""
import sys
from pathlib import Path

sys.path.insert(0, "/Users/hung/Desktop/Sem1/thesis/experiments/scripts")
import build_pqa
import dataset_profile
import select_pqa

prof = dataset_profile.profile("v2")
generic = select_pqa.generic_tokens(prof.pqa_manifest, prof.interim_dir)
tallies = select_pqa.tally(prof.pqa_manifest, prof.interim_dir, generic)
select_pqa.check_pins(tallies, select_pqa.v2_pins())
print("pins: all 17 leaves reproduce")
new = prof.leaves[len(build_pqa.LEAVES):]
eligible = {leaf: len(t.eligible) for leaf, t in tallies.items()}
quota, notes = select_pqa.fill_short_leaves(prof.quota, eligible, new)
print("fallback:", notes)
dept = {}
for spec in prof.leaves:
    print(f"{spec.leaf:32s} {spec.department:10s} eligible {eligible[spec.leaf]:4d} quota {prof.quota[spec.leaf]:3d} -> {quota[spec.leaf]:3d}")
    dept.setdefault(spec.department, 0)
    dept[spec.department] += quota[spec.leaf]
print(dept, sum(dept.values()))
chosen = select_pqa.draw({l: sorted(t.eligible) for l, t in tallies.items()}, quota, select_pqa.v2_seeds(new))
print({l: len(a) for l, a in chosen.items()})
# v1's draw on the six v1 leaves, recomputed with v1's QUOTA and SEED, equals v2's.
v1_chosen = select_pqa.draw({l: sorted(tallies[l].eligible) for l in select_pqa.QUOTA}, select_pqa.QUOTA)
print("v1 leaves draw equals v1's draw:", all(chosen[l] == v1_chosen[l] for l in select_pqa.QUOTA))
