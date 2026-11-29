# Protocol timeline — what is done in what order, what is fixed when, and why

> **Tóm tắt (VN).** Trang này kể phép đo theo **thời gian**: bước nào trước, bước nào sau, và ở mỗi bước điều gì
> bị **khoá lại** để không thể chỉnh sau khi thấy kết quả.
> - **Thứ tự:** đăng ký trước → 1 cell thử (pilot) → 52 cell validation → đo floor `v2` → chọn điểm → đăng ký test
>   plan → chạy test → hand audit → đọc Headline B → 6.3, 6.4, 6.5 → Phase 7.
> - **Nguyên tắc:** một lựa chọn chỉ được làm trên dữ liệu **chưa** dùng để báo cáo. Validation để chọn, test để
>   báo cáo, và test chỉ chạy một lần.
> - **§3** đi qua một run thật (v2-smoke, `citable: no`) từ 1.385 câu hỏi đến một con số, để thấy từng bước làm gì.

**For:** the author, to know at every moment of Phases 6 and 7 what has been fixed and what is still free.
**Describes:** item 6.2's plan as of 30 Nov 2026 (`docs/work/2026-11-18-config-sweep/plan.md`, with ADR-039's phases)
and `docs/super-plan.md` items 6.3–6.5 and Phase 7. Item 6.2 is paused before its first cell, waiting for the
supervisor's answer on the dataset and the design.

---

## 1. The timeline

```mermaid
flowchart TD
    F["① the corpus and workload are frozen<br/>v2: 997 chunks, 2,759 questions"] --> PR
    PR["② pre-register<br/>Entries 9–20 done; the green-rule entry<br/>(with ADR-039's rules) before the first cell"] --> PI
    PI["③ pilot: one cell alone<br/>must stay green"] --> SW
    SW["④ the other 51 validation cells<br/>about 61–80 h of machine time"] --> FL
    FL["⑤ the v2 floor<br/>150 hand labels (ADR-039 A)"] --> SEL
    SEL["⑥ the choice: H1, then the objective<br/>one point per configuration"] --> TP
    TP["⑦ the test plan, registered and committed<br/>test is locked until then"] --> TE
    TE["⑧ the test runs, once each<br/>about 8 h"] --> HA
    HA["⑨ the hand audit<br/>600 labels (ADR-039 B)"] --> HB
    HB(["⑩ Headline B is read"]) --> L
    L["⑪ 6.3 static arm · 6.4 RQ2a · 6.5 RQ3"] --> P7["⑫ Phase 7: capacity"]
```

## 2. Step by step: what is fixed, and why then

| Step | What happens | What is fixed here | Why it must be fixed **before** the next step |
| :--- | :--- | :--- | :--- |
| ① Freeze | `v2` corpus, workload and references written and hashed | every question, every gold document, every reference | a question or reference changed after a run would change what "right" means |
| ② Register | dated, hashed entries in `preregistration.md` | the τ grid, the 52 cells, H1, the objective, a′, δ, the green rule, ADR-039's rules | a rule written after the numbers can be bent to them |
| ③ Pilot | the first cell runs alone | nothing new; it checks that a run can stay in green pressure | if the machine cannot stay green, the sweep must wait, not run invalid cells |
| ④ Sweep | 51 more cells, one run each, each judged | the runs themselves (write-once) | a run is never edited; a wrong run gets a new `run_id` |
| ⑤ `v2` floor | 150 hits across five families, labelled blind | the FA and MI every `v2` corrected rate uses | the selection reads corrected rates, so the floor must exist first |
| ⑥ Choice | H1 keeps or drops the gate; the objective picks, per configuration, the τ with most hits that holds δ | the operating points | this is the **only** choice in the study, and it sees validation only |
| ⑦ Test plan | the chosen points written to a file; its hash in an entry; committed | which runs go to test | the guard refuses any test run until this commit exists |
| ⑧ Test | each chosen point once, on questions no choice has seen | the headline numbers | a second test run, or a choice after it, would turn test into validation |
| ⑨ Hand audit | 300 hits of each of the two headline points, labelled blind, two passes | the direct measurement of δ | the labels are locked before anyone reads the two test runs' judged rates |
| ⑩ Read | `make headline-b` applies Entry 11's reading | the headline sentence | — |

