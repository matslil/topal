"""TOPAL-SYSTEMS-BOOT-PARTICIPANT-SOURCE-LOWERING-001: ordering models only."""
from copy import deepcopy
import unittest

from boot_domain_failure_native import check_terminal_progress


def trace():
    return [dict(kind=kind,slot=cpu,state=dict(journal=[0]*7+[mask]))
        for kind,cpu,mask in [(2,1,0),(3,1,2),(2,0,2),(3,0,3),(4,1,3)]]


class TerminalProgress(unittest.TestCase):
    def test_complete_and_partial_post_ack_observations_require_both_native_entries(self):
        for missing in [[],[3],[1],[1,3]]:
            with self.subTest(missing=missing):
                check_terminal_progress([r for i,r in enumerate(trace()) if i not in missing])

    def test_missing_native_entry_cannot_be_supplied_by_an_ack_or_complete_mask(self):
        for missing in [0,2]:
            rows=trace();rows.pop(missing)
            with self.subTest(missing=missing),self.assertRaises(AssertionError):
                check_terminal_progress(rows)

    def test_early_foreign_missing_and_regressing_acknowledgments_are_rejected(self):
        for index,value in [(0,1),(0,2),(0,4),(2,0),(3,2),(4,1),(4,4)]:
            rows=trace();rows[index]['state']['journal'][7]=value
            with self.subTest(index=index,value=value),self.assertRaises(AssertionError):
                check_terminal_progress(rows)

    def test_duplicate_foreign_or_reordered_entries_and_ack_stops_are_rejected(self):
        cases=[]
        for index in [0,1,2,3]:
            rows=trace();rows.insert(index,deepcopy(rows[index]));cases.append(rows)
        rows=trace();rows[1]['slot']=0;cases.append(rows)
        rows=trace();rows[0]['slot']=2;cases.append(rows)
        rows=trace();rows[0],rows[1]=rows[1],rows[0];cases.append(rows)
        for rows in cases:
            with self.subTest(rows=rows),self.assertRaises(AssertionError):
                check_terminal_progress(rows)

    def test_only_final_qualified_coordinator_completion_can_close_the_trace(self):
        cases=[trace()[:-1],trace()+[deepcopy(trace()[-1])],[]]
        rows=trace();rows[-1]['slot']=0;cases.append(rows)
        rows=trace();rows[-1]['kind']=5;cases.append(rows)
        for rows in cases:
            with self.subTest(rows=rows),self.assertRaises(AssertionError):
                check_terminal_progress(rows)


if __name__=='__main__':
    unittest.main()
