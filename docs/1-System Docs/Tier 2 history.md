# Tier 2 history — how the reuse rule got its form, and what is still open

> **Tóm tắt (VN).** File này kể lại luật tái sử dụng của Tier 2 đã thay đổi thế nào, **mỗi thay đổi xuất phát từ
> một lỗi đo được**, không phải từ ý thích. Bắt đầu là similarity thuần (không an toàn), rồi thêm namespace đọc từ
> retrieval, support gate, làn MIXED; sau đó **bỏ θ** (overlap ≈ 1 trong một sản phẩm, ADR-019); rồi đưa
> `product_id` vào mọi khoá (ADR-018, ADR-024, ADR-025); cuối cùng là bỏ phiếu chọn tài liệu policy (ADR-028),
> prompt mới với `NO_ANSWER` (ADR-029) và thử nghiệm "scope arm" không đạt (ADR-031, KEEP OFF).
> **Còn mở (item 6.1):** support gate gần như không phân biệt đúng/sai trên `v1`, nên đề xuất cho nó thành một
> "arm" do validation chọn (H1); và chọn metric false-hit chính (a′). Chưa quyết định.

**For:** anyone who must explain *why* the rule looks the way it does, and answer "why not X?" at the defence.
**Describes:** `decisions.md` up to ADR-031 and the code at `4c1affe` (14 Nov 2026). The mechanism itself is in
[`Tier 2.md`](Tier%202.md); this file is its history. **About the numbers:** all are from `dev-v0` or the `v1`
validation split, and **none is citable**.

---

## 1. The rule today, in one line

`sim(q, e) ≥ τ` **and** `namespace(q) = namespace(e)` **and** the support gate (an on/off arm), where:
- the **namespace** is the product (SPEC); the policy document most retrieved policy chunks belong to, plus the
  product (POLICY); or the pair (MIXED, an arm, off by default);
- the **support gate** checks that the stored answer's words (`S_lex ≥ 0.6`) and every number with its unit appear
  in the evidence retrieved **now**;
- **containment (θ)** is computed and logged, never served.

Each part exists because a simpler rule failed on a measured case. The rest of this file is that list.

## 2. The timeline

| Date | Decision | The measured failure behind it | The change |
| :--- | :--- | :--- | :--- |
| Sep 2026 | (before the log restarted) | lookalike questions interleave with paraphrases in similarity | the **namespace**, read from retrieval; lanes SPEC and POLICY; the product from the request pins the SPEC namespace |
| 5 Oct | **ADR-004** | a repeated question re-embeds to a bit-identical vector (similarity exactly 1.0), and the `τ_high` short-cut served it with no provenance check | one search only, inside the namespace; the unfiltered search and `τ_high` removed |
| 14 Oct | **ADR-009** | namespace and similarity read only chunk IDs; nothing read what the stored answer says | the **support gate** is served; every judged candidate gets one refusal cause |
| 14 Oct | **ADR-010** | the gate's cost and benefit must be measurable | the gate is an **on/off arm**, named on every record |
| 27 Oct | **ADR-016** | a product-and-policy question lost its product half in the POLICY key | the **MIXED lane**: one pinned band [0.20, 0.60), an on/off arm, never swept |
| 29 Oct | **ADR-018** | "is it waterproof?" on two product pages has one normalised text | the **Tier-1 key** includes `product_id` |
| 30 Oct | **ADR-019** | under product-scoped retrieval, containment is about 1 for any two questions about one product | **θ is dropped** from the served rule and logged only; configuration 3 is **similarity alone** |
| 31 Oct | **ADR-020, ADR-021** | retrieval returned another category's policy (13 of 170), and spec questions kept a single own chunk (231 of 431) | retrieval keeps only the product's category of policy, and refills a pure spec retrieval with the product's own chunks |
| 7–10 Nov | **ADR-024** | a shared policy answer named another product: 6 of 94 hits came from another product's entry, 4 judged wrong, and the gate passed all 4 | the **POLICY namespace names the product**: `{policy_doc}@{product_id}` |
| 8 Nov | **ADR-025** | a request without a `product_id` takes a weaker path with no error | `product_id` is **required** (`400`) |
| 13 Nov | **ADR-028** | one stray chunk at the top could send a request to another policy document | the policy document is a **vote** over the retrieved policy chunks |
| 13 Nov | **ADR-029** | answers said "based on the context"; a free "I don't know" could be cached and served later | a short, direct **prompt**; the model writes `NO_ANSWER`, which becomes a fixed sentence that is **never cached** |
| 13–14 Nov | **ADR-030, ADR-031** | ADR-024 made each product write its own policy answers (more generations) | the **scope arm** (share a policy answer that names nothing of its product) was built and tried: **KEEP OFF** |

