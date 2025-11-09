import threading
import socket
import ssl
import time

from client_utils import read_config, ssl_files_exist, message


def send_message(client_id: int) -> None:
    """
    Handle a single client's connection to the server.

    Each client connects to the server, sends a message,
    waits for a response,and then closes the connection.
    Retries are handled automatically in case of temporary
    network or SSL errors.

    Args:
        client_id (int): Unique identifier for the client thread.
    """
    try:
        # --- Load client configuration ---
        config = read_config()
        host = config.get("host", "127.0.0.1")
        port = int(config.get("port", 4500))
        use_ssl = (
            str(config.get("ssl_enabled", "False"))
            .strip()
            .lower()
            == "true"
        )

        timeout = float(config.get("timeout", 10))
        retries = int(config.get("retries", 2))
        payload_limit = int(config.get("payload_limit", 1020))

        # --- Prepare the outgoing message payload ---
        msg = message().strip().encode("utf-8")

        # --- Attempt to send and receive message with retries ---
        for attempt in range(1, retries + 1):
            try:
                # Create a TCP socket connection
                with socket.create_connection(
                    (host, port), timeout=timeout
                ) as sock:
                    # --- Secure the connection if SSL is enabled ---
                    if use_ssl and ssl_files_exist():
                        context = ssl.create_default_context(
                            ssl.Purpose.SERVER_AUTH)
                        context.load_verify_locations(cafile="cert.pem")
                        context.check_hostname = True
                        context.verify_mode = ssl.CERT_REQUIRED

                        # Wrap the socket with the SSL context
                        # to enable secure communication
                        with context.wrap_socket(sock,
                                                 server_hostname=host
                                                 ) as ssock:
                            ssock.sendall(msg)
                            response = ssock.recv(payload_limit)
                    else:
                        # --- Non-SSL connection ---
                        sock.sendall(msg)
                        response = sock.recv(payload_limit)

                # Print server response if successful
                print(response.decode().strip())
                return  # Exit after a successful exchange

            except Exception as e:
                # Retry the connection if it fails
                if attempt == retries:
                    print(f"[Client {client_id}] "
                          f"Failed after {retries} attempts: {e}")
                else:
                    print(f"[Client {client_id}]"
                          f"Retry {attempt}/{retries} due to: {e}")
                time.sleep(0.1)  # Short delay before retry

    except Exception as e:
        print(f"[Client {client_id}] ERROR: {e}")


def run_clients(n_clients: int) -> None:
    """
    Launch multiple client threads concurrently.

    Each client runs independently in its own thread to simulate multiple
    users connecting to the server concurrently.

    Args:
        n_clients (int): Number of concurrent client threads to launch.
    """
    threads = []

    # Spawn N concurrent client threads
    for i in range(n_clients):
        thread = threading.Thread(target=send_message, args=(i,), daemon=True)
        thread.start()
        threads.append(thread)

    # Wait for all threads to complete
    for thread in threads:
        thread.join()


if __name__ == "__main__":
    try:
        # Load configuration and start concurrent clients
        config = read_config()
        client_count = int(config.get("client_number", 1))
        run_clients(client_count)
    except KeyboardInterrupt:
        # Gracefully shut down on manual interruption
        print("\n[Client] Stopped manually.")
