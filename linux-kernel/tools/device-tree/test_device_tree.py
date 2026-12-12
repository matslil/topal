"""LK-DT-001/002. Hosted interpreter checks on first-party Device Tree data."""

import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
from typing import NamedTuple
import unittest


KERNEL = Path(__file__).resolve().parents[2]
TOPAL = KERNEL.parent / "target/debug/topal"
SOURCE = KERNEL / "kernel/firmware/device-tree.t"
BOARD = KERNEL / "labs/qemu/x86_64/device-tree/board.dts"
CACHE = KERNEL / ".cache/x86_64"
MAX_FIXTURE = 4096


def cells(*values):
    return struct.pack(f">{len(values)}I", *values)


def reserve(address, size):
    return struct.pack(">QQ", address, size)


def padded(value):
    return value + bytes(-len(value) % 4)


def node(name=b""):
    return cells(1) + padded(name + b"\0")


def prop(value, key=0):
    return cells(3, len(value), key) + padded(value)


CLOSE = cells(2)
NOP = cells(4)
END = cells(9)
MINIMAL = node() + CLOSE + END


def blob(block=MINIMAL, names=b"", reservations=bytes(16), **changes):
    """Build wire cases from independent fields, including inconsistent headers."""
    start = 40 + len(reservations)
    strings = start + len(block)
    fields = dict(
        magic=0xD00DFEED, total=strings + len(names), structure=start,
        strings=strings, reserve=40, version=17, oldest=16, cpu=0,
        name_size=len(names), size=len(block),
    )
    if changes.keys() - fields.keys():
        raise ValueError(changes)
    fields.update(changes)
    return cells(*fields.values()) + reservations + block + names


def invalid_headers():
    return {
        "empty": b"", "short": bytes(39), "incomplete": blob()[:-1],
        "magic": blob(magic=0), "total": blob(total=73),
        "trailer": blob() + b"x", "old format": blob(version=16),
        "bad compatibility": blob(oldest=17),
        "future incompatible": blob(version=18, oldest=18),
        "inside header": blob(reserve=32),
        "unaligned map": blob(reservations=bytes(24), reserve=44),
        "map overlap": blob(structure=52),
        "unaligned structure": blob(reservations=bytes(17)),
        "unaligned size": blob(size=17, strings=73, total=73) + b"x",
        "strings overlap": blob(strings=71), "strings past end": blob(name_size=1),
        "large size": blob(size=0xFFFFFFFC), "large offset": blob(strings=0xFFFFFFFF),
    }


class Some(NamedTuple):
    value: object


class Bus(NamedTuple):
    windows: bytes | None
    address_cells: int = 1
    size_cells: int = 1
    identifiers: tuple[bytes, ...] = (b"simple-bus",)


def display(value):
    """Render a hand-specified value for comparison with the interpreter."""
    if isinstance(value, Some):
        return "Some " + display(value.value)
    if isinstance(value, str):
        return f'"{value}"'
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, tuple):
        return "(" + ", ".join(map(display, value)) + ")"
    if isinstance(value, (bytes, list)):
        return "".join(f"Entry ( {display(v)}, " for v in value) + "Empty" + " )" * len(value)
    return str(value)


def decimal(data):
    if len(data) > MAX_FIXTURE:
        raise ValueError("fixture exceeds the hosted test limit")
    return "".join(f"{n:03d}" for n in data)


def clock_fields(*, identifiers=b"fixed-clock\0", count=cells(0), frequency=cells(123),
                 accuracy=None, output=None, extra=()):
    return [
        (b"compatible", identifiers), (b"#clock-cells", count),
        (b"clock-frequency", frequency), (b"clock-accuracy", accuracy),
        (b"clock-output-names", output), *extra,
    ]


def clock_rows(outcome):
    """Expected report for one root node, independent of the Topal decoder."""
    if isinstance(outcome, str):
        return [(0, Some(outcome), None)]
    if outcome is None:
        return []
    return [(0, None, Some(outcome))]


def status_cases():
    return {
        b"okay\0": Some(True), b"ok\0": Some(True), b"reserved\0": Some(False),
        b"fail-1\0": Some(False), b"OK\0": Some(False), b"unknown\0": Some(False),
        b"": None, b"\0": None, b"okay": None, b"ok\0x\0": None, b"\x80\0": None,
    }


