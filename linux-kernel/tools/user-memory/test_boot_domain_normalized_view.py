"""Schema separation only; these tests do not execute a guest or grant a view."""
from copy import deepcopy
import unittest
import boot_domain_entry_anchor as raw
import boot_domain_normalized_view as view


class NormalizedViewGuards(unittest.TestCase):
    def test_old_entry_points_refuse_new_fixture_before_artifact_reads(self):
        c=dict(schema=view.SCHEMA,entry_anchor=dict(schema='topal.boot-domain.normalized-view-entry.x86_64/1'))
        for function,args in [(raw.inspect_storage,({},dict(contract=c))),
                              (raw.source_sites,(None,c)),(raw.anchor_vectors,(None,c))]:
            with self.subTest(function=function.__name__),self.assertRaises(AssertionError):
                function(*args)

    def test_new_entry_points_refuse_old_fixture_before_artifact_reads(self):
        c=dict(schema=raw.SCHEMA)
        for function,args in [(view.inspect_storage,({},dict(contract=c,plan={}))),
                              (view.source_sites,(None,c)),(view.anchor_vectors,(None,c))]:
            with self.subTest(function=function.__name__),self.assertRaises(AssertionError):
                function(*args)

    def test_native_view_contract_has_exact_types_and_no_phase_authority(self):
        c=dict(schema=view.SCHEMA,normalized_view=view.contract())
        view.check_contract(c)
        changes=[('record_lookup',True),('phase_consumption',True),('native_qualified',True),
                 ('record_lookup',0),('adapter',raw.ADAPTER),('runtime',raw.RUNTIME),
                 ('rule',raw.RULE),('stages',['scalar','tables'])]
        for key,value in changes:
            changed=deepcopy(c);changed['normalized_view'][key]=value
            with self.subTest(key=key,value=value),self.assertRaises(AssertionError):
                view.source_sites(None,changed)


if __name__=='__main__':
    unittest.main()
