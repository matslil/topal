"""TK-VIRTIO-PORT-001. A serialized block queue over invented observations."""

from struct import pack
import unittest

from published_directory import PublishedComparison
from test_block_read import BLOCK, DRIVERS, TRANSPORT, VIRTIO
from test_device_tree import Some, display
from test_virtio_config import CONFIG, FEATURES, READY
from test_virtio_message import expected


OPEN = FEATURES + READY + """
layout is transport virtio-config active-layout
open is transport virtio-block open-port
phase is transport virtio-block port-phase
identify is transport virtio-block reserve-identity
send is transport virtio-block reserve-read
frame is transport virtio-block port-frame
storage is transport virtio-block port-identity-buffer
position is transport virtio-block ring-position
read is drivers block-read block-read
ask is drivers block-read block-request
port is open (layout ready, (0, 0))
region is Some (7, 3, 1048576, 2097152, 512, 65536)
pending is read (region, (11, 0, 8193, 8193))
first is send (port, ask pending)
inquiry is identify (port, 55)
"""
INQUIRY = display(Some(((7, 3, 55, 0, 0), pack("<IIQ", 8, 0, 0), 21)))


class VirtioPort(PublishedComparison):
    show_stages = True

    def compare_port(self, cases, setup=""):
        calls, answers = zip(*cases, strict=True)
        body = OPEN + setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, DRIVERS + TRANSPORT, [BLOCK, VIRTIO, CONFIG],
                          "(" + ", ".join(answers) + ")", check_file=True)

    def test_open(self):
        self.compare_port([
            ("phase port", "Idle"),
            ("phase (open (layout enabled, (0, 0)))", "Unavailable"),
            ("phase (open (layout ready, (1, 0)))", "Unavailable"),
            ("phase (open (layout ready, (0, 1)))", "Unavailable"),
            ("phase (open (layout ready, (1, 1)))", "Unavailable"),
            ("frame port", "None"),
            ("phase (identify (port, 0))", "Idle"),
            ("phase (send (port, Some (7, 4, 11, 512, 512)))", "Idle"),
            ("phase (send (port, Some (7, 3, 11, 0, 66048)))", "Idle"),
        ])

    def test_budget(self):
        session = (7, 3, 25165824, 512, 65536)
        cases = [("phase port", "Idle")]
        for i, bad in [(0, 256), (1, 255), (1, 65536), (2, 0), (2, 256), (3, 255), (4, 65536)]:
            budget = [0, 256, 4096, 254, 65537]
            budget[i] = bad
            data = display(Some((session, tuple(budget))))
            cases.append((f"phase (open ({data}, (0, 0)))", "Unavailable"))
        self.compare_port(cases)

    def test_reservation(self):
        self.compare_port([
            ("phase first", "Prepared"),
            ("frame first", expected(2048, 17)),
            ("frame inquiry", INQUIRY),
            ("storage inquiry", display(Some(bytes(20) + b"\xff"))),
            ("storage first", "None"),
            ("frame (send (inquiry, ask pending))", INQUIRY),
            ("frame (identify (first, 55))", expected(2048, 17)),
            ("frame (send (first, Some (7, 3, 12, 0, 512)))", expected(2048, 17)),
        ])

    def test_wrap(self):
        cases = []
        for count, depth in [(0, 4), (255, 256), (256, 256), (65534, 32768),
                             (65535, 32768), (65536, 32768), (2**64 - 1, 256), (2**64, 256)]:
            value = (count % depth, count & 0xFFFF, (count + 1) & 0xFFFF)
            cases.append((f"position ({count}, {depth})", display(Some(value))))
        self.compare_port(cases + [
            ("position (-1, 256)", "None"),
            ("position (1, 0)", "None"),
            ("position (1, 7)", "None"),
            ("position (1, 65536)", "None"),
        ])


if __name__ == "__main__":
    unittest.main()
