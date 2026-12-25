"""A protocol peer with no printer APIs. Run only by the process tests."""

import json
import sys
import time

source = sys.stdin.buffer
sys.stdout.reconfigure(newline="\n")
mode = sys.argv[1]

if mode == "blocked":
    time.sleep(30)
header = json.loads(source.readline())
source.read(header["length"])
if mode == "exit":
    sys.exit(7)
if mode == "protocol":
    print("ACCEPTED", flush=True)
    sys.exit()
print("READY", flush=True)
if source.read(1) != b"G":
    sys.exit(1)
if mode == "lost":
    sys.exit(8)
if mode == "stall":
    time.sleep(30)
print("ACCEPTED", flush=True)
