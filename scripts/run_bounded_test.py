#!/usr/bin/env python3
"""Test the bootstrap launcher's host calls with a private filesystem and mocks."""

from __future__ import annotations

import importlib.util
import io
import os
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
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
    def simulated_run(self, available: int, *options: str):
        # A private lock directory, fixed memory figures and no child process.
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict(os.environ, {"XDG_RUNTIME_DIR": directory}),
            patch.object(
                sys, "argv", ["run_bounded.py", "--memory-limit", "512M", *options, "--", "fixture"]
            ),
            patch.object(
                RUN_BOUNDED, "memory_information",
                return_value=(8 * RUN_BOUNDED.GIB, available),
            ),
            patch.object(RUN_BOUNDED, "loaded_scopes", return_value=set()) as scopes,
            patch.object(RUN_BOUNDED.subprocess, "run") as launch,
            patch.object(sys, "stderr", new_callable=io.StringIO) as log,
        ):
            self.scopes = scopes
            yield launch, log

    def test_refused_budget_stops_before_launch(self) -> None:
        with self.simulated_run(RUN_BOUNDED.GIB) as (launch, log):
            with self.assertRaisesRegex(RuntimeError, "insufficient available memory"):
                RUN_BOUNDED.main()
            self.scopes.assert_not_called()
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

    def test_scopes_use_lowest_available_number_and_reuse_one(self) -> None:
        with self.simulated_run(4 * RUN_BOUNDED.GIB) as (launch, log):
            self.scopes.side_effect = [
                set(), {"topal-bounded-1.scope", "topal-bounded-3.scope"}, set(),
            ]
            launch.return_value.returncode = 0
            for number in [1, 2, 1]:
                self.assertEqual(RUN_BOUNDED.main(), 0)
                self.assertIn(f"--unit=topal-bounded-{number}", launch.call_args.args[0])
            self.assertEqual(launch.call_count, 3)
            self.assertEqual(log.getvalue().count("scope=topal-bounded-1.scope"), 2)

    def test_failed_scope_lookup_does_not_launch(self) -> None:
        with self.simulated_run(4 * RUN_BOUNDED.GIB) as (launch, log):
            self.scopes.side_effect = RuntimeError("listing failed")
            with self.assertRaisesRegex(RuntimeError, "listing failed"):
                RUN_BOUNDED.main()
            launch.assert_not_called()
            self.assertNotIn("scope=", log.getvalue())

    def test_scratch_is_opt_in_and_only_expands_separate_paths(self) -> None:
        with self.simulated_run(4 * RUN_BOUNDED.GIB) as (launch, _):
            sys.argv.extend(["{scratch}/in", "x={scratch}"])
            launch.return_value.returncode = 0
            self.assertEqual(RUN_BOUNDED.main(), 0)
            self.assertEqual(launch.call_args.args[0][-3:], sys.argv[-3:])
            self.assertIsNone(launch.call_args.kwargs["env"])

        with (
            tempfile.TemporaryDirectory() as parent,
            self.simulated_run(4 * RUN_BOUNDED.GIB, "--scratch", parent) as (launch, _),
        ):
            slot = Path(parent).resolve() / "1"
            sys.argv.extend(["{scratch}", "{scratch}/two words", "x={scratch}", ";"])

            def child(command, *, check, env):
                self.assertEqual(env["TMPDIR"], str(slot))
                self.assertEqual(command[-5:], [
                    "fixture", str(slot), str(slot / "two words"), "x={scratch}", ";",
                ])
                self.assertEqual(list(slot.iterdir()), [])
                (slot / "output").write_text("only this run", encoding="utf-8")
                return RUN_BOUNDED.subprocess.CompletedProcess(command, 17)

            launch.side_effect = child
            for _ in range(2):
                self.assertEqual(RUN_BOUNDED.main(), 17)
                self.assertFalse(slot.exists())
            self.assertEqual(launch.call_count, 2)

    def test_scratch_cleanup_on_launch_error_preserves_other_paths(self) -> None:
        with (
            tempfile.TemporaryDirectory() as parent,
            self.simulated_run(4 * RUN_BOUNDED.GIB, "--scratch", parent) as (launch, _),
        ):
            first = Path(parent) / "1"
            first.mkdir()
            launch.side_effect = FileNotFoundError("missing launcher")
            with self.assertRaisesRegex(FileNotFoundError, "missing launcher"):
                RUN_BOUNDED.main()
            launch.assert_called_once()
            self.assertEqual(Path(launch.call_args.kwargs["env"]["TMPDIR"]).name, "2")
            self.assertEqual(list(Path(parent).iterdir()), [first])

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


