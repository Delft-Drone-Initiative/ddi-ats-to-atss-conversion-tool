# SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative
#
# SPDX-License-Identifier: Apache-2.0
"""A full output disk stops the run with a clear error and leaves no partial files."""

from collections import namedtuple

import pytest

import atsio
from atsio import _writer
from atsio.cli import main

Usage = namedtuple("Usage", "total used free")


@pytest.fixture
def full_disk(monkeypatch):
    """Pretend the output disk has only 1 kB free."""
    monkeypatch.setattr(_writer.shutil, "disk_usage", lambda _p: Usage(10**9, 10**9, 1000))


@pytest.fixture
def recording(tmp_path):
    from synthetic import RECORDINGS, make_recording

    return make_recording(tmp_path / "in", RECORDINGS[0])


def test_out_of_space_is_an_atsio_and_os_error():
    assert issubclass(atsio.OutOfSpaceError, atsio.AtsioError)
    assert issubclass(atsio.OutOfSpaceError, OSError)


def test_full_disk_stops_the_folder_after_the_first_file(full_disk, recording, tmp_path):
    out = tmp_path / "out"
    with pytest.raises(atsio.OutOfSpaceError, match="needs .* but .* free"):
        atsio.convert_dir_to_atss(recording, out)
    assert not list(out.glob("*.atss*")), "no partial or empty .atss files left"


def test_full_disk_stops_the_survey(full_disk, recording, tmp_path):
    with pytest.raises(atsio.OutOfSpaceError):
        atsio.convert_survey_to_atss(recording.parent, tmp_path / "out")


def test_cli_reports_full_disk_with_exit_code_2(full_disk, recording, tmp_path, capsys):
    assert main([str(recording), str(tmp_path / "out")]) == 2
    err = capsys.readouterr().err
    assert "free some space" in err
    assert err.count("atsio: error:") == 1, "one message, not one per file"