## 3. The story, in six steps

**Step 1 — Similarity alone is not safe.** A semantic cache serves the nearest stored answer above a threshold τ. On
17 labelled probe questions, the most similar **wrong** match scored 0.9685, and only one of seven **right** matches
scored higher (0.9899). No τ separates them: a τ high enough to refuse every trap also refuses six right reuses. This
is the baseline the thesis must beat (configuration 3), and the reason the rule asks the retriever.

**Step 2 — Ask the retriever, once.** Retrieval tells which evidence a question needs, whatever its wording. The
namespace partitions the cache by that evidence, so the warranty question never meets a return answer. An early
design let a "very similar" question skip the check (`τ_high`), and a live run showed why that is wrong: a repeated
question re-embeds to the same vector, its similarity is exactly 1.0, and it was served under another product with no
provenance check at all. ADR-004 removed the short-cut and the unfiltered search: one search, inside the namespace.

**Step 3 — Read the answer, not only the IDs; make each part measurable.** The namespace and similarity never read
what the stored answer says. The **support gate** (adopted from GroundedCache, threshold 0.6, never tuned) reads it:
its words and numbers must appear in the evidence retrieved now (ADR-009). It is an on/off arm (ADR-010), and so is
the **MIXED lane** for questions about a product and a policy at once (ADR-016). Every part can be switched off, so
each part's share of the result can be read apart. That separability is part of the claim.

**Step 4 — Drop containment: a negative finding kept as a result.** The proposal planned a fourth check, containment
(θ): the share of the stored answer's chunks that the new question also retrieves. Once retrieval is scoped to the
product, a product has about 3.2 chunks and retrieval returns 5, so two questions about one product retrieve nearly
the same chunks. Measured on 416 validation pairs: paraphrases had mean containment 0.876, same-product traps 0.784;
at θ = 0.6 containment would reuse 86 % of paraphrases **and** 85 % of traps. No θ separates them. ADR-019 drops θ
from the served rule, keeps it logged as evidence, and makes configuration 3 **similarity alone** (GPTCache's rule).
The thesis reports this as part of C1, not as a footnote: GroundedCache's overlap gate would collapse the same way
in this setting.

**Step 5 — Put the product in every key.** Several false hits had one cause: an answer written for one product
reached another.
- Tier 1 ran no rule, so the same words on two product pages shared one key; ADR-018 put `product_id` in the key.
- The POLICY namespace was the policy document alone, shared by every product of the category. The model copied the
  product's name into policy answers, so another product's customer was served "…an unopened iPhone 8 Plus…". In the
  cost run, 6 of 94 hits came from another product's entry, 4 were judged wrong, and the gate passed all 4 (`S_lex`
  0.60–0.74: a product name is one word among many). That is about 4 % from one cause, close to δ by itself. ADR-024 put the product into
  the POLICY namespace; ADR-025 made the `product_id` required.
