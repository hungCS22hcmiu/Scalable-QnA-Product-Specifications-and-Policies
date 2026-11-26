# The corpus pipeline — from raw Amazon-PQA files to the frozen `v1` and `v2`

**For:** the author, as a blueprint for the top half of D9 (Ch. 4) and for the supervisor. **Describes:** the frozen
`v1` corpus (23 Oct 2026, ADR-015), the frozen `v2` corpus (16 Nov 2026, ADR-035), and the scripts at commit
`7c36acb` (18 Nov 2026). **About the numbers:** all counts are facts about the frozen data, taken from
`docs/data-card.md` §1, §2, §7 and §8. They describe the corpus, not a result.

> **Which corpus is used now.** Every run from 16 Nov 2026 on uses **`v2`**: 9 departments, 277 products, 25 policy
> documents, 997 chunks. `v2` holds `v1`'s files byte for byte and was built by the same scripts and the same steps,
> so §1 and §2 tell how both were built, with `v1`'s numbers. §5 lists what `v2` adds. No `v2` number pools with a
> `v1` number, and `v1`'s G1 failure stays `v1`'s finding in the thesis.

**The message, in one sentence:** *products are selected from Amazon-PQA by one rule fixed in advance, policies are
written by us to rules fixed in advance, and both are checked and frozen with every failure recorded, not hidden.*

---

## 1. The pipeline (the blueprint for D9, top half)

```mermaid
flowchart TD
    subgraph PQA["Products: selected (Amazon-PQA)"]
        direction TB
        R["6 PQA leaf files<br/>1,212,029 questions · 71,794 products<br/>downloaded, NEVER redistributed"]
        R --> B["① build_pqa: check and parse<br/>size + sha256 · real field names · pinned counts<br/>(4 stops, exit 2)"]
        B --> S["② select_pqa: one pre-registered rule<br/>drop price/stock/carrier · tag policy/spec · R2 answerable<br/>product funnel · rank by sha256(seed:asin)"]
        S --> P152["152 products, 38 per department<br/>+ a pool of 4,706 kept questions"]
    end
    subgraph POL["Policies: authored (by us)"]
        direction TB
        W["③ 12 policy documents<br/>one condition per document<br/>terms from real store pages"]
        W --> CP["make policy-check<br/>schema · terms · ≥ 3 chunks · G5"]
    end
    P152 --> A["④ corpus-assemble → data/v1/<br/>164 files"]
    CP --> A
    A --> I["⑤ make ingest → 539 chunks<br/>491 product + 48 policy"]
    I --> G{"⑥ corpus gate G1–G5<br/>(with the workload, Workload.md)"}
    G -- "G2–G5 pass<br/>G1 FAILED: 21 pairs, floor 50<br/>(26 on today's retrieval)<br/>recorded, not hidden (ADR-014)" --> F["⑦ corpus-freeze<br/>data/v1-freeze.json<br/>snapshot a5708fefa62c… (167 files)"]

    classDef ok fill:#ffffff,stroke:#333333,color:#111111
    classDef warn fill:#fadcd0,stroke:#D55E00,color:#5a1f00
    class R,B,S,P152,W,CP,A,I,F ok
    class G warn
```

## 2. Step by step

**① Check and parse the six leaf files** (`make pqa-fetch`, then `make pqa-build`; `build_pqa.py`). Six Amazon-PQA
category files, about 1.9 GB, chosen to give **four store departments** (ADR-002):

| Department | PQA leaf file(s) |
| :--- | :--- |
| phones | unlocked cell phones |
| laptops | traditional laptops |
| electronics | LED & LCD TVs + over-ear headphones |
| furniture | chairs + home office desks |

The dataset's readme names fields **the data does not use**, so a builder written from the readme returns empty
records with no error. The builder therefore stops (exit 2, nothing written) on a wrong size or SHA-256, on zero
parsed records, on a missing or unknown field, or on counts that differ from numbers pinned by an earlier probe.

**② Select 152 products** (`make pqa-select`; `select_pqa.py`; ADR-011), by one rule written before the draw:
- **Questions:** price, stock and carrier questions are dropped; return and warranty questions are tagged `policy`
  (our documents answer them); the rest are `spec`, and a spec question is **answerable** (rule **R2**) when at least
  half of its content words appear in the product's own record, after removing words common to the leaf's titles.
  Most real questions are **not** answerable from their product's record: only about 20–23 % are (published
  figures for product question sets), which is why the filter exists.