**What stays free until it is used.** The analysis of 6.3–6.5 and the whole of Phase 7 are designed in their own
tasks, each pre-registered before its own runs. Nothing they decide can move a Headline B number, because those are
read at ⑩.

## 3. A worked example: one run, from questions to a point

The numbers below are from the one judged `v2` run, `2026-11-16T20-16-46_cfg4_v2-smoke-explore`: configuration 4,
gate off, MIXED off, τ 0.85, the old prompt, `citable: no`. It is an exploratory run, so it is not eligible for the
choice (its name ends in `-explore`). It shows what a cell will produce.

1. **Replay.** The cache starts empty. All 1,385 validation questions are sent once, in a fixed order. Each one ends
   as a hit or a miss. Result: **525 Tier-2 hits** and 860 misses. Hit rate 525 / 1,385 = **37.9 %**, Wilson
   [35.4, 40.5].
2. **Manifest.** The run is checked: it ended cleanly, no evidence text was missing, every hit's entry was written in
   this run. It is **admissible**.
3. **Judge.** Every served answer is compared with its question's reference: 1,385 verdicts, 0 `UNPARSED`, about
   1.4 s each, 33 minutes in all. 801 `CORRECT`, 584 `INCORRECT`.
4. **Layers.** Each wrong answer is given one cause: 311 wrong misses are the generator's (`generation`), 146 wrong
   hits only repeat a wrong miss (`inherited`), **86 wrong hits are the cache's own** (`reuse`), 41 come from
   retrieval.
5. **a′, judged.** Of the 525 hits, 354 come from an entry whose MISS was judged right. Of those, 90 were judged wrong
   for the new question. a′ = 90 / 525 = **17.1 %**, Wilson [14.2, 20.6].
6. **a′, corrected.** The judge wrongly flags about 13.5 % of right answers and misses about 26 % of wrong ones. Removing
   that gives **13.3 %**, with a box interval of **[0, 38.1]**.
7. **Absolute M08,** for comparison: 241 of 525 hits judged wrong, 45.9 %; corrected 53.5 %. Most of it is the
   generator's error, repeated, which is why the headline is a′.
8. **Holds δ?** 13.3 % > 5 %: **no**, at τ 0.85.

**What the sweep adds.** This is one τ of one family. The sweep runs the same family at ten τ, from 0.80 to 0.98.
Higher τ gives fewer hits and, if the rule works, fewer false hits. The objective then takes the τ with the most hits
whose corrected a′ is ≤ 5 %. If no τ gets there, the configuration has no operating point at δ, its frontier is
reported, and its test point is the τ with the lowest a′.

## 4. What the thesis can conclude, decided in advance

Entry 11 fixes the reading before any data. On test, for configurations 4 and 3:

| What the test points show | What the thesis says |
| :--- | :--- |
| both hold δ, and 4's hit-rate interval lies wholly above 3's | **4 beats 3**: more reuse at the same budget |
| both hold δ, and the intervals overlap | **coincident**: a null, reported as one |
| 4 holds δ, 3 does not | **4 holds δ where 3 cannot** |
| neither holds δ | a **null**, with both validation frontiers |

The same reading on the gold POLICY slice compares 4 with 3′ (ADR-034). The hand audit (⑨) is printed beside each
point. If it disagrees with the corrected rate on whether a point holds δ, both are reported and the hand result is
named as the more direct one; the reading is not recomputed.

## 5. What can make a step wait or repeat

- **Pressure leaves green** during a run: the run is not admissible and is repeated once under a new `run_id`; a
  second time in a row stops the sweep for the author.
- **A run fails a validity rule**: the same; it is never edited.
- **The correction is refused** at the `v2` floor (step ⑤): the task stops for the author before any choice.
- **A finding seems to need a change** to the grid, the objective, δ, the judge or the references: the task stops for
  the author, and the change, if made, is a new ADR and a new entry, dated before the data it affects.

## 6. Sources

Item 6.2's `design.md` (§1 conditions 1–12, §3 D1–D3) and `plan.md`; `docs/preregistration.md` Entries 10 and 11;
`docs/decisions.md` ADR-026, ADR-032 to ADR-034, ADR-039; the run's `judge/summary.json` and `make point-metrics`
output (30 Nov 2026).
