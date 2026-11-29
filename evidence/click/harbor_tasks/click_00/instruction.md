# Add Regex ParamType for pattern-based validation

Introduce a new `Regex` parameter type in `src/click/types.py` that allows developers to validate input strings against regular expressions. This fills a gap in the existing validation types (Choice, IntRange, etc.) by providing a flexible way to enforce formats like UUIDs, custom IDs, or specific string patterns directly at the parameter level.

You are working in a checkout of `pallets/click` at `/app` (commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Implement the feature described below. Existing behaviour must not change unless a requirement says so, and the repository's existing test suite must keep passing. Do not modify the existing tests.

## Requirements

### REQ-001 (must)

Implement a `Regex` class inheriting from `ParamType[str, str]` with a constructor that accepts a pattern, optional flags, and an optional custom error message.

Acceptance criteria:
- The class `Regex` exists in `src/click/types.py`.
- The constructor signature is `__init__(self, pattern: str | t.Pattern[str], flags: int = 0, error_message: t.Optional[str] = None)`.
- The class attribute `name` is set to `'regex'`.
- If a string pattern is provided, it is compiled using `re.compile(pattern, flags)` during initialization.

### REQ-002 (must)

Override the `convert` method to validate the input value against the compiled regular expression.

Acceptance criteria:
- If `value` is `None`, `convert` returns `None`.
- Validation is performed using the `match()` method of the compiled pattern (matching from the start of the string).
- If the value matches the pattern, `convert` returns the value as a string.
- If the value does not match, `convert` raises `click.exceptions.BadParameter`.

### REQ-003 (must)

Provide descriptive error messages when validation fails, supporting both default and custom messages.

Acceptance criteria:
- If `error_message` was provided to the constructor, it is used as the exception message.
- If no `error_message` was provided, the default message must follow the format: "Value '{value}' does not match the pattern '{pattern}'."
- The error message must be passed to the `BadParameter` exception.

## Required public interface

The feature is verified through these names and parameters; they must exist exactly as shown (`# new` marks additions, other comments name added parameters):

In `src/click/types.py` (importable as `click.types`):

```python
class Regex(ParamType[str, str]):  # new
    def __init__(self, pattern: str | t.Pattern[str], flags: int=0, error_message: str | None=None) -> None  # new
    def convert(self, value: t.Any, param: Parameter | None, ctx: Context | None) -> str  # new
```

## Behaviour details

- Example 1: `Regex(r'^[a-z]+$').convert('abc', None, None)` returns `'abc'`.
- Example 2: `Regex(r'^[a-z]+$').convert('123', None, None)` raises `BadParameter("Value '123' does not match the pattern '^[a-z]+$'.")`.
- Example 3: `Regex(r'\d+', error_message='Must be digits').convert('abc', None, None)` raises `BadParameter('Must be digits')`.
- Example 4: `Regex(re.compile(r'[A-Z]+', re.IGNORECASE)).convert('abc', None, None)` returns `'abc'` because the pre-compiled pattern is used.
- {'class_name': 'Regex', 'constructor_signature': '__init__(self, pattern: str | t.Pattern[str], flags: int = 0, error_message: t.Optional[str] = None)', 'name_attribute': 'regex', 'default_error_message_format': "Value '{value}' does not match the pattern '{pattern}'.", 'exception_type': 'click.exceptions.BadParameter', 'validation_method': 're.Pattern.match (must match from the start of the string)', 'input_handling': 'Non-string inputs must be converted to string using str() before matching.'}

## Edge cases to handle

- Input value is already a string that matches the pattern: should return the string.
- Input value is a non-string type (e.g., an integer): should be converted to a string before matching.
- Pattern is a pre-compiled `re.Pattern` object: the `flags` argument in `__init__` should be ignored or handled gracefully (standard `re.compile` behavior).
- Empty string input: should be validated against the pattern like any other string.

## Constraints

- Must use the standard library `re` module for regular expression operations.
- Must maintain backward compatibility: existing `ParamType` subclasses and their behavior must remain unchanged.
- The implementation must reside entirely within `src/click/types.py`.

## Assumptions

- The user of the API understands Python's `re` module syntax.
- The `match()` method is preferred over `search()` to ensure validation starts from the beginning of the input, consistent with standard CLI validation patterns.

## Out of scope

- Implementing global regex caching beyond the instance level.
- Adding support for automatic type conversion to non-string types (e.g., automatically converting a regex match to an int).
- Modifying `click.core.Context` or `click.core.Parameter`.
