import ssl
import socket
import time
from locust import User, task, between, events
from client_utils import message  # Your helper to generate the message/query

# -------------------- Configuration --------------------
HOST = "127.0.0.1"      # Server IP or domain
PORT = 4500             # TCP server port
USE_SSL = True          # Enable if your server uses SSL
SSL_CERT_FILE = "cert.pem"  # Path to your server's SSL certificate
SSL_KEY_FILE = "key.pem"   # Path to your server's private key

TIMEOUT = 10            # Connection timeout (in seconds)
query = message()       # Generate the query/message to send
# -------------------------------------------------------


def create_connection() -> socket.socket:
    """
    Create a TCP or SSL-wrapped connection to the target server.
    This function is called for every simulated user connection.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(TIMEOUT)

    if USE_SSL:
        # Create a secure SSL context using the server's certificate and key
        context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
        context.load_cert_chain(certfile=SSL_CERT_FILE, keyfile=SSL_KEY_FILE)

        # Optional: Disable hostname and certificate verification
        # if self-signed
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE

        # Wrap the socket in SSL for secure communication
        sock = context.wrap_socket(sock, server_hostname=HOST)

    # Connect to the TCP server
    sock.connect((HOST, PORT))
    return sock


class TCPUser(User):
    """
    Locust user class that simulates one TCP client.
    Each 'user' connects to the server, sends a message, waits for a response,
    and then reports latency and success/failure back to Locust's web UI.
    """
    # Delay between two requests per simulated client
    wait_time = between(0.1, 0.3)

    @task
    def send_message(self) -> None:
        """Main task that each Locust user performs."""
        start_time = time.perf_counter()  # Start timer
        success = True
        error_msg = None
        data = b""

        try:
            # Establish a TCP (or SSL) connection
            sock = create_connection()

            # Send a message/query to the server
            sock.sendall(query.encode())

            # Wait for server response
            data = sock.recv(1024)
            if not data:
                raise ValueError("No response from server")

            sock.close()

        except Exception as e:
            success = False
            error_msg = str(e)

        # Measure total request time in milliseconds
        total_time = (time.perf_counter() - start_time) * 1000
        event_name = "tcp_request"

        # Record results for the Locust dashboard and statistics
        if success:
            events.request.fire(
                request_type="TCP",
                name=event_name,
                response_time=total_time,
                response_length=len(data),
            )
        else:
            events.request.fire(
                request_type="TCP",
                name=event_name,
                response_time=total_time,
                response_length=0,
                exception=Exception(error_msg),
            )
