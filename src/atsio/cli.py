# SPDX-FileCopyrightText: 2026 Stichting Delft Drones Initiative
#
# SPDX-License-Identifier: Apache-2.0
"""Command-line interface: ``atsio INPUT OUTPUT``.

Only argument handling and reporting live here; all work is done by the public API.
"""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

from . import (
    AtsioError,
    ConversionError,
    DirResult,
    OutOfSpaceError,
    SurveyResult,
    __version__,
    convert_ats_file,
    convert_dir_to_atss,
    convert_survey_to_atss,
)

EXIT_OK = 0  # everything converted (or already existed)
EXIT_FAILED = 1  # some files could not be converted
EXIT_USAGE = 2  # bad arguments or unusable input

log = logging.getLogger("atsio")


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="atsio",
        description="Convert Metronix ADU .ats recordings to .atss + JSON.",
        epilog=(
            "INPUT can be one .ats file, a recording folder (with .ats files and their "
            "measdoc XML), or a survey folder whose sub-folders are recordings. A recording "
            "is written to OUTPUT/<recording name>/, a single file directly into OUTPUT/.\n\n"
            "exit codes: 0 all converted, 1 some files failed, "
            "2 bad arguments or input, or the output disk is full"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("input", type=Path, metavar="INPUT", help=".ats file, recording or survey")
    p.add_argument("output", type=Path, metavar="OUTPUT", help="output folder (created if needed)")
    p.add_argument(
        "--overwrite", action="store_true", help="replace existing output (default: skip it)"
    )
    p.add_argument(
        "--no-cal",
        dest="calibration",
        action="store_false",
        help="do not embed the sensor calibration from the measdoc XML",
    )
    loud = p.add_mutually_exclusive_group()
    loud.add_argument("-v", "--verbose", action="store_true", help="show every file converted")
    loud.add_argument("-q", "--quiet", action="store_true", help="show errors only")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p


def _setup_logging(verbose: bool, quiet: bool) -> None:
    level = logging.INFO if verbose else logging.ERROR if quiet else logging.WARNING
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    log.handlers[:] = [handler]
    log.setLevel(level)
    log.propagate = False


def _kind(path: Path) -> str:
    """'file', 'recording' or 'survey'; raises FileNotFoundError when it is none of them."""
    if path.is_file():
        if path.suffix.lower() != ".ats":
            raise FileNotFoundError(f"{path} is not an .ats file")
        return "file"
    if not path.is_dir():
        raise FileNotFoundError(f"{path} does not exist")
    if any(path.glob("*.ats")):
        return "recording"
    if any(any(d.glob("*.ats")) for d in path.iterdir() if d.is_dir()):
        return "survey"
    raise FileNotFoundError(f"no .ats files in {path} or its sub-folders")


def _convert(args: argparse.Namespace) -> DirResult | SurveyResult:
    opts = {"calibration": args.calibration, "overwrite": args.overwrite}
    kind = _kind(args.input)
    if kind == "survey":
        return convert_survey_to_atss(args.input, args.output, **opts)

    out = args.output if kind == "file" else args.output / args.input.name
    try:
        if kind == "file":
            results = [convert_ats_file(args.input, out, **opts)]
        else:
            results = convert_dir_to_atss(args.input, out, **opts)
    except ConversionError as e:  # some files failed; the rest converted
        return DirResult(args.input, out, tuple(e.results), dict(e.failures))
    except OutOfSpaceError:
        raise
    except AtsioError as e:  # the single file failed
        return DirResult(args.input, out, (), {args.input: e})
    return DirResult(args.input, out, tuple(results))


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line; returns the exit code (also usable from tests and scripts)."""
    parser = _parser()
    args = parser.parse_args(argv)
    _setup_logging(args.verbose, args.quiet)

    try:
        result = _convert(args)
    except OutOfSpaceError as e:
        print(f"atsio: error: {e}; free some space or choose another OUTPUT", file=sys.stderr)
        print("atsio: files converted so far are complete; rerun to continue", file=sys.stderr)
        return EXIT_USAGE
    except (FileNotFoundError, NotADirectoryError, AtsioError) as e:
        print(f"atsio: error: {e}", file=sys.stderr)
        return EXIT_USAGE

    if not args.quiet:
        print(result.summary())
    return EXIT_OK if result.ok else EXIT_FAILED


if __name__ == "__main__":
    raise SystemExit(main())
