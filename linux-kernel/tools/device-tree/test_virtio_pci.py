"""TK-VIRTIO-PCI-001. Invented, ordered PCI configuration observations."""

import unittest

from published_directory import PublishedComparison
from test_block_read import TRANSPORT, VIRTIO
from test_device_tree import Some, display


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


def walk(label, words, start="initial", source="owner"):
    lines = []
    for i, (offset, word) in enumerate(words):
        name = label if i + 1 == len(words) else f"{label}-step{i}"
        lines.append(f"{name} is receive ({start}, ({source}, {offset}, {word}))\n")
        start = name
    return "".join(lines)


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


if __name__ == "__main__":
    unittest.main()
