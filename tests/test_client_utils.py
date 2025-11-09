import sys
import pytest
from pathlib import Path
import client_utils as cu


sys.path.append(str(Path(__file__).resolve().parent.parent))


# ------------------------------
# Test read_config
# ------------------------------
def test_read_config(tmp_path):
    config_file = tmp_path / "test_config.ini"
    config_file.write_text("key1=value1\nkey2=value2\n")

    config = cu.read_config(str(config_file))
    assert config == {"key1": "value1", "key2": "value2"}

    with pytest.raises(FileNotFoundError):
        cu.read_config("non_existent.ini")

    with pytest.raises(ValueError):
        cu.read_config(tmp_path)


def test_read_config_with_invalid_line(tmp_path):
    config_file = tmp_path / "bad_config.ini"
    config_file.write_text("key1=value1\ninvalidline\n")
    config = cu.read_config(str(config_file))
    assert config == {"key1": "value1"}


# ------------------------------
# Test ssl_files_exist
# ------------------------------
def test_ssl_files_exist(tmp_path):
    cert_file = tmp_path / "cert.pem"
    key_file = tmp_path / "key.pem"

    assert cu.ssl_files_exist(str(cert_file), str(key_file)) is False

    cert_file.write_text("cert")
    key_file.write_text("key")
    assert cu.ssl_files_exist(str(cert_file), str(key_file)) is True


# ------------------------------
# Test generate_random_string
# ------------------------------
def test_generate_random_string():
    result = cu.generate_random_string()
    assert isinstance(result, str)
    numbers = result.split(";")
    assert len(numbers) == 9  # 8 numbers + trailing empty
    for num in numbers[:-1]:
        assert num.isdigit()
        assert 0 <= int(num) <= 25


# ------------------------------
# Test random_line_from_file
# ------------------------------
def test_random_line_from_file(tmp_path, monkeypatch):
    temp_file = tmp_path / "lines.txt"
    temp_file.write_text("line1\nline2\nline3\n")

    monkeypatch.setattr(
        cu,
        "read_config",
        lambda: {"linuxpath": str(temp_file)}
    )

    line = cu.random_line_from_file()
    assert line in ["line1", "line2", "line3"]

    # Test that an empty file returns an empty string
    empty_file = tmp_path / "empty.txt"
    empty_file.write_text("")
    monkeypatch.setattr(
        cu,
        "read_config",
        lambda: {"linuxpath": str(empty_file)}
    )
    line = cu.random_line_from_file()
    assert line == ""  # Correct check now


def test_random_line_from_file_missing_file(monkeypatch):
    monkeypatch.setattr(
        cu,
        "read_config",
        lambda: {"linuxpath": "no_such_file.txt"}
    )
    result = cu.random_line_from_file()
    assert result == ""


# Simulate a failure in random_line_from_file to test fallback behavior
def test_random_line_from_file_bad_config(monkeypatch):
    monkeypatch.setattr(cu, "read_config", lambda: {})
    result = cu.random_line_from_file()
    assert result == ""


# ------------------------------
# Test message
# ------------------------------
def test_message(monkeypatch):
    monkeypatch.setattr(cu.random, "randint", lambda a, b: 2)
    monkeypatch.setattr(cu, "random_line_from_file", lambda: "test_line")
    assert cu.message() == "test_line"

    monkeypatch.setattr(cu.random, "randint", lambda a, b: 3)
    monkeypatch.setattr(cu, "generate_random_string", lambda: "random_str")
    assert cu.message() == "random_str"


def test_message_error_path(monkeypatch):
    def bad_random_line():
        raise Exception("Simulated failure")

    monkeypatch.setattr(cu, "random_line_from_file", bad_random_line)
    monkeypatch.setattr(cu, "generate_random_string", lambda: "fallback")
    result = cu.message()
    assert result == "fallback"
