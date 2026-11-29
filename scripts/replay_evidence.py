"""Re-validate every shipped click task from recorded model output (no API key, no network*).

For each candidate marked "validated" in evidence/click/evidence-summary.json, the recorded
model responses (evidence/click/recordings/cand_<n>.jsonl) are replayed through the full
pipeline: specification, authoring, all five sandbox gates, packaging, Harbor export with
freshly measured fail_to_pass / pass_to_pass, and the Docker-free oracle/no-op replay.
Only the model's text is reused; every check executes again.

    python scripts/setup_click.py          # once: clone click 8.5.1 + test venv (*needs network)
    python scripts/replay_evidence.py      # -> prints PASS/FAIL per task, exit 1 on any failure
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence", default=str(ROOT / "evidence" / "click"))
    ap.add_argument("--repo", default=str(ROOT / "target_repos" / "click"))
    ap.add_argument("--keep", action="store_true", help="keep the replay output directory")
    args = ap.parse_args()

    evidence = Path(args.evidence)
    rows = json.loads((evidence / "evidence-summary.json").read_text(encoding="utf-8"))
    shipped = [r for r in rows if r["status"] == "validated"]
    if not shipped:
        print("no validated tasks in", evidence)
        return 1

    out = Path(tempfile.mkdtemp(prefix="veriloom_replay_"))
    (out / "recordings").mkdir()
    for r in shipped:
        name = f"cand_{r['candidate_index']:02d}.jsonl"
        shutil.copy2(evidence / "recordings" / name, out / "recordings" / name)

    cmd = [sys.executable, str(ROOT / "scripts" / "generate_evidence.py"), args.repo,
           "--ideas", str(evidence / "ideas.json"),
           "--candidates", ",".join(str(r["candidate_index"]) for r in shipped),
           "--out", str(out), "--harbor", "--replay"]
    print("[*]", " ".join(cmd))
    subprocess.run(cmd, cwd=ROOT, check=False)

    replayed = {r["candidate_index"]: r for r in json.loads((out / "evidence-summary.json").read_text())}
    failures = 0
    for r in shipped:
        got = replayed.get(r["candidate_index"], {})
        ok = (got.get("status") == "validated" and got.get("harbor_oracle_reward") == 1.0
              and got.get("harbor_noop_reward") == 0.0)
        failures += not ok
        print(f"{'PASS' if ok else 'FAIL'}  candidate {r['candidate_index']:>2}  {r.get('title', '')}"
              f"  oracle={got.get('harbor_oracle_reward')} nop={got.get('harbor_noop_reward')}"
              + ("" if ok else f"  ({got.get('error', got.get('status'))})"))
    print(f"\n{len(shipped) - failures}/{len(shipped)} shipped tasks re-validated from recordings")
    if args.keep:
        print("output kept in", out)
    else:
        shutil.rmtree(out, ignore_errors=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
