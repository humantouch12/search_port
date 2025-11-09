import socket
import ssl
import threading
import time
import statistics
import signal
import traceback
from concurrent.futures import ThreadPoolExecutor
from search_engine import FileCache, RereadFileSearch
from datetime import datetime
from typing import Union, cast
from server_utils import (
    read_config,
    payload_strip,
    file_search_engine,
)


# ==== CONFIGURATION ====
# Load configuration from config file (YAML/INI/JSON).
# This allows the server to run with adjustable parameters
config = read_config()
HOST = config.get("host")
PORT = int(config.get("port", "4500"))
REREAD_STATUS = config.get("reread_on_query", "False").lower() == "true"

SSL_STATUS = config.get("ssl_enabled", "False").lower() == "true"
FILE_PATH = config.get("linuxpath")
if FILE_PATH is None:
    raise ValueError("Configuration error: 'linuxpath' must be set")
BASE_WORKERS = int(config.get("base_threads", "50"))
MAX_WORKERS = int(config.get("max_threads", "300"))
SCALE_UP_COUNT = int(config.get("increment_thread_size", "10"))
PAY_LOAD = int(config.get("max_payload", "1024"))
SEARCH_MODE = cast(str, config.get("file_search_type"))
if not SEARCH_MODE:
    raise ValueError("Configuration error: 'file_search_type' must be set")

SSL_CERT = cast(str, config.get("ssl_cert"))
SSL_KEY = cast(str, config.get("ssl_key"))
if not SSL_CERT or not SSL_KEY:
    raise ValueError("SSL enabled but 'ssl_cert' or 'ssl_key' is not set")
analysis_enabled = config.get("analysis_enabled", "False").lower() == "true"
analysis_limit = int(config.get("analysis_limit", "100"))


print("SSL IS ACTIVATED" if SSL_STATUS else "SSL IS DEACTIVATED")


# ==== PREPARE SEARCH LOGIC ====
# Depending on the config, the server either:
# - rereads the file for each query (RereadFileSearch)
# - or uses a cached version of the file (FileCache)
global logic
logic: Union[FileCache, RereadFileSearch]
if REREAD_STATUS:
    print("REREAD ON QUERY IS ACTIVATED")
    searcher = RereadFileSearch(FILE_PATH)
    searcher.build_fst()  # Prebuild search structure (e.g., FST or automaton)
    logic = searcher

else:
    print("REREAD ON QUERY IS DEACTIVATED")
    cache = FileCache(FILE_PATH)
    cache.build_fst()
    logic = cache


# ==== GLOBALS ====
# Shared variables for timing and benchmarking
elapsed_times = []  # Stores per-client execution times (in ms)
elapsed_lock = threading.Lock()  # Thread-safe lock for modifying shared lists
analysis_start_time = None  # Timestamp of first recorded query in session
shutdown_event = threading.Event()  # Graceful shutdown trigger
# =================


def record_client_time(elapsed: float) -> None:
    """
    Record the execution time for each client query to support
    performance analysis.
    When the configured limit is reached, performance analysis
    is triggered automatically.
    """
    global analysis_start_time
    if not analysis_enabled:
        return

    with elapsed_lock:
        if analysis_start_time is None:
            analysis_start_time = time.time()
        elapsed_times.append(elapsed)
        # Once enough samples are collected, run analysis in background thread.
        if len(elapsed_times) >= analysis_limit:
            threading.Thread(target=analyze_performance, daemon=True).start()


