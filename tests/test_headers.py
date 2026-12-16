# SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative
#
# SPDX-License-Identifier: Apache-2.0
"""Binary header layout and round trip. No recordings needed."""

import dataclasses
import struct

import pytest

from atsio._errors import AtsFormatError
from atsio._headers import ATS_HEADER_BYTES, header_from_bytes, header_to_bytes, read_ats_header
from atsio.models import AtsHeader


def test_layout_is_1024_bytes_and_offsets_match():
    assert ATS_HEADER_BYTES == 1024
    offset = 0
    for fl in dataclasses.fields(AtsHeader):
        assert fl.metadata["offset"] == offset, fl.name
        offset += struct.calcsize("<" + fl.metadata["fmt"])
    assert offset == 1024


def test_round_trip():
    hdr = dataclasses.replace(
        header_from_bytes(bytes(1024)),
        header_length=1024,
        samples=4096,
        sample_rate=524288.0,
        lsbval=1.19e-6,
        channel_type="Hx",
        sensor_type="SHF02e",
        SystemType="ADU08",
        XmlHeader="x.xml",
    )
    raw = header_to_bytes(hdr)
    assert len(raw) == 1024
    assert header_from_bytes(raw) == hdr
    assert header_to_bytes(header_from_bytes(raw)) == raw


def test_read_short_file_names_the_file(tmp_path):
    p = tmp_path / "short.ats"
    p.write_bytes(bytes(100))
    with pytest.raises(AtsFormatError, match="short.ats"):
        read_ats_header(p)
