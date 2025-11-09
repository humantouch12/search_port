import os
from typing import Union, Callable, Any
from search_engine import FileCache, RereadFileSearch

# ---------------------------------------------------------
# Utility functions that support the TCP server.
# Handle configuration parsing, payload sanitization,
# and dispatch search logic based on mode and caching strategy.
# ---------------------------------------------------------


def read_config(config_file: str = "server_config.ini") -> dict:
    """
    Read and parse the server’s configuration file.

    Args:
        config_file (str): Path to the configuration file.

    Returns:
        dict: Configuration key-value pairs.

    Raises:
        FileNotFoundError: If the configuration file does not exist.
        ValueError: If the path exists but is not a valid file.
    """
    if not os.path.exists(config_file):
        raise FileNotFoundError(f"Config file not found: {config_file}")

    if not os.path.isfile(config_file):
        raise ValueError(f"{config_file} is not a file.")

    config = {}

    # Parse each key=value line
    with open(config_file, "r") as f:
        for line in f:
            if "=" in line:
                key, value = line.split("=", 1)
                config[key.strip()] = value.strip()

    return config


def payload_strip(payload: bytes) -> str:
    """
    Decode and clean the incoming payload data received from a client.

    Args:
        payload (bytes): Raw incoming data.

    Returns:
        str: Cleaned and validated string payload.

    Raises:
        TypeError: If input is not bytes.
        ValueError: If the payload becomes empty after cleaning.
    """
    if not isinstance(payload, bytes):
        raise TypeError(f"Input must be bytes, got {type(payload).__name__}")

    # Decode and remove unwanted control characters
    payload_str = payload.decode("utf-8")
    cleaned = (
        payload_str.replace("\r", "")
        .replace("\n", "")
        .replace("\x00", "")
        .strip()
    )

    if not cleaned:
        raise ValueError("Payload is empty after cleaning.")

    return cleaned


def file_search_engine(query: str,
                       mode: str,
                       reread_value: bool,
                       logic: Union[FileCache, RereadFileSearch]
                       ) -> bool:
    """
    Execute the appropriate search operation based on
    the selected mode and configuration.

    Args:
        query (str): Search term provided by the client.
        mode (str): Selected search method (1–6).
        reread_value (bool): Whether to reload the file before each search.
        logic (Any): Search logic instance (FileCache or RereadFileSearch).

    Returns:
        bool: True if the query was found as a full-line match, else False.

    Raises:
        RuntimeError: If a selected search method fails or is invalid.
        TypeError: If the query is not a string.
        ValueError: If mode is not between 1 and 6.

    Notes:
        - Each search method supports full-line matching only
          (partial matches are ignored).
    """
    if not isinstance(query, str):
        raise TypeError("Query must be a string")

    mode = mode.strip()
    if not mode.isdigit() or not (1 <= int(mode) <= 6):
        raise ValueError("Mode must be a number between 1 and 6")

    try:
        # ---------------------
        # Reread Mode
        # ---------------------
        if reread_value:
            searcher = logic
            searcher.refresh()  # Ensure fresh data read before searching

            methods_reread: dict[str, str] = {
                "1": "grep_searcher_search",
                "2": "regex_automata_search",
                "3": "aho_corasick_search",
                "4": "fst_search",
                "5": "ripgrep_search",
                "6": "ugrep_search",
            }

            func_name = methods_reread[mode]
            func: Callable[[str], tuple[bool, Any]] = getattr(
                searcher, func_name
            )
            found, _ = func(query)
            return found

        # ---------------------
        # Cached Mode
        # ---------------------
        cache = logic
        methods_cache: dict[str, Callable[[str], tuple[bool, Any]]] = {
            "1": cache.grep_searcher_search,
            "2": cache.regex_automata_search,
            "3": cache.aho_corasick_search,
            "4": cache.fst_search,
            "5": cache.ripgrep_search,
            "6": cache.ugrep_search,
        }

        func = methods_cache[mode]
        found, _ = func(query)
        return found

    except AttributeError as e:
        raise RuntimeError(f"Selected search method not available: {e}")

    except Exception as e:
        raise RuntimeError(f"Error while performing search: {e}")
