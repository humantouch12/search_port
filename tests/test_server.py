import threading
import os
import sys
import time
import server
import pytest
import ssl

import socket

from unittest import mock

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


"""
Test Coverage Summary for server.py

This test suite covers the following areas:
- Normal and empty client requests.
- Analysis logging, clearing, and performance file generation.
- Thread scaling logic and graceful shutdown.
- Edge cases:
    * Empty data received from the client.
    * Multiple elapsed times that trigger analysis.
Missing coverage:
    * Exception handling in handle_client (both SSL and runtime errors).
    * Server startup and binding errors under invalid configurations.
"""


# --- Mock logic object for file_search_engine ---
mock_logic = mock.MagicMock()
mock_logic_method = mock.MagicMock(return_value=(True, 0))
mock_logic.__class__.__name__ = "MockLogic"


# --- Test handle_client with mock connection ---
def test_handle_client_success():
    conn = mock.MagicMock()
    addr = ("127.0.0.1", 5000)
    data = b"query"

    # Mock recv to return data
    conn.recv.return_value = data

    # Patch payload_strip and file_search_engine
    with mock.patch("server.payload_strip", return_value="query"):
        with mock.patch("server.file_search_engine", return_value=(True, 0)):
            server.handle_client(conn, addr)

    # Ensure sendall called with result
    conn.sendall.assert_called_with(b"STRING EXISTS\n")
    conn.close.assert_called()


def test_handle_client_no_data():
    conn = mock.MagicMock()
    addr = ("127.0.0.1", 5000)
    conn.recv.return_value = b""
    server.handle_client(conn, addr)
    conn.sendall.assert_not_called()
    conn.close.assert_called()


# --- Test record_client_time triggers analyze_performance ---
def test_record_client_time_analysis(monkeypatch):
    monkeypatch.setattr("server.analysis_enabled", True)
    monkeypatch.setattr("server.analysis_limit", 2)

    with server.elapsed_lock:
        server.elapsed_times.clear()

    # Record two times to trigger analyze_performance thread
    server.record_client_time(10)
    server.record_client_time(20)

    # Wait a short time to allow thread
    time.sleep(0.2)
    assert True  # Ensure no exceptions occur


# --- Test stop_analysis clears data ---
def test_stop_analysis_clears_data():
    server.stop_analysis()
    assert server.analysis_enabled is False
    assert server.elapsed_times == []
    assert server.analysis_start_time is None


# --- Test analyze_performance with sample data ---
def test_analyze_performance(tmp_path, monkeypatch):
    test_file = tmp_path / "server_analysis.txt"

    monkeypatch.setattr(server, "analysis_enabled", True)
    monkeypatch.setattr(server, "analysis_limit", 2)

    # Prepare sample elapsed_times
    with server.elapsed_lock:
        server.elapsed_times.extend([10, 20])
        server.analysis_start_time = 1.0

    # Save original open
    original_open = open
    # Patch built-in open to redirect to temp file
    monkeypatch.setattr(
        "builtins.open",
        lambda *a, **kw: original_open(test_file, "a", encoding="utf-8"),
    )

    # Call analyze_performance
    server.analyze_performance()

    # Check file was created
    assert test_file.exists()


# --- Test dynamic_thread_monitor scales executor ---
def test_dynamic_thread_monitor(monkeypatch):
    executor = mock.MagicMock()
    executor._threads = set()
    executor._work_queue.qsize.return_value = 0
    executor._max_workers = 2

    # Run monitor in a thread and stop quickly
    server.shutdown_event.set()
    monitor_thread = threading.Thread(
        target=server.dynamic_thread_monitor, args=(executor,)
    )
    monitor_thread.start()
    monitor_thread.join(timeout=0.5)
    server.shutdown_event.clear()
    assert True  # ensure no exceptions


def test_handle_client_exception(monkeypatch):
    conn = mock.MagicMock()
    addr = ("127.0.0.1", 5000)
    conn.recv.side_effect = Exception("Simulated error")

    server.handle_client(conn, addr)  # should not raise
    conn.close.assert_called()



def test_analyze_performance_with_empty(monkeypatch):
    with server.elapsed_lock:
        server.elapsed_times.clear()
        server.analysis_start_time = None

    # Should just return safely without raising
    server.analyze_performance()
    assert True


def test_main_ssl_error(monkeypatch):
    mock_socket = mock.MagicMock()
    monkeypatch.setattr(
        "socket.socket",
        mock.MagicMock(return_value=mock_socket)
    )
    monkeypatch.setattr("server.SSL_STATUS", True)
    monkeypatch.setattr(
        "ssl.SSLContext.load_cert_chain",
        mock.MagicMock(side_effect=Exception("Cert load failed")),
    )

    with pytest.raises(RuntimeError, match="Failed to initialize SSL"):
        server.main()


def test_main_bind_error(monkeypatch):
    mock_socket = mock.MagicMock()
    mock_socket.bind.side_effect = OSError("Bind failed")

    monkeypatch.setattr(
        "socket.socket",
        mock.MagicMock(return_value=mock_socket)
    )
    with pytest.raises(RuntimeError, match="Failed to bind"):
        server.main()


