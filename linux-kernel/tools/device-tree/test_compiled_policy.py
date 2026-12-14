"""Compare Topal wire checks and driver decisions on hosted x86-64."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_device_tree import (
    CLOSE, END, SOURCE, FixedClockCases, ReferenceCases, RegisterCases, Some, WireCases,
    ancestry_fields, blob, board_fields, cells, clock_fields, clock_rows, compatible_cases, cycle_fields,
    decimal, display, expected_report, invalid_headers, node, prop, provider_fields, reserve,
    shared_clock_fields, status_cases,
)
from test_provider_graph import GRAPH, expected as graph_rows


KERNEL = Path(__file__).resolve().parents[2]
ROOT = KERNEL.parent
POLICY = KERNEL / "kernel/firmware/provider-policy.t"
CACHE = KERNEL / ".cache/x86_64"
TOPAL = ROOT / "target/debug/topal"
TOPALC = ROOT / "target/debug/topalc"
TARGET = "x86_64-unknown-linux-gnu"
STATES = "unchecked disabled waiting ready failed retiring cycle expired".split()
RESOLVED = (
    "ObserveProvider", "DisabledProvider", "Defer", "AcquisitionCandidate",
    "ProviderFailed", "ProviderRetiring", "DependencyCycle", "WaitExpired",
)
BOARD_SHA256 = "163f911bc80eb05f2ef9bf1dc2989e2bb9f43a9ca447643456f3e01cf7072324"
SHARED_CLOCK_SHA256 = "6287994027869b634b9c88f4aeb55376c7d139eddebb4fb475d3b6ede758334f"


def example_call(text):
    # Only for the reviewed synthetic records below. External data belongs
    # in an input file for the interpreter, even if it matches this alphabet.
    if re.fullmatch(r"[a-z0-9 \n-]*", text) is None:
        raise ValueError("unexpected character in fixed example")
    return f'solve "{text}"'


class HostedComparison(unittest.TestCase):
    show_stages = False

    def checked(self, stage):
        # A stopped test may never reach its final assertion. Only use
        # fixed stage labels here, never a command, input or tool output.
        if self.show_stages:
            print(f"[checked {stage}] ", end="", flush=True)

    def output(self, command, source=""):
        result = subprocess.run(
            command, cwd=ROOT, input=source.encode(), capture_output=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        self.assertEqual(result.stderr, b"")
        return result.stdout

    def compare(self, module, expression, answer):
        source = module.read_text(encoding="utf-8") + f"\n{expression}\n"
        expected = (answer + "\n").encode()
        self.assertEqual(self.output([TOPAL], source), expected)
        self.checked("interpreter result")
        CACHE.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=CACHE, prefix="hosted-policy-") as work:
            app = Path(work) / module.name
            self.run_profiles(app, source, [], expected)

    def compiler_command(self, level, output, source):
        return [TOPALC, f"-O{level}", "--target", TARGET, "-o", output, source]

    def run_profiles(self, source, text, dependencies, expected):
        data = text.encode("utf-8")
        source_digest = hashlib.sha256(data).hexdigest()
        source.write_bytes(data)
        for level in (0, 2):
            # A subTest can continue to the next build after a failure.
            try:
                output = source.with_name(f"{source.stem}-O{level}")
                self.assertEqual(self.output(self.compiler_command(level, output, source)), b"")
                self.checked(f"-O{level} build")
                self.check_output(output, source_digest, dependencies, level, expected)
            except Exception as error:
                error.add_note(f"hosted comparison stopped at -O{level}")
                raise

    def check_output(self, output, source_digest, dependencies, level, expected):
        # TOPAL-COMPILER-ARTIFACT-001. The local compiler validates its
        # manifest on emission. Bind that fresh record to this comparison.
        metadata = json.loads(Path(f"{output}.topal.json").read_bytes())
        self.assertEqual(metadata["schema"], "topal.native-artifact/1")
        self.assertEqual(metadata["target_triple"], TARGET)
        self.assertIs(type(metadata["optimization"]), int)
        self.assertEqual(metadata["optimization"], level)
        self.assertEqual(metadata["source_sha256"], source_digest)
        self.assertEqual(metadata["dependencies"], dependencies)
        with output.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        self.assertEqual(metadata["native_slices"], [{"kind": "executable", "sha256": digest}])
        self.checked(f"-O{level} artifact")
        self.assertEqual(self.output([output]), expected)
        self.checked(f"-O{level} result")

    def check_row(self, inputs, decisions):
        calls = ",\n  ".join(example_call(text) for text in inputs)
        self.compare(self.module, f"(\n  {calls}\n)", "(" + ", ".join(decisions) + ")")


class BytesComparison(HostedComparison):
    def bind_bytes(self, index, data, bindings):
        # Only the constant wire fixtures defined in these tests become
        # source literals. Use short typed chunks to limit constructor depth.
        self.assertIs(type(data), bytes)
        parts = []
        for offset in range(0, max(1, len(data)), 12):
            name = f"chunk{index}x{offset}"
            chunk = display(data[offset:offset + 12])
            bindings.append(f"{name} : List Int is {chunk}")
            parts.append(name)
        name = f"sample{index}"
        bindings.append(f"{name} : List Int is " + " concat ".join(parts))
        return name

    def check_bytes(self, cases, expression):
        for start in range(0, len(cases), 4):
            batch = cases[start:start + 4]
            bindings, calls, expected = [], [], []
            for index, (_, data, answer) in enumerate(batch):
                name = self.bind_bytes(index, data, bindings)
                calls.append(expression(name, len(data)))
                expected.append(answer)
            with self.subTest(fixtures=[label for label, _, _ in batch]):
                if len(calls) == 1:
                    self.compare(SOURCE, "\n".join(bindings + calls), display(expected[0]))
                else:
                    self.compare(SOURCE, "\n".join(bindings + ["(" + ", ".join(calls) + ")"]),
                                 display(tuple(expected)))


class CompiledTree(WireCases, BytesComparison):
    """Compare every field of a complete tree, or None on rejection."""

    def check_tree(self, data, *, cpu=0, ranges=(), nodes=None, properties=()):
        if nodes is None:
            nodes = [(0, -1, b"")]
        tree = Some((cpu, list(ranges), nodes, list(properties)))
        self.check_bytes([("valid tree", data, tree)], lambda name, _: f"decode {name}")

    def reject_all(self, cases):
        rejected = [(label, data, None) for label, data in cases.items()]
        self.check_bytes(rejected, lambda name, _: f"decode {name}")

    def test_clock_from_tree(self):
        # The root occupies bytes 0..8 in these synthetic structure blocks.
        reader = """
