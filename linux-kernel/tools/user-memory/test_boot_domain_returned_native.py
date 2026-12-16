import unittest
from copy import deepcopy
import boot_domain_returned_native as native
import boot_domain_phase_selection as previous

class NativeCandidateGuard(unittest.TestCase):
    def record(self,case=1):
        return dict(schema=native.SCHEMA,returned_native=native.candidate(case),provider_failure=dict(selection=0))

    def test_every_candidate_retains_exact_identity_and_public_refusal(self):
        for case in range(4):
            c=self.record(case);self.assertEqual(native.check_contract(c),case)
            for key,value in [('case',True),('purpose',True),('initial_invocation',2),
                              ('selector_attempts',2),('test_only',False),('native_qualified',True),
                              ('public_initialization',True),('production_qualified',True)]:
                altered=deepcopy(c);altered['returned_native'][key]=value
                with self.assertRaises(AssertionError):native.check_contract(altered)

    def test_preceding_reader_refuses_native_before_artifact_access(self):
        with self.assertRaises(AssertionError):previous.check_contract(self.record())
        with self.assertRaises(AssertionError):native.check_contract(dict(schema=previous.SCHEMA))

    def test_candidate_cannot_relabel_old_normalized_or_repeat_contracts(self):
        for key in ['normalized_view','phase_selection']:
            altered=self.record();altered[key]={}
            with self.assertRaises(AssertionError):native.check_contract(altered)

if __name__=='__main__':unittest.main()
