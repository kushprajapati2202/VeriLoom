#!/usr/bin/env bash
# Run the official Track 1 validation matrix with real Harbor (Docker required):
#   harbor run -p <task> -a nop    -k 1 -o <out> --no-delete -y   -> expected reward 0.0
#   harbor run -p <task> -a oracle -k 1 -o <out> --no-delete -y   -> expected reward 1.0
#
# Before the final trials, pass_to_pass is calibrated in the task's own environment
# (scripts/harbor_calibrate.py): ids that do not pass at the base commit inside the container
# (platform-specific parametrisations) are removed, then nop is run again on the final list.
#
# usage: scripts/harbor_validate.sh [tasks_dir] [out_dir]
#   defaults: evidence/click/harbor_tasks  evidence/click/harbor_runs
set -uo pipefail
TASKS="${1:-evidence/click/harbor_tasks}"
OUT="${2:-evidence/click/harbor_runs}"
HARBOR="${HARBOR:-harbor}"
HERE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$OUT"
"$HARBOR" --version

trial() {  # trial <task> <agent> <job_dir>
  rm -rf "$3"; mkdir -p "$3"
  "$HARBOR" run -p "$1" -a "$2" -k 1 -o "$3" --no-delete -y > "$3.log" 2>&1
  echo "   $2 exit $?"
}

for task in "$TASKS"/*/; do
  task="${task%/}"
  name="$(basename "$task")"
  [ -f "$task/task.toml" ] || continue
  echo "== $name"
  mkdir -p "$OUT/$name"
  trial "$task" nop "$OUT/$name/calibration-nop"
  nop_trial="$(dirname "$(ls "$OUT/$name/calibration-nop"/*/*/result.json | head -1)")"
  python3 "$HERE/harbor_calibrate.py" "$task" "$nop_trial"
  trial "$task" nop "$OUT/$name/nop"
  trial "$task" oracle "$OUT/$name/oracle"
done

python3 - "$OUT" <<'PY'
import glob, json, os, sys
out = sys.argv[1]
expected = {"nop": 0.0, "oracle": 1.0}
rows = []
for trial in sorted(glob.glob(os.path.join(out, "*", "*", "*", "*", "result.json"))):
    parts = trial.split(os.sep)
    task, agent = parts[-5], parts[-4]
    if agent not in expected:
        continue  # calibration run
    t = json.load(open(trial))
    vr = t.get("verifier_result") or {}
    reward = (vr.get("rewards") or {}).get("reward")
    exc = (t.get("exception_info") or {}).get("exception_type")
    res_file = os.path.join(os.path.dirname(trial), "verifier", "results.json")
    res = json.load(open(res_file)) if os.path.exists(res_file) else {}
    p2p, f2p = res.get("pass_to_pass", {}), res.get("fail_to_pass", {})
    # nop must score 0.0 *because the feature is missing*, with every existing test still green.
    ok = reward == expected[agent] and not exc and p2p.get("broken", 1) == 0
    rows.append({"task": task, "agent": agent, "reward": reward, "expected": expected[agent], "ok": ok,
                 "fail_to_pass": f"{f2p.get('passed')}/{f2p.get('total')}",
                 "pass_to_pass_broken": p2p.get("broken"), "pass_to_pass_total": p2p.get("total"),
                 "exception": exc, "trial": os.path.relpath(os.path.dirname(trial), out)})
json.dump(rows, open(os.path.join(out, "summary.json"), "w"), indent=2)
for r in rows:
    print(f"{'PASS' if r['ok'] else 'FAIL'}  {r['task']:<10} {r['agent']:<7} reward={r['reward']} "
          f"(expected {r['expected']})  f2p {r['fail_to_pass']}  p2p broken {r['pass_to_pass_broken']}"
          f"/{r['pass_to_pass_total']}{'  ' + r['exception'] if r['exception'] else ''}")
bad = [r for r in rows if not r["ok"]]
print(f"\n{len(rows) - len(bad)}/{len(rows)} trials match the validation matrix")
sys.exit(1 if bad else 0)
PY
