# SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative
#
# SPDX-License-Identifier: Apache-2.0
"""atsio: convert Metronix ADU ``.ats`` recordings to ``.atss`` + JSON.

The public API is exactly the names in ``__all__``. Everything in a module whose
name starts with ``_`` is internal and may change in any release.
"""

from importlib.metadata import version

from ._api import (
    convert_ats_file,
    convert_dir_to_atss,
    convert_survey_to_atss,
    read_ats_header,
    read_calibration,
)
from ._calibration import read_xml_calibrations
from ._errors import AtsFormatError, AtsioError, CalibrationError, ConversionError
from .models import (
    AtsHeader,
    AtssMeta,
    Calibration,
    ConversionResult,
    DirResult,
    SurveyResult,
)

__version__ = version("atsio")

__all__ = [
    "__version__",
    # converting
    "convert_ats_file",
    "convert_dir_to_atss",
    "convert_survey_to_atss",
    # reading
    "read_ats_header",
    "read_calibration",
    "read_xml_calibrations",
    # data types
    "AtsHeader",
    "AtssMeta",
    "Calibration",
    "ConversionResult",
    "DirResult",
    "SurveyResult",
    # errors
    "AtsioError",
    "AtsFormatError",
    "CalibrationError",
    "ConversionError",
]


def main() -> None:
    """Placeholder until the command-line interface exists (plan step 8)."""
    print("atsio: the command-line interface is not implemented yet")


# Show public names as atsio.X (not atsio._api.X / atsio.models.X) in reprs,
# tracebacks and documentation.
for _name in __all__:
    if not _name.startswith("__"):
        globals()[_name].__module__ = __name__
del _name
