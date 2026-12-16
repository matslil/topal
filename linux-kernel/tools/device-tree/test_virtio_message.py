"""TK-VIRTIO-MESSAGE-001. Compare ordinary values for invented block sessions."""

from struct import pack
import unittest

from published_directory import PublishedComparison
from test_block_read import BLOCK, BUS, DRIVERS, MAX, SECTORS, SELECTED, START, TRANSPORT, VIRTIO
from test_device_tree import Some, display


COMMAND = """
submit is transport virtio-block read-command
frame is transport virtio-block command-frame
first is submit ((disk, 513), initial)
"""
COMPLETION = SECTORS + """
returned is transport virtio-block returned-read
deliver is drivers block-read block-delivery
one is Some (7, 3, 11, 1024, 1)
two is Some (7, 3, 11, 1025, 1)
progress is finish (window, returned ((first, one), (513, left append 0)))
second is submit ((disk, 513), ask progress)
last is right append 0
correct is returned ((second, two), (513, last))
done is finish (progress, correct)
"""
IDENTITY = """
identify is transport virtio-block identity-command
storage is transport virtio-block identity-buffer
answer is transport virtio-block returned-identity
serial is transport virtio-block identity-observation
command is identify (disk, (12, 21))
token is Some (7, 3, 12, 0, 0)
"""
# The synthetic provider on queue 42 supplies a submission number and
# one sector of data. Only the reader can select a sector and ticket.
SECTOR_RECEIPTS = """
transfer is transport virtio-block reader-transfer
inspect-frame is transport virtio-block reader-frame
receipts is fn (
  ordinal : Int, data : List Int
) -> (((Int, Int, Int, Int), (Int, Int, Int), (Int, Int, Int)), ((Int, Int, Int, Int), Int, Optional (Int, Int, Int)), ((Int, Int, Int, Int), List Int))
  key is (7, 3, 42, ordinal)
  index is ordinal - 1
  posted is (key, (index, ordinal, 0), (0, 4096, 512))
  seen is (key, ordinal, Some (index, 0, 513))
  (posted, seen, (key, data append 0))
"""


def field(name, value):
    return (f"{name}-low : List Int is {display(value[:10])}\n"
            f"{name}-high : List Int is {display(value[10:])}\n"
            f"{name} is {name}-low concat {name}-high\n")