def compatible_cases():
    return {
        b"x\0y\0x\0": Some([(0, b"x"), (1, b"y"), (2, b"x")]),
        b"": None, b"\0": None, b"a\0\0b\0": None, b"valid\0unfinished": None,
        b"a\0b\x7f\0": None, b"\xff\0": None,
    }


class FixedClockCases:
    """Apply the same cases to a complete tree or a typed property table."""

    def test_fixed_clock_values(self):
        self.check_clock((0, Some(0), None), frequency=cells(0), accuracy=cells(0))
        self.check_clock((0xffffffff, None, Some(b"src")), frequency=cells(0xffffffff),
                         output=b"src\0")
        self.check_clock(((1 << 64) - 1, Some(0xffffffff), Some(b"wide")),
                         frequency=cells(0xffffffff, 0xffffffff), accuracy=cells(0xffffffff),
                         output=b"wide\0")
        self.check_clock(((1 << 32) + 7, None, None), frequency=cells(1, 7))

    def test_fixed_clock_match(self):
        for identifiers, expected in [
            (b"vendor,clock\0", None), (b"fixed-clock-other\0", None),
            (b"fixed-clock\0unfinished", None),
            (b"vendor,clock\0fixed-clock\0", "mixed-identifiers"),
            (b"fixed-clock\0fixed-clock\0", "mixed-identifiers"),
        ]:
            with self.subTest(identifiers=identifiers):
                self.check_clock(expected, identifiers=identifiers)

    def test_fixed_clock_errors(self):
        for reason, changes in [
            ("missing-clock-cells", dict(count=None, frequency=None)),
            ("invalid-clock-cells", dict(count=cells(1))),
            ("invalid-clock-cells", dict(count=cells(0, 0))),
            ("missing-frequency", dict(frequency=None)),
            ("invalid-frequency", dict(frequency=b"")),
            ("invalid-frequency", dict(frequency=b"abcde")),
            ("invalid-frequency", dict(frequency=cells(0, 1, 2))),
            ("invalid-accuracy", dict(accuracy=cells(1, 2), output=b"")),
            ("invalid-output-name", dict(output=b"")),
            ("invalid-output-name", dict(output=b"a\0b\0")),
            ("invalid-output-name", dict(output=b"no-terminator")),
            ("invalid-output-name", dict(output=b"a\x7f\0")),
            ("unsupported-property", dict(extra=[(b"vendor,extra", b"")])),
        ]:
            with self.subTest(reason=reason, changes=changes):
                self.check_clock(reason, **changes)


