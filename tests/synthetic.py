# SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative
#
# SPDX-License-Identifier: Apache-2.0
"""Synthetic ADU-08e recordings for the tests.

The layout copies a real ADU-08e recording field by field: the same header fields
set (including its quirks), the same measdoc XML structure. Every identifying or
measured value is replaced:

- samples: random int32 counts
- logger serial, sensor serials, position, dates: made up
- calibration tables: Metronix's theoretical sensor responses (MTHotel docs),
  not the per-coil tables of a real sensor
- the XML's hardware, self-test, status and log sections are left out

Usage:
    make_survey(folder)  ->  folder/<recording>/*.ats + *.xml, one per RECORDINGS entry
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np

from atsio._headers import _FMT, ATS_HEADER_FIELDS

N_SAMPLES = 4096  # per channel; small, but more than one 1 MiB write chunk is not needed
LOGGER_SERIAL = 101  # made up
LATITUDE_DEG, LONGITUDE_DEG, ELEVATION_M = 10.5, 20.25, 12.0  # made up


# ============================================================================ sensors


def shft02e_response(f: np.ndarray) -> np.ndarray:
    """SHFT-02e, MTHotel calibration.qmd: 50 mV/nT * 1 / (1 + i f / 300 kHz)."""
    return 50.0 / (1.0 + 1j * f / 300_000.0)


def mfs07e_response(f: np.ndarray, chopper_on: bool) -> np.ndarray:
    """MFS-07e, MTHotel calibration.qmd; chopper off adds the 0.72 Hz high-pass."""
    p1, p2, p3, p4 = (1j * f / c for c in (32.0, 45150.0, 0.72, 49735.0))
    t = 640.0 * (p1 / (1 + p1)) / (1 + p2) / (1 + p4)
    return t if chopper_on else t * p3 / (1 + p3)


@dataclass(frozen=True)
class Channel:
    number: int
    type: str  # Ex, Ey, Hx, Hy, Hz
    sensor: str  # as the ADU writes it: EFP06, SHF02e, MFS07e (max 6 chars)
    serial: int = 0
    pos: tuple[float, float, float, float, float, float] = (0, 0, 0, 0, 0, 0)  # x1 y1 z1 x2 y2 z2
    lsb: float = 1.19e-6  # mV per count
    rho_probe_ohm: float = 23_000.0

    @property
    def is_coil(self) -> bool:
        return self.type.startswith("H")


@dataclass(frozen=True)
class Recording:
    name: str
    start: datetime
    sample_rate: float
    board: str  # "HF" or "LF"
    chopper: int  # 1 = on (LF mode), 0 = off (HF mode)
    channels: tuple[Channel, ...]
    lf_filters: int = 0  # bit field, e.g. 2 = LF-RF-2
    hf_filters: int = 0  # bit field, e.g. 2 = HF-HP-500Hz on ADU-08e
    measurement: str = "CSAMT"
    xml_name: str = field(default="")

    @property
    def rate_tag(self) -> str:
        return f"{round(self.sample_rate)}H"

    @property
    def measdoc(self) -> str:
        t = self.start.strftime("%Y-%m-%d_%H-%M-%S")
        end = datetime.fromtimestamp(self.start.timestamp() + N_SAMPLES / self.sample_rate, UTC)
        return f"{LOGGER_SERIAL:03d}_{t}_{end:%Y-%m-%d_%H-%M-%S}_R000_{self.rate_tag}.xml"

    def ats_name(self, ch: Channel) -> str:
        band = "BH" if self.board == "HF" else "BL"
        return (
            f"{LOGGER_SERIAL:03d}_V01_C{ch.number:02d}_R000_T{ch.type}_{band}_{self.rate_tag}.ats"
        )


def _electrodes(length_m: float) -> tuple[Channel, Channel]:
    h = length_m / 2
    return (
        Channel(0, "Ex", "EFP06", pos=(h, 0, 0, -h, 0, 0), rho_probe_ohm=1.1e8),  # dipole points S
        Channel(1, "Ey", "EFP06", pos=(0, h, 0, 0, -h, 0), rho_probe_ohm=3.2e7),  # dipole points W
    )


RECORDINGS = (
    # Mirrors the real recording: ADU-08e, HF board, 524 kHz, 2 electrodes + 3 SHFT-02e.
    Recording(
        name="meas_2026-01-01_10-00-00",
        start=datetime(2026, 1, 1, 10, 0, 0, tzinfo=UTC),
        sample_rate=524_288.0,
        board="HF",
        chopper=0,
        channels=(
            *_electrodes(10.0),
            Channel(2, "Hx", "SHF02e", 901),
            Channel(3, "Hy", "SHF02e", 902),
            Channel(4, "Hz", "SHF02e", 903),
        ),
    ),
    # Second board path: LF board, 1024 Hz, chopper on, LF-RF-2, MFS-07e coils.
    Recording(
        name="meas_2026-01-01_11-00-00",
        start=datetime(2026, 1, 1, 11, 0, 0, tzinfo=UTC),
        sample_rate=1024.0,
        board="LF",
        chopper=1,
        lf_filters=2,
        measurement="MT",
        channels=(
            *_electrodes(50.0),
            Channel(2, "Hx", "MFS07e", 911, rho_probe_ohm=200_000.0),
            Channel(3, "Hy", "MFS07e", 912, rho_probe_ohm=200_000.0),
            Channel(4, "Hz", "MFS07e", 913, rho_probe_ohm=200_000.0),
        ),
    ),
)


# ============================================================================ .ats


def _header_bytes(rec: Recording, ch: Channel) -> bytes:
    """1024-byte header with the fields a real ADU-08e (header v80) sets."""
    values = {
        "header_length": 1024,
        "header_version": 80,
        "samples": N_SAMPLES,
        "sample_rate": rec.sample_rate,
        "start": int(rec.start.timestamp()),
        "lsbval": ch.lsb,
        "orig_sample_rate": rec.sample_rate,
        "serial_number": LOGGER_SERIAL,
        "serial_number_ADC_board": 0xFFFF,  # real ADU-08e files: 65535
        "channel_number": ch.number,
        "chopper": rec.chopper,
        "channel_type": ch.type,
        "sensor_type": ch.sensor,
        "sensor_serial_number": ch.serial,
        **dict(zip(("x1", "y1", "z1", "x2", "y2", "z2"), ch.pos, strict=True)),
        "rho_probe_ohm": ch.rho_probe_ohm,
        "DC_offset_voltage_mV": 0.25,
        "gain_stage1": 1.0,
        "gain_stage2": 1.0,
        "iLat_ms": round(LATITUDE_DEG * 3.6e6),
        "iLong_ms": round(LONGITUDE_DEG * 3.6e6),
        "iElev_cm": round(ELEVATION_M * 100),
        "Lat_Long_TYPE": "G",
        "gps_clock_status": "C",
        "SystemType": "ADU08",  # as real files store it: no hyphen, no "e"
        "type_of_meas": rec.measurement[:4],  # 4-byte field: "CSAMT" -> "CSAM"
        "InputDivOn": 0,
        "result_selftest": "OK" if ch.is_coil else "NO",
        "cal_start_address": 1024,
        "LF_filters": rec.lf_filters,
        "sensor_cal_filename": "SENSOR.CAL",
        "HF_filters": rec.hf_filters,
        # Quirk of real V01 files: these 8 bytes hold the old OriginalLSBMV double
        # (= the LSB), not a sample count. Readers must only use them when
        # samples == 0xFFFFFFFF.
        "samples_64bit": struct.unpack("<Q", struct.pack("<d", ch.lsb))[0],
        "external_gain": 1.0,
        "ADB_board_type": rec.board,
        "XmlHeader": rec.measdoc,
    }
    packed = []
    for name, code in ATS_HEADER_FIELDS:
        value = values.get(name, "" if code.endswith("s") else 0)
        packed.append(value.encode() if isinstance(value, str) else value)
    return struct.pack(_FMT, *packed)


def _write_ats(path: Path, rec: Recording, ch: Channel, rng: np.random.Generator) -> None:
    counts = rng.integers(-(2**20), 2**20, N_SAMPLES, dtype="<i4")
    path.write_bytes(_header_bytes(rec, ch) + counts.tobytes())


# ============================================================================ measdoc XML


def _cal_rows(rec: Recording, ch: Channel) -> str:
    """Both chopper tables, in the old units (V/(nT*Hz), deg) the ADU writes."""
    f = np.round(np.logspace(np.log10(100.0), np.log10(398_110.0), 73), 3)
    rows = []
    for state in ("on", "off"):
        if ch.sensor.startswith("SHF"):
            t = shft02e_response(f)  # SHFT: one response, both tables identical
        else:
            t = mfs07e_response(f, chopper_on=state == "on")
        amp = np.abs(t) / (1000.0 * f)  # mV/nT -> V/(nT*Hz)
        pha = np.degrees(np.angle(t))
        for fi, ai, pi in zip(f, amp, pha, strict=True):
            rows.append(
                f'      <caldata chopper="{state}" gain_1="0" gain_2="0" gain_3="0" '
                f'impedance="(0,0)">'
                f'<c0 unit="V">0.00000000e+00</c0>'
                f'<c1 unit="Hz">{fi:.8e}</c1>'
                f'<c2 unit="V/(nT*Hz)">{ai:.8e}</c2>'
                f'<c3 unit="deg">{pi:.8e}</c3></caldata>'
            )
    return "\n".join(rows)


def _sensor_name_xml(sensor: str) -> str:
    """The XML spells the name in full (SHFT02e) where the 6-byte header cuts it (SHF02e)."""
    return {"SHF02e": "SHFT02e"}.get(sensor, sensor)


def _measdoc(rec: Recording) -> str:
    files = "\n".join(
        f"          <ats_data_file>{escape(rec.ats_name(c))}</ats_data_file>" for c in rec.channels
    )
    config = "\n".join(
        f'          <channel id="{c.number}"><gain_stage1>1</gain_stage1>'
        f"<gain_stage2>1</gain_stage2><ext_gain>1</ext_gain><filter_type></filter_type>"
        f"<hchopper>{rec.chopper}</hchopper><echopper>0</echopper><dac_val>0</dac_val>"
        f"<dac_on>0</dac_on><input>{int(c.is_coil)}</input><direct_mode>0</direct_mode>"
        f"<input_divider>0</input_divider></channel>"
        for c in rec.channels
    )
    writer = "\n".join(
        f'          <channel id="{c.number}"><start_time>{rec.start:%H:%M:%S}</start_time>'
        f"<start_date>{rec.start:%Y-%m-%d}</start_date>"
        f"<sample_freq>{rec.sample_rate:g}</sample_freq><num_samples>{N_SAMPLES}</num_samples>"
        f"<ats_data_file>{escape(rec.ats_name(c))}</ats_data_file>"
        f"<ts_lsb>{c.lsb:.8e}</ts_lsb><channel_type>{c.type}</channel_type>"
        f"<sensor_sernum>{c.serial}</sensor_sernum>"
        f"<sensor_type>{_sensor_name_xml(c.sensor)}</sensor_type>"
        f"<sensor_cal_file>SENSOR.CAL</sensor_cal_file>"
        + "".join(
            f"<pos_{k}>{v:g}</pos_{k}>"
            for k, v in zip(("x1", "y1", "z1", "x2", "y2", "z2"), c.pos, strict=True)
        )
        + "</channel>"
        for c in rec.channels
    )
    sensors = []
    for c in rec.channels:
        if c.is_coil:
            sensors.append(
                f'    <channel id="{c.number}">\n      <calibration>\n'
                f"      <cal_version>1.0</cal_version><creator>synthetic</creator>"
                f"<user>atsio tests</user>\n"
                f'      <calibrated_item><ci identifier="coil">{_sensor_name_xml(c.sensor)}</ci>'
                f"<ci_serial_number>{c.serial}</ci_serial_number>"
                f"<ci_date>2025-01-01</ci_date><ci_time>12:00:00</ci_time></calibrated_item>\n"
                f"{_cal_rows(rec, c)}\n      </calibration>\n"
                # real files carry a second, empty <calibration> on coil channels
                f"      <calibration></calibration>\n    </channel>"
            )
        else:  # electrodes: an empty <calibration>, as in real files
            sensors.append(f'    <channel id="{c.number}"><calibration></calibration></channel>')
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<measurement>\n  <recording>\n'
        f"    <start_time>{rec.start:%H:%M:%S}</start_time>"
        f"<start_date>{rec.start:%Y-%m-%d}</start_date>\n"
        '    <input><Hardware Name="ADU-08e"><global_config>'
        f"<meas_channels>{len(rec.channels)}</meas_channels>"
        f"<sample_freq>{rec.sample_rate:g}</sample_freq></global_config>\n"
        f"        <channel_config>\n{config}\n        </channel_config></Hardware></input>\n"
        '    <output><ProcessingTree id="0"><output><ATSWriter><configuration>\n'
        f"{writer}\n          <meas_type>{rec.measurement}</meas_type>\n"
        "        </configuration>\n"
        f"        <output_file>\n{files}\n        </output_file>\n"
        "    </ATSWriter></output></ProcessingTree></output>\n  </recording>\n"
        f"  <calibration_sensors>\n{chr(10).join(sensors)}\n  </calibration_sensors>\n"
        "</measurement>\n"
    )


# ============================================================================ public


def make_recording(folder: Path, rec: Recording, seed: int = 0) -> Path:
    """Write one recording folder: one .ats per channel plus the measdoc XML."""
    out = Path(folder) / rec.name
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    for ch in rec.channels:
        _write_ats(out / rec.ats_name(ch), rec, ch, rng)
    (out / rec.measdoc).write_text(_measdoc(rec), encoding="utf-8")
    return out


def make_survey(folder: Path) -> Path:
    """Write every recording in RECORDINGS below ``folder``; returns ``folder``."""
    for i, rec in enumerate(RECORDINGS):
        make_recording(folder, rec, seed=i)
    return Path(folder)


if __name__ == "__main__":  # python tests/synthetic.py OUT_DIR
    import sys

    target = make_survey(Path(sys.argv[1] if len(sys.argv) > 1 else "synthetic-data"))
    print(f"wrote {sum(1 for _ in target.rglob('*.ats'))} .ats files to {target}")
