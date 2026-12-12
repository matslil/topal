"""TK-FIRMWARE-FILE-001. Check file contents on fixed, first-party trees."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_compiled_policy import BOARD_SHA256, HostedComparison, fixed_board_bytes
from test_device_tree import (
    BOARD, CACHE, CLOSE, END, NOP, SOURCE, blob, board_fields, cells, decimal, display, node, prop,
)


def file_bytes(size, part):
    return "FileBytes " + display((size, part))


class FileFixture(unittest.TestCase):
    def test_board_identity(self):
        # Compare as data only. No compiler output becomes Topal source.
        dtc = shutil.which(os.environ.get("DTC", "dtc"))
        self.assertIsNotNone(dtc, "install dtc or point DTC to it")
        expected = fixed_board_bytes(board_fields(), BOARD_SHA256)
        CACHE.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=CACHE, prefix="file-board-") as work:
            output = Path(work) / "board.dtb"
            subprocess.run(
                [dtc, "-I", "dts", "-O", "dtb", "-V", "17", "-H", "epapr", "-o", output, BOARD],
                check=True, timeout=10,
            )
            self.assertEqual(output.read_bytes(), expected)


class FirmwareFiles(HostedComparison):
    def test_component_limits(self):
        # A 255-byte component is admissible but absent on this tree.
        self.compare(SOURCE, f"""
decoded is decode-input "{decimal(blob())}"
parts : List List Int is Empty
empty : List Int is Empty
limit is literal "{"a" * 255}"
(
  firmware-lookup (decoded, parts append empty),
  firmware-lookup (decoded, parts append (literal ".")),
  firmware-lookup (decoded, parts append (literal "..")),
  firmware-lookup (decoded, parts append (literal "ab/c")),
  firmware-lookup (decoded, parts append ((literal "ab") append 0)),
  firmware-lookup (decoded, parts append (empty append -1)),
  firmware-lookup (decoded, parts append (empty append 256)),
  firmware-lookup (decoded, parts append limit),
  firmware-lookup (decoded, parts append (limit append 97))
)
""", "(" + ", ".join(["TreeInvalidName"] * 7 + ["TreeMissing", "TreeInvalidName"]) + ")")

    def test_path_failures(self):
        # A sibling and a property can have the same spelling in a DTB.
        block = node() + prop(b"x") + prop(b"data", 4) + node(b"bus") + CLOSE
        tree = blob(block + node(b"port@2") + CLOSE + CLOSE + END, b"bus\0data\0")
        self.compare(SOURCE, f"""
decoded is decode-input "{decimal(tree)}"
parts : List List Int is Empty
collision is parts append (literal "bus")
regular is parts append (literal "data")
absent is parts append (literal "unknown")
(
  firmware-lookup (decode-input "123", parts),
  firmware-lookup (decoded, collision),
  firmware-lookup (decoded, collision append (literal "data")),
  firmware-lookup (decoded, regular append (literal "bus")),
  firmware-lookup (decoded, absent append (literal "data")),
  firmware-lookup (decoded, absent append (literal ".")),
  firmware-lookup (decoded, parts append (literal "Data")),
  firmware-lookup (decoded, parts append (literal "port")),
  firmware-lookup (decoded, parts append (literal "port@2"))
)
""", "(TreeUnavailable, TreeConflict, TreeConflict, TreeNotDirectory, TreeMissing, "
             "TreeMissing, TreeMissing, TreeMissing, TreeDirectory 52)")

    def test_board_properties(self):
        tree = fixed_board_bytes(board_fields(), BOARD_SHA256)
        self.compare(SOURCE, f"""
decoded is decode-input "{decimal(tree)}"
parts : List List Int is Empty
bus is parts append (literal "bus@1000")
uart is bus append (literal "serial@8")
serial-data is firmware-lookup (decoded, uart append (literal "topal,data"))
serial-reg is firmware-lookup (decoded, uart append (literal "reg"))
bus-reg is firmware-lookup (decoded, bus append (literal "reg"))
alias is firmware-lookup (decoded, (parts append (literal "aliases")) append (literal "serial0"))
ids is firmware-lookup (decoded, parts append (literal "compatible"))
(
  firmware-lookup (decoded, uart),
  firmware-read (serial-data, 0, 3),
  firmware-read (serial-data, 1, 1),
  firmware-read (serial-reg, 0, 100),
  firmware-read (bus-reg, 0, 100),
  firmware-read (alias, 0, 100),
  firmware-read (ids, 0, 100)
)
""", "(" + ", ".join([
            "TreeDirectory 252", file_bytes(3, b"\0\xff\x80"), file_bytes(3, b"\xff"),
            file_bytes(8, cells(8, 8)), file_bytes(12, cells(0, 0x1000, 0x100)),
            file_bytes(19, b"/bus@1000/serial@8\0"), file_bytes(25, b"topal,x86-test\0topal,lab\0"),
        ]) + ")")

    def test_intervals(self):
        data = b"\0\xff\x80\0"
        spans = [(0, 0), (0, 2), (2, 2), (1, 99), (4, 1), (5, 1),
                 (2**64, 1), (3, 2**64), (-1, 1), (0, -1)]
        calls = [f"firmware-read (item, {pos}, {count})" for pos, count in spans]
        expected = [
            "InvalidInterval" if pos < 0 or count < 0 else file_bytes(len(data), data[pos:pos + count])
            for pos, count in spans
        ]
        self.compare(SOURCE, f"""
payload : List Int is {display(data)}
item is TreeProperty (12, literal "data", payload)
({", ".join(calls)})
""", "(" + ", ".join(expected) + ")")

    def test_present_and_missing(self):
        # The first NOP puts the root at byte 4. One property has no
        # bytes, one has a single zero and a third is absent.
        tree = blob(NOP + node() + prop(b"") + prop(b"\0", 5) + CLOSE + END, b"flag\0zero\0")
        self.compare(SOURCE, f"""
decoded is decode-input "{decimal(tree)}"
components : List List Int is Empty
top is firmware-lookup (decoded, components)
flag is firmware-lookup (decoded, components append (literal "flag"))
zero is firmware-lookup (decoded, components append (literal "zero"))
missing is firmware-lookup (decoded, components append (literal "unset"))
(
  top, flag, missing, firmware-read (flag, 0, 1),
  firmware-read (zero, 0, 1), firmware-read (missing, 0, 1),
  firmware-read (top, 0, 1)
)
""", "(TreeDirectory 4, TreeProperty " + display((4, b"flag", b"")) +
             ", TreeMissing, " + file_bytes(0, b"") + ", " + file_bytes(1, b"\0") +
             ", NotProperty, NotProperty)")


if __name__ == "__main__":
    unittest.main()
