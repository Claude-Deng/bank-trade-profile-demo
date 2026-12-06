"""Fixtures for the phase-1.1 contract tests.

These tests were originally written as a runnable script with a ``conn`` and
``tmp`` argument; pytest needs them as fixtures.
"""
import os
import subprocess
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO not in sys.path:
    sys.path.insert(0, REPO)

from gti import db  # noqa: E402


@pytest.fixture
def tmp(tmp_path):
    return str(tmp_path)


@pytest.fixture
def conn(tmp):
    path = os.path.join(tmp, "phase11.db")
    env = dict(os.environ, GTI_DB=path, PYTHONPATH=REPO)
    proc = subprocess.run([sys.executable, os.path.join(REPO, "scripts", "migrate.py")],
                          capture_output=True, text=True, env=env)
    assert proc.returncode == 0, proc.stderr[-800:]
    c = db.connect(path)
    # seed the same scenario the original script used
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "phase11_script", os.path.join(REPO, "tests", "test_phase1_1.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.build_scenario(c)
    yield c
    c.close()
