#!/usr/bin/env python3
import json
import subprocess


result = subprocess.run(
    ["pio", "device", "list", "--serial", "--json-output"],
    check=True,
    text=True,
    stdout=subprocess.PIPE,
)
devices = json.loads(result.stdout)
ports = sorted({device.get("port", "") for device in devices if device.get("port")})
if len(ports) != 1:
    formatted = ", ".join(ports) if ports else "none"
    raise SystemExit(
        f"could not select exactly one serial device (found: {formatted}); use --port"
    )
print(ports[0])
