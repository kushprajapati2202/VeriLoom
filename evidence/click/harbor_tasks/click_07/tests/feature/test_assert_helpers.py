from __future__ import annotations

import re
import sys
import pytest


def make_result(
    stdout_bytes: bytes = b"",
    stderr_bytes: bytes = b"",
    output_bytes: bytes = b"",
    return_value: object = None,
    exit_code: int = 0,
    exception: BaseException | None = None,
    exc_info: tuple[type[BaseException], BaseException, object] | None = None,
):
    from click.testing import CliRunner, Result

    runner = CliRunner()
    return Result(
        runner=runner,
        stdout_bytes=stdout_bytes,
        stderr_bytes=stderr_bytes,
        output_bytes=output_bytes,
        return_value=return_value,
        exit_code=exit_code,
        exception=exception,
        exc_info=exc_info,
    )


# --- REQ-001: assert_exit_code ---


def test_assert_exit_code_success_default():
    result = make_result(exit_code=0)
    ret = result.assert_exit_code()
    assert ret is result


def test_assert_exit_code_success_custom_code():
    result = make_result(exit_code=2)
    ret = result.assert_exit_code(2)
    assert ret is result


@pytest.mark.parametrize("bad_val", [True, False])
def test_assert_exit_code_invalid_type_bool(bad_val):
    result = make_result(exit_code=0)
    with pytest.raises(TypeError):
        result.assert_exit_code(bad_val)


@pytest.mark.parametrize("bad_val", ["0", None, 0.0, [0]])
def test_assert_exit_code_invalid_type_non_int(bad_val):
    result = make_result(exit_code=0)
    with pytest.raises(TypeError):
        result.assert_exit_code(bad_val)


def test_assert_exit_code_failure_diagnostics():
    try:
        raise ValueError("something went wrong")
    except ValueError as e:
        exc_info = sys.exc_info()
        exception = e

    result = make_result(
        stdout_bytes=b"stdout message\n",
        stderr_bytes=b"stderr message\n",
        exit_code=1,
        exception=exception,
        exc_info=exc_info,
    )

    with pytest.raises(AssertionError) as exc_info_err:
        result.assert_exit_code(0, message="Command failed unexpectedly")

    msg = str(exc_info_err.value)
    assert "Command failed unexpectedly" in msg
    assert "Expected exit code 0, got 1." in msg
    assert "ValueError: something went wrong" in msg
    assert "stdout message" in msg
    assert "stderr message" in msg


# --- REQ-002: assert_output substring & regex checks ---


def test_assert_output_contains_string_and_sequence():
    result = make_result(output_bytes=b"hello world\nline 2\n")

    # Single string
    ret1 = result.assert_output(contains="hello")
    assert ret1 is result

    # Sequence of strings
    ret2 = result.assert_output(contains=["hello", "line 2"])
    assert ret2 is result


def test_assert_output_matches_str_and_pattern():
    result = make_result(output_bytes=b"User ID: 12345\n")

    # String regex with flags
    ret1 = result.assert_output(matches=r"user id: \d+", flags=re.IGNORECASE)
    assert ret1 is result

    # Precompiled Pattern
    pattern = re.compile(r"User ID: \d+")
    ret2 = result.assert_output(matches=pattern)
    assert ret2 is result


def test_assert_output_excludes_string_and_sequence():
    result = make_result(output_bytes=b"success\n")

    ret1 = result.assert_output(excludes="error")
    assert ret1 is result

    ret2 = result.assert_output(excludes=["error", "warning", "fatal"])
    assert ret2 is result


def test_assert_output_stream_selection():
    result = make_result(
        stdout_bytes=b"stdout content\n",
        stderr_bytes=b"stderr content\n",
        output_bytes=b"stdout content\nstderr content\n",
    )

    assert result.assert_output(contains="stdout content", stream="stdout") is result
    assert result.assert_output(contains="stderr content", stream="stderr") is result
    assert result.assert_output(excludes="stdout content", stream="stderr") is result


def test_assert_output_chaining_success():
    import click
    from click.testing import CliRunner

    @click.command()
    def cli():
        click.echo("Created item 42")

    runner = CliRunner()
    res = runner.invoke(cli)
    ret = res.assert_exit_code(0).assert_output(
        contains="Created item",
        matches=r"item \d+",
        excludes=["Error", "Warning"],
    )
    assert ret is res


# --- REQ-003: Validation and partial failure aggregation ---


def test_assert_output_eager_validation_all_none():
    result = make_result(output_bytes=b"hello\n")
    with pytest.raises(ValueError, match="contains, matches, or excludes"):
        result.assert_output()