ClockCheck is Union
  MalformedTree
  CheckedClock : FixedClock

clock-at-child is fn ((cpu : Int, ranges : List (Int, Int), nodes : List (Int, Int, List Int), properties : List (Int, List Int, List Int))) -> FixedClock
  fixed-clock (properties, 8)

check-clock is fn (bytes : List Int) -> ClockCheck
  decode bytes
    None then MalformedTree
    Some tree then CheckedClock (clock-at-child tree)
"""
        for frequency, ending, expected in (
            (cells(1, 7), END, "CheckedClock FixedRate (4294967303, Some 0, None)"),
            (b"", END, "CheckedClock InvalidFrequency"),
            (cells(1, 7), CLOSE, "MalformedTree"),
        ):
            with self.subTest(expected=expected):
                block, names = node() + node(b"osc"), b""
                for key, value in clock_fields(frequency=frequency, accuracy=cells(0)):
                    if value is not None:
                        block += prop(value, len(names))
                        names += key + b"\0"
                bindings = [reader]
                sample = self.bind_bytes(0, blob(block + CLOSE * 2 + ending, names), bindings)
                self.compare(SOURCE, "\n".join(bindings + [f"check-clock {sample}"]), expected)


class CompiledWire(BytesComparison):
    """LK-DT-001. Check the header and reservation map before tree traversal."""

    def test_headers(self):
        controls = [
            ("version 17", blob(), True),
            ("compatible version", blob(version=18, oldest=17), True),
        ]
        rejected = [(label, data, False) for label, data in invalid_headers().items()]
        self.check_bytes(controls + rejected, lambda name, _: f"valid-header? {name}")

    def test_reservation_tables(self):
        end = bytes(16)
        last = 2**64 - 1
        high = reserve(last - 1, 1) + reserve(last, 1)
        cases = [
            ("empty", end, ([], True, True)),
            ("no terminator", reserve(10, 4), ([(10, 4)], False, True)),
            ("zero size", reserve(1, 0) + end, ([(1, 0)], False, False)),
            ("overflow", reserve(last, 2) + end, ([(last, 2)], False, False)),
            ("overlap", reserve(10, 5) + reserve(9, 2) + end, ([(10, 5), (9, 2)], False, False)),
            ("adjacent", high + end, ([(last - 1, 1), (last, 1)], True, True)),
            ("gap after terminator", end + reserve(3, 0), ([], True, True)),
            ("truncated", reserve(0, 3) + bytes(15), ([(0, 3)], False, True)),
        ]
        self.check_bytes(cases, lambda name, length: f"reservations ({name}, 0, {length})")


def fixed_board_bytes(fields, digest):
    # Reconstruct known layouts from the reviewed fixture constants.
    # The independent digests in step-4-device-tree.md bind every byte.
    block, names = b"", b""
    parents = [-1]
    for owner, parent, label in fields["nodes"]:
        while parents[-1] != parent:
            block += CLOSE
            parents.pop()
        if len(block) != owner:
            raise AssertionError("unexpected fixture node offset")
        parents.append(owner)
        block += node(label)
        for offset, key, value in fields["properties"]:
            if offset == owner:
                name = key + b"\0"
                if name not in names:
                    names += name
                block += prop(value, names.index(name))
    block += CLOSE * (len(parents) - 1) + END
    reservations = b"".join(reserve(*r) for r in fields.get("ranges", []))
    data = blob(block, names, reservations + bytes(16))
    if hashlib.sha256(data).hexdigest() != digest:
        raise AssertionError("board digest mismatch")
    return data


class CompiledReport(ReferenceCases, HostedComparison):
    """Compare the complete solve report on the fixed synthetic fixtures."""

    module = SOURCE

    def check_tree(self, data, **fields):
        # Only the synthetic fixtures in this class and ReferenceCases are
        # source literals. Keep dtc output and other external inputs as data.
        digits = decimal(data)
        self.assertTrue(digits.isascii() and digits.isdecimal())
        self.compare(SOURCE, example_call(digits), expected_report(**fields))

    def test_empty_root(self):
        self.check_tree(blob())

    def check_board(self, fields, digest):
        self.check_tree(fixed_board_bytes(fields, digest), **fields)

    def test_board_report(self):
        self.check_board(board_fields(), BOARD_SHA256)

    def test_provider_report(self):
        self.check_board(provider_fields(),
                         "968117172bf4b37018b4ff69391ad7555271fbe2debbfd96af691aaff1eaf9f4")

    def test_cycle_report(self):
        self.check_board(cycle_fields(),
                         "3e1ada09ad4d39fd9db471e08875c5fb190dca219cd7baeff3bbb808d95debf6")

    def test_shared_clock_report(self):
        self.check_board(shared_clock_fields(), SHARED_CLOCK_SHA256)

    def test_clock_ancestry(self):
        self.check_board(ancestry_fields(),
                         "7cb1e641d1a12262fbae45b839fea82504ecdac01cb4938f640d4f6739ff44f0")

    def test_transport(self):
        valid = decimal(blob(cpu=255))
        invalid = [valid + "0", valid + "00", valid.replace("255", "256"),
                   valid.replace("255", "25x"), decimal(blob(node() + END))]
        self.check_row(invalid, ["None"] * len(invalid))


class FixtureChecks(unittest.TestCase):
    """Check the test inputs without calling the interpreter or compiler."""

    def test_fixed_records(self):
        case = CompiledGraph()
        with patch.object(case, "compare") as compare:
            case.check_row(["", "  2 -1\n3 4\n"], ["Some Empty", "None"])
            compare.assert_called_once_with(
                GRAPH, '(\n  solve "",\n  solve "  2 -1\n3 4\n"\n)', "(Some Empty, None)",
            )

    def test_invalid_record_stops_batch(self):
        case = CompiledPolicy()
        for value in ('"', "\\", "\r", "\0", "é"):
            with self.subTest(value=value), patch.object(case, "compare") as compare:
                with self.assertRaisesRegex(ValueError, "fixed example"):
                    case.check_row(["required resolved ready", value],
                                   ["AcquisitionCandidate", "InvalidInput"])
                compare.assert_not_called()

    def test_changed_board_stops_before_comparison(self):
        case = CompiledReport()
        fields = shared_clock_fields()
        fields["properties"][0] = (8, b"clocks", cells(21, 22))
        with patch.object(case, "check_tree") as check_tree:
            with self.assertRaisesRegex(AssertionError, "board digest mismatch"):
                case.check_board(fields, SHARED_CLOCK_SHA256)
            check_tree.assert_not_called()


class CompiledClockSelection(HostedComparison):
    """TK-DRIVER-CLOCK-SELECTION-001. Isolate ancestry and request order."""

    def test_ancestor_status(self):
        self.compare(SOURCE, """
