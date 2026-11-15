"""TOPAL-SYSTEMS-BOOT-DOMAIN-PROVIDER-FATAL-001: ordering models only."""
from copy import deepcopy
import unittest

from boot_domain_process_producer import check_bsp_first_progress


def trace(unready=False):
    rows=[(2,0,0),(3,0,1),(5,0,1)] if unready else [
        (2,0,0),(3,0,1),(2,1,1),(3,1,3),(4,0,3)]
    return [dict(kind=kind,slot=cpu,state=dict(journal=[0]*7+[mask]))
        for kind,cpu,mask in rows]


class ProviderProgress(unittest.TestCase):
    def test_complete_profile_requires_each_actual_entry_with_optional_post_ack_stops(self):
        for missing in [[],[1],[3],[1,3]]:
            rows=[row for index,row in enumerate(trace()) if index not in missing]
            record=check_bsp_first_progress(rows)
            self.assertEqual(record['pending_mask'],0)
            self.assertTrue(record['complete_ordering'])
            self.assertFalse(record['native_execution'])

    def test_unready_peer_remains_pending_after_bounded_failure(self):
        for missing in [[],[1]]:
            rows=[row for index,row in enumerate(trace(True)) if index not in missing]
            record=check_bsp_first_progress(rows,unready_peer=True)
            self.assertEqual(record['observed_entry_mask'],1)
            self.assertEqual(record['pending_mask'],2)
            self.assertFalse(record['complete_ordering'])

    def test_saved_bits_and_completion_cannot_replace_actual_entries(self):
        for missing in [0,2]:
            rows=trace();rows.pop(missing)
            with self.subTest(missing=missing),self.assertRaises(AssertionError):
                check_bsp_first_progress(rows)

    def test_peer_entry_requires_causal_bsp_ack_and_monotonic_known_bits(self):
        for index,mask in [(0,1),(0,2),(0,4),(1,0),(2,0),(2,3),(3,1),(4,1),(4,4)]:
            rows=trace();rows[index]['state']['journal'][7]=mask
            with self.subTest(index=index,mask=mask),self.assertRaises(AssertionError):
                check_bsp_first_progress(rows)

    def test_duplicate_foreign_and_reordered_entry_or_post_ack_events_are_rejected(self):
        cases=[]
        for index in range(4):
            rows=trace();rows.insert(index,deepcopy(rows[index]));cases.append(rows)
        rows=trace();rows[1]['slot']=1;cases.append(rows)
        rows=trace();rows[0]['slot']=2;cases.append(rows)
        rows=trace();rows[0],rows[1]=rows[1],rows[0];cases.append(rows)
        for rows in cases:
            with self.subTest(rows=rows),self.assertRaises(AssertionError):
                check_bsp_first_progress(rows)

    def test_only_the_selected_bsp_final_outcome_closes_the_profile(self):
        cases=[[],trace()[:-1],trace()+[deepcopy(trace()[-1])]]
        rows=trace();rows[-1]['slot']=1;cases.append(rows)
        rows=trace();rows[-1]['kind']=5;cases.append(rows)
        for rows in cases:
            with self.subTest(rows=rows),self.assertRaises(AssertionError):
                check_bsp_first_progress(rows)
        with self.assertRaises(AssertionError):
            check_bsp_first_progress(trace(True))
        with self.assertRaises(AssertionError):
            check_bsp_first_progress(trace(),unready_peer=True)

    def test_unready_peer_cannot_be_acknowledged_or_removed_from_pending_membership(self):
        for index,mask in [(0,2),(1,3),(2,3),(2,0)]:
            rows=trace(True);rows[index]['state']['journal'][7]=mask
            with self.subTest(index=index,mask=mask),self.assertRaises(AssertionError):
                check_bsp_first_progress(rows,unready_peer=True)
        rows=trace(True);rows.insert(2,deepcopy(trace()[2]))
        with self.assertRaises(AssertionError):
            check_bsp_first_progress(rows,unready_peer=True)


if __name__=='__main__':
    unittest.main()