class WireCases:
    """LK-DT-001. Shared wire fixtures for decode and the full hosted report."""

    def test_wire_controls(self):
        self.check_tree(blob())
        self.check_tree(blob(version=18, oldest=17))
        # Nonzero free space, an extra reservation slot, and adjacent ranges.
        ranges = [(2**64 - 2, 1), (2**64 - 1, 1)]
        entries = b"".join(reserve(*r) for r in ranges)
        self.check_tree(
            blob(reservations=b"gap-data" + entries + bytes(32), reserve=48,
                 cpu=45, total=131) + b"end",
            cpu=45, ranges=ranges,
        )
        # A name may share the suffix of an earlier string. The value
        # contains what would be a premature END if visited as a token.
        block = NOP + node() + NOP + prop(END, 2) + CLOSE + NOP + END
        self.check_tree(blob(block, b"ab#?\0"), nodes=[(4, -1, b"")],
                        properties=[(4, b"#?", END)])

    def test_nested_tree(self):
        names = b"flag\0data\0"
        child = node(b"a@8") + prop(b"\x00\xff", 5) + CLOSE
        block = node() + prop(b"") + child + CLOSE + END
        ranges = [(2**64 - 1, 1)]
        self.check_tree(
            blob(block, names, reserve(*ranges[0]) + bytes(16), cpu=0xffffffff),
            cpu=0xffffffff, ranges=ranges, nodes=[(0, -1, b""), (20, 0, b"a@8")],
            properties=[(0, b"flag", b""), (20, b"data", b"\x00\xff")],
        )

    def test_header(self):
        self.reject_all(invalid_headers())

    def test_reservations(self):
        self.reject_all({
            "no terminator": blob(reservations=reserve(10, 4)),
            "zero size": blob(reservations=reserve(1, 0) + bytes(16)),
            "overflow": blob(reservations=reserve(2**64 - 1, 2) + bytes(16)),
            "overlap": blob(reservations=reserve(10, 5) + reserve(9, 2) + bytes(16)),
        })

    def test_nesting(self):
        child = node(b"a") + CLOSE
        self.reject_all({
            "no root": blob(NOP * 3 + END), "named root": blob(node(b"x") + CLOSE + END),
            "extra root": blob(node() + CLOSE + MINIMAL),
            "underflow": blob(CLOSE + MINIMAL), "unclosed": blob(node() + NOP + END),
            "unexpected tag": blob(cells(5) + MINIMAL), "early end": blob(END + MINIMAL),
            "missing end": blob(node() + CLOSE + NOP),
            "name padding": blob(cells(1, 1, 2, 9)),
            "empty child": blob(node() + node() + CLOSE * 2 + END),
            "sibling collision": blob(node() + child * 2 + CLOSE + END),
            "bad address": blob(node() + node(b"a@@8") + CLOSE * 2 + END),
            "bad name": blob(node() + node(b"0") + CLOSE * 2 + END),
            "long name": blob(node() + node(b"a" * 32) + CLOSE * 2 + END),
            "unterminated name": blob(node() + cells(1) + b"abcd" + END),
        })

    def test_properties(self):
        def tree(value, names=b"a\0"):
            return blob(node() + value + CLOSE + END, names)

        flag = prop(b"")
        self.reject_all({
            "outside root": blob(flag + MINIMAL, b"a\0"),
            "after child": tree(node(b"b") + CLOSE + NOP + flag),
            "short header": tree(cells(3)),
            "large value": tree(cells(3, 0xFFFFFFFF, 0)),
            "past strings": tree(prop(b"", 2)), "large key": tree(prop(b"", 0xFFFFFFFF)),
            "unterminated key": tree(flag, b"a"), "empty key": tree(flag, b"\0"),
            "bad key": tree(flag, b"a/b\0"), "long key": tree(flag, b"a" * 32 + b"\0"),
            "duplicate key": tree(flag + prop(b"", 2), b"a\0a\0"),
            "padding": tree(cells(3, 1, 0, 1)),
        })


