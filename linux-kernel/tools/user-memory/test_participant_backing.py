"""TOPAL-SYSTEMS-BOOT-PARTICIPANT-BACKING-001 byte counterexamples, not native facts."""
import struct
import unittest
from participant_backing import check_storage,root_bytes,slot_bytes,STRIDE,CAPACITY

ROOT=0x200000
SLOTS=0x300000
ROWS=[[0,7,0,1],[9,1025,1,1]]


class ParticipantBacking(unittest.TestCase):
    def test_separate_root_edges_and_actual_slot_identity_remain_distinct(self):
        root=root_bytes(ROOT);slots=slot_bytes(ROWS,SLOTS,ROOT)
        check_storage(root,slots,ROOT,SLOTS,ROWS,True)
        words=struct.unpack('<2048Q',root)
        self.assertEqual([w&~4095 for w in (words[0],words[512],words[515])],
                         [ROOT+4096,ROOT+8192,ROOT+12288])
        self.assertEqual(struct.unpack_from('<4Q',slots,STRIDE+8192),(1,1,1025,1))
        self.assertEqual(slots[2*STRIDE:],bytes((CAPACITY-2)*STRIDE))

    def test_nonleaf_alias_legacy_address_unused_entry_and_permissions_fail(self):
        slots=slot_bytes(ROWS,SLOTS,ROOT)
        for index,value in [(0,0x102003),(512,ROOT|3),(515,(ROOT+8192)|3),
                            (1,3),(1024,0x87),(2047,1),(1536+503,0xfee00083)]:
            data=bytearray(root_bytes(ROOT));struct.pack_into('<Q',data,index*8,value)
            with self.subTest(index=index),self.assertRaises(ValueError):
                check_storage(bytes(data),slots,ROOT,SLOTS,ROWS,True)

    def test_each_private_role_padding_and_unused_capacity_are_checked(self):
        root=root_bytes(ROOT)
        for at in [0,8191,8192+24,8192+128,12288,STRIDE-1,STRIDE,2*STRIDE,CAPACITY*STRIDE-1]:
            data=bytearray(slot_bytes(ROWS,SLOTS,ROOT));data[at]^=1
            with self.subTest(at=at),self.assertRaises(ValueError):
                check_storage(root,bytes(data),ROOT,SLOTS,ROWS,True)

    def test_unprepared_bytes_and_unsupported_membership_cannot_be_ready(self):
        check_storage(bytes(16384),bytes(CAPACITY*STRIDE),ROOT,SLOTS,ROWS,False)
        with self.assertRaises(ValueError):
            check_storage(root_bytes(ROOT),bytes(CAPACITY*STRIDE),ROOT,SLOTS,ROWS,False)
        with self.assertRaises(ValueError):
            check_storage(bytes(16384),bytes(CAPACITY*STRIDE),ROOT,SLOTS,ROWS,0)
        for rows in ([],[[0,0,0,2]],ROWS*9):
            with self.subTest(rows=rows),self.assertRaises(ValueError):slot_bytes(rows,SLOTS,ROOT)