def expected(sector, count=1, *, ticket=11):
    key = (7, 3, ticket, sector, count)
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

    def test_completion(self):
        delivery = Some(((7, 3, 524288, 8192, 512, 512), 11, 510, 5, [11, 12, 13, 14, 15]))
        self.compare([
            ("frame first", expected(1024)),
            ("frame second", expected(1025)),
            ("deliver (progress, owner)", "None"),
            ("result (done, owner)", SELECTED),
            ("deliver (done, owner)", display(delivery)),
            ("frame (submit ((disk, 513), ask done))", "None"),
            ("result (finish (done, correct), owner)", SELECTED),
            ("result (finish (window, correct), owner)", "ReadPending"),
        ], COMPLETION)

    def test_routing(self):
        cases = []
        for i in range(5):
            changed = [7, 3, 11, 1025, 1]
            changed[i] += 1
            cases.append((f"result (finish (progress, returned ((second, Some {display(tuple(changed))}), "
                          "(513, last))), owner)", "ReadPending"))
        self.compare(cases + [
            ("result (finish (progress, old), owner)", "ReadPending"),
            ("result (finish (progress, missing), owner)", "ReadPending"),
            ("result (finish (progress, refused), owner)", "ReadPending"),
            ("result (done, owner)", SELECTED),
        ], COMPLETION + """
absent : Optional (Int, Int, Int, Int, Int) is None
old is returned ((second, one), (1, left-edge))
missing is returned ((second, absent), (513, last))
refused is returned ((submit ((disk, 512), ask progress), two), (513, last))
""")

    def test_lengths(self):
        cases = [
            ("0, last", "InvalidReadReply"),
            ("512, last", "InvalidReadReply"),
            ("514, last", "InvalidReadReply"),
            ("513, right", "InvalidReadReply"),
            ("513, last append 0", "InvalidReadReply"),
            ("512, right", "InvalidReadReply"),
            ("514, last append 0", "InvalidReadReply"),
            ("513, last", SELECTED),
        ]
        self.compare([
            (f"result (finish (progress, returned ((second, two), ({pair}))), owner)", answer)
            for pair, answer in cases
        ], COMPLETION)

    def test_errors(self):
        self.compare([
            ("result (failed, owner)", "ReadIoError"),
            ("io data", "Empty"),
            ("deliver (failed, owner)", "None"),
            ("result (finish (failed, correct), owner)", "ReadIoError"),
            ("result (finish (progress, unsupported), owner)", "UnsupportedRead"),
            ("unsupported data", "Empty"),
            ("result (finish (progress, sentinel), owner)", "InvalidReadReply"),
            ("result (finish (progress, invalid), owner)", "InvalidReadReply"),
            ("result (finish (progress, bad), owner)", "InvalidReadReply"),
            ("result (done, owner)", SELECTED),
        ], COMPLETION + """
io is returned ((second, two), (513, right append 1))
failed is finish (progress, io)
unsupported is returned ((second, two), (513, right append 2))
sentinel is returned ((second, two), (513, right append 255))
invalid is returned ((second, two), (513, right append (-1)))
outside is (right select-index (0 .. 511)) append 256 append 0
bad is returned ((second, two), (513, outside))
""")

    def test_identity_frame(self):
        key = (7, 3, 12, 0, 0)
        self.compare([
            ("frame command", display(Some((key, pack("<IIQ", 8, 0, 0), 21)))),
            ("storage command", display(Some(bytes(20) + b"\xff"))),
            ("storage first", "None"),
            ("storage small", "None"),
            ("frame small", "None"),
            ("frame (identify (disk, (0, 21)))", "None"),
            ("frame (identify ((7, 0, 1040, 512, 512), (12, 21)))", "None"),
        ], IDENTITY + "small is identify (disk, (12, 20))\n")

    def test_serial(self):
        names = [b"", b"topal-root", b"19-character-serial", b"0123456789abcdefghij"]
        setup = IDENTITY
        cases = []
        for i, name in enumerate(names):
            setup += field(f"id{i}", name.ljust(20, b"\0"))
            cases.append((f"serial (answer ((command, token), (21, id{i} append 0)))",
                          display(Some((7, 3, 12, name)))))
        self.compare(cases, setup)

    def test_padding(self):
        valid = list(b"topal-root".ljust(20, b"\0"))
        setup = IDENTITY + field("good", valid)
        cases = [("serial (answer ((command, token), (21, good append 0)))",
                  display(Some((7, 3, 12, b"topal-root"))))]
        for i, (offset, value) in enumerate([(19, 42), (1, 0), (0, 128), (3, 255), (0, 256)]):
            bad = valid.copy()
            bad[offset] = value
            setup += field(f"bad{i}", bad)
            cases.append((f"answer ((command, token), (21, bad{i} append 0))", "InvalidIdentity"))
        self.compare(cases, setup)

    def test_identity_response(self):
        cases = [
            ("command, token", "20, complete", "InvalidIdentity"),
            ("command, token", "21, name", "InvalidIdentity"),
            ("command, token", "22, complete append 0", "InvalidIdentity"),
            ("command, token", "21, name append 1", "IdentityIoError"),
            ("command, token", "21, name append 2", "UnsupportedIdentity"),
            ("command, token", "21, name append 255", "InvalidIdentity"),
            ("first, token", "21, complete", "NoIdentityReply"),
            ("command, Some (7, 4, 12, 0, 0)", "21, complete", "NoIdentityReply"),
            ("command, Some (7, 3, 13, 0, 0)", "21, complete", "NoIdentityReply"),
            ("command, Some (7, 3, 12, 0, 1)", "21, complete", "NoIdentityReply"),
        ]
        self.compare([
            (f"answer (({command}), ({pair}))", result) for command, pair, result in cases
        ] + [
            ("serial (answer ((command, token), (21, complete)))",
             display(Some((7, 3, 12, b"topal-root")))),
            ("serial (answer ((command, token), (21, name append 1)))", "None"),
            ("result (finish (window, wrong), owner)", "ReadPending"),
        ], IDENTITY + field("name", b"topal-root".ljust(20, b"\0")) + """
complete is name append 0
wrong is transport virtio-block returned-read ((command, token), (21, complete))
""")


if __name__ == "__main__":
    unittest.main()
