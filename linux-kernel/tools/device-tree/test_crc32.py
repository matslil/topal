"""TK-DEC-514. The reflected GPT checksum, including split reads."""

import unittest
from zlib import crc32

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import Some, display


CRC32 = KERNEL / "kernel/checksums/crc32.t"
CHECKSUMS = "use library checksums (version is v0.1)\n"
BASE = """
checksum is checksums crc32 crc32
empty : List Int is Empty
"""


class Crc32(PublishedComparison):
    show_stages = True

    def compare_crc(self, cases, setup=""):
        calls, expected = zip(*cases, strict=True)
        body = BASE + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, CHECKSUMS, [CRC32], display(expected), check_file=True)

    def test_values(self):
        prior = 0xD901354F
        prefix, suffix = b"\x00\x80\xff", b"01234"
        middle = crc32(prefix, prior)
        whole = crc32(prefix + suffix, prior)
        self.compare_crc([
            ("checksum (0, sample)", Some(0xCBF43926)),
            ("checksum (0, empty)", Some(0)),
            ("checksum (4294967295, empty)", Some(0xFFFFFFFF)),
            ("checksum (seed, part)", Some(middle)),
            (f"checksum ({middle}, more)", Some(whole)),
            ("checksum (seed, part concat more)", Some(whole)),
            ("checksum (-1, sample)", None),
            ("checksum (4294967296, sample)", None),
            ("checksum (0, sample append (-1))", None),
            ("checksum (0, sample append 256)", None),
        ], f"""
sample : List Int is {display(b"123456789")}
seed is {prior}
part : List Int is {display(prefix)}
more : List Int is {display(suffix)}
""")

    def test_transition(self):
        # Check the affine origin and all input and register columns.
        cases = [("checksum (0, empty append 0)", Some(crc32(bytes(1))))]
        for i in range(40):
            seed, byte = (1 << i) & 0xFFFFFFFF, (1 << i) >> 32
            cases.append((f"checksum ({seed}, empty append {byte})",
                          Some(crc32(bytes([byte]), seed))))
        self.compare_crc(cases)

    def test_table(self):
        # A complete 128-slot table in 32 separately checksummed pieces.
        setup = "zero is empty append 0\n"
        for i in range(9):
            prior = "zero" if not i else f"padding{i - 1}"
            setup += f"padding{i} is {prior} concat {prior}\n"
        self.compare_crc([
            ("digest", Some(crc32(bytes(16384)))),
            ("checksum (0, padding8)", Some(crc32(bytes(512)))),
        ], setup + """
pages is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 32))
add is fn (prior : Optional Int, data : List Int) -> Optional Int
  absent : Optional Int is None
  prior
    None then absent
    Some seed then checksum (seed, data)
digest is pages fold (Some 0) { previous, i } add (previous, padding8)
""")


if __name__ == "__main__":
    unittest.main()