class SlotTests(unittest.TestCase):
    def test_only_loaded_user_scope_names_matter(self) -> None:
        with patch.object(RUN_BOUNDED.subprocess, "run") as listing:
            listing.return_value.returncode = 0
            listing.return_value.stdout = (
                b'[{"unit":"topal-bounded-1.scope","description":"topal-bounded-2.scope"}]'
            )
            self.assertEqual(RUN_BOUNDED.available_unit(), "topal-bounded-2")
            args = listing.call_args.args[0]
            self.assertEqual(args[:3], ["systemctl", "--user", "list-units"])
            self.assertIn("--all", args)
            self.assertIn("topal-bounded-*.scope", args)
            listing.return_value.stdout = b'[{}]'
            with self.assertRaisesRegex(RuntimeError, "unexpected systemctl"):
                RUN_BOUNDED.available_unit()
            listing.return_value.returncode = 1
            with self.assertRaisesRegex(RuntimeError, "cannot list bounded scopes"):
                RUN_BOUNDED.available_unit()

    def test_parallel_reservations_skip_files_and_links_and_reuse_holes(self) -> None:
        with tempfile.TemporaryDirectory() as parent:
            root = Path(parent).resolve()
            (root / "1").write_text("keep", encoding="utf-8")
            (root / "3").symlink_to(root / "absent")
            with ThreadPoolExecutor(max_workers=4) as executor:
                paths = list(executor.map(RUN_BOUNDED.reserve_directory, [root] * 4))
            self.assertEqual({p.name for p in paths}, {"2", "4", "5", "6"})
            self.assertTrue(all(p.stat().st_mode & 0o077 == 0 for p in paths))
            (root / "2").rmdir()
            self.assertEqual(RUN_BOUNDED.reserve_directory(root), root / "2")
            self.assertEqual((root / "1").read_text(encoding="utf-8"), "keep")
            self.assertTrue((root / "3").is_symlink())

    def test_reserve_dir_keeps_workspace_without_launching(self) -> None:
        with (
            tempfile.TemporaryDirectory() as parent,
            patch.object(sys, "argv", ["run_bounded.py", "--reserve-dir", parent]),
            patch.object(sys, "stdout", new_callable=io.StringIO) as output,
            patch.object(sys, "stderr", new_callable=io.StringIO),
            patch.object(RUN_BOUNDED.subprocess, "run") as launch,
        ):
            self.assertEqual(RUN_BOUNDED.main(), 0)
            slot = Path(parent).resolve() / "1"
            self.assertEqual(output.getvalue(), f"{slot}\n")
            self.assertTrue(slot.is_dir())
            sys.argv.extend(["--", "fixture"])
            with self.assertRaises(SystemExit):
                RUN_BOUNDED.main()
            launch.assert_not_called()

    def test_replaced_directory_is_left_alone(self) -> None:
        with tempfile.TemporaryDirectory() as parent:
            slot = RUN_BOUNDED.reserve_directory(Path(parent))
            original = slot.stat()
            slot.rename(slot.with_name("saved"))
            slot.mkdir()
            with self.assertRaisesRegex(RuntimeError, "replaced"):
                RUN_BOUNDED.remove_scratch(slot, original)
            self.assertTrue(slot.is_dir())


class SizeTests(unittest.TestCase):
    def test_binary_suffixes_are_supported(self) -> None:
        self.assertEqual(RUN_BOUNDED.parse_size("4G"), 4 * RUN_BOUNDED.GIB)
        self.assertEqual(RUN_BOUNDED.parse_size("512m"), 512 * 1024**2)


if __name__ == "__main__":
    unittest.main()
