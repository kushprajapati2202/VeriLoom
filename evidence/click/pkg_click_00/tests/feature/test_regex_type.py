import re
import pytest
import click
from click.types import Regex
from click.exceptions import BadParameter

def test_regex_initialization():
    # Test string pattern compilation
    r = Regex(r'^[a-z]+$', flags=re.IGNORECASE)
    assert r.pattern.pattern == r'^[a-z]+$'
    assert r.pattern.flags & re.IGNORECASE
    
    # Test pre-compiled pattern
    pattern = re.compile(r'\d+')
    r2 = Regex(pattern)
    assert r2.pattern is pattern

def test_regex_name_attribute():
    assert Regex.name == "regex"
    assert Regex(r'.*').name == "regex"

def test_regex_convert_success():
    r = Regex(r'^[a-z]+$')
    assert r.convert("abc", None, None) == "abc"
    
    # Case insensitive
    r_ci = Regex(r'^[a-z]+$', flags=re.IGNORECASE)
    assert r_ci.convert("ABC", None, None) == "ABC"

def test_regex_convert_failure():
    r = Regex(r'^[a-z]+$')
    with pytest.raises(BadParameter):
        r.convert("123", None, None)

def test_regex_convert_none():
    r = Regex(r'^[a-z]+$')
    assert r.convert(None, None, None) is None

def test_regex_convert_match_start():
    # match() matches from the start, so 'xabc' should fail for 'abc'
    r = Regex(r'abc')
    with pytest.raises(BadParameter):
        r.convert("xabc", None, None)
    assert r.convert("abcde", None, None) == "abcde"

def test_regex_default_error_message():
    pattern_str = r'^[a-z]+$'
    r = Regex(pattern_str)
    value = "123"
    with pytest.raises(BadParameter) as excinfo:
        r.convert(value, None, None)
    expected = f"Value '{value}' does not match the pattern '{pattern_str}'."
    assert str(excinfo.value) == expected

def test_regex_custom_error_message():
    custom_msg = "Only lowercase letters allowed"
    r = Regex(r'^[a-z]+$', error_message=custom_msg)
    with pytest.raises(BadParameter) as excinfo:
        r.convert("123", None, None)
    assert str(excinfo.value) == custom_msg

def test_regex_non_string_input():
    # Requirement: non-string types should be converted to string before matching
    r = Regex(r'^\d+$')
    assert r.convert(123, None, None) == "123"
    
    r_fail = Regex(r'^[a-z]+$')
    with pytest.raises(BadParameter):
        r_fail.convert(123, None, None)

def test_regex_empty_string():
    r = Regex(r'^$')
    assert r.convert("", None, None) == ""
    
    r_fail = Regex(r'.+')
    with pytest.raises(BadParameter):
        r_fail.convert("", None, None)

def test_regex_repr():
    r = Regex(r'^[a-z]+$')
    assert repr(r) == "Regex('^[a-z]+$')"

def test_regex_precompiled_with_flags():
    # Pre-compiled pattern should ignore flags passed to Regex constructor
    pattern = re.compile(r'[A-Z]+') # Case sensitive
    r = Regex(pattern, flags=re.IGNORECASE)
    with pytest.raises(BadParameter):
        r.convert("abc", None, None)
    assert r.convert("ABC", None, None) == "ABC"

    # Pre-compiled with its own flags
    pattern_ci = re.compile(r'[A-Z]+', re.IGNORECASE)
    r2 = Regex(pattern_ci)
    assert r2.convert("abc", None, None) == "abc"
