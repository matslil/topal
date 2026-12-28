#!/usr/bin/env python3
"""Unit tests for host-safe validation memory budgeting."""

from __future__ import annotations

import importlib.util
import io
import os
import sys
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch


MODULE_PATH = Path(__file__).with_name("run_bounded.py")
SPEC = importlib.util.spec_from_file_location("run_bounded", MODULE_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"cannot load {MODULE_PATH}")
RUN_BOUNDED = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = RUN_BOUNDED
SPEC.loader.exec_module(RUN_BOUNDED)


class MemoryBudgetTests(unittest.TestCase):
    @contextmanager
    def simulated_run(self, available: int):
        # A private lock directory, fixed memory figures and no child process.
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict(os.environ, {"XDG_RUNTIME_DIR": directory}),
            patch.object(
                sys, "argv", ["run_bounded.py", "--memory-limit", "512M", "--", "fixture"]
            ),
            patch.object(
                RUN_BOUNDED, "memory_information",
                return_value=(8 * RUN_BOUNDED.GIB, available),
            ),
            patch.object(RUN_BOUNDED.subprocess, "run") as launch,
            patch.object(sys, "stderr", new_callable=io.StringIO) as log,
        ):
            yield launch, log

    def test_refused_budget_stops_before_launch(self) -> None:
        with self.simulated_run(RUN_BOUNDED.GIB) as (launch, log):
            with self.assertRaisesRegex(RuntimeError, "insufficient available memory"):
                RUN_BOUNDED.main()
            launch.assert_not_called()
            self.assertNotIn("scope=", log.getvalue())

    def test_budget_message_can_precede_a_failed_launch(self) -> None:
        with self.simulated_run(4 * RUN_BOUNDED.GIB) as (launch, log):
            launch.side_effect = FileNotFoundError("fixture launcher unavailable")
            with self.assertRaisesRegex(FileNotFoundError, "fixture launcher unavailable"):
                RUN_BOUNDED.main()
            launch.assert_called_once()
            self.assertIn("scope=", log.getvalue())
            self.assertNotIn("fixture", log.getvalue())
            self.assertNotIn("direct child", log.getvalue())

    def test_child_result_survives_exit_status_conversion(self) -> None:
        # These two values have the same low byte. Simulate both without
        # starting or signalling any process. A successful child stays quiet.
        for result, expected in [
            (-15, "bounded validation: direct child terminated by signal 15"),
            (241, "bounded validation: direct child exited with status 241"),
            (0, None),
        ]:
            with (
                self.subTest(result=result),
                self.simulated_run(4 * RUN_BOUNDED.GIB) as (launch, log),
            ):
                launch.return_value.returncode = result
                self.assertEqual(RUN_BOUNDED.main(), result)
                launch.assert_called_once()
                lines = [line for line in log.getvalue().splitlines() if "direct child" in line]
                self.assertEqual(lines, [] if expected is None else [expected])
                self.assertNotIn("fixture", log.getvalue())

    def test_budget_message_identifies_only_the_selected_scope(self) -> None:
        with self.simulated_run(4 * RUN_BOUNDED.GIB) as (launch, log):
            launch.return_value.returncode = 17
            self.assertEqual(RUN_BOUNDED.main(), 17)
        launch.assert_called_once()
        command = launch.call_args.args[0]
        (unit,) = [arg.removeprefix("--unit=") for arg in command if arg.startswith("--unit=")]
        self.assertIn(f"scope={unit}.scope", log.getvalue())
        self.assertNotIn("fixture", log.getvalue())
        self.assertIn("--property=MemoryMax=536870912", command)
        self.assertIn("--property=MemorySwapMax=0", command)

    def test_requested_limit_is_retained_when_host_has_headroom(self) -> None:
        self.assertEqual(
            RUN_BOUNDED.bounded_memory(
                4 * RUN_BOUNDED.GIB,
                16 * RUN_BOUNDED.GIB,
                12 * RUN_BOUNDED.GIB,
            ),
            (4 * RUN_BOUNDED.GIB, 16 * RUN_BOUNDED.GIB // 5),
        )

    def test_limit_shrinks_to_preserve_host_reserve(self) -> None:
        limit, reserve = RUN_BOUNDED.bounded_memory(
            4 * RUN_BOUNDED.GIB,
            8 * RUN_BOUNDED.GIB,
            3 * RUN_BOUNDED.GIB,
        )
        self.assertEqual(reserve, 8 * RUN_BOUNDED.GIB // 5)
        self.assertEqual(limit, 3 * RUN_BOUNDED.GIB - reserve)

    def test_command_is_refused_when_reserve_cannot_be_preserved(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "insufficient available memory"):
            RUN_BOUNDED.bounded_memory(
                4 * RUN_BOUNDED.GIB,
                8 * RUN_BOUNDED.GIB,
                RUN_BOUNDED.GIB,
            )

    def test_meminfo_requires_total_and_available_memory(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "meminfo"
            path.write_text("MemTotal: 8192 kB\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "MemTotal and MemAvailable"):
                RUN_BOUNDED.memory_information(path)


class SizeTests(unittest.TestCase):
    def test_binary_suffixes_are_supported(self) -> None:
        self.assertEqual(RUN_BOUNDED.parse_size("4G"), 4 * RUN_BOUNDED.GIB)
        self.assertEqual(RUN_BOUNDED.parse_size("512m"), 512 * 1024**2)


if __name__ == "__main__":
    unittest.main()