- **What this means for the claim** (ADR-024's own framing): separation **across** products now comes from request
  metadata (`product_id`), not from provenance. So the thesis must not credit provenance for the B-cross stratum.
  The claim rests on **B-within**: the same product, different evidence, where the namespace's policy document and the
  gate do the work.

**Step 6 — Item 6.0a: three small changes and one trial** (13–14 Nov).
- **The vote** (ADR-028): the POLICY document is the one most retrieved policy chunks belong to, not the first one.
  Offline on the cost run's 158 policy questions, it picked the gold document 143 times against 131.
- **The prompt** (ADR-029): short, direct answers in the facts' own words, no product name, and `NO_ANSWER` when the
  facts do not answer; the fixed fallback sentence is never cached. Phrases like "based on the context" fell from 88
  to 23 answers in 120.
- **The scope arm** (ADR-030): share a policy answer across a category when it names nothing of its product, found by
  a second search with the product direction removed from the question vector, against its own threshold τ_P = 0.8329
  (fixed before the trial). The adoption rule, written before the runs, needed at least 20 more correct POLICY hits.
  The trial gave 8 (1 → 9). **KEEP OFF** (ADR-031). It stays in the code, off, as a measured result.

## 4. Still open: item 6.1 (pending, not decided)

**The support-gate finding** (12 Nov, a review of the cost run `2026-11-01T21-17-56_cfg4_judgecost`, configuration 4,
gate on, τ 0.85, validation, `citable: no`; re-run and confirmed by the main session):
- Under product-scoped retrieval, a new question almost always retrieves the **same evidence** as the stored entry:
  103 of 105 same-product `SUPPORT` refusals. So the gate is really asking "does this stored answer's wording match its
  own evidence?", not "is this reuse safe?".
- About half of the stored answers fail the gate on their own evidence, mostly because of the model's own words. The
  gate passed 45 % of candidates on the same question, 35 % on a wrong entry and 52 % on another question: it barely
  separates right from wrong.
- What it does not see: the same evidence with an opposite condition (RQ2a), which no check can see.

**The proposals** (from the 12 Nov report and item 6.1's design; each needs an ADR before the sweep):
- **H1, the gate as an arm that validation chooses.** No code change. Both arms run at every τ, and a rule written in
  advance decides: adopt gate off if it has at least 1.5× the hits at every τ and its judged rate is within 5 points of
  gate on, at a majority of τ, on both metrics; keep the gate if gate on is lower by more than 10 points on either
  metric at a majority of τ; otherwise let the selection objective choose. This fits the proposal's own pre-registered
  null ("the gate costs most of the reuse").
- **H2, write-time admission** (store only answers that pass the gate on their own evidence): sized offline at about
  +10 % hits over gate on, far below H1; a new mechanism to defend. Not taken.
- **Dropped by rules written before looking:** judging more than the nearest entry, relative support, an entity
  check, an ambiguity guard, confirm-before-serve.
- **The headline false-hit metric.** Today M08 counts every wrong hit, including the generator's own errors that the
  cache only repeats. Candidates: **a′** (a hit judged wrong whose entry was judged right, the error the cache adds),
  **b** (the paired difference against configuration 1), **c** (pipeline equivalence). The design proposes a′, with
  absolute M08 and M20 always printed beside it.
- **A second baseline, 3′:** similarity within the same `product_id`, beside configuration 3, so the gain splits into
  product scoping and the policy-document namespace.

Item 6.1's design is written and waits for the author's approval; nothing above is decided, and no sweep has run.

## 5. What the history says, for the defence

- **Every change came from a measured failure**, and each is a dated decision with its evidence. Nothing was tuned on
  the test split, which has not been read.
- **Negative results are kept as results:** containment (ADR-019), the scope arm (ADR-031), and possibly the gate (H1).
  The thesis is the measured frontier, not a rule that had to win.
- **The rule got simpler, not more complex:** four planned conjuncts became three, and one of them may become an arm.
  What grew is the namespace's precision: the product in every key, the category in retrieval, the vote.
- **The honest boundary:** across products, separation is `product_id`; within a product, it is the namespace's policy
  document and, perhaps, the gate; for the same evidence with an opposite condition, nothing (RQ2a).

## 6. Sources

`docs/decisions.md` ADR-004, 009, 010, 016, 018, 019, 020, 021, 024, 025, 028, 029, 030, 031;
`docs/preregistration.md` Entry 8; the trails `docs/work/2026-10-30-adr-019-theta-overlap/`,
`docs/work/2026-11-10-policy-namespace-product/`, `docs/work/2026-11-13-tier2-scope-by-evidence/` and
`docs/work/2026-11-14-sweep-preregistration/` (item 6.1, in design); the 12 Nov review
`docs/learning/tier2-recommendation-for-optimization.md` (gitignored).
