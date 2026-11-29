# Evidence: LLM-authored, sandbox-validated tasks

3 of 3 candidates passed all gates (fail-before, pass-after, regression, mutation, clarity). Rejected candidates are listed too: the gates are what make the accepted ones trustworthy.

| # | Status | Family | Target | Title | Attempts | Mutants killed | Oracle / no-op | Novelty | Package |
|---|---|---|---|---|---|---|---|---|---|
| 0 | ✅ validated | data_validation | `src/click/types.py` | Add Regex ParamType for pattern-based validation | 1 | 4/4 valid mutants killed | 1.0 / 0.0 | 1.00 | [pkg_click_00](pkg_click_00/) |
| 6 | ✅ validated | error_handling | `src/click/decorators.py` | Add error_handler decorator for mapping custom exceptions to CLI exit codes | 2 | 5/5 valid mutants killed | 1.0 / 0.0 | 0.81 | [pkg_click_06](pkg_click_06/) |
| 7 | ✅ validated | error_handling | `src/click/testing.py` | Add assert_exit_code and assert_output assertion helpers with rich diagnostics to Result | 2 | 4/4 valid mutants killed | 1.0 / 0.0 | 0.85 | [pkg_click_07](pkg_click_07/) |

**How to read this.** *Attempts* counts validate-and-repair rounds (max 3). *Mutants killed* is the mutation gate on the model's own faulty variants. *Oracle / no-op* is an independent Docker-free replay of the Harbor task: applying the reference must score 1.0, the untouched repository 0.0. Real `harbor run` results are in `harbor_runs/summary.json`.

Model used: gemini-3-flash-preview, gemini-4-hydrogen. Each package's `validation/authoring-log.json` holds every attempt and gate result.

Reproduce without an API key (recorded model output, every gate re-executed): `python scripts/setup_click.py` then `python scripts/replay_evidence.py`.
