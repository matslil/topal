"""TK-VIRTIO-PCI-001. Invented, ordered PCI configuration observations."""

import unittest

from published_directory import PublishedComparison
from test_block_read import TRANSPORT, VIRTIO
from test_device_tree import Some, display
from test_virtio_activation import ACTIVATION, KEY, REFERENCES
from test_virtio_negotiation import REPORTS, SURVEY, prefixes


PCI = VIRTIO.with_name("virtio-pci.t")
OWNER = (7, 3, 0, 0, 3, 0)
SETUP = f"""
begin is transport virtio-pci block-start
ask is transport virtio-pci pci-offset
receive is transport virtio-pci pci-receive
caps is transport virtio-pci pci-capabilities
owner is {display(OWNER)}
initial is begin owner
"""
HEADER = [(0, 0x10421AF4), (4, 0x100000), (12, 0x800000), (52, 0x98)]
# A non-vendor entry, a configuration gateway, and four regions.
CHAIN = [
    (0x98, 0x18411), (0x84, 0x05147009),
    (0x70, 0x02146009), (0x74, 4), (0x78, 12288), (0x7C, 4096), (0x80, 4),
    (0x60, 0x04105009), (0x64, 4), (0x68, 8192), (0x6C, 4096),
    (0x50, 0x03104009), (0x54, 4), (0x58, 4096), (0x5C, 4096),
    (0x40, 0x01100009), (0x44, 4), (0x48, 0), (0x4C, 4096),
]
ROWS = [(132, 5, 0, 0, 0, 0), (112, 2, 4, 12288, 4096, 4),
        (96, 4, 4, 8192, 4096, 0), (80, 3, 4, 4096, 4096, 0),
        (64, 1, 4, 0, 4096, 0)]
CONTROLLER = (*OWNER, 4096)
EXCHANGE = [(CONTROLLER, step, (132, 4, 0, 4096, delta, width), write, value)
            for step, delta, width, write, value in REPORTS]
FEATURES = """
collect-features is transport virtio-pci feature-sample
f0 : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int) is Empty
""" + prefixes(EXCHANGE, "f")
DISCOVERY = [(CONTROLLER, step, (132, 4, 0 if kind == 1 else 8192, 4096, delta, width), write, value)
             for step, kind, delta, width, write, value in SURVEY]
QUEUE_REPORTS = """
q0 : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int) is Empty
""" + prefixes(DISCOVERY, "q")
ENABLING = [(CONTROLLER, step, (132, 4, 0, 4096, delta, width), write, value)
            for step, delta, width, write, value in ACTIVATION]
PUBLICATIONS = [(CONTROLLER, reference, (132, 4, 0, 4096, delta, 8))
                for reference, delta in zip(REFERENCES, (32, 40, 48), strict=True)]


def selected_site(name, rows=ROWS):
    fields = "".join(f" append {row}" for row in rows)
    return (f"{name}-empty : List (Int, Int, Int, Int, Int, Int) is Empty\n"
            f"{name} is ({CONTROLLER}, {name}-empty{fields})\n")


def walk(label, words, start="initial", source="owner"):
    lines = []
    for i, (offset, word) in enumerate(words):
        name = label if i + 1 == len(words) else f"{label}-step{i}"
        lines.append(f"{name} is receive ({start}, ({source}, {offset}, {word}))\n")
        start = name
    return "".join(lines)


LAYOUT = walk("complete", HEADER + CHAIN) + """
bind is transport virtio-pci block-layout
regions is transport virtio-pci layout-regions
notify is transport virtio-pci queue-notification
empty : List (Int, Int) is Empty
bars is empty append (4, 16384)
layout is bind (complete, (owner, bars))
stale is (7, 4, 0, 0, 3, 0)
"""


def variant(label, changes):
    words = [(offset, changes.get(offset, word)) for offset, word in CHAIN]
    return walk(label, HEADER + words) + f"{label}-layout is bind ({label}, (owner, bars))\n"


