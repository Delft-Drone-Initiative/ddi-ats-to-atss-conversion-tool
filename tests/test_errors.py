# SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative
#
# SPDX-License-Identifier: Apache-2.0
"""Error hierarchy tests. They need no recordings, so they always run, also in CI."""

from pathlib import Path

import pytest

import atsio
from atsio._errors import AtsFormatError, CalibrationError, ConversionError


@pytest.mark.parametrize("error", [AtsFormatError, CalibrationError, ConversionError])
def test_every_error_is_an_atsio_error(error):
    assert issubclass(error, atsio.Ats2AtssError)


@pytest.mark.parametrize("error", [AtsFormatError, CalibrationError])
def test_input_errors_are_still_value_errors(error):
    assert issubclass(error, ValueError)


def test_conversion_error_keeps_results_and_failures():
    failure = AtsFormatError("too short")
    e = ConversionError("1 failed", results=["ok"], failures={Path("x.ats"): failure})
    assert str(e) == "1 failed"
    assert e.results == ["ok"]
    assert e.failures == {Path("x.ats"): failure}


def test_conversion_error_defaults_to_empty():
    e = ConversionError("nothing")
    assert e.results == [] and e.failures == {}


def test_broken_file_raises_a_catchable_conversion_error(tmp_path):
    folder = tmp_path / "meas"
    folder.mkdir()
    (folder / "broken.ats").write_bytes(bytes(100))  # shorter than the 1024-byte header

    with pytest.raises(atsio.Ats2AtssError) as caught:  # one except catches it
        atsio.convert_dir_to_atss(folder, tmp_path / "out")

    e = caught.value
    assert isinstance(e, ConversionError)
    assert e.results == []
    assert [p.name for p in e.failures] == ["broken.ats"]
    assert isinstance(e.failures[folder / "broken.ats"], AtsFormatError)
