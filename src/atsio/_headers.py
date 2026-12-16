# SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative
#
# SPDX-License-Identifier: Apache-2.0
"""The 1024-byte binary header of a Metronix .ats file.

``AtsHeader`` is the single source of truth for the layout: every field carries its
``struct`` code, and ``ATS_HEADER_FIELDS`` / ``_FMT`` are derived from the class.
Fields are declared in byte order. Do NOT reorder, insert or remove fields.
"""

from __future__ import annotations

import struct
from dataclasses import astuple, fields
from pathlib import Path

from ._errors import AtsFormatError
from .models import AtsHeader

# Derived from the class: the class is the layout.
ATS_HEADER_FIELDS: list[tuple[str, str]] = [
    (fl.name, fl.metadata["fmt"]) for fl in fields(AtsHeader)
]
_FMT = "<" + "".join(code for _, code in ATS_HEADER_FIELDS)
ATS_HEADER_BYTES = struct.calcsize(_FMT)
if ATS_HEADER_BYTES != 1024:
    raise RuntimeError(f"ATS header layout is {ATS_HEADER_BYTES} bytes, expected 1024")


def header_from_bytes(raw: bytes) -> AtsHeader:
    """Decode the first 1024 bytes of an .ats file."""
    if len(raw) < ATS_HEADER_BYTES:
        raise AtsFormatError(f"header is {len(raw)} bytes, expected {ATS_HEADER_BYTES}")
    values = []
    for (_, code), value in zip(
        ATS_HEADER_FIELDS, struct.unpack(_FMT, raw[:ATS_HEADER_BYTES]), strict=False
    ):
        if code.endswith("s"):
            value = value.split(b"\x00", 1)[0].decode("utf-8", "replace").strip()
        values.append(value)
    return AtsHeader(*values)


def header_to_bytes(hdr: AtsHeader) -> bytes:
    """Encode an AtsHeader back to 1024 bytes (strings NUL-padded); e.g. for test files."""
    values = [v.encode("utf-8") if isinstance(v, str) else v for v in astuple(hdr)]
    return struct.pack(_FMT, *values)


def read_ats_header(path: str | Path) -> AtsHeader:
    """Read the header of an .ats file."""
    path = Path(path)
    with open(path, "rb") as fh:
        raw = fh.read(ATS_HEADER_BYTES)
    try:
        return header_from_bytes(raw)
    except AtsFormatError as e:
        raise AtsFormatError(f"{path}: {e}") from None
