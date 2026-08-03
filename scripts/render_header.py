#!/usr/bin/env python3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
config_path = ROOT / 'config' / 'addon-config.json'
out_path = ROOT / 'src' / 'generated' / 'AddonConfig.h'

import sys
sys.path.append(str(ROOT / 'scripts'))
from load_config import load_jsonc

cfg = load_jsonc(config_path)

platform = cfg.get('platform', '') or ''
i2c_address = cfg.get('i2c', {}).get('address', 32)
debounce_ms = cfg.get('debounce_ms', 50)
poll_interval_ms = cfg.get('poll_interval_ms', 10)
initialize_retry_ms = cfg.get('initialize_retry_ms', 5000)
diagnostic_interval_ms = cfg.get('diagnostic_interval_ms', 30000)

content = f'''#pragma once

#include <stdint.h>

struct AddonConfig {{
  static constexpr const char* kPlatform = "{platform}";
  static constexpr uint8_t kI2cAddress = {i2c_address};
  static constexpr uint32_t kDebounceMs = {debounce_ms};
  static constexpr uint32_t kPollIntervalMs = {poll_interval_ms};
  static constexpr uint32_t kInitializeRetryMs = {initialize_retry_ms};
  static constexpr uint32_t kDiagnosticIntervalMs = {diagnostic_interval_ms};
}};
'''
out_path.write_text(content)
print(out_path)
