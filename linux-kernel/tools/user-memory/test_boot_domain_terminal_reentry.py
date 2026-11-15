import unittest
from copy import deepcopy
import boot_domain_returned_native as previous
import boot_domain_terminal_reentry as reentry


class TerminalReentryGuard(unittest.TestCase):
    def record(self):
        inherited = previous.candidate(1)
        inherited.update(runtime=reentry.RUNTIME, adapter=reentry.ADAPTER)
        return dict(schema=reentry.SCHEMA, returned_native=inherited,
                    terminal_reentry=reentry.contract(), provider_failure=dict(selection=0))

    def test_exact_private_identity_and_post_ack_predicate(self):
        record = self.record()
        self.assertEqual(reentry.check_contract(record), 1)
        for field, value in [('kind', 2), ('slot', 0), ('kind', True),
                             ('original_case', 0), ('shared_probe_effects', True),
                             ('test_only', False), ('native_qualified', True),
                             ('public_initialization', True), ('production_qualified', True)]:
            altered = deepcopy(record)
            altered['terminal_reentry'][field] = value
            with self.assertRaises(AssertionError):
                reentry.check_contract(altered)

    def test_preceding_and_new_readers_reject_each_others_contracts(self):
        with self.assertRaises(AssertionError):
            previous.check_contract(self.record())
        with self.assertRaises(AssertionError):
            reentry.check_contract(dict(schema=previous.SCHEMA,
                returned_native=previous.candidate(1), provider_failure=dict(selection=0)))

    def test_cannot_relabel_a_preceding_profile_or_change_inherited_case(self):
        for field in ['normalized_view', 'phase_selection']:
            altered = self.record()
            altered[field] = {}
            with self.assertRaises(AssertionError):
                reentry.check_contract(altered)
        for field, value in [('case', 0), ('case', True), ('runtime', previous.RUNTIME),
                             ('adapter', previous.ADAPTER)]:
            altered = self.record()
            altered['returned_native'][field] = value
            with self.assertRaises(AssertionError):
                reentry.check_contract(altered)
        for value in [True, 0, 2, 3]:
            metadata = dict(contract=self.record(),
                            plan=dict(terminal_reentry=True, returned_native=value))
            with self.assertRaises(AssertionError):
                reentry.inspect_storage(None, metadata)


if __name__ == '__main__':
    unittest.main()