class RegisterCases:
    """LK-DT-002. Shared local spans and complete bus translations."""

    def test_registers(self):
        names = b"#address-cells\0#size-cells\0reg\0"
        for label, address, size, data, expected in [
            ("two entries", cells(1), cells(1), cells(4, 8, 24, 0),
             Some([(4, Some(8), Some(4)), (24, Some(0), None)])),
            ("high cells", cells(2), cells(2), cells(1, 2, 3, 4),
             Some([((1 << 32) + 2, Some((3 << 32) + 4), Some((1 << 32) + 2))])),
            ("omitted size", cells(1), cells(0), cells(3, 9),
             Some([(3, None, None), (9, None, None)])),
            ("short address width", b"\x01", cells(1), cells(0, 8), None),
            ("empty size width", cells(1), b"", cells(0, 8), None),
            ("unsupported address width", cells(3), cells(1), cells(0, 0, 0, 8), None),
            ("unsupported size width", cells(1), cells(3), cells(0, 0, 0, 8), None),
            ("zero stride", cells(0), cells(0), cells(0), None),
            ("partial tuple", cells(1), cells(1), cells(4, 8, 9), None),
            ("partial cell", cells(1), cells(0), b"\x00\x01", None),
            ("empty value", cells(1), cells(1), b"", None),
        ]:
            with self.subTest(case=label):
                header = node() + prop(address) + prop(size, names.index(b"#size"))
                child = len(header)
                block = header + node(b"d") + prop(data, names.index(b"reg")) + CLOSE * 2 + END
                self.check_tree(
                    blob(block, names), nodes=[(0, -1, b""), (child, 0, b"d")],
                    properties=[(0, b"#address-cells", address), (0, b"#size-cells", size),
                                (child, b"reg", data)],
                    views=[(0, Some(True), Some([]), Some([])),
                           (child, Some(True), Some([]), expected)],
                )

    def test_bus_defaults(self):
        # A grandparent's one-cell address must not override bus-local defaults.
        names = b"#address-cells\0reg\0"
        prefix = node() + prop(cells(1)) + node(b"bus") + node(b"d")
        data = cells(1, 0, 8)
        block = prefix + prop(data, names.index(b"reg")) + CLOSE * 3 + END
        self.check_tree(
            blob(block, names), nodes=[(0, -1, b""), (24, 0, b"bus"), (32, 24, b"d")],
            properties=[(0, b"#address-cells", cells(1)), (32, b"reg", data)],
            views=[(0, Some(True), Some([]), Some([])), (24, Some(True), Some([]), Some([])),
                   (32, Some(True), Some([]), Some([(1 << 32, Some(8), None)]))],
        )

    def check_translation(self, buses, registers, root_cells=2):
        """Assemble a path and compare explicit (local, size, root) expectations."""
        names = b"#address-cells\0#size-cells\0compatible\0ranges\0reg\0"
        block = bytearray()
        nodes = []
        properties = []
        views = []

        def start(name):
            owner = len(block)
            parent = nodes[-1][0] if nodes else -1
            nodes.append((owner, parent, name))
            block.extend(node(name))
            return owner

        def put(owner, key, value):
            properties.append((owner, key, value))
            block.extend(prop(value, names.index(key + b"\0")))

        root = start(b"")
        put(root, b"#address-cells", cells(root_cells))
        views.append((root, Some(True), Some([]), Some([])))
        for bus in buses:
            owner = start(b"bus")
            put(owner, b"#address-cells", cells(bus.address_cells))
            put(owner, b"#size-cells", cells(bus.size_cells))
            put(owner, b"compatible", b"\0".join(bus.identifiers) + b"\0")
            if bus.windows is not None:
                put(owner, b"ranges", bus.windows)
            views.append((owner, Some(True), Some(list(enumerate(bus.identifiers))), Some([])))
        leaf = start(b"device")
        value = b"".join(
            local.to_bytes(4 * buses[-1].address_cells, "big")
            + size.to_bytes(4 * buses[-1].size_cells, "big")
            for local, size, _ in registers
        )
        put(leaf, b"reg", value)
        views.append((leaf, Some(True), Some([]), Some([
            (local, Some(size), None if address is None else Some(address))
            for local, size, address in registers
        ])))
        block.extend(CLOSE * len(nodes) + END)
        self.check_tree(blob(bytes(block), names), nodes=nodes, properties=properties, views=views)

    def test_nested_ranges(self):
        # A two-cell child maps into a one-cell outer bus. Only the first
        # register also fits the full window into the two-cell root.
        self.check_translation([
            Bus(cells(0x1000, 1, 0x8000, 0x100)),
            Bus(cells(1, 0, 0x1080, 0, 0x100), address_cells=2, size_cells=2,
                identifiers=(b"topal,bridge", b"simple-bus")),
        ], [(0x100000070, 16, 0x1000080F0), (0x100000070, 17, None)])

    def test_range_edges(self):
        self.check_translation([Bus(cells(8, 0, 0x200, 8, 16, 0, 0x400, 8))], [
            (8, 8, 0x200), (10, 2, 0x202), (7, 2, None),
            (15, 2, None), (16, 8, 0x400), (24, 1, None),
        ])
        self.check_translation([Bus(cells(0xFFFFFFF8, 0xFFFFFFFF, 0xFFFFFFF8, 8))], [
            (0xFFFFFFFF, 1, 2**64 - 1), (0xFFFFFFFF, 2, None),
        ])

    def test_identity_ranges(self):
        self.check_translation([Bus(b"", address_cells=2)], [
            (5, 1, 5), (0xFFFFFFFF, 1, 0xFFFFFFFF), (0xFFFFFFFF, 2, None),
        ], root_cells=1)
        self.check_translation([Bus(None)], [(5, 1, None)])
        self.check_translation([Bus(b"", identifiers=(b"other",))], [(5, 1, None)])

    def test_invalid_ranges(self):
        first = cells(8, 0, 0x200, 8)
        # Bad entries after a match invalidate the complete mapping.
        for label, suffix in {
            "partial tuple": cells(42), "partial cell": b"\x01",
            "empty span": cells(32, 0, 0x800, 0),
            "ambiguous": cells(15, 0, 0x800, 8),
            "child overflow": cells(0xFFFFFFFE, 0, 0x800, 3),
            "parent overflow": cells(32, 0xFFFFFFFF, 0xFFFFFFFE, 3),
        }.items():
            with self.subTest(case=label):
                self.check_translation([Bus(first + suffix)], [(8, 1, None)])


