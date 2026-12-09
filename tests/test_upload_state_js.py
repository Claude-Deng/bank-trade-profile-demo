"""Pending-upload state machine, exercised with Node's built-in test runner.

The portal is plain browser JavaScript; these tests keep the refresh/retry rules
honest without a browser. Skipped when Node is unavailable.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")


@pytest.mark.skipif(NODE is None, reason="node is not installed")
def test_upload_state_js_suite():
    proc = subprocess.run(
        [NODE, "--test",
         str(ROOT / "tests" / "js" / "upload_state.test.cjs"),
         str(ROOT / "tests" / "js" / "upload_guard.test.cjs")],
        cwd=str(ROOT), capture_output=True, text=True, timeout=120,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
