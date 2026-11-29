"""Re-measure a task's pass_to_pass list in its own Harbor/Docker environment.

pass_to_pass is first measured on the generation host. Some tests are platform specific: click,
for example, parametrises tests with os.sep, so a test id generated on Windows
(`...[example\\cli.py-...]`) does not exist in the Linux task image. The authoritative definition
of pass_to_pass is "passes at the base commit in the task environment", so after a `nop` trial
this script keeps exactly the ids that passed there and records what it removed.

    python scripts/harbor_calibrate.py <task_dir> <nop_trial_dir>

Writes the filtered tests/pass_to_pass.json, updates pass_to_pass_count in task.toml and writes
<task_dir>/../<task>.calibration.json (outside the task, so it is not shipped to agents).
Exit code 0 when nothing had to change, 3 when the list was recalibrated, 1 on error.
"""

import json
import re
import sys
from pathlib import Path


def main(task_dir: str, trial_dir: str) -> int:
    task, trial = Path(task_dir), Path(trial_dir)
    outcomes_file = trial / "verifier" / "regression-outcomes.json"
    if not outcomes_file.exists():
        print(f"no regression outcomes in {trial}", file=sys.stderr)
        return 1
    outcomes = json.loads(outcomes_file.read_text(encoding="utf-8"))
    p2p_file = task / "tests" / "pass_to_pass.json"
    p2p = json.loads(p2p_file.read_text(encoding="utf-8"))

    kept, removed = [], []
    for test_id in p2p:
        if test_id.startswith("/tests/feature/"):
            kept.append(test_id)  # hidden feature tests are judged by the feature run
        elif outcomes.get(test_id) in ("passed", "skipped"):
            kept.append(test_id)
        else:
            removed.append({"id": test_id, "base_outcome_in_container": outcomes.get(test_id, "missing")})
    if not removed:
        print(f"{task.name}: pass_to_pass already matches the task environment ({len(p2p)} tests)")
        return 0

    p2p_file.write_text(json.dumps(kept, indent=2) + "\n", encoding="utf-8", newline="\n")
    toml = task / "task.toml"
    text = toml.read_text(encoding="utf-8")
    text = re.sub(r"(?m)^pass_to_pass_count = \d+$", f"pass_to_pass_count = {len(kept)}", text)
    toml.write_text(text, encoding="utf-8", newline="\n")
    report = {"task": task.name, "before": len(p2p), "after": len(kept), "removed": removed,
              "reason": "not passing at the base commit inside the task's Docker environment"}
    (task.parent / f"{task.name}.calibration.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"{task.name}: pass_to_pass {len(p2p)} -> {len(kept)} (removed {len(removed)} platform-specific ids)")
    return 3


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
