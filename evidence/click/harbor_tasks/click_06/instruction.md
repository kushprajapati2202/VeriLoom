# Add error_handler decorator for mapping custom exceptions to CLI exit codes

Add an error_handler decorator function in src/click/decorators.py that allows command callbacks and Command instances to declaratively catch specified exception types, format error messages, and terminate with configurable CLI exit codes.

You are working in a checkout of `pallets/click` at `/app` (commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`). Implement the feature described below. Existing behaviour must not change unless a requirement says so, and the repository's existing test suite must keep passing. Do not modify the existing tests.

## Requirements

### REQ-001 (must)

Implement the `error_handler` decorator function in `src/click/decorators.py` to intercept targeted exception types raised by callbacks.

Acceptance criteria:
- Calling `error_handler(exception_type, exit_code=1, message=None, echo_error=True)` returns a decorator function that wraps a callable or `Command` instance.
- If `exception_type` is not a `BaseException` subclass or a tuple of `BaseException` subclasses, `error_handler` raises a `TypeError` with message `'exception_type must be a subclass of BaseException or a tuple of such classes'` upon decorator creation.
- When a decorated function or command callback raises an exception `exc` matching `isinstance(exc, exception_type)`, the wrapper catches `exc` and prevents an unhandled traceback from bubbling up.
- Uncaught exceptions (exceptions not matching `exception_type`) are not intercepted and bubble up normally.

### REQ-002 (must)

Format and output error messages to stderr when an intercepted exception is caught.

Acceptance criteria:
- When `echo_error=True` (default) and an exception `exc` is caught, an error message is printed to stderr via `echo(..., err=True)`.
- If `message` is `None`, the default output message printed is `f"Error: {exc}"` when `str(exc)` is non-empty, or `f"Error: {exc.__class__.__name__}"` when `str(exc)` is empty.
- If `message` is a `str`, formatting placeholders `{e}`, `{err}`, and `{exception}` in `message` are evaluated against `exc` (e.g. `message.format(e=exc, err=exc, exception=exc)`).
- When `echo_error=False`, no output is printed to stdout or stderr when an exception is caught.

### REQ-003 (must)

Exit execution with specified exit code upon catching an exception.

Acceptance criteria:
- When an active Click context exists (`get_current_context(silent=True)` is not `None`), catching an exception calls `ctx.exit(exit_code)`.
- When no active Click context exists, catching an exception raises `SystemExit(exit_code)`.
- The exit code defaults to `1` when `exit_code` is not explicitly provided.

### REQ-004 (must)

Support decorating both standalone functions and existing `Command` instances while preserving function metadata and parameters.

Acceptance criteria:
- When applied to a function `f`, `error_handler` returns a wrapped function created with `update_wrapper`, preserving `__name__`, `__doc__`, and `__click_params__`.
- When applied to a `Command` instance `cmd`, `error_handler` wraps `cmd.callback` in-place and returns `cmd`.

## Required public interface

The feature is verified through these names and parameters; they must exist exactly as shown (`# new` marks additions, other comments name added parameters):

In `src/click/decorators.py` (importable as `click.decorators`):

```python
def error_handler(exception_type: type[BaseException] | tuple[type[BaseException], ...], exit_code: int=1, message: str | None=None, echo_error: bool=True) -> t.Callable[[FC], FC]  # new
```

## Behaviour details

- Decorating a function raising `ValueError('invalid state')` with `@error_handler(ValueError, exit_code=2, message='Failed: {e}')` catches `ValueError`, prints `'Failed: invalid state'` to stderr, and invokes `ctx.exit(2)`.
- Decorating a command with `@error_handler(KeyError, exit_code=1)` when `KeyError()` (empty message) is raised prints `'Error: KeyError'` to stderr and exits with code 1.
- When `@error_handler(RuntimeError, echo_error=False)` intercepts `RuntimeError('db down')`, it suppresses stderr printing and exits with code 1.
- The `error_handler` decorator function is defined in `src/click/decorators.py` with signature `error_handler(exception_type, exit_code=1, message=None, echo_error=True)`. Parameter `exception_type` can be a `BaseException` subclass or a tuple of `BaseException` subclasses (including the empty tuple `()`). Passing invalid values (such as `123`, `'ValueError'`, `[ValueError]`, `(ValueError, 123)`, `None`, or an exception instance `ValueError()`) raises `TypeError` with message `'exception_type must be a subclass of BaseException or a tuple of such classes'`. When `echo_error=True` and `message=None`, stderr output is `f"Error: {exc}"` when `str(exc)` is non-empty (for example, `ValueError('non-empty description')` outputs `'Error: non-empty description\n'`, and `KeyError('key err')` outputs `"Error: 'key err'\n"`), or `f"Error: {exc.__class__.__name__}"` when `str(exc)` is empty (for example, `KeyError()` outputs `'Error: KeyError\n'`). When `message` is a `str`, placeholders `{e}`, `{err}`, and `{exception}` are formatted with `exc` (for example, `'Failed: {e} / {err} / {exception}'` with `ValueError('invalid input')` outputs `'Failed: invalid input / invalid input / invalid input\n'`). When `echo_error=False`, nothing is printed to stdout or stderr. When an active Click context exists, `ctx.exit(exit_code)` is called (supporting `exit_code=0`, `1`, `2`, `3`, etc.); when no active Click context exists, `SystemExit(exit_code)` is raised (for example `SystemExit(42)`). When applied to a function, `update_wrapper` preserves `__name__`, `__doc__`, and `__click_params__`. When applied to a `Command` instance, `cmd.callback` is wrapped in-place and `cmd` is returned.

## Edge cases to handle

- Passing an empty tuple `()` as `exception_type`: no exceptions are caught and the callback executes normally.
- Intercepting exceptions whose `str(e)` representation is an empty string `""`: falls back to `Error: ExceptionClassName`.
- Specifying `exit_code=0`: process exits cleanly with code 0 after printing the formatted error message.
- Multiple stacked `@error_handler` decorators: evaluated top-to-bottom; the outer decorator catches matching exceptions first before passing uncaught exceptions to inner handlers.

## Constraints

- Must use standard library components and existing internal utilities in `src/click/decorators.py` (`get_current_context`, `echo`, `update_wrapper`, `Command`).
- Must preserve backward compatibility for existing command decorators (`@command`, `@group`, `@option`, `@argument`).

## Assumptions

- `get_current_context(silent=True)` returns the active `Context` object if invoked within a Click command execution, or `None` if called outside Click context boundaries.

## Out of scope

- Global exception handling across multi-command groups or context hierarchies.
- Asynchronous exception handling or async callback decorators.