eligible is fn ((owner : Int, status : List Int)) -> List Int
  none : List (Int, Int) is Empty
  empty : List (Int, Int, List Int) is Empty
  name : List Int is Empty
  base-nodes is empty append (0, -1, name)
  branch is (base-nodes append (8, 0, literal "bus")) append (20, 8, literal "child")
  nodes is (branch append (36, 20, literal "leaf")) append (52, 0, literal "sibling")
  fields : List (Int, List Int, List Int) is Empty
  tree is (0, none, nodes, fields append (owner, literal "status", status))
  active-nodes (tree, describe tree)

disabled is (literal "disabled") append 0
okay is (literal "okay") append 0
(
  eligible (8, okay),
  eligible (8, literal "okay"),
  eligible (8, disabled),
  eligible (20, disabled),
  eligible (0, disabled)
)
""", display(([0, 8, 20, 36, 52], [0, 52], [0, 52], [0, 8, 52], [])))

    def test_complete_ordered_requests(self):
        self.compare(SOURCE, """
blank : List Int is Empty
ready is (blank append 44) append 96
ok : Optional (Int, String) is None
empty : List (Int, Int, List Int) is Empty
start is empty append (7, 96, blank)
all is (start append (11, 44, blank)) append (7, 96, blank)
arg is (start append (11, 44, blank append 0)) append (7, 96, blank)
(
  select-clocks ((true, ready), (ok, all)),
  select-clocks ((true, ready), (ok, arg)),
  select-clocks ((true, blank append 96), (ok, all)),
  select-clocks ((true, blank append 44), (ok, all)),
  select-clocks ((false, ready), (ok, all)),
  select-clocks ((true, ready), (ok, empty)),
  select-clocks ((true, ready), (Some (4, "missing-provider"), empty))
)
""", display((Some([96, 44, 96]), None, None, None, None, None, None)))


class CompiledNodeValues(BytesComparison):
    """LK-DT-002. Missing and malformed values have different meanings."""

    def test_absent(self):
        self.compare(SOURCE, """
