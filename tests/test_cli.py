# SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative
#
# SPDX-License-Identifier: Apache-2.0
"""Command-line tests: ``atsio INPUT OUTPUT`` on synthetic recordings.

These call ``atsio.cli.main(argv)`` directly (fast, and pytest sees the output),
plus two subprocess runs to check that ``python -m atsio`` and the ``atsio``
command really start. They always use tests/synthetic.py, never --data.
"""

import json
import subprocess
import sys
from importlib.metadata import entry_points

import pytest
from synthetic import RECORDINGS, make_recording, make_survey

import atsio
from atsio.cli import EXIT_FAILED, EXIT_OK, EXIT_USAGE, main

N_CHANNELS = 5  # each synthetic recording has Ex, Ey, Hx, Hy, Hz


# ============================================================================ fixtures


@pytest.fixture
def recording(tmp_path):
    """One synthetic recording folder (5 .ats files + measdoc XML)."""
    return make_recording(tmp_path / "in", RECORDINGS[0])


@pytest.fixture
def survey(tmp_path):
    """A survey folder holding both synthetic recordings."""
    folder = tmp_path / "survey"
    make_survey(folder)
    return folder


@pytest.fixture
def out(tmp_path):
    return tmp_path / "out"


def run(*args) -> int:
    return main([str(a) for a in args])


# ============================================================================ arguments


def test_version(capsys):
    with pytest.raises(SystemExit) as e:
        run("--version")
    assert e.value.code == EXIT_OK
    assert capsys.readouterr().out.strip() == f"atsio {atsio.__version__}"


def test_help_lists_exit_codes(capsys):
    with pytest.raises(SystemExit) as e:
        run("--help")
    assert e.value.code == EXIT_OK
    text = capsys.readouterr().out
    assert "INPUT" in text and "OUTPUT" in text and "exit codes" in text


@pytest.mark.parametrize(
    "args",
    [
        [],  # no arguments
        ["only-input"],  # OUTPUT missing
        ["in", "out", "--no-such-option"],
        ["in", "out", "-v", "-q"],  # mutually exclusive
    ],
    ids=["none", "no-output", "unknown-option", "verbose-and-quiet"],
)
def test_bad_arguments_exit_2(args, capsys):
    with pytest.raises(SystemExit) as e:
        run(*args)
    assert e.value.code == EXIT_USAGE
    assert "usage: atsio" in capsys.readouterr().err


# ============================================================================ unusable input


def test_missing_input(tmp_path, out, capsys):
    assert run(tmp_path / "nope", out) == EXIT_USAGE
    assert "does not exist" in capsys.readouterr().err
    assert not out.exists()


def test_input_not_an_ats_file(tmp_path, out, capsys):
    txt = tmp_path / "notes.txt"
    txt.write_text("hello")
    assert run(txt, out) == EXIT_USAGE
    assert "not an .ats file" in capsys.readouterr().err


def test_folder_without_ats_files(tmp_path, out, capsys):
    (tmp_path / "empty" / "sub").mkdir(parents=True)
    assert run(tmp_path / "empty", out) == EXIT_USAGE
    assert "no .ats files" in capsys.readouterr().err


# ============================================================================ conversions


def test_recording_goes_to_output_slash_name(recording, out, capsys):
    assert run(recording, out) == EXIT_OK
    target = out / recording.name
    assert len(list(target.glob("*.atss"))) == N_CHANNELS
    assert len(list(target.glob("*.json"))) == N_CHANNELS
    assert f"{N_CHANNELS} converted, 0 skipped, 0 failed" in capsys.readouterr().out


def test_single_file_goes_directly_into_output(recording, out):
    ats = sorted(recording.glob("*.ats"))[0]
    assert run(ats, out) == EXIT_OK
    assert len(list(out.glob("*.atss"))) == 1
    assert len(list(out.glob("*.json"))) == 1


def test_survey_converts_every_recording(survey, out, capsys):
    assert run(survey, out) == EXIT_OK
    for rec in RECORDINGS:
        assert len(list((out / rec.name).glob("*.atss"))) == N_CHANNELS
    assert "total:" in capsys.readouterr().out


def test_existing_output_is_skipped_unless_overwrite(recording, out, capsys):
    run(recording, out)
    capsys.readouterr()

    assert run(recording, out) == EXIT_OK
    assert f"0 converted, {N_CHANNELS} skipped" in capsys.readouterr().out

    assert run(recording, out, "--overwrite") == EXIT_OK
    assert f"{N_CHANNELS} converted, 0 skipped" in capsys.readouterr().out


def _calibrations(folder):
    return [json.loads(p.read_text())["sensor_calibration"] for p in sorted(folder.glob("*.json"))]


def test_calibration_embedded_by_default(recording, out):
    run(recording, out)
    coils = [c for c in _calibrations(out / recording.name) if c["f"]]
    assert len(coils) == 3, "Hx, Hy, Hz carry a calibration table"


def test_no_cal_leaves_tables_empty(recording, out):
    run(recording, out, "--no-cal")
    cals = _calibrations(out / recording.name)
    assert len(cals) == N_CHANNELS
    assert all(c["f"] == [] and c["a"] == [] and c["p"] == [] for c in cals)


# ============================================================================ failures


def test_broken_file_gives_exit_1_and_converts_the_rest(recording, out, capsys):
    broken = sorted(recording.glob("*.ats"))[0]
    broken.write_bytes(b"\0" * 100)  # shorter than the 1024-byte header

    assert run(recording, out) == EXIT_FAILED
    captured = capsys.readouterr()
    assert f"{N_CHANNELS - 1} converted, 0 skipped, 1 failed" in captured.out
    assert broken.name in captured.err
    assert len(list((out / recording.name).glob("*.atss"))) == N_CHANNELS - 1


def test_broken_single_file_gives_exit_1(tmp_path, out, capsys):
    broken = tmp_path / "broken.ats"
    broken.write_bytes(b"\0" * 100)
    assert run(broken, out) == EXIT_FAILED
    assert "1 failed" in capsys.readouterr().out


# ============================================================================ output level


def test_quiet_prints_nothing_on_success(recording, out, capsys):
    assert run(recording, out, "-q") == EXIT_OK
    captured = capsys.readouterr()
    assert captured.out == "" and captured.err == ""


def test_quiet_still_shows_errors(recording, out, capsys):
    sorted(recording.glob("*.ats"))[0].write_bytes(b"\0" * 100)
    assert run(recording, out, "-q") == EXIT_FAILED
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "ERROR" in captured.err


def test_verbose_shows_every_file(recording, out, capsys):
    assert run(recording, out, "-v") == EXIT_OK
    err = capsys.readouterr().err
    assert err.count("INFO:") >= N_CHANNELS
    for ats in recording.glob("*.ats"):
        assert ats.name in err


# ============================================================================ entry points


def test_atsio_command_is_registered():
    (ep,) = [e for e in entry_points(group="console_scripts") if e.name == "atsio"]
    assert ep.value == "atsio.cli:main"


def test_python_dash_m_atsio(recording, out):
    """``python -m atsio`` runs in a fresh process with the right exit code."""
    done = subprocess.run(
        [sys.executable, "-m", "atsio", str(recording), str(out)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert done.returncode == EXIT_OK, done.stderr
    assert f"{N_CHANNELS} converted" in done.stdout


def test_python_dash_m_atsio_usage_error():
    done = subprocess.run(
        [sys.executable, "-m", "atsio"], capture_output=True, text=True, timeout=60
    )
    assert done.returncode == EXIT_USAGE
    assert "usage: atsio" in done.stderr
