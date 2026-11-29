# Task Package: click_07

**Title**: Add assert_exit_code and assert_output assertion helpers with rich diagnostics to Result
**Repository Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
**Feature Family**: `error_handling`
**Difficulty**: `intermediate`
**Verdict**: `VALIDATED`

## Summary
Extend Result in src/click/testing.py with chainable assertion methods Result.assert_exit_code and Result.assert_output. When an assertion fails, these helpers raise an AssertionError containing structured diagnostic details combining expected vs. actual exit codes, formatted exception tracebacks from exc_info/exception, and captured standard output/error streams.

## Independent Verification
To replay and verify this package:
```bash
python scripts/replay_package.py --package pkg_click_07
```
