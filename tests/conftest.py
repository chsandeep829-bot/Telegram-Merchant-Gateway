"""Test configuration shared by the sandbox API suite."""
from __future__ import annotations

import sys
from pathlib import Path

# Ensure the repository root is importable when pytest is launched via its
# console entry point in GitHub Actions and local virtual environments.
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