- **Products** pass a funnel: a title, at least 3 bullets, no warranty term in their own text, records that agree,
  5–50 kept questions, at least 5 answerable spec questions, and at least one near-duplicate question pair.
- **The draw:** inside each leaf, eligible products are ranked by `sha256("v1-item-3.2:" + asin)` and the first ones
  are taken. **38 per department**, split over its leaves.

| Leaf | Eligible / in | Taken |
| :--- | ---: | ---: |
| phones | 205 / 15,298 | 38 |
| laptops | 77 / 19,742 | 38 |
| TVs | 13 / 3,970 | 13 (short leaf: the pre-registered fallback) |
| headphones | 52 / 6,605 | 25 |
| chairs | 65 / 19,193 | 19 |
| desks | 40 / 6,986 | 19 |
| **total** | | **152** |

The selected products keep **4,706** questions (1,180 answerable spec, 3,399 not answerable, 127 policy). That pool
feeds the workload ([`Workload.md`](Workload.md)).

**③ Write 12 policy documents** (`data/policies-v1/`; ADR-012). PQA has questions about returns and warranty, but no
store policy to answer them, so we write it. **One condition per document**: returns for opened and unopened phones
are two files, and so are new and renewed laptops, opened and unopened furniture, and domestic and international
phone warranty. This is the corpus's only defence against "same evidence, opposite condition" traps. The terms are
taken from real store and maker pages (Best Buy, Amazon, Target, IKEA, Samsung, HP, Sony). `make policy-check` checks
the schema, that the only numbers are the declared terms, that each document gives at least 3 chunks (it gives 4),
and gate G5.

**④ Assemble** `data/v1/` (`make corpus-assemble`): 152 product files + 12 policy files = **164 files**, copied byte
for byte.

**⑤ Ingest** (`make ingest`, [`RAG.md`](RAG.md) §1): **539 chunks**, 491 from products (about 3.2 each) and 48 from
policies (4 each).

**⑥ The corpus gate** (`make gate-corpus`, with the workload):

| | Criterion | Result |
| :-- | :--- | :--- |
| **G1** | at least about 50 pairs with high similarity (cosine ≥ 0.85) and low evidence overlap (Jaccard ≤ 0.2), inside a split | **FAILED: 21** (validation 13, test 8) at the freeze; **26** (validation 17, test 9) re-measured on 31 Oct 2026 on today's retrieval (ADR-020, ADR-021), still failed |
| **G2** | at least one `B-within` trap (same product, different evidence) | pass (re-measured: B-within 7 and 4, B-cross 10 and 5, validation and test) |
| **G3** | zero Tier-1 collisions in the workload | pass |
| **G4** | every `doc_id` starts with `product-` or `policy-` | pass |
| **G5** | no policy document names a condition it does not declare | pass |

**⑦ Freeze** (`make corpus-freeze`; ADR-014, ADR-015). The author chose to freeze `v1` **with G1 recorded as
failed**, not to change the gate: it is a **finding that limits C1** (less power to show it on same-product traps).
`data/v1-freeze.json` holds the snapshot digest `a5708fefa62c…` over **167 files** (164 corpus + 3 workload), the
chunk digest, `K` per run file, and statistics. **No names, ASINs or paths**, because the repository is public.

## 3. Licensing (put it on the figure)

- **Amazon-PQA:** academic use granted, **redistribution not granted**. Every PQA-derived file (`data/raw/`,
  `data/v1-draft/`, `data/v1/`) is gitignored. The repository ships the **build scripts and hash manifests**, never the
  text. Citation: Rozen et al., NAACL-HLT 2021.
- **The 12 policies:** written by the author, free to release.

## 4. Drawing notes

- **Two sources, two colours or two columns:** products are **selected**, policies are **authored**. That difference
  is the first thing a reader should see.
- **Write the count on every box** (6 files → 152 products → 164 files → 539 chunks).
- **Write G1's failure on the arrow** to the freeze, in red-orange `#D55E00`. It must not be hidden.
- **Must show:** "never redistributed" on the PQA box.
- **Combine with [`Workload.md`](Workload.md)** for the full D9: the workload joins at the gate.
- **File:** `d09-corpus-build`.
- **For `v2`:** draw the same pipeline once, with two count labels per box (`v1` → `v2`), and write G1's
  `v1` failure and `v2` pass side by side on the arrow to the freeze.