missing : Optional List Int is None
(availability missing, compatibility missing)
""", display((Some(True), Some([]))))

    def test_status(self):
        cases = [(data, data, expected) for data, expected in status_cases().items()]
        self.check_bytes(cases, lambda name, _: f"availability (Some {name})")

    def test_compatible(self):
        cases = [(data, data, expected) for data, expected in compatible_cases().items()]
        self.check_bytes(cases, lambda name, _: f"compatibility (Some {name})")


class CompiledNodeViews(RegisterCases, BytesComparison):
    """Compare every node's status, compatibility order and translated spans."""

    def check_tree(self, data, *, nodes, properties, views):
        # All rows here come from RegisterCases. Keep external data out of source.
        bindings = [
            "ranges : List (Int, Int) is Empty",
            "nodes0 : List (Int, Int, List Int) is Empty",
            "props0 : List (Int, List Int, List Int) is Empty",
        ]
        for i, (owner, parent, name) in enumerate(nodes):
            label = self.bind_bytes(i, name, bindings)
            bindings.append(f"nodes{i+1} is nodes{i} append ({owner}, {parent}, {label})")
        for i, (owner, key, value) in enumerate(properties):
            label = self.bind_bytes(len(nodes) + 2 * i, key, bindings)
            raw = self.bind_bytes(len(nodes) + 2 * i + 1, value, bindings)
            bindings.append(f"props{i+1} is props{i} append ({owner}, {label}, {raw})")
        bindings.append(f"describe (0, ranges, nodes{len(nodes)}, props{len(properties)})")
        self.compare(SOURCE, "\n".join(bindings), display(views))

    def test_decoded_views(self):
        names = b"status\0compatible\0reg\0"
        block = node() + node(b"d")
        block += prop(b"disabled\0") + prop(b"x\0y\0x\0", names.index(b"compatible"))
        block += prop(cells(1, 7, 8), names.index(b"reg")) + CLOSE * 2 + END
        expected = [
            (0, Some(True), Some([]), Some([])),
            (8, Some(False), Some([(0, b"x"), (1, b"y"), (2, b"x")]),
             Some([(4294967303, Some(8), Some(4294967303))])),
        ]
        bindings = ["""
read-views is fn (bytes : List Int) -> Optional List (Int, Optional Boolean, Optional List (Int, List Int), Optional List (Int, Optional Int, Optional Int))
  absent : Optional List (Int, Optional Boolean, Optional List (Int, List Int), Optional List (Int, Optional Int, Optional Int)) is None
  decode bytes
    None then absent
    Some tree then Some (describe tree)
"""]
        valid = self.bind_bytes(0, blob(block, names), bindings)
        broken = self.bind_bytes(1, blob(node() + END), bindings)
        bindings.append(f"(read-views {valid}, read-views {broken})")
        self.compare(SOURCE, "\n".join(bindings), display((Some(expected), None)))