def test_assert_output_eager_validation_invalid_stream():
    result = make_result(output_bytes=b"hello\n")
    with pytest.raises(ValueError, match="Invalid stream"):
        result.assert_output(contains="hello", stream="invalid_stream")


def test_assert_output_eager_validation_pattern_with_flags():
    result = make_result(output_bytes=b"hello\n")
    pattern = re.compile("hello")
    with pytest.raises(ValueError, match="Cannot specify flags"):
        result.assert_output(matches=pattern, flags=re.IGNORECASE)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"contains": b"bytes_value"},
        {"contains": ["valid", 123]},
        {"excludes": b"bytes_value"},
        {"excludes": ["valid", None]},
        {"matches": 12345},
    ],
)
def test_assert_output_eager_validation_invalid_types(kwargs):
    result = make_result(output_bytes=b"hello\n")
    with pytest.raises(TypeError):
        result.assert_output(**kwargs)


def test_assert_output_aggregates_all_failures():
    result = make_result(
        output_bytes=b"Starting...\nFATAL: disk full\n",
        exit_code=1,
        exception=RuntimeError("disk full"),
    )

    with pytest.raises(AssertionError) as exc_info:
        result.assert_output(
            contains=["Starting...", "Done", "Verified"],
            matches=r"Completed in \d+s",
            excludes="FATAL",
            message="Overall status check failed",
        )

    msg = str(exc_info.value)
    assert "Overall status check failed" in msg
    assert "Output assertion failed for stream 'output':" in msg
    assert "Expected substring 'Done' not found in output." in msg
    assert "Expected substring 'Verified' not found in output." in msg
    assert "Pattern 'Completed in \\\\d+s' did not match output." in msg
    assert "Excluded substring 'FATAL' found in output." in msg
    assert "exit_code: 1" in msg
    assert "RuntimeError: disk full" in msg


def test_assert_output_validation_order():
    result = make_result(output_bytes=b"hello\n")

    # Invalid stream checked before all-None check
    with pytest.raises(ValueError, match="Invalid stream"):
        result.assert_output(stream="bad_stream")

    # Invalid stream checked before bad types
    with pytest.raises(ValueError, match="Invalid stream"):
        result.assert_output(contains=b"bad_bytes", stream="bad_stream")

    # All-None check before type validation
    with pytest.raises(ValueError, match="contains, matches, or excludes"):
        result.assert_output()


# --- REQ-004: Traceback & exception formatting ---


def test_exception_diagnostics_with_exc_info_tuple():
    try:
        raise KeyError("missing key")
    except KeyError as e:
        exc_info = sys.exc_info()
        exception = e

    result = make_result(
        exit_code=1,
        exception=exception,
        exc_info=exc_info,
    )

    with pytest.raises(AssertionError) as exc_info_err:
        result.assert_exit_code(0)

    msg = str(exc_info_err.value)
    assert "KeyError: 'missing key'" in msg
    assert "Traceback (most recent call last):" in msg


def test_exception_diagnostics_exception_only():
    result = make_result(
        exit_code=1,
        exception=RuntimeError("manual exception without exc_info"),
        exc_info=None,
    )

    with pytest.raises(AssertionError) as exc_info_err:
        result.assert_exit_code(0)

    msg = str(exc_info_err.value)
    assert "RuntimeError: manual exception without exc_info" in msg


def test_exception_diagnostics_no_exception():
    result = make_result(exit_code=1, exception=None, exc_info=None)

    with pytest.raises(AssertionError) as exc_info_err:
        result.assert_exit_code(0)

    msg = str(exc_info_err.value)
    assert "Expected exit code 0, got 1." in msg
    assert "Exception" not in msg
    assert "Traceback" not in msg


# --- Edge cases ---


def test_empty_streams_formatting():
    result = make_result(stdout_bytes=b"", stderr_bytes=b"", exit_code=1)

    with pytest.raises(AssertionError) as exc_info:
        result.assert_exit_code(0)

    msg = str(exc_info.value)
    assert "stdout:\n<empty>" in msg
    assert "stderr:\n<empty>" in msg


def test_invalid_regex_str_raises_re_error():
    result = make_result(output_bytes=b"hello\n")
    with pytest.raises(re.error):
        result.assert_output(matches="[unclosed")


def test_partial_failure_reports_all_failures():
    result = make_result(output_bytes=b"foo bar baz\n")

    with pytest.raises(AssertionError) as exc_info:
        result.assert_output(
            contains="foo",
            matches=r"missing_\d+",
            excludes="bar",
        )

    msg = str(exc_info.value)
    assert "Pattern 'missing_\\\\d+' did not match output." in msg
    assert "Excluded substring 'bar' found output." not in msg  # exact wording check
    assert "Excluded substring 'bar' found in output." in msg
    assert "Expected substring 'foo' not found" not in msg
