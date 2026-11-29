# VeriLoom: technical explanation

Track 1 (Coding Task Factory). Target repository: **pallets/click**, release tag **8.5.1**,
base commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`. Task format: **Harbor 0.25**.

This document covers design decisions, assumptions, reused components, model choices and the
variation strategy, and lists every model and tool used.

## 1. Pipeline

```
ideate ──> specify ──> author ──> validate in sandbox (5 gates) ──> repair? ──> package ──> Harbor export ──> nop/oracle
  │           │          │                    │                                      │
  │           │          │                    └─ fail_before, pass_after,            └─ fail_to_pass / pass_to_pass
  │           │          │                       regression, mutation, clarity          measured by running the suite
  │           │          └─ reference change (search/replace edits), hidden tests, mutants
  │           └─ requirements, acceptance criteria, worked examples
  └─ portfolio of feature ideas from click's real API + changelog, novelty-checked against upstream
```

| Stage | Module | What it does |
|---|---|---|
| Target setup | `scripts/setup_click.py`, `veriloom/validation/target_env.py` | Clones click, checks out 8.5.1, verifies the SHA, creates an isolated venv (pytest 8.4.2 + click editable) and runs click's suite (2356 passed, 102 skipped). |
| Ideation | `veriloom/task_generation/ideation.py` | Gives the model click's public API (classes with constructor parameters and methods, functions) and the latest changelog; asks for N feature ideas, each confined to one source file, opt-in and testable through the public API. |
| Novelty | `veriloom/task_generation/novelty.py` | `git grep -w` for every identifier an idea introduces, at the base commit (in the target file) **and on upstream `origin/HEAD`**. Ideas whose names already exist are dropped (this removed `IntRange(clamp=...)` and `HelpFormatter(indent_increment=...)`, which click already has). |
| Specification | `veriloom/task_generation/spec_generator.py` | Requirements, acceptance criteria, edge cases, behaviour details with worked examples. Large files are excerpted around the symbols the idea extends. |
| Authoring | `veriloom/authoring/llm_author.py` | The model sees the target file and the existing tests that use it, and returns (a) search/replace edits (files over 20 KB; `core.py` is 153 KB) or a whole new file, (b) a hidden pytest module mapped to requirements, (c) behaviour details, (d) at least 4 mutants of its own implementation. |
| Validation | `veriloom/validation/sandbox.py` | Every attempt runs in a throwaway `git archive` copy of the base commit, installed editable into the target venv. Five gates (below). |
| Repair | `llm_author.py`, `orchestrator/pipeline.py` | Failed gates, test output and surviving mutant diffs go back to the model (3 attempts). If every attempt breaks existing tests, the *specification* is rewritten (1 extra round). A candidate that never passes is rejected and not shipped. |
| Packaging | `veriloom/packaging/builder.py` | Specification, patch, tests, gate logs, mutation results, variation report, SHA-256 checksums. |
| Harbor export | `veriloom/packaging/harbor_exporter.py` | Harbor 0.25 task directory (section 3). |
| Validation matrix | `scripts/harbor_validate.sh` | Real `harbor run -a nop` and `-a oracle` in Docker for every task. |

## 2. Validation gates

| Gate | A candidate passes only if |
|---|---|
| fail_before | every requirement has a test that fails on the unmodified base commit |
| pass_after | every feature test passes with the reference implementation |
| regression | every click test file that passed at the base commit still passes (whole suite, ~2.4k tests) |
| mutation | ≥ 3 valid mutants and ≥ 80 % of them killed by the feature tests |
| clarity | every literal a test asserts is stated in the task text or the derived public interface |

Execution decides; no model grades another model.

## 3. Harbor task layout

```
<task>/
  instruction.md            the only file the evaluated agent sees
  task.toml                 [metadata] repository, repository_url, base_commit (40 hex), base_ref, license, ...
  environment/Dockerfile    python:3.12-slim pinned by digest; git fetch --depth 1 of base_commit; SHA asserted; pip install -e .
  solution/solve.sh         git apply solution/reference.patch
  tests/test.sh             restores pristine click tests, runs tests/lib/grade.py
  tests/fail_to_pass.json   feature tests: fail on base, pass with reference (measured)
  tests/pass_to_pass.json   click tests passing both before and after (measured, ~2.4k ids)
  tests/feature/*.py        hidden feature tests
  tests/regression/tests/   pristine copy of click's test tree
  tests/lib/                grade.py + veriloom_outcomes.py (pytest plugin recording node-id outcomes)
```

Reward (`tests/lib/grade.py`), exactly the published matrix: `0.0` if any pass_to_pass test fails or
disappears; otherwise the share of fail_to_pass tests that pass (`1.0` for a complete solution).
The untouched repository therefore scores `0.0`, the oracle `1.0`, and a partial solution in between
(unit-tested: 3 of 4 feature tests -> `0.75`; one broken click test -> `0.0`).

The verifier runs SWE-bench style in the agent's container (`environment_mode = "shared"`) with
`network_mode = "no-network"`; tests need neither network nor credentials. The single remaining
`harbor lint` finding is `shared-verifier`, which this choice implies.

## 4. Variation strategy

Variation is enforced at three levels:

1. **Portfolio level (ideation).** Ideas must use each behaviour family at most twice and span at
   least five different source files; the shipped set covers different files *and* families.
2. **Novelty against the catalogue.** Each new specification is generated with the list of tasks
   already produced, and `veriloom/variation` scores it against them on behaviour tags, rule
   structure and code-token distance (the score is in every package's `variation-report.json`).
3. **Novelty against upstream.** No task asks for something click already has, at the base commit
   or later on `main`.

## 5. Model choices

| Use | Model | Why |
|---|---|---|
| Ideation, specification, authoring, repair | Google `gemini-3-flash-preview` via the Gemini API (free tier), fallback `gemini-3.7-flash` | Only Gemini key available to the team; Pro models have no free-tier quota. Flash models were frequently overloaded (HTTP 503) during the event; `gemini-3-flash-preview` was the one that stayed available. |
| Grading | none | All acceptance decisions are test executions. |

Every model response is recorded (`evidence/click/recordings/*.jsonl`), so a run can be replayed
without a key while every gate re-executes (`scripts/replay_evidence.py`). Provider outages are
retried and reported as `infra_error`, never counted as task rejections.

## 6. Assumptions and limitations

- One target file per task (the feature is confined to one click module).
- The clarity gate checks numeric and string `==` literals; structural expectations are not checked.
- Mutants come from the same model as the reference, so shared blind spots are possible; the
  fail_before gate and the 80 % threshold reduce, but do not remove, this risk.
- pass_to_pass is first measured on the generation host, then **calibrated in the task's own
  Docker image** (`scripts/harbor_calibrate.py`, run by `harbor_validate.sh` after a first `nop`
  trial): ids that do not pass at the base commit inside the container are removed and listed in
  `<task>.calibration.json`. On click this removed 3 ids per task, tests parametrised with Windows
  path separators (`test_detect_program_name[example\cli.py-...]`) that do not exist on Linux.
  Found by the first real `harbor run`, which scored the oracle 0.0 because of them.
- The sandbox isolates file system state (throwaway copies) and enforces timeouts; it does not
  sandbox the network during generation. Harbor verification runs with `no-network`.

## 7. Reused components

| Component | Use |
|---|---|
| pytest 8.4.2 | test runner (click's own) |
| Harbor 0.25.0 | task format, `harbor lint`, nop/oracle trials |
| Docker 29 (WSL 2 Ubuntu) | Harbor environments |
| git | snapshots (`git archive`), patches (`git apply`), novelty (`git grep`) |
| pydantic, httpx, click, FastAPI | VeriLoom's own data contracts, HTTP client, CLI and dashboard |

## 8. Tools used to build VeriLoom (declared per the participant guide)

| Tool | Role |
|---|---|
| Claude Code (Anthropic, Claude Opus 5.5) | coding agent used to develop and refactor the pipeline, write tests and documentation |
| Google Antigravity | IDE/agent used during the initial build phase |
| Google Gemini API | the pipeline's model (section 5) |

## 9. Manual fixes

None to generated tasks: every shipped task is exactly what the pipeline produced and validated.
Interventions were on the pipeline itself (for example, the CRLF line-ending fix in
`.gitattributes` after real Harbor runs failed with `env: 'bash\r'`), and are in the git history.
