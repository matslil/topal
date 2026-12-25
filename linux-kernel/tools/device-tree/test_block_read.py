"""TK-BLOCK-READ-001. Static board facts and invented partition data."""

import json
import unittest

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import Some, display


BLOCK = KERNEL / "kernel/drivers/block-read.t"
VIRTIO = KERNEL / "kernel/transport/virtio-block.t"
BOARD = KERNEL / "kernel/arch/x86_64/board/q35-root.t"
MANIFEST = KERNEL / "labs/qemu/x86_64/manifest.json"
PROFILE = "use library board (version is v0.1)\n"
DRIVERS = "use library drivers (version is v0.1)\n"
TRANSPORT = "use library transport (version is v0.1)\n"
MAX = 2**64 - 1
START = """
read is drivers block-read block-read
ask is drivers block-read block-request
result is drivers block-read block-result
within is drivers block-read block-range?
region is Some (7, 3, 4096, 8192, 512, 1300)
owner is (7, 3, 11)
"""
PENDING = "ReadPending"
MISSING = "NoReadResult"
COMPLETE = f"""
finish is drivers block-read block-complete
disk is Some (7, 3, 32, 64, 4, 9)
window is read (disk, (11, 6, 12, 12))
left : List Int is {display([90, 91, 1, 2, 3, 4, 5, 6])}
right : List Int is {display([7, 8, 9, 10, 11, 12, 98, 99])}
chunk is (checked is ask window, status is Some 0, data is left)
progress is finish (window, chunk)
last is (checked is ask progress, status is Some 0, data is right)
done is finish (progress, last)
"""
DONE = "ReadBytes " + display(bytes(range(1, 13)))
OPERATIONS = """
partition is transport virtio-block virtio-partition
project is transport virtio-block virtio-read
receive is transport virtio-block virtio-return
finish is drivers block-read block-complete
"""
BUS = OPERATIONS + """
disk is (7, 3, 1040, 512, 512)
location is (7, 3, 1024, 16)
volume is partition (disk, location)
window is read (volume, (11, 510, 5, 5))
initial is ask window
range-one is project initial
"""
SECTORS = """
byte : List Int is Entry ( 0, Empty )
""" + "".join(
    f"bytes{i} is {prior} concat {prior}\n"
    for i, prior in enumerate(["byte"] + [f"bytes{j}" for j in range(8)])
) + f"""
left-edge : List Int is {display([11, 12])}
right-edge : List Int is {display([13, 14, 15])}
left is (bytes8 select-index (0 .. 510)) concat left-edge
right is right-edge concat (bytes8 select-index (0 .. 509))
"""
RETURN = SECTORS + """
progress is finish (window, receive ((initial, range-one), (Some 0, left)))
following is ask progress
range-two is project following
done is finish (progress, receive ((following, range-two), (Some 0, right)))
"""
SELECTED = "ReadBytes " + display([11, 12, 13, 14, 15])
Q35 = OPERATIONS + f"""
select-volume is board q35-root root-partition
serial : List Int is {display(b"topal-root")}
device is (7, 3, 0, 3, 0, serial)
disk is (7, 3, 25165824, 512, 512)
location is (7, 3, 2048, 4096)
selection is (disk, 1, location)
volume is select-volume (device, selection)
"""
ROOT_REGION = display(Some((7, 3, 1048576, 2097152, 512, 512)))


def request(start, length, ticket=11):
    return display(Some((7, 3, ticket, start, length)))