def board_fields():
    # Independent expected values from the fixture, including the alias
    # resolved by dtc and offsets relative to the structure block.
    return dict(
        ranges=[(1 << 32, 8192)],
        nodes=[
            (0, -1, b""), (80, 0, b"aliases"), (128, 0, b"bus@1000"),
            (252, 128, b"serial@8"),
        ],
        properties=[
            (0, b"compatible", b"topal,x86-test\0topal,lab\0"),
            (0, b"#address-cells", cells(2)), (0, b"#size-cells", cells(1)),
            (80, b"serial0", b"/bus@1000/serial@8\0"),
            (128, b"compatible", b"simple-bus\0"),
            (128, b"reg", cells(0, 0x1000, 0x100)),
            (128, b"#address-cells", cells(1)), (128, b"#size-cells", cells(1)),
            (128, b"ranges", cells(0, 0, 0x1000, 0x100)),
            (252, b"compatible", b"topal,test-console\0"),
            (252, b"reg", cells(8, 8)), (252, b"status", b"disabled\0"),
            (252, b"topal,flag", b""), (252, b"topal,data", b"\0\xff\x80"),
        ],
        views=[
            (0, Some(True), Some([(0, b"topal,x86-test"), (1, b"topal,lab")]), Some([])),
            (80, Some(True), Some([]), Some([])),
            (128, Some(True), Some([(0, b"simple-bus")]),
             Some([(0x1000, Some(256), Some(0x1000))])),
            (252, Some(False), Some([(0, b"topal,test-console")]),
             Some([(8, Some(8), Some(0x1008))])),
        ],
    )


def provider_fields():
    return dict(
        nodes=[(0, -1, b""), (8, 0, b"client"), (96, 0, b"oscillator"),
               (188, 0, b"controller")],
        properties=[
            (8, b"clocks", cells(17, 42, 7, 17)), (8, b"resets", cells(42, 3, 5)),
            (8, b"power-domains", cells(42, 0)), (96, b"compatible", b"fixed-clock\0"),
            (96, b"phandle", cells(17)), (96, b"#clock-cells", cells(0)),
            (96, b"clock-frequency", cells(24000000)),
            (188, b"compatible", b"topal,test-hub\0"), (188, b"phandle", cells(42)),
            (188, b"#clock-cells", cells(1)), (188, b"#reset-cells", cells(2)),
            (188, b"#power-domain-cells", cells(1)), (188, b"status", b"disabled\0"),
        ],
        views=[
            (0, Some(True), Some([]), Some([])), (8, Some(True), Some([]), Some([])),
            (96, Some(True), Some([(0, b"fixed-clock")]), Some([])),
            (188, Some(False), Some([(0, b"topal,test-hub")]), Some([])),
        ],
        references=(Some([(17, 96), (42, 188)]), [
            (8, b"clocks", (None, [(17, 96, []), (42, 188, [7]), (17, 96, [])])),
            (8, b"resets", (None, [(42, 188, [3, 5])])),
            (8, b"power-domains", (None, [(42, 188, [0])])),
        ]),
        fixed_clocks=[(96, None, Some((24000000, None, None)))],
        clock_plans=[(8, None)],
    )