class CompiledProperties(HostedComparison):
    """LK-DT-002. Preserve property identity and absent versus empty values."""

    def test_lookup(self):
        self.compare(SOURCE, """
blank : List Int is Empty
key : List Int is Entry (7, Empty)
other : List Int is Entry (8, Empty)
bytes : List Int is Entry (0, Entry (255, Empty))
zero : List Int is Entry (0, Empty)
none : List (Int, List Int, List Int) is Empty
a is none append (1, key, bytes)
b is a append (2, key, blank)
c is b append (1, other, key)
rows is c append (2, other, zero)
(
  lookup (none, 1, key),
  lookup (rows, 3, key),
  lookup (rows, 1, key),
  lookup (rows, 2, key),
  lookup (rows, 1, other),
  lookup (rows, 2, other)
)
""", display((None, None, Some([0, 255]), Some([]), Some([7]), Some([0]))))

    def test_allowed_names(self):
        self.compare(SOURCE, """
blank : List Int is Empty
none : List (Int, List Int, List Int) is Empty
base is none append (1, literal "compatible", blank)
rows is base append (1, literal "clock-output-names", blank)
other is rows append (2, literal "extra", blank)
short is rows append (1, literal "clock-output-name", blank)
long is rows append (1, literal "clock-output-namesx", blank)
unnamed is rows append (1, blank, blank)
(
  clock-fields (none, 1),
  clock-fields (rows, 1),
  clock-fields (other, 1),
  clock-fields (other, 2),
  clock-fields (short, 1),
  clock-fields (long, 1),
  clock-fields (unnamed, 1)
)
""", display((True, True, True, False, False, False, False)))


