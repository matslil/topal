"""Fixture separation only; no guest or phase authority is created here."""
from copy import deepcopy
import unittest
import boot_domain_entry_anchor as raw
import boot_domain_normalized_view as normal
import boot_domain_phase_selection as phase


class PhaseSelectionGuards(unittest.TestCase):
    def test_preceding_readers_refuse_phase_fixture_before_artifact_reads(self):
        c=dict(schema=phase.SCHEMA,entry_anchor=dict(schema='topal.boot-domain.phase-selector-entry.x86_64/1'))
        for old in [raw,normal]:
            for function,args in [(old.inspect_storage,({},dict(contract=c,plan={}))),
                                  (old.source_sites,(None,c)),(old.anchor_vectors,(None,c))]:
                with self.subTest(function=function.__module__+'.'+function.__name__),self.assertRaises(AssertionError):
                    function(*args)

    def test_phase_reader_refuses_both_preceding_fixtures(self):
        for schema in [raw.SCHEMA,normal.SCHEMA]:
            c=dict(schema=schema)
            for function,args in [(phase.inspect_storage,({},dict(contract=c,plan={}))),
                                  (phase.source_sites,(None,c)),(phase.anchor_vectors,(None,c))]:
                with self.subTest(schema=schema,function=function.__name__),self.assertRaises(AssertionError):
                    function(*args)

    def test_initial_selection_contract_cannot_grant_terminal_authority(self):
        c=dict(schema=phase.SCHEMA,phase_selection=phase.contract())
        phase.check_contract(c)
        changes=[('attempts',1),('expected_invocation',2),('selected',5),('record_lookup',1),
                 ('returned_terminal_admission',True),('native_qualified',True),('adapter',normal.ADAPTER)]
        for key,value in changes:
            changed=deepcopy(c);changed['phase_selection'][key]=value
            with self.subTest(key=key),self.assertRaises(AssertionError):
                phase.source_sites(None,changed)


if __name__=='__main__':
    unittest.main()
