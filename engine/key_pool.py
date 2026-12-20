"""
AIRA Cinema Engine v2.0 — Multi-Key Rotation Pool
Supports comma/newline-separated GEMINI_API_KEYS plus single GEMINI_API_KEY,
automatically rotating across keys on 429 quota or auth errors.
"""

import os
import re
from typing import List, Optional


def get_gemini_keys(explicit_key: Optional[str] = None) -> List[str]:
    keys: List[str] = []
    if explicit_key and explicit_key.strip():
        keys.append(explicit_key.strip())

    multi = os.getenv("GEMINI_API_KEYS", "")
    if multi:
        for k in re.split(r"[\s,;]+", multi.strip()):
            k = k.strip()
            if k and k not in keys:
                keys.append(k)

    single = os.getenv("GEMINI_API_KEY", "").strip()
    if single and single not in keys:
        keys.append(single)

    return keys
