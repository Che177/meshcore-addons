#!/usr/bin/env python3
import json
import sys
from pathlib import Path


if len(sys.argv) != 3:
    raise SystemExit("usage: json_value.py FILE KEY")

value = json.loads(Path(sys.argv[1]).read_text())
for part in sys.argv[2].split("."):
    value = value[part]
if isinstance(value, bool):
    print("1" if value else "0")
else:
    print(value)
