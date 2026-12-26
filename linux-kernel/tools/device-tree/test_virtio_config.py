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
RUNNING = LIMITS + """
bind is transport virtio-config running-check
reads is transport virtio-config running-reads
notice is transport virtio-config running-index
current is bind ((7, 3, 102, 1, 24, 255, 256), words)
plain is bind ((7, 3, 0, 3, 8, 255, 256), capacity)
start : List (Int, Int, Int, Int) is Empty
"""
COMMON = [(1, 20, 1, 15), (1, 21, 1, 255), (1, 18, 2, 1), (1, 22, 2, 0),
          (1, 24, 2, 256), (1, 28, 2, 1), (1, 30, 2, 1023)]
DEVICE = [(4, 0, 4, 25165824), (4, 4, 4, 0), (4, 8, 4, 4096), (4, 12, 4, 254), (4, 20, 4, 512)]
OBSERVED = COMMON + DEVICE + COMMON[1::-1]
PLAN = LIMITS + """
plan is transport virtio-config plan-queue
budget is transport virtio-config queue-budget
queue is plan (limits, (7, 3, 0, 256, 0, 4096, 65537))
"""
READY = PLAN + """
enable is transport virtio-config queue-enabled
start is transport virtio-config queue-ready
active is transport virtio-config active-session
pieces is transport virtio-config payload-shape
key is (7, 3, 0, 0, 256, 1)
enabled is enable (queue, (key, 11))
ready is start (enabled, (key, 15))
"""
SESSION = Some((7, 3, 25165824, 512, 65536))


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

    def test_running_plan(self):
        cases = [
            ("reads current", [row[:3] for row in OBSERVED]),
            ("reads plain", [row[:3] for row in COMMON + DEVICE[:2] + COMMON[1::-1]]),
            ("reads (bind ((7, 3, 102, 1, 24, 255, 256), base))", []),
            ("reads (bind ((7, 3, 0, 3, 24, 255, 256), words))", []),
        ]
        for i, value in [(0, 0), (1, 0), (2, 103), (3, 5), (4, 23), (5, 256), (6, 255)]:
            profile = [7, 3, 102, 1, 24, 255, 256]
            profile[i] = value
            cases.append((f"reads (bind ({tuple(profile)}, words))", []))
        self.compare_config(cases, RUNNING)

    def test_running(self):
        cases = []

        def check(rows, expected=None, plan="current"):
            sample = "start" + "".join(f" append {row}" for row in rows)
            cases.append((f"notice ({plan}, {sample})", expected))

        check(OBSERVED, Some(1023))
        check(COMMON + DEVICE[:2] + COMMON[1::-1], Some(1023), "plain")
        check(OBSERVED, plan="plain")
        check(OBSERVED, plan="bind ((7, 3, 102, 1, 23, 255, 256), words)")
        check(OBSERVED[:-1])
        check(OBSERVED + [OBSERVED[-1]])
        check(OBSERVED[:7] + OBSERVED[8:10] + OBSERVED[7:8] + OBSERVED[10:])
        for index, value in enumerate([11, 0, 2, 1, 128, 0, 65536, 0, 1, 2048, 255, 1024, 0, 79]):
            rows = OBSERVED.copy()
            rows[index] = (*rows[index][:3], value)
            check(rows)
        for row, expected in [((1, 30, 2, 0), Some(0)), ((1, 30, 2, 65535), Some(65535)),
                              ((1, 30, 2, -1), None),
                              ((4, 30, 2, 0), None), ((1, 30, 4, 0), None), ((1, 24, 2, 0), None)]:
            check(OBSERVED[:6] + [row] + OBSERVED[7:], expected)
        self.compare_config(cases, RUNNING)

    def test_transfer(self):
        chain = 2**32
        wide = 2**64 - 1
        cases = []
        for length, segment, slots, space in [
                (512, 512, 1, 513), (512, 512, 1, 512), (512, 256, 2, 513),
                (512, 255, 2, 513), (0, 512, 1, 513), (-1, 512, 1, 513),
                (512, -512, -1, 513), (512, wide, 0, 513), (512, wide, wide, 513),
                (chain - 17, wide, 1, chain), (chain - 16, wide, 1, chain),
                (wide, wide, wide, wide), (1, 1, 1, 2)]:
            parts = (length, segment, slots, space)
            fits = (min(parts) > 0 and length <= segment * slots and
                    length + 17 <= chain and length < space)
            cases.append((f"transport virtio-config transfer-fits? {display(parts)}", fits))
        self.compare_config(cases)

    def test_transfer_limit(self):
        # TK-DEC-793. Check maximality against both byte budgets and the
        # full segment product. The device's geometry is checked separately.
        chain = 2**32
        wide = 2**64 - 1
        cases = []
        for parts in [
                (512, 512, 1, 513), (512, 512, 1, 512), (512, 512, 1, 0),
                (512, 256, 2, 513), (512, 255, 2, 513), (512, 300, 6, 1024),
                (512, 300, 6, 1025), (512, 300, 6, 2049), (4096, 2048, 2, 4097),
                (0, 512, 1, 513), (-1, 512, 1, 513), (512, -512, -1, 513),
                (512, 512, 0, 513), (1, 1, 1, 2), (1, wide, wide, wide),
                (chain - 17, wide, 1, chain), (chain - 16, wide, 1, chain),
                (512, wide, wide, wide), (wide, wide, wide, wide)]:
            unit, segment, slots, space = parts
            limit = 0
            if min(parts) > 0:
                blocks = min((chain - 17) // unit, (space - 1) // unit,
                             segment * slots // unit)
                limit = blocks * unit
            cases.append((f"transport virtio-config transfer-limit {display(parts)}", limit))
        self.compare_config(cases)

    def test_queue(self):
        cases = [("budget queue", Some((256, 254, 4096, 65536)))]
        for i, bad in [(0, 8), (1, 4), (2, 1), (3, 0), (3, 2), (3, 255), (3, 65536),
                       (4, 1), (5, 19), (6, 512)]:
            values = [7, 3, 0, 256, 0, 4096, 65537]
            values[i] = bad
            cases.append((f"budget (plan (limits, {display(tuple(values))}))", None))
        self.compare_config(cases + [
            ("budget (plan (changed, observation))", None),
            ("budget (plan (invalid, observation))", None),
        ], PLAN + """
observation is (7, 3, 0, 256, 0, 4096, 65537)
changed is inspect (range, (7, 3, 11, 0, 1, words))
invalid is inspect (range, (7, 3, 11, 0, 0, base))
""")

    def test_storage(self):
        cases = []
        for depth, sizes in [(4, (64, 14, 38)), (256, (4096, 518, 2054)),
                             (32768, (524288, 65542, 262150))]:
            key = (7, 3, 0, 0, depth, 9)
            for room in (513, 65537):
                decision = f"plan (limits, (7, 3, 0, {depth}, 0, 4096, {room}))"
                for role, size, alignment in zip((1, 2, 3), sizes, (16, 2, 4), strict=True):
                    cases.append((f"storage ({decision}, (9, {role}))", Some((key, role, size, alignment))))
        self.compare_config(cases + [
            ("storage (queue, (0, 1))", None),
            ("storage (queue, (-1, 1))", None),
            ("storage (queue, (9, 0))", None),
            ("storage (queue, (9, 4))", None),
            ("storage (plan (limits, (7, 4, 0, 256, 0, 4096, 513)), (9, 1))", None),
            ("storage (plan (limits, (7, 3, 0, 65536, 0, 4096, 513)), (9, 1))", None),
        ], PLAN + "storage is transport virtio-config queue-storage\n")

    def test_budget(self):
        cases = []
        for entries, mapping, space in [
                (4, 4096, 8193), (4, 8192, 16385), (4, 300, 2048), (4, 255, 2048),
                (8, 1024, 2048), (8, 1024, 2049), (256, 512, 513),
                (256, 20, 8193), (32768, 4096, 2**32)]:
            segment = min(mapping, 4096)
            slots = min(entries - 2, 254)
            limit = min(slots * segment, space - 1) // 512 * 512
            answer = Some((entries, slots, segment, limit)) if limit else None
            request = (7, 3, 0, entries, 0, mapping, space)
            cases.append((f"budget (plan (limits, {display(request)}))", answer))
        self.compare_config(cases, PLAN)

    def test_chain(self):
        self.compare_config([
            ("budget (plan (large, maximum))", Some((32768, 32766, 2**32 - 1, 2**32 - 512))),
            ("budget (plan (large, small))", Some((4, 2, 8192, 16384))),
            ("budget (plan (single, small))", Some((4, 1, 8192, 8192))),
            ("budget (plan (four, short))", None),
            ("budget (plan (four, fits))", Some((4, 2, 2048, 4096))),
        ], PLAN + """
maximum is (7, 3, 0, 32768, 0, 4294967296, 8589934592)
small is (7, 3, 0, 4, 0, 8192, 65537)
short is (7, 3, 0, 4, 0, 2047, 4097)
fits is (7, 3, 0, 4, 0, 2048, 4097)
many is capacity append (8, 4294967295) append (12, 4294967295)
large is inspect (range, (7, 3, 11, 0, 0, many append (20, 512)))
plain is confirm (select (device, (0, 1, false)), (7, 3, 0, 1, 11))
single is inspect ((plain, 8), (7, 3, 11, 0, 0, capacity))
four is inspect (range, (7, 3, 11, 0, 0, base append (20, 4096)))
""")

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

    def test_activation(self):
        self.compare_config([
            ("active enabled", None),
            ("pieces (enabled, 512)", None),
            ("active ready", SESSION),
            ("active (start (ready, (key, 15)))", None),
            ("active (start (early, (key, 15)))", None),
            ("active (start (failed, (key, 15)))", None),
            ("active (start (enabled, (key, 11)))", None),
            ("active (start (enabled, (key, 79)))", None),
            ("active (start (enabled, (key, 143)))", None),
            ("active (start (enable (invalid, (key, 11)), (key, 15)))", None),
        ], READY + """
early is enable (queue, (key, 15))
failed is enable (queue, (key, 75))
invalid is plan (limits, (7, 3, 0, 256, 1, 4096, 65537))
""")

    def test_readback(self):
        cases = [("active ready", SESSION)]
        for i, bad in enumerate([8, 4, 1, 1, 128, 0]):
            changed = [7, 3, 0, 0, 256, 1]
            changed[i] = bad
            observed = display(tuple(changed))
            cases.extend([
                (f"active (start (enable (queue, ({observed}, 11)), (key, 15)))", None),
                (f"active (start (enabled, ({observed}, 15)))", None),
            ])
        self.compare_config(cases, READY)

    def test_segments(self):
        cases = []
        for length in (-512, 0, 511, 512, 4096, 4608, 65536, 65537, 66048):
            valid = 0 < length <= 65536 and length % 512 == 0
            parts = (length + 4095) // 4096
            answer = Some((parts - 1, 4096, length - 4096 * (parts - 1))) if valid else None
            cases.append((f"pieces (ready, {length})", answer))
        self.compare_config(cases + [
            ("pieces (odd, 512)", Some((1, 300, 212))),
            ("pieces (odd, 1024)", Some((3, 300, 124))),
            ("pieces (odd, 1536)", None),
            ("pieces (exact, 4096)", Some((1, 2048, 2048))),
            ("pieces (exact, 512)", None),
        ], READY + """
small is (7, 3, 0, 0, 8, 1)
tiny is plan (limits, (7, 3, 0, 8, 0, 300, 1025))
odd is start (enable (tiny, (small, 11)), (small, 15))
four is inspect (range, (7, 3, 11, 0, 0, base append (20, 4096)))
larger is plan (four, (7, 3, 0, 8, 0, 2048, 4097))
exact is start (enable (larger, (small, 11)), (small, 15))
""")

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