def cycle_fields():
    # The disabled supplier retains both links. These are resolved firmware
    # references, independent of the later graph and driver policy checks.
    return dict(
        nodes=[(0, -1, b""), (8, 0, b"client"), (44, 0, b"first"),
               (108, 0, b"second"), (200, 0, b"oscillator")],
        properties=[
            (8, b"clocks", cells(11, 11)),
            (44, b"phandle", cells(11)), (44, b"#clock-cells", cells(0)),
            (44, b"clocks", cells(12)),
            (108, b"phandle", cells(12)), (108, b"#clock-cells", cells(0)),
            (108, b"clocks", cells(11, 13)), (108, b"status", b"disabled\0"),
            (200, b"phandle", cells(13)), (200, b"#clock-cells", cells(0)),
        ],
        views=[
            (0, Some(True), Some([]), Some([])), (8, Some(True), Some([]), Some([])),
            (44, Some(True), Some([]), Some([])), (108, Some(False), Some([]), Some([])),
            (200, Some(True), Some([]), Some([])),
        ],
        references=(Some([(11, 44), (12, 108), (13, 200)]), [
            (8, b"clocks", (None, [(11, 44, []), (11, 44, [])])),
            (44, b"clocks", (None, [(12, 108, [])])),
            (108, b"clocks", (None, [(11, 44, []), (13, 200, [])])),
        ]),
        clock_plans=[(8, None), (44, None), (108, None)],
    )


def shared_clock_fields():
    return dict(
        nodes=[(0, -1, b""), (8, 0, b"client"), (44, 0, b"clock-4294967303")],
        properties=[
            (8, b"clocks", cells(21, 21)), (44, b"compatible", b"fixed-clock\0"),
            (44, b"phandle", cells(21)), (44, b"#clock-cells", cells(0)),
            (44, b"clock-frequency", cells(1, 7)), (44, b"clock-accuracy", cells(25)),
            (44, b"clock-output-names", b"reference\0"),
        ],
        views=[
            (0, Some(True), Some([]), Some([])), (8, Some(True), Some([]), Some([])),
            (44, Some(True), Some([(0, b"fixed-clock")]), Some([])),
        ],
        references=(Some([(21, 44)]), [
            (8, b"clocks", (None, [(21, 44, []), (21, 44, [])])),
        ]),
        fixed_clocks=[(44, None, Some((4294967303, Some(25), Some(b"reference"))))],
        clock_plans=[(8, Some([44, 44]))],
    )


def ancestry_fields():
    # TK-DRIVER-CLOCK-SELECTION-001. All five references resolve. Only the
    # sibling has both an eligible consumer and a complete set of sources.
    return dict(
        nodes=[(0, -1, b""), (8, 0, b"clock"), (96, 0, b"bus"),
               (128, 96, b"client"), (160, 96, b"spare"), (252, 0, b"client"),
               (292, 0, b"sibling")],
        properties=[
            (8, b"compatible", b"fixed-clock\0"), (8, b"phandle", cells(51)),
            (8, b"#clock-cells", cells(0)), (8, b"clock-frequency", cells(0)),
            (96, b"status", b"disabled\0"), (128, b"clocks", cells(51)),
            (160, b"compatible", b"fixed-clock\0"), (160, b"phandle", cells(52)),
            (160, b"#clock-cells", cells(0)), (160, b"clock-frequency", cells(12)),
            (252, b"clocks", cells(51, 52, 51)), (292, b"clocks", cells(51)),
        ],
        views=[
            (0, Some(True), Some([]), Some([])),
            (8, Some(True), Some([(0, b"fixed-clock")]), Some([])),
            (96, Some(False), Some([]), Some([])), (128, Some(True), Some([]), Some([])),
            (160, Some(True), Some([(0, b"fixed-clock")]), Some([])),
            (252, Some(True), Some([]), Some([])), (292, Some(True), Some([]), Some([])),
        ],
        references=(Some([(51, 8), (52, 160)]), [
            (128, b"clocks", (None, [(51, 8, [])])),
            (252, b"clocks", (None, [(51, 8, []), (52, 160, []), (51, 8, [])])),
            (292, b"clocks", (None, [(51, 8, [])])),
        ]),
        fixed_clocks=[(8, None, Some((0, None, None))), (160, None, Some((12, None, None)))],
        clock_plans=[(128, None), (252, None), (292, Some([8]))],
    )


