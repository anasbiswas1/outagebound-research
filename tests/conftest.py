import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import config as cf  # noqa: E402


def pytest_configure(config):
    config.addinivalue_line("markers", "pilot_menu: reproduces the pilot's numbers; runs only with OUTAGEBOUND_MENU=pilot")


def pytest_collection_modifyitems(config, items):
    if cf.MENU == "pilot":
        return
    skip = pytest.mark.skip(reason="pilot menu only (OUTAGEBOUND_MENU=pilot)")
    for item in items:
        if "pilot_menu" in item.keywords:
            item.add_marker(skip)
