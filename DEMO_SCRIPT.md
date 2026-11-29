# VeriLoom walkthrough (about 8 minutes)

Audience: judges and Innodata reviewers. Goal: show the factory turning pallets/click into a
validated Harbor task, prove it with the official nop/oracle matrix, and show that the gates
reject bad tasks. Use this for the recorded walkthrough video and the live finale.

## Before recording

```bash
python scripts/setup_click.py                # click 8.5.1 at cf19179e..., test venv, suite green
rm -rf demo_out
```
- Open `evidence/click/EVIDENCE.md` and `evidence/click/harbor_runs/summary.json` in a browser or editor.
- Docker running; `harbor --version` prints 0.25.x.
- **Run mode.** Replay (no API key, about 3 minutes, every gate executes live) is the safe default.
  Live generation takes 5–15 minutes per task on Gemini's free tier and can hit quota limits.

## 1. The problem (45 s)

> "Asking a model for a coding task with tests is easy. Knowing the task is solvable, that its tests
> catch a wrong solution, and that it doesn't break the codebase is the hard part. VeriLoom doesn't
> trust the model: every task is executed before it ships."

## 2. The repository and the base commit (45 s)

```bash
python -m veriloom inspect target_repos/click
```
Point out: release tag 8.5.1, full 40-character commit, all 2356 click tests green at this commit.

## 3. Ideation with an upstream novelty check (60 s)

Open `evidence/click/ideas.json`. Each idea names the click file it changes and the identifiers it
introduces. Explain: every identifier is `git grep`-ed at the base commit and on click's upstream
`main`; ideas that already exist are dropped. In development this rejected `IntRange(clamp=...)` and
`HelpFormatter(indent_increment=...)`, both of which click already has.

## 4. Generate and prove a task (about 3 minutes, replay)

```bash
mkdir -p demo_out && cp -r evidence/click/recordings demo_out/   # --replay reads <out>/recordings/
python scripts/generate_evidence.py target_repos/click --ideas evidence/click/ideas.json \
    --candidates 0 --out demo_out --harbor --replay
```

Narrate the log as it runs:
- **Spec**: requirements and worked examples for a `Regex` parameter type in `click/types.py`.
- **Gates**: fail_before, pass_after, regression (all 2356 click tests), mutation (4/4 faulty
  variants caught), clarity.
- **Export**: `fail_to_pass` (12 tests) and `pass_to_pass` (about 2350 tests) are *measured* by
  running the suite before and after the reference change.

Show the task: `demo_out/harbor_tasks/click_00/` with `instruction.md`, `task.toml`
(`base_commit`, `license = "BSD-3-Clause"`), `environment/Dockerfile` (clones click at the commit),
`tests/fail_to_pass.json`, `tests/pass_to_pass.json`.

## 5. The official validation matrix in Docker (90 s)

```bash
bash scripts/harbor_validate.sh evidence/click/harbor_tasks evidence/click/harbor_runs
```
(Pre-run if time is short and show `harbor_runs/summary.json`.) Every task: `nop` 0.0 with all
existing tests green, `oracle` 1.0.

Mention the calibration step: the first real Harbor run scored the oracle 0.0 because 3 click tests
are parametrised with Windows path separators and do not exist in the Linux image. VeriLoom now
re-measures pass_to_pass inside the task's own container and logs what it removed.

## 6. The gates say no (45 s)

Open `evidence/click/EVIDENCE.md`. Show rejected candidates and the gate that stopped them. For
example, tests that expected `pytest.raises(UsageError)` around `CliRunner.invoke`, which can never
pass because click's runner reports errors as exit codes (pass_after gate), and a shell-completion
change that broke click's existing completion tests (regression gate).

## 7. Close (30 s)

> "Five realistic click features, each in a different module, each proven by execution: tests that
> fail without the feature, pass with it, catch deliberately broken versions, and leave all of
> click's own tests green. Anyone can re-check them without an API key."

```bash
python scripts/replay_evidence.py
```
