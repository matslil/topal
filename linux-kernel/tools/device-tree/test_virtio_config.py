"""TK-VIRTIO-CONFIG-001. Negotiation and geometry from synthetic observations."""

import unittest

from published_directory import PublishedComparison
from test_block_read import TRANSPORT, VIRTIO
from test_device_tree import Some, display


CONFIG = VIRTIO.with_name("virtio-config.t")
FEATURES = """
select is transport virtio-config block-choice
chosen is transport virtio-config selected-features
confirm is transport virtio-config confirm-features
fields is transport virtio-config config-offsets
device is (7, 3, 2, 3)
offer is select (device, (4294967295, 4294967293, false))
receipt is (7, 3, 102, 1, 11)
accepted is confirm (offer, receipt)
"""
LIMITS = """
inspect is transport virtio-config block-limits
stable is transport virtio-config stable-config
changed? is transport virtio-config config-changed?
empty : List (Int, Int) is Empty
capacity is empty append (0, 25165824) append (4, 0)
base is capacity append (8, 4096) append (12, 254)
words is base append (20, 512)
range is (accepted, 24)
sample is (7, 3, 11, 0, 0, words)
limits is inspect (range, sample)
"""
BOUND = Some(((7, 3, 102, 1), 0, (25165824, 512, 4096, 254)))


class VirtioConfig(PublishedComparison):
    show_stages = True

    def compare_config(self, cases, setup=""):
        calls, answers = zip(*cases, strict=True)
        body = FEATURES + setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, TRANSPORT, [CONFIG], display(answers), check_file=True)

    def test_choice(self):
        cases = [("chosen offer", Some((7, 3, 102, 1)))]
        for bit in range(32):
            low = 1 << bit
            cases.append((f"chosen (select (device, ({low}, 3, true)))",
                          Some((7, 3, low & 0x66, 3))))
        self.compare_config(cases)

    def test_offer(self):
        self.compare_config([
            ("chosen (select (device, (0, 1, false)))", Some((7, 3, 0, 1))),
            ("chosen (select (device, (0, 3, true)))", Some((7, 3, 0, 3))),
            ("chosen (select (device, (0, 3, false)))", None),
            ("chosen (select (device, (0, 1, true)))", None),
            ("chosen (select (device, (0, 2, true)))", None),
            ("chosen (select (device, (0, 0, false)))", None),
            ("chosen (select (device, (-1, 1, false)))", None),
            ("chosen (select (device, (4294967296, 1, false)))", None),
            ("chosen (select (device, (0, 4294967297, false)))", None),
        ] + [(f"chosen (select ({display(source)}, (0, 1, false)))", None)
             for source in [(0, 3, 2, 3), (7, 0, 2, 3), (7, 3, 1, 3), (7, 3, 2, 11)]])

    def test_confirmation(self):
        cases = [
            ("fields (offer, 24)", None),
            ("fields (accepted, 24)", Some([0, 4, 8, 12, 20])),
            ("fields (confirm (accepted, receipt), 24)", None),
            ("chosen accepted", None),
        ]
        for i in range(5):
            wrong = [7, 3, 102, 1, 11]
            wrong[i] += 1
            cases.append((f"fields (confirm (offer, {display(tuple(wrong))}), 24)", None))
        for status in (3, 15, 75, 139):
            cases.append((f"fields (confirm (offer, (7, 3, 102, 1, {status})), 24)", None))
        self.compare_config(cases)

    def test_offsets(self):
        cases, setup = [], ""
        for i in range(8):
            low = (i & 3) * 2 + (64 if i & 4 else 0)
            offsets = [0, 4] + [offset for mask, offset in [(2, 8), (4, 12), (64, 20)] if low & mask]
            size = offsets[-1] + 4
            setup += (f"c{i} is confirm (select (device, ({low}, 1, false)), "
                      f"(7, 3, {low}, 1, 11))\n")
            cases.extend([(f"fields (c{i}, {size - 1})", None),
                          (f"fields (c{i}, {size})", Some(offsets)),
                          (f"fields (c{i}, 4096)", Some(offsets))])
        self.compare_config(cases, setup)

    def test_capacity(self):
        self.compare_config([
            ("stable limits", BOUND),
            ("stable (inspect ((plain, 8), (7, 3, 11, 255, 255, wide)))",
             Some(((7, 3, 0, 1), 255, (2**64 - 1, 512, 2**32 - 1, 1)))),
            ("stable (inspect ((plain, 8), (7, 3, 11, 3, 3, high)))",
             Some(((7, 3, 0, 1), 3, (2**32, 512, 2**32 - 1, 1)))),
            ("stable (inspect ((counts, 16), (7, 3, 11, 9, 9, zero)))",
             Some(((7, 3, 4, 3), 9, (25165824, 512, 2**32 - 1, 1)))),
            ("stable (inspect ((plain, 8), (7, 3, 11, 0, 0, none)))", None),
            ("stable (inspect ((plain, 24), sample))", None),
        ], LIMITS + """
plain is confirm (select (device, (0, 1, false)), (7, 3, 0, 1, 11))
counts is confirm (select (device, (4, 3, true)), (7, 3, 4, 3, 11))
wide is empty append (0, 4294967295) append (4, 4294967295)
high is empty append (0, 0) append (4, 1)
none is empty append (0, 0) append (4, 0)
zero is capacity append (12, 0)
""")

    def test_generation(self):
        cases = [
            ("stable limits", BOUND),
            ("changed? limits", False),
            ("stable (inspect ((accepted, 23), sample))", None),
            ("stable (inspect ((offer, 24), sample))", None),
        ]
        for owner, changed in [
                ((8, 3, 11, 0, 0), False), ((7, 4, 11, 0, 0), False),
                ((7, 3, 75, 0, 0), False), ((7, 3, 11, 0, 1), True),
                ((7, 3, 11, 255, 0), True), ((7, 3, 11, 256, 256), False),
                ((7, 3, 11, -1, 0), False), ((7, 3, 11, 0, 256), False)]:
            call = f"inspect (range, ({', '.join(map(str, owner))}, words))"
            cases.extend([(f"stable ({call})", None), (f"changed? ({call})", changed)])
        self.compare_config(cases, LIMITS)

    def test_words(self):
        options = [
            "base", "words append (24, 0)", "base append (12, 512)",
            "capacity append (12, 254) append (8, 4096) append (20, 512)",
            "capacity append (8, 0) append (12, 254) append (20, 512)",
            "capacity append (8, 4096) append (12, -1) append (20, 512)",
            "empty append (0, 4294967296) append (4, 0) append (8, 1) append (12, 1) append (20, 512)",
            "empty append (0, 9) append (4, 0) append (8, 4096) append (12, 1) append (20, 4096)",
        ]
        self.compare_config([("stable limits", BOUND)] + [
            (f"stable (inspect (range, (7, 3, 11, 0, 0, {values})))", None)
            for values in options
        ], LIMITS)

    def test_logical_blocks(self):
        cases = []
        for unit in (0, 256, 512, 1024, 1536, 4096, 65536, 2**31, 2**32):
            valid = unit in (512, 1024, 4096, 65536, 2**31)
            result = Some(((7, 3, 102, 1), 0, (25165824, unit, 4096, 254))) if valid else None
            cases.append((f"stable (inspect (range, (7, 3, 11, 0, 0, base append (20, {unit}))))",
                          result))
        self.compare_config(cases, LIMITS)


if __name__ == "__main__":
    unittest.main()