class CompiledClockReport(BytesComparison):
    """Keep structural failure, an empty report and individual binding errors distinct."""

    def test_decoded_clocks(self):
        reader = """
read-clocks is fn (bytes : List Int) -> Optional List (Int, Optional String, Optional (Int, Optional Int, Optional List Int))
  absent : Optional List (Int, Optional String, Optional (Int, Optional Int, Optional List Int)) is None
  decode bytes
    None then absent
    Some tree then Some (clock-report tree)
"""
        block, names = node(), b""
        name_offsets = {}
        offsets = []
        for label, fields in [
            (b"osc", clock_fields(frequency=cells(1, 7), accuracy=cells(0), output=b"src\0",
                                  extra=[(b"status", b"disabled\0")])),
            (b"bus", [(b"compatible", b"simple-bus\0")]),
            (b"bad", clock_fields(frequency=None)),
            (b"zero", clock_fields(frequency=cells(0))),
        ]:
            offsets.append(len(block))
            block += node(label)
            for key, value in fields:
                if value is None:
                    continue
                if key not in name_offsets:
                    name_offsets[key] = len(names)
                    names += key + b"\0"
                block += prop(value, name_offsets[key])
            block += CLOSE
        expected = [
            (offsets[0], None, Some((4294967303, Some(0), Some(b"src")))),
            (offsets[2], Some("missing-frequency"), None),
            (offsets[3], None, Some((0, None, None))),
        ]
        bindings = [reader]
        valid = self.bind_bytes(0, blob(block + CLOSE + END, names), bindings)
        empty = self.bind_bytes(1, blob(), bindings)
        broken = self.bind_bytes(2, blob(node() + END), bindings)
        bindings.append(f"(read-clocks {valid}, read-clocks {empty}, read-clocks {broken})")
        self.compare(SOURCE, "\n".join(bindings), display((Some(expected), Some([]), None)))


class CompiledFixedClock(FixedClockCases, HostedComparison):
    """Compare the public decision with its report row on a typed root node."""

    def check_clock(self, outcome, **changes):
        labels = {
            None: "OtherBinding",
            "mixed-identifiers": "MixedClockIdentifiers",
            "missing-clock-cells": "MissingClockCells",
            "invalid-clock-cells": "InvalidClockCells",
            "missing-frequency": "MissingFrequency",
            "invalid-frequency": "InvalidFrequency",
            "invalid-accuracy": "InvalidAccuracy",
            "invalid-output-name": "InvalidOutputName",
            "unsupported-property": "UnsupportedClockProperty",
        }
        expected = "FixedRate " + display(outcome) if isinstance(outcome, tuple) else labels[outcome]
        # Only the synthetic byte constants from FixedClockCases become
        # typed literals. No dtc output or external input goes into source.
        bindings = ["p0 : List (Int, List Int, List Int) is Empty"]
        rows = [(k, v) for k, v in clock_fields(**changes) if v is not None]
        for i, (name, value) in enumerate(rows):
            bindings.append(f"key{i} : List Int is {display(name)}")
            bindings.append(f"data{i} : List Int is {display(value)}")
            bindings.append(f"p{i + 1} is p{i} append (0, key{i}, data{i})")
        bindings.extend([
            "name : List Int is Empty",
            "nodes : List (Int, Int, List Int) is Entry ((0, -1, name), Empty)",
            "ranges : List (Int, Int) is Empty",
            f"(fixed-clock (p{len(rows)}, 0), clock-report (0, ranges, nodes, p{len(rows)}))",
        ])
        self.compare(SOURCE, "\n".join(bindings), f"({expected}, {display(clock_rows(outcome))})")


