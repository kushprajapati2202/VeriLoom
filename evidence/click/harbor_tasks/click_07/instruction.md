# Add assert_exit_code and assert_output assertion helpers with rich diagnostics to Result

Extend Result in src/click/testing.py with chainable assertion methods Result.assert_exit_code and Result.assert_output. When an assertion fails, these helpers raise an AssertionError containing structured diagnostic details combining expected vs. actual exit codes, formatted exception tracebacks from exc_info/exception, and captured standard output/error streams.

You are working in a checkout of `pallets/click` at `/app` (commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Implement the feature described below. Existing behaviour must not change unless a requirement says so, and the repository's existing test suite must keep passing. Do not modify the existing tests.

## Requirements

### REQ-001 (must)

Add Result.assert_exit_code(self, expected_code: int = 0, *, message: str | None = None) -> Result to validate the captured exit code and return self for chaining on success.

Acceptance criteria:
- Calling result.assert_exit_code() defaults expected_code to 0 and returns the Result instance when result.exit_code == 0.
- Calling result.assert_exit_code(2) returns the Result instance when result.exit_code == 2.
- Passing a non-integer or boolean value for expected_code (such as True, False, '0', or None) raises TypeError.
- When result.exit_code != expected_code, assert_exit_code raises AssertionError whose message includes the expected exit code, the actual exit code, any optional custom message prefix, any captured stdout/stderr content, and formatted exception details when result.exception is not None.

### REQ-002 (must)

Add Result.assert_output(self, contains: str | Sequence[str] | None = None, matches: str | re.Pattern[str] | None = None, excludes: str | Sequence[str] | None = None, *, stream: Literal['output', 'stdout', 'stderr'] = 'output', flags: int = 0, message: str | None = None) -> Result to assert substrings and regular expression patterns against a selected captured stream.

Acceptance criteria:
- When stream='output' (the default), checks run against result.output; when stream='stdout', checks run against result.stdout; when stream='stderr', checks run against result.stderr.
- contains accepts either a single str or a sequence/iterable of str values and passes only if every specified substring is present in the selected stream.
- matches accepts either a regex str (compiled with flags via re.compile) or a precompiled re.Pattern[str] and passes only if pattern.search(target_text) returns a match.
- excludes accepts either a single str or a sequence/iterable of str values and passes only if none of the specified substrings appear in the selected stream.
- When all provided checks pass, assert_output returns the Result instance (self), enabling chaining such as result.assert_exit_code(0).assert_output(contains='ok').

### REQ-003 (must)

Validate assert_output arguments eagerly and aggregate all assertion failures into a single rich AssertionError diagnostic message.

Acceptance criteria:
- If all three of contains, matches, and excludes are None, assert_output raises ValueError.
- If stream is not one of 'output', 'stdout', or 'stderr', assert_output raises ValueError.
- If matches is an already compiled re.Pattern and flags != 0, assert_output raises ValueError.
- If contains or excludes is passed a bytes object or a sequence containing a non-str element, or if matches is neither None, str, nor re.Pattern, assert_output raises TypeError.
- All configured checks (contains, matches, excludes) are evaluated even if an earlier check fails, and the resulting AssertionError lists every failed condition along with the inspected stream name, actual exit_code, captured stream contents, and formatted exception/traceback when present.

### REQ-004 (must)

Format exception and traceback diagnostics consistently across both assertion helpers using Result.exception and Result.exc_info.

Acceptance criteria:
- When result.exc_info is a 3-tuple, the AssertionError diagnostic block includes the formatted traceback lines produced by traceback.format_exception(*result.exc_info).
- When result.exception is not None and result.exc_info is None (for example, a manually constructed Result), the AssertionError diagnostic block includes the exception type name and message without raising an error.
- When result.exception is None, no spurious traceback section is included in the AssertionError message.

## Required public interface

The feature is verified through these names and parameters; they must exist exactly as shown (`# new` marks additions, other comments name added parameters):

In `src/click/testing.py` (importable as `click.testing`):

```python
class Result:
    def assert_exit_code(self, expected_code: int=0, *, message: str | None=None) -> Result  # new
    def assert_output(self, contains: str | cabc.Iterable[str] | None=None, matches: str | re.Pattern[str] | None=None, excludes: str | cabc.Iterable[str] | None=None, *, stream: t.Literal['output', 'stdout', 'stderr']='output', flags: int=0, message: str | None=None) -> Result  # new
```

## Behaviour details

- Signature 1: Result.assert_exit_code(self, expected_code: int = 0, *, message: str | None = None) -> Result. Validation checks `if isinstance(expected_code, bool) or not isinstance(expected_code, int): raise TypeError(...)`. If `self.exit_code == expected_code`, returns `self`. Otherwise raises `AssertionError` formatted with `message` (if provided and non-empty), `Expected exit code {expected_code}, got {self.exit_code}.`, formatted exception/traceback from `self.exc_info` / `self.exception`, and non-empty `stdout` and `stderr` sections (or `<empty>` if both are empty).
- Signature 2: Result.assert_output(self, contains: str | cabc.Iterable[str] | None = None, matches: str | re.Pattern[str] | None = None, excludes: str | cabc.Iterable[str] | None = None, *, stream: t.Literal['output', 'stdout', 'stderr'] = 'output', flags: int = 0, message: str | None = None) -> Result. Validation order: (1) check `stream in {'output', 'stdout', 'stderr'}` else `ValueError`; (2) check not all of `contains`, `matches`, `excludes` are `None` else `ValueError`; (3) normalize `contains` and `excludes` (`str` -> `[val]`, `bytes` -> `TypeError`, iterable of `str` -> `list[str]`, any non-`str` item or non-iterable -> `TypeError`); (4) validate `matches` (`None`, `str`, or `re.Pattern`; if `re.Pattern` and `flags != 0`, raise `ValueError`; if other type, raise `TypeError`; if `str`, compile with `re.compile(matches, flags)`).
- Evaluation & partial failure aggregation in assert_output: Check `contains` items in order (`sub not in target` -> failure), then `matches` (`pattern.search(target) is None` -> failure), then `excludes` items in order (`sub in target` -> failure). If any failures are collected, raise `AssertionError` containing `message` (if given), the stream name, all failure lines, `exit_code`, formatted exception/traceback if `self.exception is not None`, and the captured stream text.
- Worked example 1 (chaining & success): Given `result = Result(runner=CliRunner(), stdout_bytes=b'Created item 42\n', stderr_bytes=b'', output_bytes=b'Created item 42\n', return_value=42, exit_code=0, exception=None)`, calling `result.assert_exit_code(0).assert_output(contains='Created item', matches=r'item \d+', excludes=['Error', 'Warning'])` evaluates all checks against `result.output` ('Created item 42\n'), passes every check, and returns `result`.
- Worked example 2 (partial failure & diagnostic context): Given `result` with `exit_code=1`, `stdout_bytes=b'Starting...\n'`, `stderr_bytes=b'FATAL: disk full\n'`, `output_bytes=b'Starting...\nFATAL: disk full\n'`, `exception=RuntimeError('disk full')`, calling `result.assert_output(contains=['Starting...', 'Done'], matches=r'Completed in \d+s', excludes='FATAL')` evaluates all checks and raises `AssertionError` reporting all three failures ('Done' missing, pattern `r'Completed in \d+s'` not matched, 'FATAL' unexpectedly present), along with `stream='output'`, `exit_code=1`, `RuntimeError: disk full`, and the captured stream text.
- Result.assert_exit_code(self, expected_code: int = 0, *, message: str | None = None) -> Result raises TypeError('expected_code must be an integer.') if expected_code is a bool (True or False) or not an int. If self.exit_code == expected_code, returns self. Otherwise raises AssertionError with lines: optional message (if truthy), f'Expected exit code {expected_code}, got {self.exit_code}.', optional f'Exception / Traceback:\n{exc_diag.strip()}' (using traceback.format_exception(*self.exc_info) if exc_info is not None, else f'{type(self.exception).__name__}: {self.exception}' if exception is not None), f'stdout:\n{stdout_str if stdout_str else "<empty>"}', and f'stderr:\n{stderr_str if stderr_str else "<empty>"}'. Result.assert_output(self, contains: str | Iterable[str] | None = None, matches: str | re.Pattern[str] | None = None, excludes: str | Iterable[str] | None = None, *, stream: Literal['output', 'stdout', 'stderr'] = 'output', flags: int = 0, message: str | None = None) -> Result validates in order: (1) stream in {'output', 'stdout', 'stderr'}, else ValueError(f"Invalid stream: {stream!r}. Must be 'output', 'stdout', or 'stderr'."); (2) not all of contains, matches, excludes are None, else ValueError('At least one of contains, matches, or excludes must be specified.'); (3) normalize contains and excludes (bytes/bytearray or non-iterable or iterable containing non-str/bytes raises TypeError, str becomes [val]); (4) if matches is re.Pattern and flags != 0 raise ValueError('Cannot specify flags when matches is an already compiled re.Pattern.'), if str compile with re.compile(matches, flags), if other non-None type raise TypeError. Evaluates all contains items, then matches, then all excludes items without short-circuiting, appending f'Expected substring {sub!r} not found in {stream}.', f'Pattern {compiled_pattern.pattern!r} did not match {stream}.', and f'Excluded substring {sub!r} found in {stream}.' for failures. If failures exist, raises AssertionError containing optional message, f"Output assertion failed for stream {stream!r}:", each failure prefixed by ' - ', f'exit_code: {self.exit_code}', optional 'Exception / Traceback:' block when exception/exc_info is present, and f'captured {stream}:\n{target_text if target_text else "<empty>"}'.

## Edge cases to handle

- expected_code passed as a boolean (True or False) in assert_exit_code: because bool subclasses int in Python, it must be explicitly rejected with TypeError rather than treated as 1 or 0.
- Empty captured streams (stdout_bytes=b'', stderr_bytes=b'', output_bytes=b'') when assert_exit_code or assert_output fails: diagnostic output must handle empty streams cleanly (e.g. indicating empty stream rather than failing to format).
- Passing bytes to contains or excludes (or an iterable containing non-str items like [123]): must raise TypeError instead of iterating integer byte values or failing deep inside string operations.
- Passing a single string vs. a list/tuple of strings to contains or excludes: a single str must be checked as one substring, not iterated character-by-character.
- Invalid regular expression string passed to matches (e.g. '[unclosed'): re.compile raises re.error directly.
- Manually instantiated Result where exception is set but exc_info is None: diagnostic formatting must fall back to formatting exception type and str(exception) without unpacking None.
- Partial failure in assert_output where contains passes, matches fails, and excludes finds a forbidden substring: AssertionError must report both the unmatched regex pattern and the forbidden substring found.

## Constraints

- All changes must reside in src/click/testing.py and use only Python standard library modules (such as re, traceback, collections.abc, and typing).
- Existing Result constructor signature, public attributes, properties (output, stdout, stderr), __repr__, and CliRunner behaviour must remain 100% backward-compatible.
- New methods must not mutate Result state (stdout_bytes, stderr_bytes, output_bytes, exit_code, exception, exc_info, return_value) or global interpreter streams.

## Assumptions

- Result.output, Result.stdout, and Result.stderr decode bytes using Result.runner.charset with 'replace' error handling and normalize '\r\n' to '\n', as already implemented in src/click/testing.py.
- Callers use standard Python/pytest assertion catching (AssertionError) and standard method invocation on Result instances returned by CliRunner.invoke or constructed directly.

## Out of scope

- Modifying CliRunner.invoke or CliRunner.isolation to automatically assert exit codes or outputs.
- Adding pytest plugin hooks, custom diffing libraries, or ANSI-stripping helpers beyond the existing Result.output/stdout/stderr properties.
- Changing Result.__init__ parameters or adding assertion helpers to classes outside src/click/testing.py.
