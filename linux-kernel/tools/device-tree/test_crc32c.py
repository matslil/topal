"""TK-DEC-456. Compare the byte transition with independent polynomial division."""

import unittest

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import Some, display


CRC = KERNEL / "kernel/checksums/crc32c.t"
CHECKSUMS = "use library checksums (version is v0.1)\n"
ONES = 0xFFFFFFFF


def reverse(word, width):
    return int(f"{word:0{width}b}"[::-1], 2)


def crc32c(data, seed=ONES):
    # Divide MSB first, reversing the input and result at the edges.
    remainder = reverse(seed, 32)
    for byte in data:
        remainder ^= reverse(byte, 8) << 24
        for _ in range(8):
            remainder <<= 1
            if remainder >> 32:
                remainder ^= 0x11EDC6F41
    return reverse(remainder, 32)


class Crc32c(PublishedComparison):
    def compare_crc(self, cases, setup=""):
        calls, expected = zip(*cases, strict=True)
        body = "sum is checksums crc32c crc32c\nempty : List Int is Empty\n"
        body += setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, CHECKSUMS, [CRC], display(expected), check_file=True)

    def test_values(self):
        self.assertEqual(crc32c(b"123456789"), 0x1CF96D7C)
        self.compare_crc([
            ("sum (0, empty)", Some(0)),
            ("sum (4294967295, empty)", Some(ONES)),
            ("sum (305419896, empty)", Some(0x12345678)),
            ("sum (4294967295, sample)", Some(0x1CF96D7C)),
            ("sum (4294967295, zeros)", Some(crc32c(bytes(8)))),
            ("sum (4294967295, zeros append 128)", Some(crc32c(bytes(8) + b"\x80"))),
            ("sum (-1, sample)", None),
            ("sum (4294967296, sample)", None),
            ("sum (0, sample append (-1))", None),
            ("sum (0, sample append 256)", None),
        ], f"sample : List Int is {display(b'123456789')}\nzeros : List Int is {display(bytes(8))}\n")

    def test_basis(self):
        # The transition is linear over the 32 register and 8 input bits.
        # Check each of those columns, including carry from the top bit.
        for start in range(0, 40, 8):
            if start:
                self.new_workspace()
            cases = []
            for i in range(start, start + 8):
                seed = (1 << i) & ONES
                byte = (1 << i) >> 32
                cases.append((f"sum ({seed}, empty append {byte})",
                              Some(crc32c(bytes([byte]), seed))))
            self.compare_crc(cases)

    def test_parts(self):
        first, second = b"\x00\x80\xffabc", b"xyz\x00"
        seed = 0x89ABCDEF
        middle = crc32c(first, seed)
        whole = Some(crc32c(first + second, seed))
        self.compare_crc([
            (f"sum ({seed}, prefix)", Some(middle)),
            (f"sum ({middle}, suffix)", whole),
            (f"sum ({seed}, prefix concat suffix)", whole),
            ("sum (0, suffix)", Some(crc32c(second, 0))),
        ], f"""
prefix : List Int is {display(first)}
suffix : List Int is {display(second)}
""")

    def test_primary_size(self):
        part = b"\x00\xfe\x80\x01"
        bindings = [f"row0 : List Int is {display(part)}"]
        for i in range(8):
            bindings.append(f"row{i + 1} is row{i} concat row{i}")
        self.compare_crc([
            ("sum (4294967295, row8 select-index (0 .. 1020))", Some(crc32c(part * 255))),
            ("sum (4294967295, row0)", Some(crc32c(part))),
        ], "\n".join(bindings))


if __name__ == "__main__":
    unittest.main()