def expected_report(*, cpu=0, ranges=(), nodes=None, properties=(), views=None,
                    references=None, fixed_clocks=(), clock_plans=()):
    if nodes is None:
        nodes = [(0, -1, b"")]
    if views is None:
        views = [(owner, Some(True), Some([]), Some([])) for owner, _, _ in nodes]
    if references is None:
        references = (Some([]), [])
    expected = (cpu, list(ranges), nodes, list(properties))
    result = (expected, views, references, list(fixed_clocks), list(clock_plans))
    return display(Some(result))


class ReferenceCases:
    """LK-DT-003. Shared provider, argument and unresolved reference cases."""

    def check_providers(self, consumer, providers, index, bindings):
        # A client at the root references its children. The expected
        # references use node names, independent of property byte lengths.
        block = bytearray()
        names = bytearray()
        nodes = []
        properties = []
        ids = {}
        for name, entries in [(b"", consumer), *providers]:
            owner = len(block)
            ids[name] = owner
            nodes.append((owner, 0 if name else -1, name))
            block.extend(node(name))
            for key, data in entries:
                properties.append((owner, key, data))
                block.extend(prop(data, len(names)))
                names.extend(key + b"\0")
            if name:
                block.extend(CLOSE)
        block.extend(CLOSE + END)
        expected = None if index is None else Some([(h, ids[name]) for h, name in index])
        links = []
        for key, outcome in bindings:
            if isinstance(outcome, tuple):
                result = (Some(outcome), [])
            else:
                result = (None, [(h, ids[n], args) for h, n, args in outcome])
            links.append((0, key, result))
        # None of these count and identity fixtures has a fixed clock binding.
        plans = [(0, None)] if b"clocks" in dict(consumer) else []
        self.check_tree(blob(bytes(block), bytes(names)), nodes=nodes, properties=properties,
                        references=(expected, links), clock_plans=plans)

    def test_handle_index(self):
        standard = (b"phandle", cells(1))
        legacy = (b"linux,phandle", cells(1))
        for label, definitions, valid in [
            ("legacy", [legacy], True), ("both", [legacy, standard], True),
            ("conflicting aliases", [standard, (b"linux,phandle", cells(2))], False),
            ("zero", [(b"phandle", cells(0))], False),
            ("placeholder", [(b"phandle", cells(0xFFFFFFFF))], False),
            ("wrong size", [(b"phandle", cells(1, 0))], False),
        ]:
            with self.subTest(case=label):
                self.check_providers(
                    [(b"clocks", cells(1))],
                    [(b"a", definitions + [(b"#clock-cells", cells(0))])],
                    [(1, b"a")] if valid else None,
                    [(b"clocks", [(1, b"a", [])] if valid else (0, "invalid-index"))],
                )
        self.check_providers(
            [(b"clocks", cells(1))],
            [(b"a", [standard, (b"#clock-cells", cells(0))]), (b"b", [legacy])],
            None, [(b"clocks", (0, "invalid-index"))],
        )

    def test_provider_argument_counts(self):
        self.check_providers(
            [(b"clocks", cells(9)), (b"resets", cells(9, 0)),
             (b"power-domains", cells(9)), (b"opaque", cells(9))],
            [(b"a", [(b"phandle", cells(9)), (b"#clock-cells", b"\0"),
                     (b"#reset-cells", cells(0xFFFFFFFF))])],
            [(9, b"a")], [(b"clocks", (0, "invalid-count")),
                          (b"resets", (0, "truncated-arguments")),
                          (b"power-domains", (0, "missing-count"))],
        )

    def test_partial_reference_list(self):
        # An unresolved handle or incomplete final argument invalidates
        # the list. A valid property on the same consumer is independent.
        for data, error in [
            (cells(7, 42, 99), (8, "missing-provider")),
            (cells(7, 42, 7), (8, "truncated-arguments")),
            (cells(7, 42) + b"\x01", (8, "partial-cell")),
            (cells(0), (0, "invalid-handle")),
            (cells(0xFFFFFFFF, 7), (0, "invalid-handle")),
            (b"", (0, "empty-list")),
        ]:
            with self.subTest(error=error, data=data):
                self.check_providers(
                    [(b"clocks", data), (b"resets", cells(7, 7, 0xFFFFFFFF))],
                    [(b"a", [(b"phandle", cells(7)), (b"#clock-cells", cells(1)),
                             (b"#reset-cells", cells(2))])],
                    [(7, b"a")],
                    [(b"clocks", error), (b"resets", [(7, b"a", [7, 0xFFFFFFFF])])],
                )


