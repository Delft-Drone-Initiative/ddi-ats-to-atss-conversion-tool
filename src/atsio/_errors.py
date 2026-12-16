# SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative
#
# SPDX-License-Identifier: Apache-2.0
"""Exceptions raised by atsio.

Every error atsio raises on purpose derives from ``AtsioError``, so callers can
catch them all with one ``except atsio.AtsioError``. The subclasses that also
derive from ``ValueError`` keep working for code that catches ``ValueError``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


class AtsioError(Exception):
    """Base class for all atsio errors."""


class AtsFormatError(AtsioError, ValueError):
    """The file is not a readable .ats file (too short, truncated, sliced, unsupported)."""


class CalibrationError(AtsioError, ValueError):
    """A measdoc XML is present but its calibration is unusable."""


class ConversionError(AtsioError):
    """One or more files of a batch could not be converted.

    Attributes:
        results: the ConversionResults of the files that did convert (or were skipped).
        failures: each failed file mapped to the exception it raised.
    """

    def __init__(
        self,
        message: str,
        results: list[Any] | None = None,
        failures: dict[Path, Exception] | None = None,
    ) -> None:
        super().__init__(message)
        self.results: list[Any] = list(results or [])
        self.failures: dict[Path, Exception] = dict(failures or {})


class OutOfSpaceError(AtsioError, OSError):
    """The output disk is full, or too small for the next file. Stops the whole run."""
