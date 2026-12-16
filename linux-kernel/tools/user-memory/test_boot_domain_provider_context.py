"""Provider context geometry/table models only, not native qualification."""
import struct
import unittest

from boot_domain_provider_context import inspect_frame_context,stack_window,syscall_stack_window,table_view
from boot_domain_context import FIELDS


def kernel_context():
    base=0x300000
    current=dict(cs=16,cr0=0x80010011,cr3=0x4000000,cr4=1568)
    values=[current['cr0'],current['cr3'],current['cr4'],0xd01,
        base+12288,base+20480,48,63,4095,16,0,2,4]
    record=[0]*32;record[0]=2
    for index,value in zip(FIELDS,values):record[index]=value
    monitor=f'GDT= {base+12288:x} 003f\nIDT= {base+20480:x} 0fff\nTR = 0030 {base+12416:x} 0067\nCS =0010\nSS =0000\nEFER=0d01'
    return base,current,record,monitor


class ProviderContext(unittest.TestCase):
    def test_actual_syscall_resume_is_distinct_from_the_aligned_callee_window(self):
        resource=dict(role='bootstrap-stack',start=0x108000,end=0x180000)
        resume=0x17ff68
        for stack in [resume-16,resume-4096]:
            result=syscall_stack_window(resource,resume,stack)
            self.assertFalse(result['live_ownership_certified'])
            self.assertEqual(result['call_stack_bytes'],4096)
        # The previously observed unadapted CALL entered at resume-8. Reject
        # that entry, a guessed16-aligned resume and any expanded depth window.
        for continuation,stack in [(resume,resume),(resume,resume-8),
            (resume,resume-4104),(resume-8,resume-24),(0x109008,0x107ff8),
            (0x180008,0x17fff8),(resume,resume-17)]:
            with self.subTest(continuation=continuation,stack=stack),self.assertRaises(AssertionError):
                syscall_stack_window(resource,continuation,stack)

    def test_only_the_complete_bounded_continuation_window_fits_the_resource(self):
        resource=dict(role='bootstrap-stack',start=0x108000,end=0x180000)
        for stack in [0x17f000,0x17fff8]:
            result=stack_window(resource,0x180000,stack)
            self.assertFalse(result['live_ownership_certified'])
        for continuation,stack in [(0x108000,0x108000),(0x109000,0x107ff8),
            (0x180000,0x17eff8),(0x180000,0x180000),(0x17fff8,0x17fff0),
            (0x180000,0x17ffff),(0x180010,0x17fff8)]:
            with self.subTest(continuation=continuation,stack=stack),self.assertRaises(AssertionError):
                stack_window(resource,continuation,stack)

    def test_accessed_nonleaves_and_accessed_dirty_leaves_have_stable_views(self):
        data=bytearray(5*4096)
        for offset,word in [(0,0x401007),(4096,0x402007),(8192,0x83),
            (8192+8,0x404007),(12288+502*8,0xfec0009b),(16384,0x500007)]:
            struct.pack_into('<Q',data,offset,word)
        original=table_view(data)
        for offset,mask in [(0,32),(4096,32),(8192,96),(8200,32),
            (12288+502*8,96),(16384,96)]:
            changed=bytearray(data)
            word=struct.unpack_from('<Q',changed,offset)[0]
            struct.pack_into('<Q',changed,offset,word|mask)
            self.assertEqual(table_view(changed),original)

    def test_nonleaf_dirty_absent_bits_and_permission_changes_are_not_hidden(self):
        data=bytearray(5*4096)
        struct.pack_into('<Q',data,0,0x401007)
        original=table_view(data)
        for offset,word in [(0,0x401047),(0,0x401005),(8,32),(8,64)]:
            changed=bytearray(data);struct.pack_into('<Q',changed,offset,word)
            self.assertNotEqual(table_view(changed),original)

    def test_the_separate_metadata_table_is_a_leaf_without_relaxing_absent_words(self):
        data=bytearray(4096);struct.pack_into('<Q',data,0,0x500007)
        changed=bytearray(data);struct.pack_into('<Q',changed,0,0x500067)
        self.assertEqual(table_view(data,metadata=True),table_view(changed,metadata=True))
        struct.pack_into('<Q',changed,8,32)
        self.assertNotEqual(table_view(data,metadata=True),table_view(changed,metadata=True))

    def test_kernel_process_purpose_is_compared_to_actual_controls_and_descriptors(self):
        base,current,record,monitor=kernel_context()
        result=inspect_frame_context(record,current,monitor,slot=0,slot_base=base,purpose=4)
        self.assertEqual(result['purpose'],4)
        self.assertFalse(result['live_authority'])
        for index in FIELDS:
            changed=record.copy();changed[index]^=256 if index==22 else 1
            with self.subTest(index=index),self.assertRaises(AssertionError):
                inspect_frame_context(changed,current,monitor,slot=0,slot_base=base,purpose=4)
        for purpose in [1,2,3]:
            with self.subTest(purpose=purpose),self.assertRaises(AssertionError):
                inspect_frame_context(record,current,monitor,slot=0,slot_base=base,purpose=purpose)

    def test_foreign_hardware_root_or_monitor_cannot_certify_a_kernel_purpose(self):
        base,current,record,monitor=kernel_context()
        for name in ['cr0','cr3','cr4','cs']:
            changed=dict(current);changed[name]^=1
            with self.subTest(register=name),self.assertRaises(AssertionError):
                inspect_frame_context(record,changed,monitor,slot=0,slot_base=base,purpose=4)
        for old,new in [('303000','304000'),('305000','306000'),('003f','007f'),
            ('0fff','07ff'),('0030','0020'),('303080','303088'),('0067','0066'),
            ('CS =0010','CS =002b'),('SS =0000','SS =0018'),('EFER=0d01','EFER=0d00')]:
            self.assertIn(old,monitor)
            with self.subTest(field=old),self.assertRaises(AssertionError):
                inspect_frame_context(record,current,monitor.replace(old,new),slot=0,slot_base=base,purpose=4)
        with self.assertRaises(AssertionError):
            inspect_frame_context(record,current,monitor,slot=1,slot_base=base,purpose=4)


if __name__=='__main__':unittest.main()
