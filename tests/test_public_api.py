# SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative
#
# SPDX-License-Identifier: Apache-2.0
"""The public API: what `import atsio` offers. Changing these names is a breaking change."""

import pytest

import atsio

PUBLIC = {
    "__version__",
    "convert_ats_file",
    "convert_dir_to_atss",
    "convert_survey_to_atss",
    "read_ats_header",
    "read_calibration",
    "read_xml_calibrations",
    "AtsHeader",
    "AtssMeta",
    "Calibration",
    "ConversionResult",
    "DirResult",
    "SurveyResult",
    "AtsioError",
    "AtsFormatError",
    "CalibrationError",
    "ConversionError",
    "OutOfSpaceError",
}


def test_all_is_exactly_the_public_api():
    assert set(atsio.__all__) == PUBLIC
    assert len(atsio.__all__) == len(PUBLIC), "duplicate name in __all__"


@pytest.mark.parametrize("name", sorted(PUBLIC))
def test_every_public_name_exists(name):
    assert hasattr(atsio, name)


@pytest.mark.parametrize("name", sorted(PUBLIC - {"__version__"}))
def test_public_names_show_as_atsio(name):
    assert getattr(atsio, name).__module__ == "atsio"


def test_star_import_gives_only_public_names():
    namespace: dict = {}
    exec("from atsio import *", namespace)
    assert {k for k in namespace if k != "__builtins__"} == PUBLIC


def test_version_is_a_string():
    assert isinstance(atsio.__version__, str) and atsio.__version__


def test_errors_reachable_from_the_package():
    for err in (
        atsio.AtsFormatError,
        atsio.CalibrationError,
        atsio.ConversionError,
        atsio.OutOfSpaceError,
    ):
        assert issubclass(err, atsio.AtsioError)