class DeviceTree(WireCases, FixedClockCases, RegisterCases, ReferenceCases, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CACHE.mkdir(parents=True, exist_ok=True)
        work = tempfile.TemporaryDirectory(dir=CACHE, prefix="device-tree-")
        cls.addClassCleanup(work.cleanup)
        cls.work = Path(work.name)
        cls.maxDiff = None

    def interpret(self, text):
        path = self.work / "input.txt"
        path.write_text(text, encoding="ascii")
        result = subprocess.run(
            [TOPAL, SOURCE, path], capture_output=True, text=True, timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        return result.stdout.strip()

    def check_tree(self, data, **fields):
        self.assertEqual(self.interpret(decimal(data)), expected_report(**fields))

    def reject_all(self, cases):
        for label, data in cases.items():
            with self.subTest(case=label):
                self.assertEqual(self.interpret(decimal(data)), "None")

    def compile_board(self, source):
        dtc = shutil.which(os.environ.get("DTC", "dtc"))
        self.assertIsNotNone(dtc, "install dtc or set DTC to its path")
        output = self.work / "board.dtb"
        subprocess.run(
            [dtc, "-I", "dts", "-O", "dtb", "-V", "17", "-H", "epapr", "-o", output, source],
            check=True, timeout=10,
        )
        return output.read_bytes()

    def test_dtc_board(self):
        self.check_tree(self.compile_board(BOARD), **board_fields())

    def test_dtc_providers(self):
        self.check_tree(self.compile_board(BOARD.with_name("providers.dts")), **provider_fields())

    def test_dtc_cycle(self):
        self.check_tree(self.compile_board(BOARD.with_name("cycle.dts")), **cycle_fields())

    def test_dtc_shared_clock(self):
        data = self.compile_board(BOARD.with_name("fixed-clock.dts"))
        self.check_tree(data, **shared_clock_fields())

    def test_dtc_clock_ancestry(self):
        data = self.compile_board(BOARD.with_name("clock-ancestry.dts"))
        self.check_tree(data, **ancestry_fields())

    def check_clock(self, outcome, **changes):
        fields = clock_fields(**changes)
        identifiers = dict(fields)[b"compatible"]
        block = node()
        names = b""
        properties = []
        for key, value in fields:
            if value is not None:
                block += prop(value, len(names))
                names += key + b"\0"
                properties.append((0, key, value))
        compatible = None
        if identifiers.endswith(b"\0"):
            compatible = Some(list(enumerate(identifiers[:-1].split(b"\0"))))
        self.check_tree(blob(block + CLOSE + END, names), properties=properties,
                        views=[(0, Some(True), compatible, Some([]))],
                        fixed_clocks=clock_rows(outcome))

    def test_status(self):
        for value, expected in status_cases().items():
            with self.subTest(value=value):
                block = node() + prop(value) + CLOSE + END
                self.check_tree(blob(block, b"status\0"), properties=[(0, b"status", value)],
                                views=[(0, expected, Some([]), Some([]))])

    def test_compatible(self):
        for value, expected in compatible_cases().items():
            with self.subTest(value=value):
                block = node() + prop(value) + CLOSE + END
                self.check_tree(blob(block, b"compatible\0"),
                                properties=[(0, b"compatible", value)],
                                views=[(0, Some(True), expected, Some([]))])

    def test_host_transport(self):
        text = decimal(blob(cpu=255))
        for label, bad in {
            "partial octet": text + "0", "two digits": text + "00",
            "out of range": text.replace("255", "256"),
            "non-digit": text.replace("255", "25x"),
        }.items():
            with self.subTest(case=label):
                self.assertEqual(self.interpret(bad), "None")
        with self.assertRaises(ValueError):
            decimal(bytes(MAX_FIXTURE + 1))


if __name__ == "__main__":
    unittest.main()