def analyze_performance() -> None:
    """
    Analyze collected execution times to produce a benchmark report.
    The report includes average, fastest, slowest, and throughput statistics.
    Results are appended to 'server_analysis.txt'.
    """
    global elapsed_times, analysis_start_time

    with elapsed_lock:
        times_copy = elapsed_times[:]
        elapsed_times.clear()
        start_time = analysis_start_time
        analysis_start_time = None

    if not times_copy or start_time is None:
        return

    report_lines = [
        f"Server Performance Analysis "
        f"({datetime.now().strftime('%Y-%m-%d %H:%M:%S')})",
        "=" * 60,
    ]
    # Run analysis on multiple sample sizes to show scalability
    test_segments = {
        "Test 1 (First 10)": 10,
        "Test 2 (First 50)": 50,
        "Test 3 (First 100)": 100,
        "Test 4 (Configured Limit)": analysis_limit,
    }

    for label, count in test_segments.items():
        if len(times_copy) < count:
            continue

        subset = times_copy[:count]
        total_clients = len(subset)
        avg_ms = statistics.mean(subset) if subset else 0
        fastest = min(subset)
        slowest = max(subset)
        segment_duration_sec = sum(s / 1000.0 for s in subset)
        throughput = (
            (total_clients / segment_duration_sec)
            if segment_duration_sec > 0 else 0.0
        )

        report_lines.extend(
            [
                "",
                label,
                "-" * 40,
                f"Total Clients: {total_clients}",
                f"Fastest: {fastest:.2f} ms",
                f"Slowest: {slowest:.2f} ms",
                f"Average: {avg_ms:.2f} ms",
                f"Throughput: {throughput:.2f} clients/sec",
            ]
        )

    report_lines.append("=" * 60)
    report_lines.append("\n")

    try:
        with open("server_analysis.txt", "a", encoding="utf-8") as f:
            f.write("\n".join(report_lines))

        print("[Analysis] Report saved to server_analysis.txt")

    except Exception as e:
        raise RuntimeError(f"[Analysis] Failed to write analysis report: {e}")


def log_ssl_error(addr, e: Exception, context: str = "client") -> None:
    """
    Centralized logging for SSL errors.

    Parameters:
        addr: client address tuple or None
        e: the exception instance
        context: where the error occurred (e.g., 'handshake', 'client', 'main')
    """
    client_info = f"{addr[0]}:{addr[1]}" if addr else "server"
    print(f"[SSL {context.upper()}] Error with {client_info}: {repr(e)}")
    traceback.print_exc()


def stop_analysis() -> None:
    """Manually stop ongoing performance analysis and clear collected data."""
    global analysis_enabled, elapsed_times, analysis_start_time

    analysis_enabled = False
    with elapsed_lock:
        elapsed_times.clear()

    analysis_start_time = None
    print("[Analysis] Analysis stopped and data cleared.")


# ==== CLIENT HANDLER ====
def handle_client(conn, addr) -> None:
    """
    Handle individual client connections.
    Measures execution time for each query (in milliseconds) and logs it.
    """
    try:
        data = conn.recv(PAY_LOAD)
        if not data:
            return

        start = time.perf_counter()  # Start timing benchmark
        query = payload_strip(data)
        match = file_search_engine(query, SEARCH_MODE, REREAD_STATUS, logic)
        result = "STRING EXISTS\n" if match else "STRING NOT FOUND\n"
        conn.sendall(result.encode())

        # Compute elapsed time in milliseconds
        elapsed = (time.perf_counter() - start) * 1000
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # Log per-query benchmark result (execution time + outcome)
        print(
            f"DEBUG: [{timestamp}] | {addr[0]} | Query: {query} |"
            f"Time: {elapsed:.2f}ms | Result: {match}"
        )
        # Store this execution time for aggregate analysis
        record_client_time(elapsed)

    except ssl.SSLError as e:
        log_ssl_error(addr, e, context="client")
        try:
            conn.close()
        except Exception:
            pass
        return

    except Exception as e:
        print(f"[{addr}] Client handling error: {e}")
        try:
            conn.close()
        except Exception:
            pass
        return

    finally:
        try:
            conn.close()

        except Exception:
            pass


