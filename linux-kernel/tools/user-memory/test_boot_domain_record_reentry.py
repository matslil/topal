import unittest
from copy import deepcopy
import boot_domain_record_reentry as record
import boot_domain_returned_native as returned
import boot_domain_terminal_reentry as post_ack


class RecordReentryGuard(unittest.TestCase):
    def candidate(self,case):
        inherited=returned.candidate(1)
        inherited.update(runtime=record.RUNTIME,adapter=record.ADAPTER)
        return dict(schema=record.SCHEMA,returned_native=inherited,
                    record_reentry=record.contract(case),provider_failure=dict(selection=0))

    def test_all_three_candidates_keep_exact_boundary_and_pending_membership(self):
        for case in range(3):
            c=self.candidate(case);self.assertEqual(record.check_contract(c),case)
            self.assertEqual(record.inherited_case(c),1)
            for field,value in [('case',True),('case',3),('ack_mask',3),('pending_mask',0),
                                ('expected_record_state',3),('test_only',False),
                                ('native_qualified',True),('shared_probe_effects',True),
                                ('public_initialization',True),('production_qualified',True)]:
                altered=deepcopy(c);altered['record_reentry'][field]=value
                with self.assertRaises(AssertionError):record.check_contract(altered)

    def test_older_public_guards_refuse_new_candidates_without_relabeling(self):
        for case in range(3):
            c=self.candidate(case)
            for reader in [returned,post_ack]:
                with self.assertRaises(AssertionError):reader.check_contract(c)
                with self.assertRaises(AssertionError):record.check_contract(dict(schema=reader.SCHEMA))
            for name in ['terminal_reentry','normalized_view','phase_selection']:
                altered=deepcopy(c);altered[name]={}
                with self.assertRaises(AssertionError):record.check_contract(altered)

    def test_plan_case_and_inherited_case_cannot_be_substituted(self):
        for case in range(3):
            c=self.candidate(case)
            for value in [True,*[v for v in range(3) if v!=case]]:
                metadata=dict(contract=c,plan=dict(record_reentry=value,returned_native=1))
                with self.assertRaises(AssertionError):record.inspect_storage(None,metadata)
            for field,value in [('case',case if case!=1 else 0),('runtime',returned.RUNTIME),('adapter',post_ack.ADAPTER)]:
                altered=deepcopy(c);altered['returned_native'][field]=value
                with self.assertRaises(AssertionError):record.check_contract(altered)


class PublicationPrefixes(unittest.TestCase):
    def fixture(self):
        return 0x1008,[2,0,0x2000,16,2,0x3000,24],[0x80010011,0x4000,32,0xd00,0x5000,0x6000,32,63,4095,16,0,2,2],(1<<32)|4102,1

    def test_partial_fields_do_not_create_a_completed_record(self):
        prefixes=record.publication_prefixes(*self.fixture())
        self.assertEqual(prefixes[0],[0]*32)
        partial=[0]*32;partial[0]=1;partial[1]=2;partial[3]=0x1008
        self.assertEqual(prefixes[3],partial)
        self.assertTrue(all(p[0]==1 for p in prefixes[1:-1]))
        promoted=partial[:];promoted[0]=2
        self.assertNotIn(promoted,prefixes)

    def test_full_context_and_frame_precede_release_publication(self):
        frame,words,context,first,slot=self.fixture();prefixes=record.publication_prefixes(frame,words,context,first,slot)
        final=prefixes[-1]
        self.assertEqual([final[i] for i in record.FIELDS],context)
        self.assertEqual([final[1],final[2],*final[4:9]],words)
        self.assertEqual(final[3],frame);self.assertEqual(final[15:17],[slot,first])
        self.assertEqual(prefixes[-2][1:],final[1:]);self.assertEqual(prefixes[-2][0],1)
        self.assertEqual(final[0],2);self.assertEqual(final[24:],[0]*8)

    def test_invalid_input_shapes_cannot_establish_a_record_prefix(self):
        args=list(self.fixture())
        for index,value in [(0,1),(1,[2]),(2,[0]*12),(3,True),(4,True)]:
            altered=args[:];altered[index]=value
            with self.assertRaises(AssertionError):record.publication_prefixes(*altered)


if __name__=='__main__':unittest.main()
