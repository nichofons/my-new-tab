"""Starts the server when the new tab's "Start server" button asks.

Firefox runs this through native messaging (registered by install-autostart.ps1), and only for the My New Tab
extension. It reads one message and can do one thing: start the server, by running the "MyNewTab Server"
scheduled task. Going through the task means the server isn't a child of Firefox, so it keeps running after
this helper exits, and hidden, the same way it runs at login. If the task isn't installed, it starts pythonw itself.

Protocol: each message is a 4-byte little-endian length, then that much UTF-8 JSON, on stdin and stdout.
Only the standard library is used, and nothing is printed except replies.
"""

from __future__ import annotations

import json
import socket
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASK = "MyNewTab Server"
PORT = 7777
NO_WINDOW = 0x08000000  # CREATE_NO_WINDOW
DETACHED = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
BREAKAWAY = 0x01000000  # CREATE_BREAKAWAY_FROM_JOB: outlive Firefox's job object


def read() -> dict:
    head = sys.stdin.buffer.read(4)
    if len(head) < 4:
        return {}
    (size,) = struct.unpack("<I", head)
    if size > 1_000_000:
        return {}
    return json.loads(sys.stdin.buffer.read(size).decode("utf-8"))


def reply(msg: dict) -> None:
    data = json.dumps(msg).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I", len(data)) + data)
    sys.stdout.buffer.flush()


def running() -> bool:
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=0.5):
            return True
    except OSError:
        return False


def start() -> dict:
    if running():
        return {"ok": True, "state": "running"}
    r = subprocess.run(["schtasks", "/Run", "/TN", TASK], capture_output=True, creationflags=NO_WINDOW)
    if r.returncode == 0:
        return {"ok": True, "state": "starting", "via": "task"}
    pythonw = ROOT / ".venv" / "Scripts" / "pythonw.exe"
    if not pythonw.exists():
        return {"ok": False, "error": f"No Python environment at {pythonw}"}
    args = dict(cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                close_fds=True)
    try:
        subprocess.Popen([str(pythonw), "-m", "server"], creationflags=DETACHED | BREAKAWAY, **args)
    except OSError:  # this job doesn't allow breakaway; the server may stop when Firefox closes
        subprocess.Popen([str(pythonw), "-m", "server"], creationflags=DETACHED, **args)
    return {"ok": True, "state": "starting", "via": "process"}


def main() -> None:
    try:
        msg = read()
        action = msg.get("action")
        if action == "start":
            reply(start())
        elif action == "ping":
            reply({"ok": True, "state": "running" if running() else "stopped"})
        else:
            reply({"ok": False, "error": f"Unknown action {action!r}"})
    except Exception as exc:  # always answer, so the page can say what went wrong
        reply({"ok": False, "error": str(exc) or type(exc).__name__})


if __name__ == "__main__":
    main()
