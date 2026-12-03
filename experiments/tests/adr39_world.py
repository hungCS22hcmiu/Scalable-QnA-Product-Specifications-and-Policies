"""A hand-made results folder for the ADR-039 tests (`test_label_floor_v2.py`, `test_label_audit.py`).

Each run holds `n` MISSes and `n` hits. Hit `i` is served from MISS `i`'s entry with MISS `i`'s answer, for
its own question. No Redis, no model, no real run: files in a tmp dir only.
"""

import hashlib
import json
import re
from pathlib import Path

import judge
import yaml


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


class World:
    def __init__(self, root: Path):
        self.results = root / "results"
        self.refs_dir = root / "refs"
        (self.refs_dir / "answers").mkdir(parents=True)
        self.texts: dict[str, str] = {}
        self.index: list[dict] = []
        self.runs: list[str] = []
        self.hit_key: dict[tuple[str, int], str] = {}
        self.miss_key: dict[tuple[str, int], str] = {}

    def _record(
        self, run_dir, run_id, name, cache, i, kind, entry, overlap, records, judged
    ):
        product = f"prod-{self._tag}-{i}"
        question = f"QTXT {self._tag} {i} {kind}"
        answer = f"ATXT {self._tag} {i} here."
        a_sha = sha(answer)
        (run_dir / "raw" / "answers" / f"{a_sha}.txt").write_text(answer)
        records.append(
            {
                "request_id": name,
                "cache": cache,
                "entry_id": entry,
                "answer_sha256": a_sha,
                "query_raw": question,
                "product_id": product,
                "source_overlap": overlap,
            }
        )
        key = judge.verdict_key(question, product, a_sha)
        chunk = f"doc-{self._tag}-{name[len(run_id) + 1 :]}#0"
        self.texts[chunk] = f"CTXT {self._tag} {name[len(run_id) + 1 :]}"
        ref_text = f"RTXT {self._tag} {name[len(run_id) + 1 :]}"
        (self.refs_dir / "answers" / f"{sha(ref_text)}.txt").write_text(ref_text)
        self.index.append(
            {
                "qa_id": f"qa-{name}",
                "question": question,
                "product_id": product,
                "stratum": "A",
                "answerable": True,
                "gold_doc_ids": [chunk],
                "chunk_ids": [chunk],
                "reference_sha256": sha(ref_text),
            }
        )
        return key

    def add_run(
        self,
        run_id: str,
        arms: dict,
        n: int = 0,
        hit_verdict=lambda i: "CORRECT",
        miss_verdict=lambda i: "CORRECT",
        later_miss: bool = False,
    ) -> Path:
        """`n` MISS/hit pairs. `later_miss` adds, after each hit, a second MISS with the same `entry_id`
        and another question (a later MISS that rewrites what `entry_id` finds)."""
        self._tag = f"t{len(self.runs)}"  # what a sheet shows: never the run id
        run_dir = self.results / run_id
        (run_dir / "raw" / "answers").mkdir(parents=True)
        (run_dir / "judge").mkdir()
        records: list[dict] = []
        judged: list[dict] = []
        verdicts: dict[str, str] = {}

        def judge_row(name, cache, key, verdict, miss=None):
            judged.append(
                {
                    "request_id": name,
                    "cache": cache,
                    "qa_id": f"qa-{name}",
                    "stratum": "A",
                    "answerable": True,
                    "verdict_key": key,
                    "verdict": verdict,
                    "entry_miss_request_id": miss,
                    "judge_version": "judge-v1",
                }
            )
            verdicts.setdefault(key, verdict)

        for i in range(n):
            mk = self._record(
                run_dir,
                run_id,
                f"{run_id}-m{i}",
                "MISS",
                i,
                "miss",
                f"E{i}",
                None,
                records,
                judged,
            )
            judge_row(f"{run_id}-m{i}", "MISS", mk, miss_verdict(i))
            self.miss_key[(run_id, i)] = mk
        for i in range(n):
            hk = self._record(
                run_dir,
                run_id,
                f"{run_id}-h{i}",
                "TIER2_HIT",
                i,
                "hit",
                f"E{i}",
                1.0,
                records,
                judged,
            )
            judge_row(
                f"{run_id}-h{i}", "TIER2_HIT", hk, hit_verdict(i), miss=f"{run_id}-m{i}"
            )
            self.hit_key[(run_id, i)] = hk
            if later_miss:
                name = f"{run_id}-later{i}"
                lk = self._record(
                    run_dir,
                    run_id,
                    name,
                    "MISS",
                    1000 + i,
                    "later",
                    f"E{i}",
                    None,
                    records,
                    judged,
                )
                judge_row(name, "MISS", lk, "CORRECT")
        (run_dir / "raw" / "requests.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in records)
        )
        manifest = {
            "run_id": run_id,
            "arms": {"mutation": "off", **arms},
            "admissibility": {"admissible": True},
        }
        (run_dir / "manifest.yaml").write_text(yaml.safe_dump(manifest))
        (run_dir / "judge" / "records.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in judged)
        )
        (run_dir / "judge" / "verdicts.jsonl").write_text(
            "".join(
                json.dumps({"verdict_key": k, "verdict": v, "reply": v}) + "\n"
                for k, v in verdicts.items()
            )
        )
        (self.refs_dir / "index.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in self.index)
        )
        self.runs.append(run_id)
        return run_dir


FAMILY_ARMS = {
    "3": {"config_id": 3, "support_gate": "off", "mixed_lane": "off"},
    "3p": {
        "config_id": 3,
        "support_gate": "off",
        "mixed_lane": "off",
        "search_scope": "product",
    },
    "4-off-off": {"config_id": 4, "support_gate": "off", "mixed_lane": "off"},
    "4-on-off": {"config_id": 4, "support_gate": "on", "mixed_lane": "off"},
    "4-on-on": {"config_id": 4, "support_gate": "on", "mixed_lane": "on"},
}


def fill(sheet: Path, words: dict[int, str], field: str = "label:") -> None:
    """Write `words[item]` after `field` in each item's section of a sheet (the author's marks)."""
    text = sheet.read_text()
    parts = re.split(r"(?m)^(?=## Item \d+[ \t]*$)", text)
    out = [parts[0]]
    for part in parts[1:]:
        n = int(re.match(r"## Item (\d+)", part).group(1))
        if n in words:
            part = re.sub(
                rf"(?m)^{re.escape(field)}[ \t]*$", f"{field} {words[n]}", part
            )
        out.append(part)
    sheet.write_text("".join(out))
