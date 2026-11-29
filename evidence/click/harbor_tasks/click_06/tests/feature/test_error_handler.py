import pytest
import click
from click.testing import CliRunner


def test_error_handler_type_error_on_invalid_type():
    from click.decorators import error_handler

    invalid_types = [
        123,
        "ValueError",
        [ValueError],
        (ValueError, 123),
        None,
        ValueError(),
    ]
    expected_msg = (
        "exception_type must be a subclass of BaseException or a tuple of such classes"
    )

    for invalid in invalid_types:
        with pytest.raises(TypeError) as exc_info:
            error_handler(invalid)
        assert str(exc_info.value) == expected_msg


def test_error_handler_intercepts_matching_exception():
    from click.decorators import error_handler

    @click.command()
    @error_handler(ValueError, exit_code=1)
    def cli():
        raise ValueError("something invalid")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 1
    assert "Error: something invalid" in result.stderr


def test_error_handler_uncaught_exception_bubbles():
    from click.decorators import error_handler

    @click.command()
    @error_handler(ValueError)
    def cli():
        raise KeyError("missing key")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert isinstance(result.exception, KeyError)


def test_error_handler_empty_tuple():
    from click.decorators import error_handler

    @click.command()
    @error_handler(())
    def cli_success():
        click.echo("ok")

    @click.command()
    @error_handler(())
    def cli_error():
        raise ValueError("uncaught")

    runner = CliRunner()
    res1 = runner.invoke(cli_success)
    assert res1.exit_code == 0
    assert res1.output == "ok\n"

    res2 = runner.invoke(cli_error)
    assert isinstance(res2.exception, ValueError)


def test_error_handler_tuple_of_exceptions():
    from click.decorators import error_handler

    @click.command()
    @error_handler((ValueError, KeyError), exit_code=2)
    @click.option("--mode", type=click.Choice(["val", "key", "runtime"]))
    def cli(mode):
        if mode == "val":
            raise ValueError("val err")
        elif mode == "key":
            raise KeyError("key err")
        else:
            raise RuntimeError("runtime err")

    runner = CliRunner()
    r1 = runner.invoke(cli, ["--mode", "val"])
    assert r1.exit_code == 2
    assert r1.stderr == "Error: val err\n"

    r2 = runner.invoke(cli, ["--mode", "key"])
    assert r2.exit_code == 2
    assert r2.stderr == "Error: 'key err'\n"

    r3 = runner.invoke(cli, ["--mode", "runtime"])
    assert isinstance(r3.exception, RuntimeError)


def test_error_handler_default_message_nonempty_str():
    from click.decorators import error_handler

    @click.command()
    @error_handler(ValueError)
    def cli():
        raise ValueError("non-empty description")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.stderr == "Error: non-empty description\n"


def test_error_handler_default_message_empty_str():
    from click.decorators import error_handler

    @click.command()
    @error_handler(KeyError)
    def cli():
        raise KeyError()

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.stderr == "Error: KeyError\n"


def test_error_handler_custom_message_placeholders():
    from click.decorators import error_handler

    @click.command()
    @error_handler(
        ValueError,
        message="Failed: {e} / {err} / {exception}",
    )
    def cli():
        raise ValueError("invalid input")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.stderr == "Failed: invalid input / invalid input / invalid input\n"


def test_error_handler_echo_error_false():
    from click.decorators import error_handler

    @click.command()
    @error_handler(RuntimeError, exit_code=1, echo_error=False)
    def cli():
        raise RuntimeError("db down")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 1
    assert result.stderr == ""
    assert result.stdout == ""


def test_error_handler_exit_code_default_and_custom():
    from click.decorators import error_handler

    @click.command()
    @error_handler(ValueError)
    def cli_default():
        raise ValueError("default code")

    @click.command()
    @error_handler(ValueError, exit_code=2)
    def cli_custom():
        raise ValueError("custom code")

    runner = CliRunner()
    res_def = runner.invoke(cli_default)
    assert res_def.exit_code == 1

    res_cust = runner.invoke(cli_custom)
    assert res_cust.exit_code == 2


def test_error_handler_exit_code_zero():
    from click.decorators import error_handler

    @click.command()
    @error_handler(ValueError, exit_code=0, message="Clean exit: {e}")
    def cli():
        raise ValueError("done early")

    runner = CliRunner()
    result = runner.invoke(cli)
    assert result.exit_code == 0
    assert result.stderr == "Clean exit: done early\n"


def test_error_handler_system_exit_without_context(capsys):
    from click.decorators import error_handler

    @error_handler(ValueError, exit_code=42, message="No context: {e}")
    def standalone():
        raise ValueError("standalone error")

    with pytest.raises(SystemExit) as exc_info:
        standalone()

    assert exc_info.value.code == 42
    captured = capsys.readouterr()
    assert "No context: standalone error" in captured.err


def test_error_handler_decorates_function_preserves_metadata():
    from click.decorators import error_handler

    @error_handler(ValueError)
    @click.option("--count", default=1)
    def my_func(count):
        """My docstring."""
        pass

    assert my_func.__name__ == "my_func"
    assert my_func.__doc__ == "My docstring."
    assert hasattr(my_func, "__click_params__")
    assert len(my_func.__click_params__) == 1

    cmd = click.command()(my_func)
    runner = CliRunner()
    result = runner.invoke(cmd, ["--help"])
    assert "--count" in result.output
    assert "My docstring." in result.output


def test_error_handler_decorates_command_instance():
    from click.decorators import error_handler

    cmd = click.Command(
        "test_cmd", callback=lambda: (_ for _ in ()).throw(ValueError("cmd err"))
    )
    decorated_cmd = error_handler(ValueError, exit_code=3)(cmd)

    assert decorated_cmd is cmd

    runner = CliRunner()
    result = runner.invoke(decorated_cmd)
    assert result.exit_code == 3
    assert result.stderr == "Error: cmd err\n"


def test_error_handler_stacked_decorators():
    from click.decorators import error_handler

    @error_handler(ValueError, exit_code=2, message="Outer: {e}")
    @error_handler(KeyError, exit_code=3, message="Inner: {e}")
    def my_func(exc_type):
        if exc_type == "val":
            raise ValueError("bad val")
        elif exc_type == "key":
            raise KeyError("bad key")

    @click.command()
    @click.argument("exc_type")
    def cli(exc_type):
        my_func(exc_type)

    runner = CliRunner()

    res_key = runner.invoke(cli, ["key"])
    assert res_key.exit_code == 3
    assert res_key.stderr == "Inner: 'bad key'\n"

    res_val = runner.invoke(cli, ["val"])
    assert res_val.exit_code == 2
    assert res_val.stderr == "Outer: bad val\n"
