"""Pytest configuration.

Some suites in tests/ are script-style checks (they build data and call
sys.exit at import time).  They must not be imported by pytest; the CI
workflow runs them as plain scripts instead.
"""
import os

_SCRIPT_SUITES = {
    "test_demo10.py",
    "test_demo11.py",
    "test_demo13.py",
    "test_demo14.py",
    "test_core_consistency.py",
    "test_identity_vi.py",
    "test_phase1_api.py",
}


def pytest_ignore_collect(collection_path, config):
    name = os.path.basename(str(collection_path))
    return name in _SCRIPT_SUITES
