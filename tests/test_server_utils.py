import pytest
from unittest import mock
from search_engine import FileCache, RereadFileSearch
from server_utils import (
    read_config,
    payload_strip,
    file_search_engine,
    # file_open
)

# --- Tests for read_config() ---


def test_read_config_success(tmp_path):
    cfg_file = tmp_path / "server_config.ini"
    cfg_file.write_text("key1=value1\nkey2=value2")
    result = read_config(str(cfg_file))
    assert result == {"key1": "value1", "key2": "value2"}


def test_read_config_file_not_found():
    with pytest.raises(FileNotFoundError):
        read_config("nonexistent.ini")


def test_read_config_not_a_file(tmp_path):
    dir_path = tmp_path / "my_dir"
    dir_path.mkdir()
    with pytest.raises(ValueError):
        read_config(str(dir_path))


# --- Tests for payload_strip() ---


def test_payload_strip_cleaning():
    payload = b"\r\nhello world\x00\n"
    cleaned = payload_strip(payload)
    assert cleaned == "hello world"


def test_payload_strip_wrong_type():
    with pytest.raises(TypeError):
        payload_strip("not bytes")


def test_payload_strip_empty_after_cleaning():
    with pytest.raises(ValueError):
        payload_strip(b"\r\n\x00  ")


def test_read_config_malformed_line(tmp_path):
    cfg_file = tmp_path / "server_config.ini"
    cfg_file.write_text("key1=value1\ninvalid_line_without_equal\nkey2=value2")
    result = read_config(str(cfg_file))
    assert "key1" in result and "key2" in result


# --- Tests for file_search_engine() ---


class MockSearcher:
    def refresh(self):
        self.refreshed = True

    def grep_searcher_search(self, query):
        return f"found:{query}", None

    def regex_automata_search(self, query):
        return f"found:{query}", None

    def aho_corasick_search(self, query):
        return f"found:{query}", None

    def fst_search(self, query):
        return f"found:{query}", None

    def ripgrep_search(self, query):
        return f"found:{query}", None

    def ugrep_search(self, query):
        return f"found:{query}", None


def test_file_search_engine_reread_mode():
    searcher = MockSearcher()
    result = file_search_engine("hello", "1", True, searcher)
    assert result == "found:hello"
    assert hasattr(searcher, "refreshed")


def test_file_search_engine_cached_mode():
    cache = MockSearcher()
    result = file_search_engine("world", "1", False, cache)
    assert result == "found:world"


def test_file_search_engine_invalid_mode():
    with pytest.raises(ValueError):
        file_search_engine("query", "10", True, MockSearcher())


def test_file_search_engine_missing_method():
    class EmptyLogic:
        pass

    with pytest.raises(RuntimeError):
        file_search_engine("q", "1", True, EmptyLogic())


def test_file_search_engine_non_string_query():
    with pytest.raises(TypeError):
        file_search_engine(123, "1", True, MockSearcher())


def test_file_search_engine_internal_error():
    class BrokenSearcher:
        def grep_searcher_search(self, query):
            raise Exception("Unexpected")

    with pytest.raises(RuntimeError):
        file_search_engine("query", "1", False, BrokenSearcher())


def build_test_instance(file_path, reread_value, mode):
    """Light weight helper function for building test instances."""
    if reread_value:
        logic = RereadFileSearch(file_path)
    else:
        logic = FileCache(file_path)

    # Build FST if mode 4 is used
    if mode == "4":
        logic.build_fst()

    return logic


@pytest.fixture
def sample_file(tmp_path):
    """Creates a temporary sample file with predefined contents."""
    file_path = tmp_path / "sample.txt"
    file_path.write_text("apple\nbanana\norange\n")
    return str(file_path)


@pytest.fixture(params=[True, False])
def logic_instance(sample_file, request):
    """
    Return a FileCache or
    RereadFileSearch instance based on the reread mode.
    """
    reread_value = request.param
    if reread_value:
        return RereadFileSearch(sample_file)
    return FileCache(sample_file)



def test_file_search_engine_empty_file(tmp_path):
    """Ensure search_engine handles empty files gracefully."""
    empty_file = tmp_path / "empty.txt"
    empty_file.write_text("")  # create an empty file
    logic = RereadFileSearch(str(empty_file))

    # Try searching any word in an empty file — should return False or empty result
    result = file_search_engine("anything", "1", True, logic)
    assert result in (False, None, []), "Expected no match result for empty file"


def test_file_search_engine_single_line_file(tmp_path):
    """Ensure search_engine handles single-line files correctly."""
    single_line_file = tmp_path / "single.txt"
    single_line_file.write_text("unique_word")
    logic = RereadFileSearch(str(single_line_file))

    # Should find exact word match
    assert file_search_engine("unique_word", "1", True, logic) is True

    # Should not match partial substring
    assert file_search_engine("unique", "1", True, logic) is False


@pytest.mark.parametrize("mode", ["1", "2", "3", "4", "5", "6"])
@pytest.mark.parametrize("reread_value", [True, False])
def test_whole_line_and_partial_match(mode, reread_value, sample_file):
    """
    Ensure each search method returns True only
    for full-line matches, not partial ones.
    """
    logic = build_test_instance(sample_file, reread_value, mode)

    # ✅ Should match the full line
    assert file_search_engine("apple", mode, reread_value, logic) is True

    # ❌ Should NOT match partial occurrences
    assert file_search_engine("app", mode, reread_value, logic) is False
    assert file_search_engine("ban", mode, reread_value, logic) is False
    assert file_search_engine("apple pie", mode, reread_value, logic) is False
