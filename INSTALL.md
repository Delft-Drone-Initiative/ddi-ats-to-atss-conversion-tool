<!--
SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative

SPDX-License-Identifier: Apache-2.0
-->

# Installing atsio

atsio is installed by cloning this repository. It is not on PyPI, so
`pip install atsio` does not work.

You need:

- [git](https://git-scm.com/)
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
  (`curl -LsSf https://astral.sh/uv/install.sh | sh`, or `sudo dnf install uv` on Fedora)

uv downloads a suitable Python (3.12 or newer) by itself if you don't have one.

## 1. Clone

```bash
git clone https://github.com/Delft-Drone-Initiative/ddi-ats-to-atss-conversion-tool.git
cd ddi-ats-to-atss-conversion-tool
uv sync
```

`uv sync` creates a `.venv` folder with atsio and everything it needs. Nothing is
installed outside the cloned folder.

To use a released version instead of the latest code, check out its tag first
(see the repository's *Releases* page for the available versions):

```bash
git checkout v0.1.0
uv sync
```

## 2. Use it

Pick one of the three ways below.

### a. From the clone, with `uv run` (no install)

```bash
uv run atsio /path/to/recordings /path/to/output
```

Run this from inside the cloned folder. Good for occasional use.
`uv run python -m atsio ...` does the same.

### b. As a command available everywhere

```bash
uv tool install -e .
atsio /path/to/recordings /path/to/output      # from any folder
```

`-e` (editable) links the command to your clone, so after a `git pull` the
command uses the new code straight away. Remove it with `uv tool uninstall atsio`.

### c. As a library in another project

From inside **your** project, point uv at the clone:

```bash
uv add --editable /path/to/ddi-ats-to-atss-conversion-tool
```

or in a plain virtual environment:

```bash
pip install -e /path/to/ddi-ats-to-atss-conversion-tool
```

Then:

```python
import atsio

result = atsio.convert_survey_to_atss("/path/to/recordings", "/path/to/output")
print(result.summary())
```

### Command-line options

```text
atsio INPUT OUTPUT [--overwrite] [--no-cal] [-v | -q] [--version]
```

| | |
| --- | --- |
| `INPUT` | one `.ats` file, a recording folder (`.ats` files + measdoc XML), or a survey folder whose sub-folders are recordings |
| `OUTPUT` | output folder, created if needed; a recording goes to `OUTPUT/<recording name>/` |
| `--overwrite` | replace existing output (default: skip files that are already converted) |
| `--no-cal` | do not embed the sensor calibration from the measdoc XML |
| `-v` / `-q` | show every file / show errors only |

Exit codes: `0` everything converted, `1` some files failed (the rest are
converted), `2` bad arguments or input, or the output disk is full.
`atsio --help` shows the same.

### Disk space

The `.atss` output stores 8-byte samples, so it is about **twice the size** of the
`.ats` input. A 524 kHz recording is roughly 0.5 GB per channel set.

atsio checks the free space before each file and stops with a clear message when the
disk is full; files converted so far are complete, so rerun the same command to
continue. On Fedora, `/tmp` is a small RAM disk: write large output to your home
folder or an external drive instead.

## 3. Update

```bash
cd ddi-ats-to-atss-conversion-tool
git pull
uv sync
```

With options **b** and **c** (editable) nothing else is needed.

## 4. Check that it works on your data

```bash
uv run pytest --data=/path/to/recording -v
```

This converts your recording into a temporary folder and checks the output.
Write `--data=` with an `=`. Without `--data` the tests use generated synthetic
recordings, so no real data is needed.
See [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow.

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `git: command not found` | `sudo dnf install git` (Fedora), `sudo apt install git` (Debian/Ubuntu) |
| `uv: command not found` | Install uv (see top), then open a new terminal |
| `atsio: command not found` after `uv tool install` | Run `uv tool update-shell` and open a new terminal |
| Clone asks for a password | Check the URL; the repository is public, so cloning needs no account |
| `uv run` warns that `VIRTUAL_ENV` does not match | Another virtual environment is active: run `deactivate`, then retry |
| `Failed to spawn: atsio` or `pytest` | The `.venv` is stale (e.g. copied or moved): `rm -rf .venv && uv sync` |
| `No space left on device` / exit code 2 | Free space or choose another `OUTPUT`, then rerun (see *Disk space*) |
| Errors after `git pull` | Run `uv sync` again; dependencies may have changed |
