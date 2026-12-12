"""TOPAL-SYSTEMS-BOOT-DOMAIN-DOUBLE-FAULT-NATIVE-001 synthetic snapshots only."""
import struct
import unittest

from boot_domain_double_view import inspect_transition
from boot_domain_healthy import exception_bytes


def madt(*flags):
    data = bytearray(44)
    for index, flag in enumerate(flags):
        data.extend(struct.pack('<BBBBI', 0, 8, index + 10, index, flag))
    struct.pack_into('<4sIB', data, 0, b'APIC', len(data), 1)
    struct.pack_into('<I', data, 36, 0xfee00000)
    data[9] = -sum(data) % 256
    return bytes(data)


def sample(pool=0x300000):
    facts = dict(madt=madt(1, 1), bsp=0, pool=pool, root=0x200000, low=0x8000, vectors=0x500000,
                 gdt=bytes(range(48)), idt=bytes(range(256)) * 16)
    data = bytearray(16 * 36864)
    for index in (0, 1):
        start = index * 36864
        base = pool + start
        struct.pack_into('<20Q', data, start + 8192, 4, 1, index + 10, index, 0, 1,
                         index, facts['root'], base, 8192, base + 8192, 4096,
                         base + 12288, 24576, 1, 1, index, index, 1, 0)
        data[start + 12288:start + 36864] = exception_bytes(
            pool + start, facts['low'], facts['vectors'], facts['gdt'], facts['idt'], index == 0)
    original = bytes(data)
    data[73728:77824] = original[57344:61440]
    data[73728 + 213] = 14
    data[77824:77834] = b'\xff\x0f' + (pool + 73728).to_bytes(8, 'little')
    return original, bytes(data), facts


def changed(data, offset):
    copy = bytearray(data)
    copy[offset] ^= 1
    return bytes(copy)


class DoubleView(unittest.TestCase):
    def test_exact_view_and_mutable_ordinary_stacks_grant_no_authority(self):
        for base in (0x300000, 0x700000):
            before, after, facts = sample(base)
            after = changed(changed(after, 8191), 36864)
            self.assertEqual(inspect_transition(before, after, **facts),
                             dict(view_offset=73728, checked_bytes=8192, members=2,
                                  native_qualified=False, owner_authority=False))

    def test_complete_inventory_and_disjoint_geometry(self):
        before, after, facts = sample()
        for update in (dict(madt=madt(1)), dict(madt=madt(1, 2)), dict(bsp=1),
                       dict(madt=madt(1, 1, 2)), dict(madt=madt(1, 1, 1)),
                       dict(pool=True), dict(pool=0x300001), dict(low=0),
                       dict(vectors=0x300000 + 73728), dict(pool=1 << 30),
                       dict(root=0x300000 + 73728), dict(root=0x600000)):
            with self.subTest(update=update), self.assertRaises(ValueError):
                inspect_transition(before, after, **(facts | update))

    def test_ordinary_and_prepared_snapshots_are_not_interchangeable(self):
        before, after, facts = sample()
        for first, last in ((after, after), (before, before), (after, before),
                            (before[:-1], after), (before, after + b'\0'),
                            (changed(before, -1), after)):
            with self.assertRaises(ValueError):
                inspect_transition(first, last, **facts)

    def test_both_original_tables_and_other_storage_are_preserved(self):
        before, after, facts = sample()
        for offset in (8192, 12288, 20480, 36863, 45056, 49152, 57344, 73727,
                       81920, 3 * 36864, len(after) - 1):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                inspect_transition(before, changed(after, offset), **facts)
        # A matching error in both original snapshots and the derived copy
        # must still be rejected against the independently rebuilt AP table.
        with self.assertRaises(ValueError):
            inspect_transition(changed(before, 57344), changed(changed(after, 57344), 73728),
                               **facts)
        # The earlier entry-anchor fixture also routed BSP vector 6 through
        # the domain table. This candidate keeps the original application gate.
        gate = 6 * 16
        bsp, ap = 20480 + gate, 57344 + gate

        def anchored(snapshot):
            return snapshot[:bsp] + snapshot[ap:ap + 16] + snapshot[bsp + 16:]

        with self.assertRaisesRegex(ValueError, 'original exception storage'):
            inspect_transition(anchored(before), anchored(after), **facts)

    def test_equal_but_stale_mailboxes_do_not_match_the_inventory(self):
        before, after, facts = sample()
        for start in (8192, 45056):
            for field in (*range(20), 47, *range(59, 64), 96, 511):
                offset = start + field * 8
                with self.subTest(start=start, field=field), self.assertRaises(ValueError):
                    inspect_transition(changed(before, offset), changed(after, offset), **facts)

    def test_gate_operand_and_padding_are_all_checked(self):
        before, after, facts = sample()
        for offset in (0, 2 * 16 + 4, 8 * 16 + 4, 213, 4095, *range(4096, 4106), 4106, 8191):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                inspect_transition(before, changed(after, 73728 + offset), **facts)
        _, different, _ = sample(0x700000)
        with self.assertRaises(ValueError):
            inspect_transition(before, after[:77824] + different[77824:], **facts)


if __name__ == '__main__':
    unittest.main()
