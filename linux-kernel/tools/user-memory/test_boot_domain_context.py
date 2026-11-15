"""TOPAL-SYSTEMS-BOOT-DOMAIN-CONTEXT-001: saved-record evidence only."""
from copy import deepcopy
import unittest

from boot_domain_context import FIELDS, inspect


def fixture(slot=0,user=False):
    base=0x300000+slot*36864
    current=dict(cr0=0x80010011 if user or slot else 0x80000011,
                 cr3=0x500000 if user and not slot else 0x400000 if slot else 0x101000,
                 cr4=0x620 if user and not slot else 0x20,cs=16)
    efer=0xd01 if user and not slot else 0xd00 if slot else 0x500
    task=32 if slot else 48
    monitor=(f'CS =0010 0000000000000000\nSS =0000 0000000000000000\n'
             f'TR ={task:04x} {base+12416:016x} 00000067\n'
             f'GDT= {base+12288:016x} 0000003f\nIDT= {base+20480:016x} 00000fff\n'
             f'EFER={efer:016x}\n')
    record=[0]*32
    record[0]=2
    # A saved USER frame remains distinct from current kernel IST selectors.
    record[5],record[8]=(43,35) if user and not slot else (16,24)
    values=[current['cr0'],current['cr3'],current['cr4'],efer,base+12288,base+20480,
            task,63,4095,16,0,2,2 if slot else 3 if user else 1]
    for index,value in zip(FIELDS,values):record[index]=value
    return record,current,monitor,dict(slot=slot,slot_base=base,userspace=user)


class BootDomainContext(unittest.TestCase):
    def test_actual_producer_classes_remain_distinct_and_grant_no_source_authority(self):
        for slot,user,purpose in [(0,False,1),(1,False,2),(0,True,3),(1,True,2)]:
            record,current,monitor,args=fixture(slot,user)
            result=inspect(record,current,monitor,**args)
            self.assertTrue(result['current_context_checked'])
            self.assertEqual(result['purpose'],purpose)
            self.assertFalse(result['source_authority'])
            self.assertEqual(record[5],43 if user and not slot else 16)
            self.assertEqual(record[20:22],[16,0])

    def test_each_captured_word_must_match_its_independent_hardware_view(self):
        for index in FIELDS:
            record,current,monitor,args=fixture(0,True)
            record[index] ^= 512 if index==22 else 1
            with self.subTest(index=index),self.assertRaises(AssertionError):
                inspect(record,current,monitor,**args)

    def test_descriptor_extent_task_and_current_selectors_are_required(self):
        for before,after in [('0000003f','00000040'),('00000fff','000007ff'),
                             ('TR =0030','TR =0020'),('CS =0010','CS =002b'),
                             ('SS =0000','SS =0023')]:
            record,current,monitor,args=fixture(0,True)
            self.assertIn(before,monitor)
            with self.subTest(before=before),self.assertRaises(AssertionError):
                inspect(record,current,monitor.replace(before,after),**args)

    def test_external_register_changes_cannot_be_hidden_by_a_passed_flag(self):
        for field in ['cr0','cr3','cr4','cs']:
            record,current,monitor,args=fixture()
            changed=deepcopy(current);changed[field]^=1
            with self.subTest(field=field),self.assertRaises(AssertionError):
                inspect(record,changed,monitor,**args)

    def test_pending_records_and_reserved_authority_fields_cannot_supply_a_capture(self):
        for state in [0,1]:
            record,current,monitor,args=fixture();record[0]=state
            with self.subTest(state=state),self.assertRaises(AssertionError):
                inspect(record,current,monitor,**args)
        for index in range(24,32):
            record,current,monitor,args=fixture();record[index]=1
            with self.subTest(index=index),self.assertRaises(AssertionError):
                inspect(record,current,monitor,**args)


if __name__=='__main__':
    unittest.main()
