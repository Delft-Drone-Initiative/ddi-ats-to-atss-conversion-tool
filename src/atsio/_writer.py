# SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative
#
# SPDX-License-Identifier: Apache-2.0
"""File I/O: reading the samples of an .ats file and writing .atss + .json."""

from __future__ import annotations

import errno
import json
import shutil
from pathlib import Path

import numpy as np

from ._errors import AtsFormatError, OutOfSpaceError
from ._headers import ATS_HEADER_BYTES
from .models import AtsHeader, AtssMeta

CHUNK = 1 << 20  # samples per write: ~8 MB of float64


def sample_dtype(ats_path: Path, hdr: AtsHeader) -> str:
    """'<i4' or '<i8', decided from the file size (header flags are unreliable in old files)."""
    data_bytes = ats_path.stat().st_size - ATS_HEADER_BYTES
    n = hdr.n_samples
    if n and data_bytes == n * 4:
        return "<i4"
    if n and data_bytes == n * 8:
        return "<i8"
    raise AtsFormatError(
        f"{ats_path.name}: {data_bytes} data bytes != samples ({n}) x 4 or x 8; "
        f"file may be sliced or truncated"
    )


def ats_files(path: Path) -> list[Path]:
    """The .ats file itself, or the .ats files directly inside a folder, sorted."""
    return [path] if path.is_file() else sorted(path.glob("*.ats"))


def write_atss_data(ats_path: Path, hdr: AtsHeader, lsb: float, atss_path: Path) -> int:
    """Scale the counts to float64 and stream them into ``atss_path``. Returns the sample count."""
    dtype = sample_dtype(ats_path, hdr)
    n = hdr.n_samples
    counts = np.memmap(ats_path, dtype=dtype, mode="r", offset=ATS_HEADER_BYTES, shape=(n,))
    needed = n * 8
    free = shutil.disk_usage(atss_path.parent).free
    if free < needed:
        raise OutOfSpaceError(
            errno.ENOSPC,
            f"{atss_path.name} needs {_mb(needed)} but {atss_path.parent} has {_mb(free)} free",
        )
    tmp = atss_path.with_suffix(".atss.part")
    try:
        with open(tmp, "wb") as out:
            for i in range(0, n, CHUNK):
                (counts[i : i + CHUNK].astype("<f8") * lsb).tofile(out)
    except OSError as e:
        tmp.unlink(missing_ok=True)  # never leave a half-written file behind
        # numpy reports a full disk as "N requested and M written", without an errno
        if e.errno == errno.ENOSPC or "requested and" in str(e):
            raise OutOfSpaceError(
                errno.ENOSPC, f"disk full while writing {atss_path} ({_mb(needed)})"
            ) from e
        raise OSError(f"{atss_path}: {e}") from e
    tmp.replace(atss_path)  # only a complete file gets the final name
    return n


def _mb(n_bytes: int) -> str:
    """Human-readable size: 412 kB, 106.0 MB, 3.7 GB."""
    for unit, size in (("GB", 1e9), ("MB", 1e6)):
        if n_bytes >= size:
            return f"{n_bytes / size:.1f} {unit}"
    return f"{n_bytes / 1e3:.0f} kB"


def write_atss_json(meta: AtssMeta, json_path: Path) -> None:
    json_path.write_text(json.dumps(meta.to_json(), indent=2, ensure_ascii=False), encoding="utf-8")
