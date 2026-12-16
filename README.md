<!--
SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative

SPDX-License-Identifier: Apache-2.0
-->

# atsio

Turn Metronix `.ats` recordings into `.atss` files, using nothing but Python.

[![CI](https://github.com/Delft-Drone-Initiative/ddi-ats-to-atss-conversion-tool/actions/workflows/ci.yml/badge.svg)](https://github.com/Delft-Drone-Initiative/ddi-ats-to-atss-conversion-tool/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
![Python](https://img.shields.io/badge/python-3.12%2B-blue)

Metronix data loggers, such as the ADU-08e, save their measurements as `.ats` files:
a binary format most tools can't read directly. atsio converts each channel into the
open `.atss` format: a raw data file plus a readable JSON file with the channel's
metadata and sensor calibration.

The output follows the layout and JSON structure used by
[MTHotel](https://github.com/bfrmtx/MTHotel), so it works with MTHotel and other tools
that read `.atss`.

> **Status:** early development (0.1.0). The command line and the Python API may still
> change between versions.

## Why use it?

- **Easy to install.** Pure Python with NumPy as the only dependency; nothing to compile.
- **Whole surveys at once.** Point it at one file, one recording, or a folder of recordings.
- **Safe.** Truncated or unreadable files are reported and skipped, never written half;
  a full disk stops the run with a clear message, and a rerun continues where it stopped.
- **Two ways to use it.** A command-line tool, and a Python library for your own scripts.

## Install

atsio is not on PyPI; install it by cloning this repository. You need
[git](https://git-scm.com/) and [uv](https://docs.astral.sh/uv/getting-started/installation/);
uv fetches Python 3.12 or newer by itself if needed.

```bash
git clone https://github.com/Delft-Drone-Initiative/ddi-ats-to-atss-conversion-tool.git
cd ddi-ats-to-atss-conversion-tool
uv sync
```

See [INSTALL.md](INSTALL.md) for installing `atsio` as a command available everywhere,
using it as a library in another project, updating, and troubleshooting.

## Command line

```bash
uv run atsio INPUT OUTPUT
```

`INPUT` can be:

| INPUT | Output goes to |
| --- | --- |
| one `.ats` file | `OUTPUT/` |
| a recording folder (`.ats` files + measdoc XML) | `OUTPUT/<recording name>/` |
| a survey folder whose sub-folders are recordings | `OUTPUT/<recording name>/` for each |

Options:

| Option | Meaning |
| --- | --- |
| `--overwrite` | replace existing output (default: skip files that are already converted) |
| `--no-cal` | do not embed the sensor calibration from the measdoc XML |
| `-v`, `--verbose` | show every file converted |
| `-q`, `--quiet` | show errors only |
| `--version` | print the version |

Exit codes: `0` everything converted, `1` some files failed (the rest are converted),
`2` bad arguments or input, or the output disk is full.

Example:

```console
$ uv run atsio ~/surveys/site01 ~/atss/site01
meas_2026-01-01_10-00-00: 5 converted, 0 skipped, 0 failed -> /home/me/atss/site01/meas_2026-01-01_10-00-00
meas_2026-01-01_11-00-00: 5 converted, 0 skipped, 0 failed -> /home/me/atss/site01/meas_2026-01-01_11-00-00
total: 10 converted, 0 skipped, 0 failed files, 0 failed folders in 2 folder(s)
```

## Python library

```python
import atsio

# a whole survey, one recording, or one file
survey = atsio.convert_survey_to_atss("surveys/site01", "atss/site01")
print(survey.summary())

try:
    results = atsio.convert_dir_to_atss("surveys/site01/meas_2026-01-01_10-00-00", "atss/rec")
except atsio.ConversionError as e:  # some files failed; e.results holds the ones that worked
    print(e.failures)

result = atsio.convert_ats_file(
    "rec/101_V01_C02_R000_THx_BH_524288H.ats", "atss/", calibration=False
)
print(result.atss, result.json, result.meta.units)

# read without converting
header = atsio.read_ats_header("rec/101_V01_C02_R000_THx_BH_524288H.ats")
calibration = atsio.read_calibration("rec/101_V01_C02_R000_THx_BH_524288H.ats")
```

Every error atsio raises is a subclass of `atsio.AtsioError`. The public API is the
set of names in `atsio.__all__`; modules starting with `_` are internal.

## Output

For each channel atsio writes two files, named the MTHotel way, for example
`101_ADU-08e_C002_THx_524288Hz.atss` and `.json`:

- **`.atss`**: the samples as little-endian 64-bit floats, no header. Electric channels
  are in mV/km when the dipole length is known (otherwise mV), magnetic channels in mV.
- **`.json`**: date, position, azimuth, tilt, probe resistance, units, filter settings,
  and the sensor calibration table (frequency, amplitude in mV/nT, phase in degrees)
  taken from the recording's measdoc XML.

The `.atss` output is about twice the size of the `.ats` input.

## Limitations

- Tested with ADU-08e recordings. Other ADU systems are recognised from the header but
  have not been tested with real data yet; reports and sample files are welcome.
- Only whole `.ats` files are converted. Sliced or truncated files (where the data size
  does not match the sample count in the header) are reported as errors and skipped.
- Calibration is read only from the measdoc XML next to the `.ats` files. Without the
  XML the channel is still converted, with an empty calibration table.
- Conversion is one way: atsio does not write `.ats` files.

## Testing

```bash
uv run pytest
```

The tests run on synthetic recordings generated on the fly (`tests/synthetic.py`), so no
real data is needed. To check the conversion of your own recordings, add
`--data=/path/to/recording` (written with `=`).

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and our
[Code of Conduct](CODE_OF_CONDUCT.md).

## Security

Please report vulnerabilities privately, see [SECURITY.md](SECURITY.md).

## License and credits

Licensed under the Apache License, version 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

The `.atss` layout, file naming and metadata conventions follow
[MTHotel](https://github.com/bfrmtx/MTHotel) by Bernhard Friedrichs. atsio is an
independent Python implementation and is not affiliated with Metronix.
