#!/usr/bin/env python3
"""Run a repository command in a host-safe systemd memory cgroup.

This bootstrap launcher must run before the first Topal build. It needs
host file locks, memory accounting and process launch outside Topal.
"""

from __future__ import annotations

import argparse
import fcntl
import json
import os
import shutil
import subprocess
import sys
from contextlib import ExitStack
from itertools import count
from pathlib import Path


GIB = 1024**3
MINIMUM_BUDGET = 256 * 1024**2


def parse_size(value: str) -> int:
    suffixes = {"K": 1024, "M": 1024**2, "G": GIB, "T": 1024**4}
    normalized = value.strip().upper()
    if not normalized:
        raise ValueError("empty size")
    if normalized[-1] in suffixes:
        return int(normalized[:-1]) * suffixes[normalized[-1]]
    return int(normalized)


def memory_information(path: Path = Path("/proc/meminfo")) -> tuple[int, int]:
    values = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        name, separator, remainder = line.partition(":")
        if separator and name in {"MemTotal", "MemAvailable"}:
            values[name] = int(remainder.split()[0]) * 1024
    if set(values) != {"MemTotal", "MemAvailable"}:
        raise RuntimeError(f"{path} does not report MemTotal and MemAvailable")
    return values["MemTotal"], values["MemAvailable"]


def bounded_memory(
    requested: int, total: int, available: int, reserve: int | None = None
) -> tuple[int, int]:
    retained = reserve if reserve is not None else max(GIB, total // 5)
    safe = available - retained
    if safe < MINIMUM_BUDGET:
        raise RuntimeError(
            "insufficient available memory: "
            f"{available // 1024**2} MiB available, "
            f"{retained // 1024**2} MiB reserved"
        )
    return min(requested, safe), retained


def loaded_scopes() -> set[str]:
    # A previous scope can outlive its launcher or still be awaiting collection.
    result = subprocess.run(
        [
            "systemctl", "--user", "list-units", "--all", "--type=scope",
            "--output=json", "--no-pager", "topal-bounded-*.scope",
        ],
        stdout=subprocess.PIPE,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(f"cannot list bounded scopes (status {result.returncode})")
    units = json.loads(result.stdout)
    if not isinstance(units, list) or not all(
        isinstance(row, dict) and isinstance(row.get("unit"), str) for row in units
    ):
        raise RuntimeError("unexpected systemctl scope listing")
    return {row["unit"] for row in units}


def available_unit() -> str:
    occupied = loaded_scopes()
    for number in count(1):
        unit = f"topal-bounded-{number}"
        if f"{unit}.scope" not in occupied:
            return unit


def reserve_directory(parent: Path) -> Path:
    # Claim the name atomically, including for preparations outside the budget lock.
    parent = parent.resolve(strict=True)
    for number in count(1):
        candidate = parent / str(number)
        try:
            candidate.mkdir(mode=0o700)
        except FileExistsError:
            continue
        return candidate


def remove_scratch(path: Path, original: os.stat_result) -> None:
    try:
        current = path.lstat()
    except FileNotFoundError:
        return
    if not os.path.samestat(original, current):
        raise RuntimeError(f"scratch directory was replaced, leaving it untouched: {path}")
    shutil.rmtree(path)


def scratch_argument(argument: str, directory: Path) -> str:
    # Only an explicit path prefix is special. Never interpret command text.
    if argument == "{scratch}" or argument.startswith("{scratch}/"):
        return str(directory) + argument.removeprefix("{scratch}")
    return argument


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--memory-limit", help="requested memory cap (default 4G)")
    directories = parser.add_mutually_exclusive_group()
    directories.add_argument(
        "--reserve-dir", type=Path, metavar="PARENT",
        help="print and keep a fresh numbered directory for several steps, without launching a command",
    )
    directories.add_argument(
        "--scratch", type=Path, metavar="PARENT",
        help="use a fresh numbered TMPDIR for one command and expand {scratch} path arguments",
    )
    parser.add_argument("command", nargs=argparse.REMAINDER)
    parsed = parser.parse_args()
    if parsed.reserve_dir is not None:
        if parsed.command or parsed.memory_limit is not None:
            parser.error("--reserve-dir takes only a parent directory")
        return parsed
    if parsed.command[:1] == ["--"]:
        parsed.command = parsed.command[1:]
    if not parsed.command:
        parser.error("a command is required after --")
    return parsed


def main() -> int:
    parsed = arguments()
    if parsed.reserve_dir is not None:
        print(reserve_directory(parsed.reserve_dir))
        return 0
    requested = parse_size("4G" if parsed.memory_limit is None else parsed.memory_limit)
    if requested < 1:
        raise ValueError("--memory-limit must be positive")
    runtime_directory = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp"))
    lock_path = runtime_directory / f"topal-bounded-{os.getuid()}.lock"
    with lock_path.open("w", encoding="utf-8") as lock, ExitStack() as cleanup:
        print("bounded validation: waiting for exclusive host budget", file=sys.stderr)
        fcntl.flock(lock, fcntl.LOCK_EX)
        total, available = memory_information()
        limit, retained = bounded_memory(requested, total, available)
        unit = available_unit()
        command = parsed.command
        environment = None
        if parsed.scratch is not None:
            scratch = reserve_directory(parsed.scratch)
            cleanup.callback(remove_scratch, scratch, scratch.lstat())
            environment = dict(os.environ, TMPDIR=str(scratch))
            command = [command[0], *(scratch_argument(arg, scratch) for arg in command[1:])]
        print(
            "bounded validation: "
            f"limit={limit // 1024**2}MiB swap=0MiB "
            f"host-reserve={retained // 1024**2}MiB scope={unit}.scope",
            file=sys.stderr,
            flush=True,
        )
        completed = subprocess.run(
            [
                "systemd-run",
                "--user",
                "--scope",
                "--quiet",
                "--collect",
                f"--unit={unit}",
                "--property=MemoryAccounting=yes",
                f"--property=MemoryMax={limit}",
                "--property=MemorySwapMax=0",
                "--",
                *command,
            ],
            env=environment,
            check=False,
        )
        # Preserve the distinction before a negative subprocess result
        # becomes an ordinary exit status at the outer process boundary.
        # This describes only our direct child, never the cause of failure.
        if completed.returncode < 0:
            print(
                f"bounded validation: direct child terminated by signal {-completed.returncode}",
                file=sys.stderr,
            )
        elif completed.returncode > 0:
            print(
                f"bounded validation: direct child exited with status {completed.returncode}",
                file=sys.stderr,
            )
        return completed.returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError) as error:
        print(f"run-bounded: {error}", file=sys.stderr)
        raise SystemExit(2) from error
