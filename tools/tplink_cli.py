#!/usr/bin/env python3
import socket
import sys
import time
from config import get_env

HOST = get_env("TPLINK_HOST", "10.10.10.3")
PORT = int(get_env("TPLINK_PORT", "23"))
USER = get_env("TPLINK_USER", "")
PASS = get_env("TPLINK_PASS", "")


def run_command(command, wait_time=1.0):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(10)
    s.connect((HOST, PORT))

    def read_until(prompt, timeout=5):
        buf = b""
        start = time.time()
        while time.time() - start < timeout:
            try:
                chunk = s.recv(1024)
                if not chunk:
                    break
                buf += chunk
                if prompt.encode() in buf:
                    return buf
            except socket.timeout:
                break
        return buf

    read_until("User:")
    s.sendall(USER.encode() + b"\r\n")
    read_until("Password:")
    s.sendall(PASS.encode() + b"\r\n")
    read_until(">")
    s.sendall(b"enable\r\n")
    read_until("#")

    s.sendall(command.encode() + b"\r\n")
    time.sleep(wait_time)

    out = b""
    start = time.time()
    while time.time() - start < 15:
        try:
            chunk = s.recv(4096)
            if not chunk:
                break
            out += chunk
            if b"Press any key to continue" in chunk:
                s.sendall(b" ")
                time.sleep(0.2)
            elif b"TL-SG3210#" in chunk or b"TL-SG3210(config)#" in chunk:
                break
        except socket.timeout:
            break

    s.close()

    text = out.decode(errors="replace")
    cleaned_lines = [
        line for line in text.splitlines() if "Press any key to continue" not in line
    ]
    return "\n".join(cleaned_lines)


if __name__ == "__main__":
    cmd = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "show system-info"
    print(run_command(cmd))
