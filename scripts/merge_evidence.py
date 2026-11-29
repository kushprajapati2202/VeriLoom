"""Merge evidence produced by parallel workers into one evidence folder.

Each worker (scripts/generate_evidence.py with its own --out and VERILOOM_HOME) writes packages,
Harbor tasks, recordings and an evidence-summary.json. This copies them into the main folder,
keeps one row per candidate (a finished result beats an infrastructure error) and rewrites
EVIDENCE.md.

    python scripts/merge_evidence.py evidence/click evidence/click_w1 evidence/click_w2 ...
"""

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from generate_evidence import write_markdown  # noqa: E402

RANK = {"validated": 3, "rejected": 2, "infra_error": 1}


def main(dest: str, *workers: str) -> int:
    dest_p = Path(dest)
    summary_path = dest_p / "evidence-summary.json"
    rows = {r["candidate_index"]: r for r in json.loads(summary_path.read_text())} if summary_path.exists() else {}
    for w in map(Path, workers):
        wsum = w / "evidence-summary.json"
        if not wsum.exists():
            print(f"skip {w}: no summary yet")
            continue
        for r in json.loads(wsum.read_text()):
            idx = r["candidate_index"]
            if idx in rows and RANK.get(rows[idx]["status"], 0) > RANK.get(r["status"], 0):
                continue
            rows[idx] = r
            if r["status"] == "validated":
                for sub in (r["package"], f"harbor_tasks/{r['task_id']}"):
                    src, dst = w / sub, dest_p / sub
                    if dst.exists():
                        shutil.rmtree(dst)
                    shutil.copytree(src, dst)
                for f in (w / "harbor_tasks").glob(f"{r['task_id']}.*.json"):
                    shutil.copy2(f, dest_p / "harbor_tasks" / f.name)
            rec = w / "recordings" / f"cand_{idx:02d}.jsonl"
            if rec.exists():
                (dest_p / "recordings").mkdir(exist_ok=True)
                shutil.copy2(rec, dest_p / "recordings" / rec.name)
            print(f"candidate {idx:>2}: {r['status']:<11} from {w.name}")
    merged = sorted(rows.values(), key=lambda r: r["candidate_index"])
    summary_path.write_text(json.dumps(merged, indent=2), encoding="utf-8")
    write_markdown(dest_p, merged)
    ok = sum(r["status"] == "validated" for r in merged)
    print(f"\n{ok} validated of {sum(r['status'] != 'infra_error' for r in merged)} completed candidates")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