class BlockRead(PublishedComparison):
    def compare_read(self, cases, setup="", *, libraries=DRIVERS, modules=None):
        calls, expected = zip(*cases, strict=True)
        body = START + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, libraries, modules or [BLOCK],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_bounds(self):
        self.compare_read([
            ("within (0, 0, 0)", "true"),
            ("within (7, 1, 8)", "true"),
            ("within (8, 0, 8)", "true"),
            ("within (8, 1, 8)", "false"),
            ("within (0, -1, 8)", "false"),
            ("within (-1, 1, 8)", "false"),
            ("within (0, 0, -1)", "false"),
            (f"within ({MAX}, 0, {MAX})", "true"),
            (f"within ({MAX}, 1, {MAX})", "false"),
            (f"within ({MAX}, {MAX}, {MAX})", "false"),
        ])

    def test_plan(self):
        self.compare_read([
            ("ask (read (region, (11, 0, 1, 1)))", request(4096, 512)),
            ("ask (read (region, (11, 512, 512, 512)))", request(4608, 512)),
            ("ask (read (region, (11, 511, 2, 2)))", request(4096, 1024)),
            ("ask (read (region, (11, 511, 514, 514)))", request(4096, 1024)),
            ("ask (read (region, (11, 8191, 1, 1)))", request(11776, 512)),
            ("ask empty-read", "None"),
            ("result (empty-read, owner)", "ReadBytes Empty"),
            ("result (empty-read, (7, 4, 11))", MISSING),
            ("result (waiting, owner)", PENDING),
            ("result (waiting, (7, 3, 12))", MISSING),
        ], """
empty-read is read (region, (11, 8192, 0, 0))
waiting is read (region, (11, 0, 8192, 8192))
""")

    def test_refusal(self):
        geometry = (7, 3, 4096, 8192, 512, 1300)
        cases = []
        for i, bad in enumerate((0, -1, 1, 8193, 0, 511)):
            facts = list(geometry)
            facts[i] = bad
            cases.append((f"read (Some {display(tuple(facts))}, (11, 1, 1, 1))",
                          "RefusedWindow"))
        for bad in [(0, 1, 1, 1), (11, -1, 1, 1), (11, 8191, 2, 2),
                    (11, 1, -1, 1), (11, 8193, 0, 0), (11, 0, 3, 2)]:
            cases.append((f"read (region, {display(bad)})", "RefusedWindow"))
        self.compare_read(cases + [
            ("read (absent, (11, 0, 0, 0))", "RefusedWindow"),
            ("ask (read (region, (11, 0, 3, 3)))", request(4096, 512)),
        ], "absent : Optional (Int, Int, Int, Int, Int, Int) is None\n")

    def test_wide(self):
        # The portable byte arithmetic can cross a machine word.
        size = MAX * 512
        self.compare_read([
            (f"ask (read (wide, (11, {size - 1}, 1, 1)))", request(size - 512, 512)),
            (f"ask (read (wide, (11, {size - 1}, 2, 2)))", "None"),
            ("ask (read (large, (11, 4095, 2, 2)))", request(8192, 8192)),
            ("ask (read (large, (11, 1024, 1024, 1024)))", request(8192, 4096)),
        ], f"""
wide is Some (7, 3, 0, {size}, 512, 512)
large is Some (7, 3, 8192, 8192, 4096, 12288)
""")

    def test_sequence(self):
        self.compare_read([
            ("ask window", request(36, 8)),
            ("result (window, owner)", PENDING),
            ("ask progress", request(44, 8)),
            ("result (progress, owner)", PENDING),
            ("ask done", "None"),
            ("result (done, owner)", DONE),
            ("result (done, (7, 3, 10))", MISSING),
            ("result (done, (7, 4, 11))", MISSING),
            ("result (done, (8, 3, 11))", MISSING),
            ("result (finish (done, chunk), owner)", DONE),
        ], COMPLETE)

    def test_status(self):
        self.compare_read([
            ("result (failed, owner)", "ReadIoError"),
            ("ask failed", "None"),
            ("result (finish (failed, last), owner)", "ReadIoError"),
            ("result (unknown, owner)", "InvalidReadReply"),
            ("result (declined, owner)", "UnsupportedRead"),
            ("result (invalid, owner)", "InvalidReadReply"),
            ("result (done, owner)", DONE),
        ], COMPLETE + """
absent : Optional Int is None
failed is finish (progress, last with (status is Some 1))
declined is finish (progress, last with (status is Some 2))
unknown is finish (progress, last with (status is absent))
invalid is finish (progress, last with (status is Some 3))
""")

    def test_routing(self):
        cases = []
        for i in range(5):
            wrong = [7, 3, 11, 44, 8]
            wrong[i] += 1
            reply = f"last with (checked is Some {display(tuple(wrong))})"
            cases.append((f"ask (finish (progress, {reply}))", request(44, 8)))
        self.compare_read(cases + [
            ("ask (finish (progress, chunk))", request(44, 8)),
            ("ask skipped", request(44, 8)),
            ("result (finish (skipped, last), owner)", DONE),
            ("result (finish (window, last), owner)", PENDING),
        ], COMPLETE + """
absent : Optional (Int, Int, Int, Int, Int) is None
skipped is finish (progress, last with (checked is absent))
""")

    def test_payload(self):
        self.compare_read([
            ("result (short, owner)", "InvalidReadReply"),
            ("result (long, owner)", "InvalidReadReply"),
            ("result (outside, owner)", "InvalidReadReply"),
            ("result (negative, owner)", "InvalidReadReply"),
            ("result (done, owner)", DONE),
        ], COMPLETE + """
part is right select-index (0 .. 7)
short is finish (progress, last with (data is part))
long is finish (progress, last with (data is right append 0))
outside is finish (progress, last with (data is part append 256))
negative is finish (progress, last with (data is part append (-1)))
""")

    def compare_transport(self, cases, setup=""):
        self.compare_read(cases, BUS + setup, libraries=DRIVERS + TRANSPORT,
                          modules=[BLOCK, VIRTIO])

    def test_partition(self):
        self.compare_transport([
            ("volume", display(Some((7, 3, 524288, 8192, 512, 512)))),
            ("partition (disk, (8, 3, 1024, 16))", "None"),
            ("partition (disk, (7, 2, 1024, 16))", "None"),
            ("partition (disk, (7, 3, 1024, 17))", "None"),
            ("partition (disk, (7, 3, 1040, 0))", "None"),
            ("partition (disk, (7, 3, -1, 1))", "None"),
            ("partition ((7, 3, 1040, 0, 512), location)", "None"),
            ("partition ((7, 3, 1040, 768, 1536), location)", "None"),
            ("partition ((7, 3, 1040, 512, 511), location)", "None"),
            ("partition ((7, 3, 1040, 512, 4294967296), location)", "None"),
            (f"partition ((7, 3, {MAX + 1}, 512, 512), location)", "None"),
        ])

    def test_units(self):
        self.compare_transport([
            ("large-volume", display(Some((7, 3, 524288, 8192, 4096, 4096)))),
            ("partition (large, (7, 3, 1025, 8))", "None"),
            ("partition (large, (7, 3, 1024, 9))", "None"),
            ("project (ask cut)", request(1032, 8)),
            ("project (Some (7, 3, 11, 513, 512))", "None"),
            ("project (Some (7, 3, 11, 512, 0))", "None"),
            ("project (Some (7, 3, 11, 512, 513))", "None"),
            ("project (Some (7, 3, 11, -512, 512))", "None"),
            (f"project (Some (7, 3, 11, {MAX * 512}, 512))", "None"),
            (f"project (Some (7, 3, 11, {(MAX - 1) * 512}, 512))", request(MAX - 1, 1)),
        ], """
large is (7, 3, 1040, 4096, 4096)
large-volume is partition (large, location)
cut is read (large-volume, (11, 4097, 1, 1))
""")

    def test_transport(self):
        self.compare_transport([
            ("initial", request(524288, 512)),
            ("range-one", request(1024, 1)),
            ("following", request(524800, 512)),
            ("range-two", request(1025, 1)),
            ("result (progress, owner)", PENDING),
            ("result (done, owner)", SELECTED),
            ("ask done", "None"),
            ("project (ask done)", "None"),
        ], RETURN)

    def test_errors(self):
        self.compare_transport([
            ("ask stale", request(524800, 512)),
            ("ask wrong-device", request(524800, 512)),
            ("ask missing", request(524800, 512)),
            ("result (finish (progress, error), owner)", "ReadIoError"),
            ("error data", "Empty"),
            ("result (declined, owner)", "UnsupportedRead"),
            ("result (bad, owner)", "InvalidReadReply"),
            ("result (short, owner)", "InvalidReadReply"),
            ("result (done, owner)", SELECTED),
        ], RETURN + """
no-key : Optional (Int, Int, Int, Int, Int) is None
stale is finish (progress, receive ((following, range-one), (Some 0, left)))
other is Some (8, 3, 11, 1025, 1)
wrong-device is finish (progress, receive ((following, other), (Some 0, right)))
missing is finish (progress, receive ((following, no-key), (Some 0, right)))
error is receive ((following, range-two), (Some 1, right))
declined is finish (progress, receive ((following, range-two), (Some 2, right)))
bad is finish (progress, receive ((following, range-two), (Some 255, right)))
short is finish (progress, receive ((following, range-two), (Some 0, right-edge)))
""")

    def compare_board(self, cases, setup=""):
        self.compare_read(cases, Q35 + setup, libraries=PROFILE + DRIVERS + TRANSPORT,
                          modules=[BOARD, BLOCK, VIRTIO])

    def test_root(self):
        # Check the expectations as data. Nothing in the manifest is executed
        # or inserted into Topal source. The partition extent is invented.
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(manifest["architecture"], "x86_64")
        root = manifest["devices"]["root_disk"]
        self.assertEqual(root["model"], "virtio-blk-pci-non-transitional")
        self.assertEqual(root["pci_address"], "00:03.0")
        self.assertEqual(root["serial"], "topal-root")
        self.assertEqual(root["virtual_size_gib"], 12)
        self.assertEqual(root["root_partition"], "/dev/vda1")
        arguments = manifest["boot"]["reference"]["command_line"].split()
        self.assertEqual([a for a in arguments if a.startswith("root=")], ["root=/dev/vda1"])
        seed = manifest["devices"]["cloud_init_seed"]
        self.assertEqual(seed["pci_address"], "00:06.0")
        # Compare the two saved Linux inventories without importing the lab.
        report = MANIFEST.parent / "results/verification.json"
        boots = json.loads(report.read_text(encoding="utf-8"))["results"]
        self.assertCountEqual([row["boot"] for row in boots], ["distro", "reference"])
        for row in boots:
            devices = json.loads(row["facts"]["block_devices"])["blockdevices"]
            primary, = [d for d in devices if d["serial"] == "topal-root"]
            self.assertEqual(primary["name"], "vda")
            mounted, = [p for p in primary["children"] if "/" in p["mountpoints"]]
            self.assertEqual(mounted["path"], root["root_partition"])
            self.assertEqual(mounted["fstype"], "ext4")
        self.compare_board([
            ("volume", ROOT_REGION),
            ("select-volume ((7, 3, 0, 6, 0, serial), selection)", "None"),
            ("select-volume ((7, 3, 1, 3, 0, serial), selection)", "None"),
            ("select-volume ((7, 3, 0, 3, 1, serial), selection)", "None"),
            ("select-volume ((7, 3, 0, 3, 0, serial append 1), selection)", "None"),
            ("select-volume (device, (disk, 2, location))", "None"),
            ("project (ask (read (volume, (11, 0, 1, 1))))", request(2048, 1)),
        ])

    def test_board(self):
        self.compare_board([
            ("volume", ROOT_REGION),
            ("select-volume ((8, 3, 0, 3, 0, serial), selection)", "None"),
            ("select-volume ((7, 4, 0, 3, 0, serial), selection)", "None"),
            ("select-volume (device, (disk, 1, (8, 3, 2048, 4096)))", "None"),
            ("select-volume (device, (disk, 1, (7, 2, 2048, 4096)))", "None"),
            ("select-volume (device, ((7, 3, 25165823, 512, 512), 1, location))", "None"),
            ("select-volume (device, (disk, 1, (7, 3, 25165823, 2)))", "None"),
            ("project (ask (read (volume, (11, 512, 1, 1))))", request(2049, 1)),
        ])

    def test_combined(self):
        self.compare_board([
            ("range-one", request(2048, 1)),
            ("range-two", request(2049, 1)),
            ("result (progress, owner)", PENDING),
            ("result (done, owner)", SELECTED),
            ("result (done, (7, 4, 11))", MISSING),
            ("ask delayed", request(1049088, 512)),
            ("result (finish (delayed, correct), owner)", SELECTED),
        ], """
window is read (volume, (11, 510, 5, 5))
initial is ask window
range-one is project initial
""" + RETURN + """
stale is Some (7, 2, 11, 2049, 1)
delayed is finish (progress, receive ((following, stale), (Some 0, right)))
correct is receive ((following, range-two), (Some 0, right))
""")

    def test_last_sector(self):
        self.compare_board([
            ("project (ask tail)", request(25165816, 8)),
            ("ask past", "None"),
            ("result (past, owner)", MISSING),
            ("result (empty-read, owner)", "ReadBytes Empty"),
            ("project (ask (read (large, (11, 1024, 1024, 1024))))",
             request(25165808, 8)),
        ], """
large-disk is (7, 3, 25165824, 4096, 65536)
large is select-volume (device, (large-disk, 1, (7, 3, 25165808, 16)))
tail is read (large, (11, 8191, 1, 1))
past is read (large, (11, 8191, 2, 2))
empty-read is read (large, (11, 8192, 0, 0))
""")

    def test_delivery(self):
        region = (7, 3, 32, 64, 4, 9)
        expected = Some((region, 11, 6, 12, bytes(range(1, 13))))
        self.compare_read([
            ("deliver (window, owner)", "None"),
            ("deliver (progress, owner)", "None"),
            ("deliver (failed, owner)", "None"),
            ("deliver (done, (7, 3, 12))", "None"),
            ("deliver (done, owner)", display(expected)),
            ("deliver (end, owner)", display(Some((region, 11, 64, 0, b"")))),
        ], COMPLETE + """
deliver is drivers block-read block-delivery
failed is finish (progress, last with (status is Some 1))
end is read (disk, (11, 64, 0, 0))
""")

    def test_pieces(self):
        # A limit of nine admits eight aligned bytes. This read starts
        # two bytes into a unit and ends in the third transfer.
        region = (7, 3, 32, 64, 4, 9)
        cases = []
        for consumed, skip, count, payload in [
                (0, 6, 6, [1, 2, 3, 4, 5, 6]), (6, 12, 8, [7, 8, 9, 10, 11, 12, 98, 99]),
                (14, 20, 1, [90])]:
            expected = Some((region, 11, skip, count, payload))
            cases.append((f"deliver (part{consumed}, owner)", display(expected)))
        self.compare_read(cases + [
            ("ask a", request(36, 8)),
            ("ask b", request(44, 8)),
            ("ask c", request(52, 4)),
            ("result (finish (b, chunk), owner)", PENDING),
            ("result (piece (end, 0), owner)", "ReadBytes Empty"),
            ("result (piece (end, 1), owner)", MISSING),
            ("result (piece (small, 0), owner)", MISSING),
            ("result (piece (past, 0), owner)", MISSING),
            ("result (piece (missing, 0), owner)", MISSING),
        ] + [(f"result (piece (selection, {n}), owner)", MISSING)
             for n in (-2, -1, 1, 2, 4, 5, 7, 8, 10, 13, 15, 16, 22)], COMPLETE + """
piece is drivers block-read block-piece
deliver is drivers block-read block-delivery
volume is (7, 3, 32, 64, 4, 9)
selection is Some (volume, (11, 6, 15, 15))
end is Some (volume, (11, 64, 0, 0))
small is Some (volume, (11, 6, 15, 14))
past is Some (volume, (11, 58, 15, 15))
missing : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
a is piece (selection, 0)
b is piece (selection, 6)
c is piece (selection, 14)
part0 is finish (a, chunk)
part6 is finish (b, last)
tail is left select-index (0 .. 4)
part14 is finish (c, (checked is ask c, status is Some 0, data is tail))
""")

    def test_middle(self):
        selected = [2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 98, 99, 90]
        expected = Some(((7, 3, 32, 64, 4, 9), 11, 7, 14, selected))
        self.compare_read([
            ("ask again", request(36, 8)),
            ("ask second", request(44, 8)),
            ("ask third", request(52, 4)),
            ("deliver (third, owner)", "None"),
            ("deliver (ended, owner)", display(expected)),
        ], COMPLETE + """
deliver is drivers block-read block-delivery
again is read (disk, (11, 7, 14, 14))
second is finish (again, chunk)
third is finish (second, last)
tail is left select-index (0 .. 4)
ended is finish (third, (checked is ask third, status is Some 0, data is tail))
""")


if __name__ == "__main__":
    unittest.main()