## 5. `v2`: what the second corpus adds (16 Nov 2026, ADR-035)

**Why it exists.** The supervisor asked for a longer and wider dataset (item 6.0b). `v1` could not be edited in place:
that would change six runs' digests and leave nothing to compare. So `v2` was built **beside** `v1`, by the same scripts
with a `--dataset v1|v2` option (`dataset_profile.py`), and every `v1` file stays unchanged.

| | `v1` | `v2` |
| :--- | ---: | ---: |
| Departments | 4 | 9 |
| PQA leaf files | 6 | 15 |
| Products | 152 | 277 |
| Policy documents | 12 | 25 |
| Corpus files | 164 | 302 |
| Chunks | 539 (491 product + 48 policy) | 997 (897 product + 100 policy) |
| Question pool of the products | 4,706 | 8,662 |
| Workload questions | 1,274 | 2,759 ([`Workload.md`](Workload.md) §8) |
| G1 (pairs inside a split, floor 50) | 21 **failed** | 69 **passes** |
| Snapshot digest | `a5708fef…` (167 files) | `2d4cfd60…` (305 files) |

**① to ② for `v2`: five new departments, chosen by a fixed list.** Nine candidates were listed in a fixed order
before any probe. A department had to pass ADR-011's eligibility rule unchanged (at least 25 eligible products) and
have a primary source for both its return term and its warranty term.
- **Passed:** cameras, mattresses, gaming, tablets, monitors. Each gives 25 products, ranked by
  `sha256("v2-item-6.0b:" + asin)`: 13 from its first leaf and 12 from its second (tablets has one leaf, 25 from it).
- **Failed:** printers (18 eligible); wearables, apparel and home-security (no maker warranty page). The list ran out
  at five, so `v2` has **9 departments, not the 10 planned**. Nothing was relaxed to reach ten.
- `v1`'s four departments keep their 38 products each, drawn exactly as before.

**③ for `v2`: 13 new policy documents**, written by `v1`'s rules from a term table only: 5 returns and 8 warranties,
4 chunks each.
- Returns: cameras, gaming, tablets and monitors 15 days (Best Buy); mattresses 90 days (Target).
- Warranties: cameras 1 year (Vivitar), tablets 1 year (Microsoft), and three families split by region, a domestic
  and an international document each: mattresses 10 years (Zoma), gaming 12 months (Nintendo), monitors 1 year
  (Acer, a weak source and flagged). The international side is "not covered".
- So **7 families are split in all** (`v1`'s 4 and these 3), and G5 is clean on 25 of 25.

**⑥ to ⑦ for `v2`: all five criteria pass.** Two gate runs from fresh ingests agree on every count and digest, each
with 113 memory readings, all green. **G1 passes with 69 pairs** (validation 40, test 29), with no allowance; `v1`'s
allowance is pinned to `v1`'s digest and is not used. The freeze record is `data/v2-freeze.json`.

**Limits to state** (each one accepted by the author, not tuned away):
- **Narrow breadth.** Seven of the nine departments are consumer electronics, and four of them share one return
  term (15 days). A shared term makes no cross-department hit, because the policy namespace is the policy document.
- **The `monitors` leaf mixes computer monitors and baby monitors** (8 and 5 of the 13 drawn). ADR-011's rule does
  not see the difference.
- **The new policy documents were read by a Claude agent, not by the author.** The same model family wrote them, so
  it is not an independent check. For `v1` the author read and approved all 12.
- **The judge's noise floor was measured on `v1`.** Using it on `v2` assumes the judge errs at the same rates on the
  new departments.

## 6. Sources

`docs/data-card.md` §1, §2, §7, §8; ADR-002, ADR-011, ADR-012, ADR-014, ADR-015, ADR-035;
`experiments/scripts/build_pqa.py`, `select_pqa.py`, `check_policies.py`, `corpus_gate.py`, `freeze_corpus.py`,
`dataset_profile.py`; trail `docs/work/2026-11-15-corpus-v2/`;
[`data-build.md`](../Codebase/experiments/data-build.md), [`gate-and-freeze.md`](../Codebase/experiments/gate-and-freeze.md).
