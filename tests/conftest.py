# SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative
#
# SPDX-License-Identifier: Apache-2.0
"""Test settings. pytest only reads command-line options from conftest.py.

Which recordings the tests use:
    --data=PATH        your own recordings (never committed); write it with "=",
                       or name the folder too (pytest tests --data PATH), otherwise
                       pytest reads PATH as a test path before --data exists
    DATA_PATH below    the same, for running from PyCharm without arguments
    neither            synthetic recordings from tests/synthetic.py (what CI uses)
"""

import shutil
import tempfile
from pathlib import Path

from synthetic import make_survey

# Recording(s) the tests use when you run pytest without --data, e.g. from PyCharm.
# An .ats file, a recording folder, or a folder of recordings. Keep None in commits.
DATA_PATH: str | None = None


def pytest_addoption(parser):
    parser.addoption(
        "--data",
        action="store",
        default=DATA_PATH,
        help="an .ats file, a recording folder, or a folder of recordings "
             f"(default: DATA_PATH in tests/conftest.py, now {DATA_PATH!r}; "
             "if both are unset: synthetic recordings)",
    )


def pytest_configure(config):
    """Without --data / DATA_PATH, generate synthetic recordings and test those."""
    if config.getoption("--data") is not None:
        return
    folder = Path(tempfile.mkdtemp(prefix="atsio-synthetic-"))
    make_survey(folder)
    config.option.data = str(folder)
    config._atsio_synthetic = folder


def pytest_unconfigure(config):
    folder = getattr(config, "_atsio_synthetic", None)
    if folder is not None:
        shutil.rmtree(folder, ignore_errors=True)


def pytest_report_header(config):
    folder = getattr(config, "_atsio_synthetic", None)
    source = "synthetic (tests/synthetic.py)" if folder else config.getoption("--data")
    return f"atsio test data: {source}"