# ==== THREAD POOL MONITOR ====
def dynamic_thread_monitor(executor) -> None:
    """
    Dynamically scales the number of active worker threads
    based on queue load and system utilization.
    Prevents under- or over-utilization of system resources.
    """

    current_max = getattr(executor, "_max_workers", BASE_WORKERS)
    cooldown = 0

    while not shutdown_event.is_set():
        time.sleep(2)
        try:
            threads_count = len(getattr(executor, "_threads", set()))
            queued = (
                executor._work_queue.qsize() if hasattr(executor,
                                                        "_work_queue") else 0
            )
            utilization = (queued / max(1, current_max)) + (
                threads_count / max(1, current_max)
            )

            if utilization >= 0.8 and current_max < MAX_WORKERS:
                new_limit = min(current_max + SCALE_UP_COUNT, MAX_WORKERS)
                executor._max_workers = new_limit
                current_max = new_limit
                print(f"[Monitor] Scaled up to {current_max} workers")

            elif utilization < 0.2 and current_max > BASE_WORKERS:
                cooldown += 1

                if cooldown >= 3:
                    new_limit = max(BASE_WORKERS, current_max - SCALE_UP_COUNT)

                    executor._max_workers = new_limit
                    current_max = new_limit
                    print(f"[Monitor] Scaled down to {current_max} workers")
                    cooldown = 0

            else:
                cooldown = 0

        except Exception as e:
            raise RuntimeError(f"[Monitor] Unexpected error: {e}")


# ==== MAIN SERVER ENTRY ====
def main() -> None:
    """
    Main server entry point.
    Sets up socket binding, SSL context, thread pool,
    and graceful shutdown logic.
    """

    base_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    base_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    try:
        base_sock.bind((HOST, PORT))
        base_sock.listen(MAX_WORKERS * 2)
        base_sock.settimeout(1.0)
    except Exception as e:
        base_sock.close()
        raise RuntimeError(f"Failed to bind/listen on {HOST}:{PORT}: {e}")
    # Initialize SSL context if enabled in config
    server_sock: Union[socket.socket, ssl.SSLSocket]
    if SSL_STATUS:
        try:
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(certfile=SSL_CERT, keyfile=SSL_KEY)
            server_sock = context.wrap_socket(base_sock, server_side=True)
            print("[Server] SSL enabled successfully.")
        except Exception as e:
            base_sock.close()
            raise RuntimeError(f"[Server] Failed to initialize SSL: {e}")
    else:
        server_sock = base_sock
        print("[Server] Running without SSL (plain TCP).")

    # Graceful shutdown signals (Ctrl+C / system stop)
    def _signal_handler(signum, frame):
        print(
            f"\n[Server] Signal {signum} received."
            "Shutting down gracefully..."
        )

        shutdown_event.set()

    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    # Thread pool for handling clients concurrently
    with ThreadPoolExecutor(max_workers=BASE_WORKERS) as executor:
        # print(f"[Server] Started with {BASE_WORKERS} workers")
        threading.Thread(
            target=dynamic_thread_monitor, args=(executor,), daemon=True
        ).start()

        try:
            while not shutdown_event.is_set():
                try:
                    conn, addr = server_sock.accept()

                    # If SSL is enabled, verify that the handshake succeeded
                    if SSL_STATUS and not isinstance(conn, ssl.SSLSocket):
                        print(
                            f"[Server] Non-SSL connection rejected from {addr}"
                            )
                        conn.close()
                        continue

                    executor.submit(handle_client, conn, addr)

                except socket.timeout:
                    continue

                except ssl.SSLError as e:
                    log_ssl_error(
                        addr if 'addr' in locals() else None,
                        e,
                        context="handshake"
                    )
                    try:
                        conn.close()
                    except Exception:
                        pass
                    continue

                except Exception as e:
                    print(f"[Server] Connection error: {e}")
                    continue

        except KeyboardInterrupt:
            print(
                "\n[Server] Keyboard interrupt detected. "
                "Shutting down gracefully..."
            )
            shutdown_event.set()

        finally:
            print(
                "[Server] Closing sockets and waiting for "
                "threads to finish..."
            )
            try:
                server_sock.close()

            except Exception:
                pass

            print("[Server] Shutdown complete.")


if __name__ == "__main__":
    main()
