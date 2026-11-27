"""Wait until a TCP port accepts connections (the PostgreSQL service of the
pipeline starts together with the first steps).

    python cicd/ci/wait_for_port.py <host> <port> [seconds]
"""
import socket
import sys
import time

host, port = sys.argv[1], int(sys.argv[2])
deadline = time.monotonic() + (float(sys.argv[3]) if len(sys.argv) > 3 else 60)
while True:
    try:
        socket.create_connection((host, port), timeout=1).close()
        print(f"{host}:{port} ready")
        break
    except OSError:
        if time.monotonic() > deadline:
            sys.exit(f"{host}:{port} not reachable")
        print(f"waiting for {host}:{port}...")
        time.sleep(2)
