import socket
from unittest import mock
from client import send_message, run_clients


# --- Mocks for client_utils functions ---
@mock.patch("client.ssl_files_exist", return_value=True)
@mock.patch(
    "client.read_config",
    return_value={
        "host": "127.0.0.1",
        "port": 4500,
        "ssl_enabled": "False",
        "timeout": 1,
        "retries": 1,
        "payload_limit": 1024,
    },
)
@mock.patch("client.message", return_value="test message")
@mock.patch("socket.create_connection")
def test_send_message_socket(
    mock_socket,
    mock_message,
    mock_config,
    mock_ssl_exist
):
    # mock_socket returns a context manager that supports
    # sendall() and recv()
    mock_conn = mock.MagicMock()
    mock_conn.recv.return_value = b"response"
    mock_socket.return_value.__enter__.return_value = mock_conn

    send_message(1)

    # Verify that sendall() was called with the encoded message
    mock_conn.sendall.assert_called_with(b"test message")
    # Verify that recv() was called
    mock_conn.recv.assert_called()


# --- Test SSL path ---
@mock.patch("client.ssl_files_exist", return_value=True)
@mock.patch(
    "client.read_config",
    return_value={
        "host": "127.0.0.1",
        "port": 4500,
        "ssl_enabled": "True",
        "timeout": 1,
        "retries": 1,
        "payload_limit": 1024,
    },
)
@mock.patch("client.message", return_value="ssl message")
@mock.patch("socket.create_connection")
@mock.patch("ssl.create_default_context")
def test_send_message_ssl(
    mock_ssl_ctx, mock_socket, mock_message, mock_config, mock_ssl_exist
):
    mock_conn = mock.MagicMock()
    mock_conn.recv.return_value = b"ssl response"
    mock_socket.return_value.__enter__.return_value = mock_conn

    mock_ssl_sock = mock.MagicMock()
    mock_ssl_sock.recv.return_value = b"ssl response"
    # wrap_socket() returns a context manager
    mock_wrap = mock_ssl_ctx.return_value.wrap_socket.return_value.__enter__
    mock_wrap.return_value = mock_ssl_sock

    send_message(2)

    mock_ssl_sock.sendall.assert_called_with(b"ssl message")
    mock_ssl_sock.recv.assert_called()


# --- Test that run_clients() launches multiple threads ---
@mock.patch("client.send_message")
def test_run_clients_threads(mock_send_message):
    run_clients(5)
    # send_message() should be called five times
    assert mock_send_message.call_count == 5


# --- Test connection failure path ---
@mock.patch(
        "client.socket.create_connection",
        side_effect=socket.timeout("timed out")
)
@mock.patch(
    "client.read_config",
    return_value={
        "host": "127.0.0.1",
        "port": 4500,
        "ssl_enabled": "False",
        "timeout": 1,
        "retries": 1,
        "payload_limit": 1024,
    },
)
@mock.patch("client.message", return_value="fail message")
def test_send_message_connection_fail(mock_msg, mock_conf, mock_conn):
    # Should print a retry or failure message without raising an exception
    send_message(99)


# --- Test fallback behavior when SSL files are missing ---
@mock.patch("client.ssl_files_exist", return_value=False)
@mock.patch(
    "client.read_config",
    return_value={
        "host": "127.0.0.1",
        "port": 4500,
        "ssl_enabled": "True",
        "timeout": 1,
        "retries": 1,
        "payload_limit": 1024,
    },
)
@mock.patch("client.message", return_value="no ssl file message")
@mock.patch("socket.create_connection")
def test_send_message_no_ssl_files(mock_sock, mock_msg, mock_conf, mock_ssl):
    mock_conn = mock.MagicMock()
    mock_conn.recv.return_value = b"plain response"
    mock_sock.return_value.__enter__.return_value = mock_conn

    send_message(100)
    mock_conn.sendall.assert_called_with(b"no ssl file message")


# --- Test handling of invalid configuration exceptions ---
@mock.patch("client.read_config", side_effect=Exception("Bad config"))
def test_send_message_config_error(mock_conf):
    # Should not raise exception, just print error
    send_message(101)
