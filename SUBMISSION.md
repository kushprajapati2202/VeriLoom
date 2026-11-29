# VeriLoom: a coding task factory that proves its tasks

**Innodata AI Hackathon 2026, Track 1: Coding Task Factory**
Repository: https://github.com/kushprajapati2202/VeriLoom

| | |
|---|---|
| Target repository | [pallets/click](https://github.com/pallets/click) (Python, pytest) |
| Base commit | release **8.5.1**, `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (all 2356 click tests pass) |
| Task format | Harbor 0.25 (`instruction.md`, `task.toml`, `environment/`, `solution/`, `tests/` with `fail_to_pass.json` / `pass_to_pass.json`) |
| Pipeline model | Google Gemini (free tier); see [TECHNICAL.md](TECHNICAL.md) for every model and tool used |

## The problem we solve

Asking a model for "a feature task with tests" is easy. Knowing that the task is solvable, that its
tests detect a missing or wrong implementation, and that the change leaves the existing code base
intact is the hard part. VeriLoom does not trust the model: every task is executed against click at
the base commit and is shipped only if it passes five gates and the official Harbor matrix.

## How it works

1. **Ideate** from click's real public API and changelog: a portfolio of features across different
   modules and behaviour families. Every identifier an idea introduces is `git grep`-ed at the base
   commit and on click's upstream `main`; ideas that already exist are dropped.
2. **Specify** requirements, acceptance criteria and worked examples.
3. **Author** the reference change (search/replace edits for large files such as the 153 KB
   `core.py`), hidden pytest tests, and faulty variants (mutants) of the model's own code.
4. **Validate** in a throwaway copy of the base commit, click installed editable in an isolated venv:

   | Gate | Passes only if |
   |---|---|
   | fail_before | every requirement has a test that fails on the original code |
   | pass_after | every feature test passes with the reference |
   | regression | all click tests that passed before still pass (2356) |
   | mutation | ≥ 3 valid mutants, ≥ 80 % caught |
   | clarity | every value a test asserts is stated in the task |

5. **Repair**: failed gates with test output go back to the model (3 attempts; a spec rewrite when
   the spec itself forces regressions). Candidates that never pass are rejected.
6. **Export** to Harbor 0.25. `fail_to_pass` and `pass_to_pass` are measured by running click's suite
   and the feature tests before and after the reference change, then calibrated inside the task's own
   Docker image.
7. **Prove** with real `harbor run -a nop` (must be 0.0) and `harbor run -a oracle` (must be 1.0).

## Results

Shipped tasks ([evidence/click/](evidence/click/), Harbor tasks in
[evidence/click/harbor_tasks/](evidence/click/harbor_tasks/)):

| Task | Feature | click module | Family | Feature tests | Mutants caught | Harbor nop | Harbor oracle |
|---|---|---|---|---|---|---|---|
| click_00 | `Regex` parameter type: pattern, flags and a custom error message | `types.py` | data validation | 12 | 4/4 | 0.0 | 1.0 |
| click_06 | `error_handler` decorator mapping exceptions to exit codes and messages | `decorators.py` | error handling | 15 | 5/5 | 0.0 | 1.0 |
| click_07 | `Result.assert_exit_code()` / `assert_output()` chainable test assertions with diagnostics | `testing.py` | error handling | 30 | 4/4 | 0.0 | 1.0 |

- Every task: `nop` 0.0 with **0 of 2353** click tests broken; `oracle` 1.0 with every feature test
  passing and 0 click tests broken. Raw Harbor job directories and `summary.json` are in
  [evidence/click/harbor_runs/](evidence/click/harbor_runs/).
- `task.toml` of every task parses with Harbor's own `TaskConfig`; `harbor lint` reports only
  `shared-verifier`, a deliberate SWE-bench style choice (the verifier grades the agent's tree in place).
- The three tasks change three different modules and differ in behaviour (a new parameter type, a new
  decorator, new test-runner assertions), not in wording.

## What the gates and real Harbor caught

Real failures from our runs, each blocked automatically (logs in [evidence/click/logs/](evidence/click/logs/)):

- **Tests that could never pass**: a mutually-exclusive-options candidate wrapped `CliRunner.invoke`
  in `pytest.raises(UsageError)`, but click's runner reports errors as exit code 2 (pass_after gate,
  three times). Led to a general prompt rule: follow the existing tests' conventions.
- **A change that broke click**: a shell-completion candidate broke `tests/test_shell_completion.py`
  (regression gate).
- **Logic errors in the reference**: the first `error_handler` attempt failed 2 of its 11 tests
  (stderr capture, stacked handlers); repaired on attempt 2.
- **Features that already exist**: the novelty check removed `IntRange(clamp=...)` and
  `HelpFormatter(indent_increment=...)` proposals.
- **Platform-specific test ids**: the first real `harbor run` scored the oracle 0.0, because 3 click
  tests are parametrised with Windows path separators and do not exist in the Linux image. VeriLoom now
  calibrates `pass_to_pass` in the task's container and records what it removed
  (`harbor_tasks/<task>.calibration.json`).
- **Broken shell scripts**: CRLF line endings made every earlier exported task fail under Harbor;
  `.gitattributes` now forces LF.

Provider outages and the Gemini free-tier daily quota (20 requests per model per day) interrupted
several runs; these are recorded as `infra_error`, never as rejections, and the candidates are re-run.

## Reproduce

```bash
pip install -r requirements.txt && pip install -e .
python scripts/setup_click.py                         # click 8.5.1, SHA verified, suite green
pytest                                                # VeriLoom's tests (offline)

python scripts/replay_evidence.py                     # re-validate shipped tasks from recorded model output, no key
bash scripts/harbor_validate.sh                       # real Harbor nop/oracle (Docker + harbor 0.25)

# live generation (GEMINI_API_KEY in .env)
python -m veriloom ideate target_repos/click --out /tmp/c/ideas.json
python scripts/generate_evidence.py target_repos/click --ideas /tmp/c/ideas.json --candidates 0-5 \
    --out /tmp/c --harbor --record
```

Docker: `docker build -t veriloom . && docker run --rm veriloom python scripts/replay_evidence.py`.

## Engineering decisions

- **Execution over judgement.** No model grades another model; every acceptance decision is a test run.
- **Measured test lists.** `fail_to_pass` / `pass_to_pass` come from running the suite, in the
  environment the task will be graded in, not from the model's claims.
- **Mutants from the reference author.** The model knows where its own logic is fragile; the mutation
  gate turns that into a test-strength check.
- **Clarity as a gate.** A hidden test that asserts an unstated value makes a task unfair; it is
  rejected, and the instruction's interface section is derived from the reference code itself.
- **Novelty against upstream**, not just against the base commit.
- **Replayable runs.** Every model response is recorded; replays re-execute every gate.

## Limitations

- One click module per task; Python only.
- Mutants come from the same model as the reference: shared blind spots are possible.
- The free-tier model limits throughput (20 requests per model per day); a paid key removes this.
- See [TECHNICAL.md](TECHNICAL.md) section 6 for the full list.
