"""Private guard, saved-byte and observer checks; no native exception evidence."""
import ast
from copy import deepcopy
import importlib.util
from pathlib import Path
import struct
import unittest

import boot_domain_retained_native as reader


def candidate(case):
    original=reader.base.candidate(1)
    original.update(runtime=reader.RUNTIME,adapter=reader.ADAPTER)
    return dict(schema=reader.SCHEMA,mode=2,public_source_initialization=False,
        production_qualified=False,retained_native=reader.contract(case),
        returned_native=original,provider_failure=dict(selection=0))


class RetainedNativeGuards(unittest.TestCase):
    def test_four_cases_keep_their_identity_and_share_only_the_inherited_source(self):
        for case in range(4):
            c=candidate(case);before=deepcopy(c)
            self.assertEqual(reader.check_contract(c),case)
            self.assertEqual(reader.inherited_case(c),1)
            self.assertEqual(c,before)
            self.assertEqual(c['retained_native']['expected_record_state'],min(case,2))
            self.assertEqual(c['retained_native']['pending_mask'],0 if case==3 else 3)

    def test_numeric_and_boolean_types_cannot_substitute_in_private_contracts(self):
        for case in range(4):
            for path,value in [('case',True),('bsp',False),('ack_mask',False),
                ('landing_bytes',128.0),('test_only',1),('native_qualified',0)]:
                c=candidate(case);c['retained_native'][path]=value
                with self.assertRaises(AssertionError):reader.check_contract(c)
            for value in [True,False,2.0]:
                c=candidate(case);c['mode']=value
                with self.assertRaises(AssertionError):reader.check_contract(c)

    def test_preceding_and_mixed_profiles_are_refused(self):
        import boot_domain_record_reentry as preceding
        for case in range(4):
            c=candidate(case)
            with self.assertRaises(AssertionError):reader.base.check_contract(c)
            with self.assertRaises(AssertionError):preceding.check_contract(c)
            for field in ['normalized_view','phase_selection','record_reentry','terminal_reentry']:
                mixed=deepcopy(c);mixed[field]={}
                with self.assertRaises(AssertionError):reader.check_contract(mixed)
            mixed=deepcopy(c);mixed['returned_native']['runtime']=reader.base.RUNTIME
            with self.assertRaises(AssertionError):reader.check_contract(mixed)

    def test_public_or_production_flags_cannot_activate_candidates(self):
        for case in range(4):
            for path in ['public_source_initialization','production_qualified']:
                for value in [True,0,'false']:
                    c=candidate(case);c[path]=value
                    with self.assertRaises(AssertionError):reader.check_contract(c)

    def test_saved_words_require_exact_digest_complete_extent_and_alignment(self):
        payload=struct.pack('<16Q',*range(16));row=dict(stack=dict(start=4096,
            bytes=len(payload),file='owned.bin',sha256=reader.raw.digest(payload)))
        def read(name):
            self.assertEqual(name,'owned.bin')
            return payload
        for count in [0,1,2,5,7,13]:
            self.assertEqual(reader.words_at(row,4104,count,read),list(range(1,1+count)))
        for address,count in [(True,1),(4097,1),(4088,1),(4224,1),(4096,-1),(4096,14),(4096,True)]:
            with self.assertRaises(AssertionError):reader.words_at(row,address,count,read)
        bad=deepcopy(row);bad['stack']['sha256']='0'*64
        with self.assertRaises(AssertionError):reader.words_at(bad,4096,7,read)
        bad=deepcopy(row);bad['stack']['bytes']-=8
        with self.assertRaises(AssertionError):reader.words_at(bad,4096,7,read)

    def test_observer_adds_only_hardware_sites_and_read_only_gdb_calls(self):
        path=Path(__file__).resolve().parents[2]/'labs/qemu/x86_64/boot_domain_retained_native_observer.py'
        spec=importlib.util.spec_from_file_location('retained_native_observer_test',path)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        tree=ast.parse(module.GDB_EXTENSION);constructors=[];gdb_calls=set()
        for node in ast.walk(tree):
            if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Attribute):continue
            if isinstance(node.func.value,ast.Name) and node.func.value.id=='gdb':gdb_calls.add(node.func.attr)
            if node.func.attr=='__init__':
                constructors.append(node)
                values={item.arg:item.value for item in node.keywords}
                self.assertIsInstance(values.get('type'),ast.Attribute)
                self.assertEqual(values['type'].attr,'BP_HARDWARE_BREAKPOINT')
        self.assertEqual(len(constructors),8)
        self.assertEqual(gdb_calls,{'breakpoints','selected_thread'})


if __name__=='__main__':unittest.main()