class CompiledPolicy(HostedComparison):
    """TK-DRIVER-DEPENDENCY-001."""

    module = POLICY

    def test_typed_and_text(self):
        self.compare(POLICY, """(
  dependency-decision (true, Resolved, Waiting),
  solve "required resolved waiting",
  solve "required resolved waiting extra"
)""", "(Defer, Defer, InvalidInput)")

    def test_decisions(self):
        for kind, absent in (("required", "MissingRequired"), ("optional", "SkipOptional")):
            inconsistent = ("InconsistentEvidence",) * 7
            for reference, expected in (
                ("absent", (absent, *inconsistent)),
                ("invalid", ("InvalidReference", *inconsistent)),
                ("unresolved", ("MissingProvider", *inconsistent)),
                ("resolved", RESOLVED),
            ):
                with self.subTest(kind=kind, reference=reference):
                    inputs = [f"{kind} {reference} {state}" for state in STATES]
                    self.check_row(inputs, expected)

    def test_fields(self):
        self.check_row((
            "", "required", "required resolved", "required resolved ready extra",
            "maybe resolved ready", "optional unknown unchecked", "required resolved ok",
            "  optional  resolved   ready  ",
        ), ("InvalidInput",) * 7 + ("AcquisitionCandidate",))


class CompiledGraph(HostedComparison):
    """TK-DRIVER-GRAPH-001."""

    module = GRAPH

    def test_links(self):
        cycle = [(0, 1), (1, 2), (2, 1), (0, 3)]
        graphs = [
            [], cycle, cycle[:2] + cycle[3:], cycle[::-1] + [(0, 1)],
            [(4, 4), (5, 4), (7, 8)], [(4294967303, 5), (5, 4294967303)],
        ]
        inputs = [" ".join(f"{a} {b}" for a, b in links) for links in graphs]
        answers = [display(Some(graph_rows(links))) for links in graphs]
        self.check_row(inputs + ["0 1 2", "0 -1"], answers + ["None", "None"])

    def test_reachability_rows(self):
        # Exercise nested List display directly, before public classification.
        links = [(0, 1), (1, 2), (2, 1), (0, 3)]
        rows = [(0, [1, 3, 2]), (1, [2, 1]), (2, [1, 2])]
        expression = f"links : List (Int, Int) is {display(links)}\nclosure links"
        self.compare(GRAPH, expression, display(rows))


