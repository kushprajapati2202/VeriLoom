# VeriLoom

**A coding-task factory that proves its tasks.** VeriLoom reads a real repository at a pinned
commit and produces feature-development tasks in the **Harbor 0.25** format. Every task ships with a
reference implementation, hidden tests and SWE-bench style `fail_to_pass` / `pass_to_pass` lists.
A task is shipped only after its tests have been executed and shown to detect a missing or
wrong implementation.

Innodata AI Hackathon 2026, Track 1. Target repository: **[pallets/click](https://github.com/pallets/click)**
at release **8.5.1** (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).

- Results and sample tasks: [`evidence/click/`](evidence/click/) ([EVIDENCE.md](evidence/click/EVIDENCE.md))
- Design, models and tools: [TECHNICAL.md](TECHNICAL.md)
- Submission summary: [SUBMISSION.md](SUBMISSION.md)

## How it works

1. **Ideate.** The model reads click's public API and changelog and proposes a portfolio of
   features, spread over different modules and behaviour families. Each idea must name the
   identifiers it introduces; `git grep` rejects any that already exist at the base commit or
   upstream.
2. **Specify.** Requirements, acceptance criteria and worked examples are written for one idea.
3. **Author.** The model writes the change (search/replace edits for large files), hidden pytest
   tests and deliberately faulty variants (mutants) of its own code.
4. **Validate** in a throwaway copy of the base commit, with click installed editable into an
   isolated venv:

   | Gate | Passes only if |
   |---|---|
   | fail_before | every requirement has a test that fails on the original code |
   | pass_after | every feature test passes with the reference |
   | regression | every click test that passed before still passes (~2.4k tests) |
   | mutation | ≥ 3 valid mutants, ≥ 80 % killed |
   | clarity | every value a test asserts is stated in the task |

5. **Repair** failed gates (3 attempts, plus a specification rewrite when the spec itself forces
   regressions). Candidates that never pass are rejected and listed in the evidence.
6. **Export** to Harbor 0.25 and run the validation matrix: `nop` must score 0.0 and `oracle` 1.0.

## Quickstart

Requirements: Python 3.12, git. For Harbor trials: Docker and `pip install "harbor==0.25.*"`.

```bash
pip install -r requirements.txt && pip install -e .
python scripts/setup_click.py            # clone click 8.5.1, verify the SHA, create its test venv, run its suite
pytest                                   # VeriLoom's own tests (offline)
```

### Re-validate the shipped tasks (no API key)

```bash
python scripts/replay_evidence.py        # recorded model output, every gate and the export re-executed
bash scripts/harbor_validate.sh          # real `harbor run -a nop` / `-a oracle` for every task (Docker)
```

### Generate new tasks (needs `GEMINI_API_KEY`, `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` in `.env`)

```bash
python -m veriloom ideate target_repos/click --count 12 --out /tmp/click/ideas.json
python scripts/generate_evidence.py target_repos/click --ideas /tmp/click/ideas.json \
    --candidates 0-5 --out /tmp/click --harbor --record
```

One candidate at a time:

```bash
python -m veriloom run-pipeline target_repos/click --ideas /tmp/click/ideas.json \
    --candidate-index 0 --harbor --output-dir /tmp/click
```

### Docker

```bash
docker build -t veriloom .
docker run --rm veriloom pytest -q
docker run --rm veriloom python scripts/replay_evidence.py
```

## CLI

| Command | Purpose |
|---|---|
| `veriloom setup-target <repo>` | create the isolated test venv for a target repository |
| `veriloom inspect <repo>` | pin the commit, detect stack and tests |
| `veriloom ideate <repo>` | propose novelty-checked feature ideas (`ideas.json`) |
| `veriloom run-pipeline <repo> --ideas ... --candidate-index N --harbor` | full pipeline for one idea |
| `veriloom export-harbor <pkg> --repo <repo>` | export a package to Harbor and replay nop/oracle locally |
| `veriloom verify-package <pkg>` | check a package's SHA-256 checksums |
| `veriloom benchmark --package <pkg> --solution <patch>` | score a candidate solution |
| `veriloom serve` | dashboard and REST API |

Model responses can be recorded (`--record`) and replayed (`--replay`): replay needs no key or
network for the model, while every gate still executes.

## Harbor task layout

```
instruction.md   task.toml (base_commit, repository, license)   environment/Dockerfile
solution/solve.sh + reference.patch
tests/test.sh  tests/fail_to_pass.json  tests/pass_to_pass.json  tests/feature/  tests/regression/  tests/lib/grade.py
```

Reward: `0.0` if any pass_to_pass test fails, otherwise the share of fail_to_pass tests that pass.

## Limitations

- Python repositories, one target file per task.
- The pipeline's model is Gemini Flash on a free-tier key; outages are retried and reported
  separately from gate rejections.
- Mutants come from the same model as the reference; the fail_before gate and the 80 % threshold
  reduce, but do not remove, shared blind spots.

See [TECHNICAL.md](TECHNICAL.md) for the full list.

## License

VeriLoom: see repository. Generated tasks build on pallets/click (BSD-3-Clause).
