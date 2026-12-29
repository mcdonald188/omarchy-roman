#!/usr/bin/python3 -I
"""Local subprocess fixture for the redraw CLI tests."""
import json
import os
from pathlib import Path
import sys
import time

args = sys.argv[1:]
with open("calls", "a") as log:
    print(json.dumps(args), file=log)

state = Path("mode")
if args[0] == "eval":
    state.write_text(args[1].split("damage_tracking = ")[1][0])
    print("ok")
    sys.exit()

mode = int(state.read_text()) if state.exists() else 1
reply = json.dumps({"option": "debug:damage_tracking", "int": mode, "set": True}).encode()
case = os.environ["CASE"]
if case in ("stdout", "stderr", "both"):
    for _ in range(256):
        if case != "stderr":
            os.write(1, b" " * 4096)
        if case != "stdout":
            os.write(2, b"x" * 4096)
    Path(case + ".drained").touch()
elif case == "partial":
    os.write(1, reply[:-1])
else:
    size = {"limit": 4096, "over": 4097}.get(case, 0)
    os.write(1, reply.ljust(size))
    if case == "warning":
        os.write(2, b"warning")
    if case == "nonzero":
        sys.exit(1)
    if case in ("pending", "closed"):
        Path("pid").write_text(str(os.getpid()))
        if case == "closed":
            os.close(1)
            os.close(2)
        time.sleep(10)
