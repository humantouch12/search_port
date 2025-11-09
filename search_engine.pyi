from typing import Any, Tuple, Callable

class FileCache:
    def __init__(self, filename: str) -> None: ...
    
    # Basic search
    def search(self, query: str) -> bool: ...
    
    # Build the finite state transducer (FST)
    def build_fst(self) -> None: ...
    
    # Full-line search methods: always return Tuple[bool, Any]
    grep_searcher_search: Callable[[str], Tuple[bool, Any]]
    regex_automata_search: Callable[[str], Tuple[bool, Any]]
    aho_corasick_search: Callable[[str], Tuple[bool, Any]]
    fst_search: Callable[[str], Tuple[bool, Any]]
    ripgrep_search: Callable[[str], Tuple[bool, Any]]
    ugrep_search: Callable[[str], Tuple[bool, Any]]
    
    # Refresh file cache (for reread mode)
    def refresh(self) -> None: ...

class RereadFileSearch(FileCache):
    """
    Inherits from FileCache. Implements reread logic where
    the file can be reloaded on every query.
    """
    ...