class CompiledLedger(HostedComparison):
    """TK-DRIVER-ACQUISITION-001 on snapshots and complete event streams."""

    module = KERNEL / "kernel/drivers/acquisitions.t"

    def test_planning_and_cleanup(self):
        source = """plan : List (Int, Int) is Entry ((13, 1), Empty)
done : List (Int, Int) is Empty
held : List (Int, Int, Int) is Entry ((13, 1, 8), Entry ((13, 1, 7), Empty))
none-held : List (Int, Int, Int) is Empty
(
  prepare (plan, Request (13, 1)),
  prepare (plan, Request (13, 2)),
  prepare (plan, Begin),
  transfer (plan, held),
  transfer (done, held),
  rollback held,
  rollback none-held
)"""
        plan = display([(13, 1)])
        repeated = display([(13, 1), (13, 1)])
        held = display([(13, 1, 8), (13, 1, 7)])
        expected = (
            f"Advanced Planning {repeated}",
            f"Refused (Planning {plan}, MixedGenerations)",
            f"Advanced Collecting ({plan}, Empty)",
            f"Refused (Collecting ({plan}, {held}), IncompletePlan)",
            f"Advanced Transferred {held}",
            f"Advanced Releasing {held}",
            "Advanced RolledBack",
        )
        self.compare(self.module, source, "(" + ", ".join(expected) + ")")

    def test_ticket_identity_across_suppliers(self):
        source = """pending : List (Int, Int) is Entry ((9, 4), Empty)
held : List (Int, Int, Int) is Entry ((5, 6, 8), Entry ((2, 3, 7), Empty))
current is Collecting (pending, held)
(
  advance (current, Acquired (9, 4, 7)),
  advance (current, Acquired (9, 4, 8)),
  advance (current, Acquired (9, 4, 5)),
  advance (current, Acquired (9, 4, 3))
)"""
        held = [(5, 6, 8), (2, 3, 7)]
        state = f"Collecting ({display([(9, 4)])}, {display(held)})"
        # A ticket may equal another receipt's service or generation.
        reused = f"Refused ({state}, ReusedTicket)"
        expected = [reused, reused] + [
            f"Advanced Collecting (Empty, {display([(9, 4, ticket), *held])})"
            for ticket in (5, 3)
        ]
        self.compare(self.module, source, "(" + ", ".join(expected) + ")")

    def test_complete_replays(self):
        begin = "request 13 1\nrequest 13 1\nbegin"
        partial = begin + "\nacquired 13 1 7"
        full = partial + "\nacquired 13 1 8"
        failed = full + "\nfailed"
        release = failed + "\nreleased 13 1 8"
        plan = display([(13, 1), (13, 1)])
        last = display([(13, 1)])
        first = display([(13, 1, 7)])
        both = display([(13, 1, 8), (13, 1, 7)])
        self.check_row([
            "", begin, partial, full + "\nsucceeded", failed, release,
            release + "\nreleased 13 1 7", "begin\nfailed",
        ], [
            "Advanced Planning Empty",
            f"Advanced Collecting ({plan}, Empty)",
            f"Advanced Collecting ({last}, {first})",
            f"Advanced Transferred {both}",
            f"Advanced Releasing {both}",
            f"Advanced Releasing {first}",
            "Advanced RolledBack", "Advanced RolledBack",
        ])

    def test_refusal_stops_replay(self):
        # A later valid event must never conceal a refusal or consume work.
        partial = "request 2 3\nrequest 9 4\nbegin\nacquired 2 3 6\n"
        state = f"Collecting ({display([(9, 4)])}, {display([(2, 3, 6)])})"
        records = [
            ("acquired 9 4 6", "ReusedTicket"),
            ("acquired 9 3 7", "WrongSupplier"),
            ("acquired 9 4 -1", "InvalidIdentity"),
            ("succeeded", "IncompletePlan"),
            ("begin", "UnexpectedEvent"),
            ("acquired 9 4 7 0", "MalformedInput"),
            ("acquired 9 bad 7", "MalformedInput"),
            ("acquired 9", "MalformedInput"),
        ]
        self.check_row(
            [partial + event + "\nacquired 9 4 7\nsucceeded" for event, _ in records],
            [f"Refused ({state}, {reason})" for _, reason in records],
        )

    def test_release_order_and_terminal_states(self):
        full = "request 4 2\nrequest 4 2\nbegin\nacquired 4 2 3\nacquired 4 2 7\n"
        held = display([(4, 2, 7), (4, 2, 3)])
        first = display([(4, 2, 3)])
        failed = full + "failed\n"
        newest = "released 4 2 7\n"
        oldest = "released 4 2 3\n"
        self.check_row([
            failed + oldest + newest,
            failed + "released 4 1 7",
            failed + newest + newest,
            failed + newest + oldest + "begin",
            full + "succeeded\nfailed",
            "request 4 2\nrequest 4 1\nbegin",
            "begin\nacquired 4 2 7",
            "  request  4  2\n\nbegin\nacquired 4 2 4294967303\nsucceeded\n",
        ], [
            f"Refused (Releasing {held}, WrongRelease)",
            f"Refused (Releasing {held}, WrongRelease)",
            f"Refused (Releasing {first}, WrongRelease)",
            "Refused (RolledBack, UnexpectedEvent)",
            f"Refused (Transferred {held}, UnexpectedEvent)",
            f"Refused (Planning {display([(4, 2)])}, MixedGenerations)",
            "Refused (Collecting (Empty, Empty), NoRequest)",
            f"Advanced Transferred {display([(4, 2, 4294967303)])}",
        ])


if __name__ == "__main__":
    unittest.main()