class VirtioPCI(PublishedComparison):
    show_stages = True

    def compare_pci(self, cases, extra=""):
        calls, expected = zip(*cases, strict=True)
        body = SETUP + extra + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, TRANSPORT, [PCI], display(expected), check_file=True)

    def test_walk(self):
        self.compare_pci([
            ("ask initial", Some(0)), ("ask header", Some(152)),
            ("ask gateway", Some(112)), ("caps gateway", None),
            ("ask length", Some(128)), ("caps length", None),
            ("ask complete", None), ("caps complete", Some(ROWS)),
            ("caps (receive (complete, (owner, 64, 0)))", None),
        ], walk("header", HEADER) + walk("gateway", CHAIN[:2], "header")
           + walk("length", CHAIN[2:6], "gateway") + walk("complete", CHAIN[6:], "length"))

    def test_owner(self):
        wrong = [(8, 3, 0, 0, 3, 0), (7, 4, 0, 0, 3, 0), (7, 3, 1, 0, 3, 0),
                 (7, 3, 0, 1, 3, 0), (7, 3, 0, 0, 6, 0), (7, 3, 0, 0, 3, 1)]
        invalid = [(0, 3, 0, 0, 3, 0), (7, 0, 0, 0, 3, 0), (7, 3, 65536, 0, 3, 0),
                   (7, 3, 0, 256, 3, 0), (7, 3, 0, 0, 32, 0), (7, 3, 0, 0, 3, -1)]
        self.compare_pci([
            *((f"ask (begin {display(key)})", None) for key in invalid),
            *((f"ask (receive (header, ({display(key)}, 152, 99345)))", None) for key in wrong),
            ("ask (receive (header, (owner, 152, 99345)))", Some(132)),
            ("ask (receive (header, (owner, 132, 99345)))", None),
            ("ask (receive (header, (owner, 152, 4294967296)))", None),
            ("ask (receive (header, (owner, 152, -1)))", None),
        ], walk("header", HEADER))

    def test_headers(self):
        bad = [[(0, 0x10441AF4)], [(0, 0x10011AF4)], [(0, 0x1042FFFF)],
               HEADER[:1] + [(4, 0)], HEADER[:2] + [(12, 1 << 16)],
               *(HEADER[:3] + [(52, value)] for value in (0, 60, 65, 255))]
        self.refusals(bad)

    def test_links(self):
        bad = [
            [(64, 0x4001)], [(64, 0x5001), (80, 0x4001)],
            [(64, 0x4811)], [(64, 0x050F0009)], [(64, 0x02100009)],
            [(64, 0x01100009), (68, 4), (72, 0), (76, 8), (80, 0)],
            [(64, 0x05145009)], [(64, 0x0514F409), (244, 0x01100009)],
            [(64, 0x80105009), (80, 0x01104C09), (84, 4), (88, 0), (92, 0)],
        ]
        self.refusals([HEADER[:3] + [(52, 64)] + tail for tail in bad])

    def refusals(self, samples):
        setup, cases = "", []
        for i, words in enumerate(samples):
            label = f"case{i}"
            setup += walk(label, words)
            cases.extend([(f"ask {label}", None), (f"caps {label}", None)])
        self.compare_pci(cases, setup)

    def test_extensions(self):
        words = HEADER[:3] + [
            (52, 64), (64, 0xEE105009), (80, 0x01106009), (84, 6),
            (96, 0x01180009), (100, 0x12340002), (104, 0), (108, 56),
        ]
        self.compare_pci([
            ("caps extended", Some([(96, 1, 2, 0, 56, 0)])),
            ("ask extended", None),
        ], walk("extended", words))

    def test_regions(self):
        self.compare_pci([
            ("regions (layout, owner)", Some(ROWS)),
            ("regions (layout, stale)", None),
            ("regions (bind (complete, (stale, bars)), owner)", None),
            ("regions (bind (complete, (owner, empty)), owner)", None),
            ("regions (bind (complete, (owner, bars append (4, 16384))), owner)", None),
            ("regions (bind (complete, (owner, empty append (4, 16383))), owner)", None),
            ("regions (bind (complete, (owner, bars append (6, 4096))), owner)", None),
            ("regions (bind (complete, (owner, bars append (1, 0))), owner)", None),
            ("regions (bind (complete, (owner, bars append (1, 18446744073709551616))), owner)", None),
        ], LAYOUT)

    def test_notification(self):
        self.compare_pci([
            ("notify (layout, (owner, 0, 0))", Some((132, 4, 12288, 4096, 0, 2))),
            ("notify (layout, (owner, 0, 1023))", Some((132, 4, 12288, 4096, 4092, 2))),
            ("notify (layout, (owner, 0, 1024))", None),
            ("notify (layout, (owner, 1, 0))", None),
            ("notify (layout, (stale, 0, 0))", None),
            ("notify (shared-layout, (owner, 0, 65535))", Some((132, 4, 12288, 2, 0, 2))),
            ("notify (shared-layout, (owner, 0, 65536))", None),
            ("notify (shared-layout, (owner, 0, -1))", None),
            ("notify (wide-layout, (owner, 0, 65535))", None),
        ], LAYOUT + variant("shared", {124: 2, 128: 0}) + variant("wide", {128: 1 << 31}))

    def test_feature_fields(self):
        setup = selected_site("site") + """
location is transport virtio-pci feature-field
read : Optional Int is None
"""
        cases = []
        for owner, step, field, write, value in EXCHANGE:
            output = f"Some {value}" if write else "read"
            request = f"Some ({step}, {field[4]}, {field[5]}, {output})"
            expected = Some((owner, step, field, Some(value) if write else None))
            cases.append((f"location (site, {request})", expected))
        for invalid in ["0, 20, 1, read", "16, 20, 1, read", "1, 20, 2, read",
                        "2, 20, 1, Some 0", "6, 0, 4, read", "6, 0, 4, Some 2",
                        "7, 4, 4, Some 1", "7, 21, 1, read", "11, 12, 4, read",
                        "11, 12, 4, Some 4294967296", "11, 16, 4, Some 0"]:
            cases.append((f"location (site, Some ({invalid}))", None))
        self.compare_pci(cases, setup)

    def test_survey_fields(self):
        setup = selected_site("site") + selected_site("short", [
            (*row[:4], 23, row[5]) if row[1] == 4 else row for row in ROWS
        ]) + "project is transport virtio-pci survey-field\n"
        cases = []
        for request, (owner, step, field, write, _) in zip(SURVEY, DISCOVERY, strict=True):
            operation = display((step, request[1:5]))
            expected = Some((owner, step, field, Some(0) if write else None))
            cases.append((f"project (site, Some {operation})", expected))
        for invalid in [(15, 1, 20, 1, False), (31, 1, 21, 1, False), (19, 1, 22, 2, False),
                        (20, 1, 22, 2, True), (19, 1, 22, 4, True), (19, 1, 28, 2, True),
                        (19, 4, 22, 2, True), (16, 3, 0, 1, False), (27, 4, 20, 1, False)]:
            cases.append((f"project (site, Some {display((invalid[0], invalid[1:]))})", None))
        cases.append(("project (short, Some (27, (4, 20, 4, false)))", None))
        self.compare_pci(cases, setup)

    def test_survey_reports(self):
        setup = selected_site("site") + QUEUE_REPORTS + "decode is transport virtio-pci survey-words\n"
        invalid = (0, 0, 0, 0, False, 0)
        cases = [("decode (site, q14)", SURVEY)]
        for _, step, field, write, value in DISCOVERY:
            # Keep the direction and value but cross the common and block regions.
            wrong = (*field[:2], 8192 if field[2] == 0 else 0, *field[3:])
            row = (CONTROLLER, step, wrong, write, value)
            cases.append((f"decode (site, q0 append {display(row)})", [invalid]))
        for part in (0, 2):
            for i in range(len(DISCOVERY[3][part])):
                row = list(DISCOVERY[3])
                fields = list(row[part])
                fields[i] += 1
                row[part] = tuple(fields)
                cases.append((f"decode (site, q0 append {display(tuple(row))})", [invalid]))
        wrong = (*DISCOVERY[3][:-1], 1)
        cases.append((f"decode (site, q3 append {display(wrong)} append {display(DISCOVERY[4])})",
                      SURVEY[:3] + [invalid, SURVEY[4]]))
        self.compare_pci(cases, setup)

    def test_reference_fields(self):
        setup = selected_site("site") + selected_site("missing", ROWS[1:]) + """
project is transport virtio-pci reference-field
absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
"""
        cases = [("project (site, absent)", None)]
        for i, reference in enumerate(REFERENCES):
            cases.append((f"project (site, Some {reference})", Some(PUBLICATIONS[i])))
        for name, gate, bar, base, size in [
                ("tight", 236, 5, 4, 56), ("short", 132, 4, 0, 55),
                ("crossed", 132, 4, 2**32 - 52, 56), ("unaligned", 132, 4, 2, 56),
                ("bad-bar", 132, 6, 0, 56), ("late", 240, 4, 0, 56),
                ("odd", 133, 4, 0, 56)]:
            rows = [(gate, 5, 0, 0, 0, 0), *ROWS[1:-1], (64, 1, bar, base, size, 0)]
            setup += selected_site(name, rows)
            expected = Some((CONTROLLER, REFERENCES[2], (236, 5, 4, 56, 48, 8))) if name == "tight" else None
            cases.append((f"project ({name}, Some {REFERENCES[2]})", expected))
        cases.append((f"project (missing, Some {REFERENCES[0]})", None))
        for i, value in [(0, 8), (1, 4), (2, 256), (3, 1), (4, 0), (5, 0)]:
            key = list(KEY)
            key[i] = value
            cases.append((f"project (site, Some {(tuple(key), 1, 31, 0)})", None))
        for role, label, offset in [(0, 31, 0), (4, 31, 0), (1, 0, 0), (2, 32, 128), (3, 33, 148)]:
            cases.append((f"project (site, Some {(KEY, role, label, offset)})", None))
        self.compare_pci(cases, setup)

    def test_reference_reports(self):
        setup = selected_site("site") + f"""
project is transport virtio-pci reference-field
published? is transport virtio-pci reference-published?
pending is project (site, Some {REFERENCES[1]})
none-ready : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
absent is project (site, none-ready)
"""
        cases = [
            ("published? (pending, (pending, true))", True),
            ("published? (pending, (pending, false))", False),
            ("published? (absent, (absent, true))", False),
            ("published? (pending, (absent, true))", False),
            ("published? (absent, (pending, true))", False),
            (f"published? (pending, (Some {PUBLICATIONS[0]}, true))", False),
            (f"published? (pending, (Some {PUBLICATIONS[2]}, true))", False),
        ]
        owner, reference, field = PUBLICATIONS[1]
        for group, values in enumerate((owner, reference[0], reference[1:], field)):
            for i in range(len(values)):
                altered = list(values)
                altered[i] += 1
                groups = [owner, reference[0], reference[1:], field]
                groups[group] = tuple(altered)
                report = (groups[0], (groups[1], *groups[2]), groups[3])
                cases.append((f"published? (pending, (Some {report}, true))", False))
        half = (owner, reference, (*field[:-1], 4))
        cases.append((f"published? (pending, (Some {half}, true))", False))
        self.compare_pci(cases, setup)

    def test_activation_fields(self):
        setup = selected_site("site") + selected_site("missing", ROWS[1:]) + selected_site("short", [
            (*row[:4], 29, row[5]) if row[1] == 1 else row for row in ROWS
        ]) + """
project is transport virtio-pci activation-field
read : Optional Int is None
absent : Optional (Int, Int, Int, Optional Int) is None
"""
        cases = [
            ("project (site, absent)", None),
            ("project (missing, Some (31, 20, 1, read))", None),
            ("project (short, Some (36, 28, 2, Some 1))", None),
        ]
        for owner, step, field, write, value in ENABLING:
            output = f"Some {value}" if write else "read"
            request = f"Some ({step}, {field[4]}, {field[5]}, {output})"
            expected = Some((owner, step, field, Some(value) if write else None))
            cases.append((f"project (site, {request})", expected))
        for invalid in ["30, 20, 1, read", "49, 20, 1, read", "31, 20, 2, read", "32, 21, 2, read",
                        "33, 22, 1, read", "34, 24, 4, read", "35, 28, 2, Some 1",
                        "36, 28, 2, read", "36, 28, 2, Some 0", "36, 24, 2, Some 1",
                        "37, 30, 2, read", "41, 20, 1, Some 15", "42, 20, 1, read",
                        "42, 20, 1, Some 0", "42, 20, 1, Some 11", "42, 21, 1, Some 15",
                        "43, 18, 2, read", "44, 22, 2, Some 0"]:
            cases.append((f"project (site, Some ({invalid}))", None))
        self.compare_pci(cases, setup)

    def test_activation_reports(self):
        setup = selected_site("site") + """
decode is transport virtio-pci activation-words
a0 : List ((Int, Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int, Int, Int), Boolean, Int) is Empty
""" + prefixes(ENABLING, "a")
        invalid = (0, 0, 0, False, 0)
        cases = [("decode (site, a18)", ACTIVATION),
                 (f"decode (site, a18 append {display(ENABLING[-1])})", [invalid])]
        for part in (0, 2):
            for i in range(len(ENABLING[5][part])):
                row = list(ENABLING[5])
                fields = list(row[part])
                fields[i] += 1
                row[part] = tuple(fields)
                cases.append((f"decode (site, a0 append {display(tuple(row))})", [invalid]))
        for i, step, write, value in [(5, 35, True, 1), (5, 36, True, 0), (5, 36, False, 1),
                                      (11, 42, True, 11), (11, 42, False, 15), (11, 43, True, 15)]:
            row = (CONTROLLER, step, ENABLING[i][2], write, value)
            cases.append((f"decode (site, a{i} append {display(row)} append {display(ENABLING[i+1])})",
                          ACTIVATION[:i] + [invalid, ACTIVATION[i+1]]))
        self.compare_pci(cases, setup)

    def test_feature_reports(self):
        def sample(rows):
            return Some(((CONTROLLER, ROWS), rows))

        rejected = (0, 0, 0, False, 0)
        cases = [
            ("collect-features (layout, (owner, f0))", sample([])),
            ("collect-features (layout, (owner, f15))", sample(REPORTS)),
            ("collect-features (layout, (stale, f0))", None),
            ("collect-features (layout, (owner, extra))", sample([rejected])),
        ]
        owner, step, field, write, value = EXCHANGE[1]
        wrong = []
        for part in (owner, field):
            for index in range(len(part)):
                changed = list(part)
                changed[index] += 1
                wrong.append((tuple(changed), field) if part == owner else (owner, tuple(changed)))
        for source, target in wrong + [(owner, (132, 4, 8192, 4096, 20, 1))]:
            row = (source, step, target, write, value)
            reports = f"f1 append {display(row)} append {display(EXCHANGE[2])}"
            cases.append((f"collect-features (layout, (owner, {reports}))",
                          sample([REPORTS[0], rejected, REPORTS[2]])))
        self.compare_pci(cases, LAYOUT + FEATURES + f"extra is f15 append {display(EXCHANGE[-1])}\n")

    def test_running_fields(self):
        common = [(1, 20, 1), (1, 21, 1), (1, 18, 2), (1, 22, 2),
                  (1, 24, 2), (1, 28, 2), (1, 30, 2)]
        reads = common + [(4, i, 4) for i in [0, 4, 8, 12, 20]] + common[1::-1]
        fields = [(132, 4, 0 if kind == 1 else 8192, 4096, offset, width)
                  for kind, offset, width in reads]
        setup = LAYOUT + variant("short", {108: 23}) + variant("shared", {128: 0}) + """
location is transport virtio-pci running-site
map-fields is transport virtio-pci running-fields
notice is transport virtio-pci running-notice
site is location (layout, owner)
old is location (layout, stale)
shared-site is location (shared-layout, owner)
start : List (Int, Int, Int) is Empty
""" + "reads is start" + "".join(f" append {row}" for row in reads) + "\n"
        cases = [
            ("site", Some(((*OWNER, 4096), ROWS))),
            ("old", None),
            ("map-fields (site, reads)", fields),
            ("map-fields (old, reads)", []),
            ("map-fields (location (short-layout, owner), reads)", []),
            ("notice (old, 0)", None),
            ("notice (site, 1023)", Some((132, 4, 12288, 4096, 4092, 2))),
            ("notice (site, 1024)", None),
            ("notice (shared-site, 65535)", Some((132, 4, 12288, 4096, 0, 2))),
            ("notice (shared-site, 65536)", None),
        ]
        for invalid in [(1, 20, 2), (1, 24, 1), (1, 26, 2), (1, 32, 4), (4, 20, 1),
                        (4, -4, 4), (4, 16, 4), (2, 0, 2), (3, 0, 1), (5, 0, 4), (0, 0, 4)]:
            cases.append((f"map-fields (site, start append (1, 20, 1) append {invalid})", []))
        self.compare_pci(cases, setup)

    def test_interrupt_field(self):
        source = (*OWNER, 4096)
        notify = (132, 4, 12288, 4096, 4092, 2)
        self.compare_pci([
            ("interrupt (layout, line)", Some((source, notify, (132, 4, 4096, 4096, 0, 1)))),
            ("interrupt (odd-layout, line)", Some((source, notify, (132, 4, 4097, 1, 0, 1)))),
            ("interrupt (layout, absent)", None),
            ("interrupt (layout, Some (owner, true, 1023))", None),
            ("interrupt (layout, Some (stale, false, 1023))", None),
            ("interrupt (layout, Some (owner, false, 1024))", None),
            ("interrupt (short-layout, line)", None),
            ("interrupt (outside-layout, line)", None),
        ], LAYOUT + variant("odd", {88: 4097, 92: 1}) + variant("short", {92: 0})
           + variant("outside", {88: 16384, 92: 1}) + """
interrupt is transport virtio-pci block-interrupt
absent : Optional ((Int, Int, Int, Int, Int, Int), Boolean, Int) is None
line is Some (owner, false, 1023)
""")

    def test_interrupt_bits(self):
        self.compare_pci([
            ("bits (empty append 0)", Some((False, False))),
            ("bits (empty append 1)", Some((True, False))),
            ("bits (empty append 2)", Some((False, True))),
            ("bits (empty append 3)", Some((True, True))),
            ("bits empty", None), ("bits (empty append 1 append 0)", None),
            *((f"bits (empty append ({value}))", None) for value in [-1, 4, 5, 255, 257]),
        ], """
bits is transport virtio-pci interrupt-bits
empty : List Int is Empty
""")

    def test_bad_regions(self):
        setup = LAYOUT
        cases = []
        for i, changes in enumerate([
            {76: 55}, {72: 2, 76: 56}, {124: 1}, {120: 12289, 124: 2},
            {128: 1}, {128: 6}, {92: 0}, {108: 7}, {104: 8194, 108: 8},
            {104: 4096}, {132: 0x06147009}, {100: 6},
        ]):
            setup += variant(f"bad{i}", changes)
            cases.append((f"regions (bad{i}-layout, owner)", None))
        self.compare_pci(cases, setup)

    def test_preference(self):
        extra = [(164, 0x01109809), (168, 2), (172, 0), (176, 56)]
        first = [(164, 1, 2, 0, 56, 0), *ROWS[:-1]]
        self.compare_pci([
            ("regions (bind (two, (owner, available)), owner)", Some(first)),
            ("regions (bind (two, (owner, bars)), owner)", Some(ROWS)),
            ("regions (bind (two, (owner, small)), owner)", Some(ROWS)),
        ], LAYOUT + walk("two", HEADER[:3] + [(52, 164)] + extra + CHAIN) + """
available is bars append (2, 56)
small is bars append (2, 55)
""")

    def test_gateway_limit(self):
        at_end = [*ROWS]
        at_end[2] = (96, 4, 4, 2**32 - 8, 8, 0)
        self.compare_pci([
            ("regions (bind (last, (owner, large)), owner)", Some(at_end)),
            ("regions (bind (past, (owner, large)), owner)", None),
        ], LAYOUT + variant("last", {104: 2**32 - 8, 108: 8})
           + variant("past", {104: 2**32 - 8, 108: 12}) + """
large is empty append (4, 8589934592)
""")


if __name__ == "__main__":
    unittest.main()
