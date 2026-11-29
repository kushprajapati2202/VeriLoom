# Task Package: click_00

**Title**: Add Regex ParamType for pattern-based validation
**Repository Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
**Feature Family**: `data_validation`
**Difficulty**: `intermediate`
**Verdict**: `VALIDATED`

## Summary
Introduce a new `Regex` parameter type in `src/click/types.py` that allows developers to validate input strings against regular expressions. This fills a gap in the existing validation types (Choice, IntRange, etc.) by providing a flexible way to enforce formats like UUIDs, custom IDs, or specific string patterns directly at the parameter level.

## Independent Verification
To replay and verify this package:
```bash
python scripts/replay_package.py --package pkg_click_00
```
