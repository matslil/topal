"""TK-VIRTIO-MESSAGE-001. Compare ordinary values for invented block sessions."""

from struct import pack
import unittest

from published_directory import PublishedComparison
from test_block_read import BLOCK, BUS, DRIVERS, MAX, START, TRANSPORT, VIRTIO
from test_device_tree import Some, display


COMMAND = """
submit is transport virtio-block read-command
frame is transport virtio-block command-frame
first is submit ((disk, 513), initial)
"""


def expected(sector, count=1):
    key = (7, 3, 11, sector, count)
    return display(Some((key, pack("<IIQ", 0, 0, sector), 512 * count + 1)))


class VirtioMessage(PublishedComparison):
    show_stages = True

    def compare(self, cases, setup=""):
        calls, answers = zip(*cases, strict=True)
        body = START + BUS + COMMAND + setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, DRIVERS + TRANSPORT, [BLOCK, VIRTIO],
                          "(" + ", ".join(answers) + ")", check_file=True)

    def test_header(self):
        sector = 0xFEDCBA9876543210
        maximum = 2**32 - 512
        self.compare([
            ("frame first", expected(1024)),
            ("frame (submit ((disk, 513), Some (7, 3, 11, 0, 512)))", expected(0)),
            ("frame (submit ((large, 4097), aligned))", expected(1032, 8)),
            ("frame (submit ((wide, 513), high))", expected(sector)),
            ("frame (submit ((wide, 513), final))", expected(MAX - 1)),
            ("frame (submit ((wide, available), big))", expected(0, maximum // 512)),
            ("frame (submit ((wide, available - 1), big))", "None"),
        ], f"""
large is (7, 3, 1040, 4096, 4096)
aligned is Some (7, 3, 11, 528384, 4096)
wide is (7, 3, {MAX}, 512, {2**32 - 1})
high is Some (7, 3, 11, {sector * 512}, 512)
final is Some (7, 3, 11, {(MAX - 1) * 512}, 512)
available is {maximum + 1}
big is Some (7, 3, 11, 0, {maximum})
""")

    def test_admission(self):
        self.compare([
            ("frame first", expected(1024)),
            ("frame (submit ((disk, 512), initial))", "None"),
            ("frame (submit ((disk, 513), absent))", "None"),
            ("frame (submit ((disk, 513), Some (7, 3, 0, 0, 512)))", "None"),
            ("frame (submit ((disk, 513), Some (7, 4, 11, 0, 512)))", "None"),
            ("frame (submit ((disk, 513), Some (8, 3, 11, 0, 512)))", "None"),
            ("frame (submit ((disk, 1025), Some (7, 3, 11, 0, 1024)))", "None"),
            ("frame (submit ((disk, 513), Some (7, 3, 11, 532480, 512)))", "None"),
            ("frame (submit ((disk, 513), Some (7, 3, 11, 531968, 512)))", expected(1039)),
            ("frame (submit ((large, 4097), initial))", "None"),
            ("frame (submit ((large, 4097), Some (7, 3, 11, 512, 4096)))", "None"),
            ("frame (submit (((7, 3, 1040, 0, 512), 513), initial))", "None"),
        ], """
large is (7, 3, 1040, 4096, 4096)
absent : Optional (Int, Int, Int, Int, Int) is None
""")


if __name__ == "__main__":
    unittest.main()
