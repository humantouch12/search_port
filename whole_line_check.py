from pathlib import Path
from server_utils import file_search_engine
from search_engine import FileCache


def create_sample_file() -> str:
    """
    Create a temporary sample file in the current directory.
    The file will be used for testing search modes.

    Returns:
        str: Path to the created temporary file.
    """
    # Sample dataset (the reviewer can modify or expand these lines)
    sample_lines = [
        "apple",
        "banana",
        "grape juice",
        "orange",
        "mango smoothie",
        "cherry pie",
        "strawberry milkshake",
        "pineapple tart",
        "apple crumble pie",
        "banana bread recipe",
    ]

    file_path = "sample_data.txt"
    Path(file_path).write_text("\n".join(sample_lines), encoding="utf-8")
    print(f"[INFO] Temporary sample file created: {file_path}")
    return file_path


def test_mode(file_path: str, mode: str, mode_name: str, query: str) -> str:
    """
    Run the search for a specific mode and query.

    Args:
        file_path (str): Path to the file containing searchable content.
        mode (str): Mode number (1–6).
        mode_name (str): Descriptive name of the search mode.
        query (str): Text to search for.

    Returns:
        str: A formatted string describing whether the query was found or not.
    """
    try:
        # Initialize the search logic for each test
        cache = FileCache(file_path)
        cache.build_fst()

        # Perform the search using the selected mode
        match = file_search_engine(query, mode, False, cache)
        status = "FOUND" if match else "NOT FOUND"

        return f"{mode:<6}{mode_name:<25}{query:<30}{status:<15}"
    except Exception as e:
        return f"{mode:<6}{mode_name:<25}{query:<30}ERROR: {e}"


def run_test() -> None:
    """
    Run tests for all search modes and write results to a file.
    Creates a sample dataset automatically for testing.
    """

    # Step 1: Create a sample file for the test
    file_path = create_sample_file()

    # Step 2: Define search modes and descriptions
    modes = {
        "1": "grep_searcher_search",
        "2": "regex_automata_search",
        "3": "aho_corasick_search",
        "4": "fst_search",
        "5": "ripgrep_search",
        "6": "ugrep_search",
    }

    # Step 3: Define test cases for full-line (exact) matches
    full_match_queries = [
        "apple",
        "banana",
        "grape juice",
        "mango smoothie",
        "banana bread recipe",
    ]

    # Step 4: Define test cases for partial matches
    partial_match_queries = [
        "app",      # in "apple", "apple crumble pie"
        "grape",    # in "grape juice"
        "smooth",   # in "mango smoothie"
        "bread",    # in "banana bread recipe"
        "milk",     # in "strawberry milkshake"
        "pie",      # in "cherry pie", "apple crumble pie"
    ]

    # Step 5: Prepare the output results file
    result_file = Path("match_results.txt")

    with result_file.open("w", encoding="utf-8") as f:
        # --- FULL MATCH TESTS ---
        f.write("FULL MATCH TEST RESULTS\n")
        f.write("=" * 90 + "\n")
        f.write(f"{'MODE':<6}{'MODE NAME':<25}{'QUERY':<30}{'RESULT':<15}\n")
        f.write("-" * 90 + "\n")

        for mode, mode_name in modes.items():
            for query in full_match_queries:
                result = test_mode(file_path, mode, mode_name, query)
                f.write(result + "\n")

        f.write("\nPARTIAL MATCH TEST RESULTS\n")
        f.write("=" * 90 + "\n")
        f.write(f"{'MODE':<6}{'MODE NAME':<25}{'QUERY':<30}{'RESULT':<15}\n")
        f.write("-" * 90 + "\n")

        for mode, mode_name in modes.items():
            for query in partial_match_queries:
                result = test_mode(file_path, mode, mode_name, query)
                f.write(result + "\n")

    print(f"[INFO] Match results saved to {result_file.resolve()}")


if __name__ == "__main__":
    run_test()