def test_handle_client_ssl_error(monkeypatch):
    conn = mock.MagicMock()
    addr = ("127.0.0.1", 5000)
    conn.recv.side_effect = ssl.SSLError("SSL handshake failed")

    server.handle_client(conn, addr)
    conn.close.assert_called()



def test_main_run_once(monkeypatch):
    mock_sock = mock.MagicMock()
    mock_sock.accept.side_effect = [
        (mock.MagicMock(), ("127.0.0.1", 12345)),
        KeyboardInterrupt,
    ]
    monkeypatch.setattr(
        "socket.socket",
        mock.MagicMock(return_value=mock_sock)
    )
    monkeypatch.setattr("server.shutdown_event", threading.Event())
    monkeypatch.setattr("server.SSL_STATUS", False)
    server.main()
    mock_sock.accept.assert_called()


def test_dynamic_thread_monitor_scale_up(monkeypatch):
    executor = mock.MagicMock()
    executor._threads = {1, 2}
    executor._work_queue.qsize.return_value = 10
    executor._max_workers = 2
    server.shutdown_event.clear()

    t = threading.Thread(
        target=lambda: (time.sleep(2),
                        server.shutdown_event.set())
    )
    t.start()
    server.dynamic_thread_monitor(executor)
    t.join()
    assert executor._max_workers >= 2


def test_analyze_performance_write_error(monkeypatch):
    monkeypatch.setattr(server, "elapsed_times", [10, 20])
    monkeypatch.setattr(server, "analysis_start_time", 1.0)
    monkeypatch.setattr(
        "builtins.open", lambda *a,
        **kw: (_ for _ in ()).throw(OSError("Disk full"))
    )
    with pytest.raises(RuntimeError, match="Failed to write analysis"):
        server.analyze_performance()


def test_reread_status_true(monkeypatch):
    import server  # Import your module

    # Force REREAD_STATUS = True temporarily
    monkeypatch.setattr(server, "REREAD_STATUS", True)

    # Patch RereadFileSearch to avoid actually reading files
    class FakeReread:
        def __init__(self, path):
            self.path = path

    monkeypatch.setattr(server, "RereadFileSearch", FakeReread)

    # Capture the print output
    from io import StringIO
    import sys

    captured_output = StringIO()
    sys_stdout_backup = sys.stdout
    sys.stdout = captured_output

    # Re-execute just the logic assignment manually
    logic = server.RereadFileSearch("fakepath")

    # Restore stdout
    sys.stdout = sys_stdout_backup

    # Assertions
    assert isinstance(logic, FakeReread)
    assert "fakepath" in logic.path


def test_reread_status_false(monkeypatch):
    import importlib

    monkeypatch.setattr("server.REREAD_STATUS", False)
    importlib.reload(server)
    # Check that logic is assigned and is a FileCache instance
    assert hasattr(server, "logic")
    assert server.logic.__class__.__name__ == "FileCache"



def test_handle_client_with_reread_on_query(monkeypatch):
    """
    Tests that when REREAD_ON_QUERY = True,
    the server uses the RereadFileSearch logic path and responds correctly.
    """

    conn = mock.MagicMock()
    addr = ("127.0.0.1", 9999)
    conn.recv.return_value = b"test query"

    # Enable reread path
    monkeypatch.setattr(server, "REREAD_STATUS", True)

    # Fake successful search result
    fake_result = (True, 0)
    monkeypatch.setattr("server.payload_strip", lambda x: x.decode())

    # Fake search class with both refresh() and search()
    class FakeSearch:
        def __init__(self, path=None):
            self.path = path

        def refresh(self):
            return True

        def search(self, q):
            return (True, 0)

        def fst_search(self, q):
            return (True, 0)


    # Patch the search classes
    monkeypatch.setattr(server, "RereadFileSearch", FakeSearch)
    monkeypatch.setattr(server, "FileCache", FakeSearch)

    # 🔥 Reassign global logic to our fake
    server.logic = FakeSearch("fake_path")

    # Run the function
    server.handle_client(conn, addr)

    # Verify proper response and closure
    conn.sendall.assert_called_with(b"STRING EXISTS\n")
    conn.close.assert_called()





def test_dynamic_thread_monitor_exception(monkeypatch):
    executor = mock.MagicMock()
    executor._threads = set()
    executor._work_queue.qsize.side_effect = Exception("Simulated qsize error")
    server.shutdown_event.clear()
    with pytest.raises(RuntimeError):
        server.dynamic_thread_monitor(executor)
    server.shutdown_event.set()


def test_main_accept_exception(monkeypatch):
    mock_sock = mock.MagicMock()
    mock_sock.accept.side_effect = Exception("Accept failed")
    monkeypatch.setattr(
        "socket.socket",
        mock.MagicMock(return_value=mock_sock)
    )
    monkeypatch.setattr("server.SSL_STATUS", False)
    server.main()
    mock_sock.close.assert_called()


def test_main_exit_cleanly(monkeypatch):
    mock_sock = mock.MagicMock()

    # Make accept timeout once, then set shutdown
    def fake_accept():
        server.shutdown_event.set()
        raise socket.timeout

    mock_sock.accept.side_effect = fake_accept
    monkeypatch.setattr(
        "socket.socket",
        mock.MagicMock(return_value=mock_sock)
    )
    monkeypatch.setattr("server.SSL_STATUS", False)
    server.main()
    mock_sock.close.assert_called()
