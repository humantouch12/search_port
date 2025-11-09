import os
import random
from pathlib import Path


# --------------------------------------------------------------------
# Utility module for client operations:
# - Reading configuration files
# - Verifying SSL certificate/key existence
# - Generating random strings or messages
# - Selecting random lines from input files
# --------------------------------------------------------------------


def read_config(config_file: str = "client_config.ini") -> dict:
    """
    Reads configuration parameters from an INI-style configuration file.

    Args:
        config_file (str): Path to the configuration file.

    Returns:
        dict: Dictionary containing key-value pairs from the config file.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the path exists but is not a file.
    """
    if not os.path.exists(config_file):
        raise FileNotFoundError(f"Config file not found: {config_file}")

    config = {}
    if not os.path.isfile(config_file):
        raise ValueError(f"{config_file} is not a file.")

    with open(config_file, "r") as f:
        for line in f:
            # Parse only valid key=value lines
            if "=" in line:
                key, value = line.split("=", 1)
                config[key.strip()] = value.strip()
    return config


def ssl_files_exist(
    cert_file: str = "cert.pem",
    key_file: str = "key.pem"
) -> bool:

    """
    Checks if SSL certificate and private key files exist.

    Args:
        cert_file (str): Path to SSL certificate file.
        key_file (str): Path to SSL key file.

    Returns:
        bool: True if both files exist, otherwise False.
    """
    cert_path = Path(cert_file)
    key_path = Path(key_file)

    # Verify both certificate and key paths exist before returning True
    if cert_path.exists() and key_path.exists():
        return True
    return False


def generate_random_string() -> str:
    """
    Generates a pseudo-random 8-character string composed
    of integers from 0–25.
    Used to create test or fallback messages for client requests.

    Returns:
        str: Semicolon-separated random numeric string.

    Raises:
        TypeError: If the random module is not properly loaded.
    """
    if not isinstance(random, object):
        raise TypeError(
            "'random' module is not properly imported or is corrupted."
        )
    result = ""
    for _ in range(8):
        result += f"{random.randint(0, 25)};"
    return result


def message() -> str:
    """
    Randomly decides whether to return a valid line from the file or
    a generated random string. This simulates dynamic client queries.


    Returns:
        str: Randomly selected query message.

    Notes:
        - If an error occurs, a fallback random string is generated.
        - Used by clients to simulate real-time varied query inputs.
    """
    try:
        random_num = random.randint(0, 9999)

        # Even numbers: pick a random valid line from file.
        # Odd numbers: generate a random fallback string.
        if random_num % 2 == 0:
            result = random_line_from_file()
        else:
            result = generate_random_string()
        return result

    except Exception as e:
        # Log the error without interrupting client operations
        print(
            f"DEBUG: Error in message generation"
            f" — {type(e).__name__}: {e}"
            )
        return generate_random_string()


def random_line_from_file() -> str:
    """
    Reads and returns a random non-empty line from the configured text file.

    Returns:
        str: A randomly selected non-empty line.

    Raises:
        ValueError: If the file is empty.

    Notes:
        - Uses the `linuxpath` parameter defined in `client_config.ini`.
        - Handles all file-related exceptions gracefully.
    """
    try:
        config = read_config()
        file_path = config["linuxpath"]

        # Open the source file and read all lines
        with open(file_path, "r", encoding="utf-8") as file:
            lines = file.readlines()

        if not lines:
            raise ValueError("The file is empty.")
        return random.choice(lines).strip()

    except FileNotFoundError:
        print(f"Error: File not found at {file_path}")

    except Exception as e:
        print(f"Error reading file — {type(e).__name__}: {e}")
    return ""
