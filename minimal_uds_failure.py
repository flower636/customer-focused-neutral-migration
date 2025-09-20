"""
A minimal, sequential demonstration of UNIX Domain Socket (UDS) failure.

This script illustrates a common pitfall with datagram (SOCK_DGRAM) UDS sockets.
When a client uses `connect()` on a UDS socket, it doesn't connect to the
filesystem *path*, but rather to the underlying kernel object, which is
identified by its inode.

If the server process restarts and recreates the socket at the same path,
a new file with a new inode is created. The already-connected client, however,
remains bound to the old, now-defunct inode, and any subsequent `send()`
calls will fail.

This script walks through that exact scenario step-by-step.
"""
import socket
import os
import time

# The filesystem path for our UDS socket.
SOCKET_FILE = "/tmp/minimal_uds_demo.sock"

# --- Setup ---
# Ensure the socket file doesn't exist from a previous run to start clean.
if os.path.exists(SOCKET_FILE):
    os.remove(SOCKET_FILE)

try:
    # --- Step 1: Server creates the initial socket ---
    # The server creates a socket and binds it to a path on the filesystem.
    # This creates a special file that acts as an address. The OS assigns this
    # file an inode number, just like any other file.
    print("--- Step 1: Server creates the initial socket ---")
    server_sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    server_sock.bind(SOCKET_FILE)
    initial_inode = os.stat(SOCKET_FILE).st_ino
    print(f"Socket created at '{SOCKET_FILE}' with Inode: {initial_inode}")

    # --- Step 2: Client connects to the socket path ---
    # The client creates its own socket and calls `connect()`. The OS resolves
    # the path to its current inode (`initial_inode`) and permanently associates
    # the client's socket with that specific inode for all future sends.
    print("\n--- Step 2: Client connects to the socket path ---")
    client_sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    client_sock.connect(SOCKET_FILE)
    print("Client is now connected to the original inode.")

    # --- Step 3: A message is sent successfully ---
    # The client sends data. Since its socket is connected to the valid,
    # existing inode of the server's socket, the message is delivered correctly.
    print("\n--- Step 3: Client sends a message (this will succeed) ---")
    client_sock.send(b"message 1")
    data = server_sock.recv(1024)
    print(f"Server received: '{data.decode()}'")

    # --- Step 4: Server "restarts" by recreating the socket ---
    # This simulates a service restarting. The old socket is closed, and the
    # file is removed. A new socket is then created and bound to the exact
    # same path. Crucially, the OS assigns this NEW file a NEW inode.
    print("\n--- Step 4: Server 'restarts' ---")
    server_sock.close()
    os.remove(SOCKET_FILE)
    
    server_sock = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    server_sock.bind(SOCKET_FILE)
    new_inode = os.stat(SOCKET_FILE).st_ino
    print(f"New socket created at the same path with Inode: {new_inode}")
    print(f"Note: The original Inode ({initial_inode}) is now gone.")

    # --- Step 5: Client tries to send again, which now fails ---
    # The client's socket is still pointing to the old inode, which no longer
    # represents a valid socket. When `send()` is called, the OS sees that
    # the destination is gone and returns an error. The data is not delivered.
    print("\n--- Step 5: Client sends another message (this will fail) ---")
    try:
        client_sock.send(b"message 2")
        print("  [UNEXPECTED] Send succeeded!")
    except Exception as e:
        print(f"  [SUCCESS] Send failed as expected!")
        print(f"  Error: {e}")

finally:
    # --- Step 6: Cleanup ---
    # Always clean up sockets and files.
    print("\n--- Step 6: Cleaning up ---")
    client_sock.close()
    server_sock.close()
    if os.path.exists(SOCKET_FILE):
        os.remove(SOCKET_FILE)
    print("Cleanup complete.")