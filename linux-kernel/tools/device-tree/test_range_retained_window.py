"""TK-VFS-RANGE-RETAINED-WINDOW-001. A second private positional reader."""

import unittest

from test_device_tree import Some, display
from test_range_main import MainComparison, OPEN
from test_range_retention import CHOICE, KEY, NONE, PEER


WINDOW = """
inspect-held is vfs immutable-file range-retained-window
ask-held is vfs immutable-file range-retained-request
report-held is vfs immutable-file range-retained-report
advance-held is vfs immutable-file range-retained-advance
answer-held is vfs immutable-file range-retained-answer
stop-held is vfs immutable-file range-retained-stop
"""
TICKET = (5, 102, 42, 115, 56)
PIECES = CHOICE + WINDOW + f"""
ticket is {display(Some(TICKET))}
initial is inspect-held (held, (56, ticket))
left : List Int is {display(b"ab")}
right : List Int is {display(b"cde")}
front is Some (peer, 115, left)
tail is Some (peer, 117, right)
origin-key is Some (42, 115, 5)
rest is Some (peer, 117, 3)
done : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
half is advance-held ((initial, front), (origin-key, front, rest))
whole is advance-held ((half, tail), (origin-key, tail, done))
"""


class RetainedWindow(MainComparison):
    def test_delivery(self):
        first = (Some((42, 115, 5)), Some((PEER, 115, b"ab")), Some((PEER, 117, 3)))
        last = (Some((42, 115, 5)), Some((PEER, 117, b"cde")), None)
        self.compare_main([
            ("ask-held initial", display(Some((42, PEER, 115, 5)))),
            ("report-held (initial, front)", display(first)),
            ("partial selection", display(Some(KEY))),
            ("partial ticket", display(Some(TICKET))),
            ("partial bytes", "None"),
            ("ask-held half", "None"),
            ("report-held (half, tail)", display(last)),
            ("result selection", display(Some(KEY))),
            ("result ticket", display(Some(TICKET))),
            ("result bytes", display(Some(b"abcde"))),
            ("held-key whole", display(Some(KEY))),
            ("ask-held next", display(Some((42, PEER, 0, 64)))),
            ("identity main", OPEN),
            ("release whole", "RangeRetentionReleased"),
        ], """
partial is answer-held half
result is answer-held whole
next is inspect-held (stop-held whole, (64, Some (4, 102, 42, 0, 64)))
""", source=PIECES)

    def test_admission(self):
        invalid = ["(55, ticket)", "(0, ticket)", "(56, absent)"]
        for i, value in [(1, 101), (2, 41), (3, -1), (3, 4041), (4, -1)]:
            changed = (*TICKET[:i], value, *TICKET[i + 1:])
            invalid.append(f"(56, {display(Some(changed))})")
        self.compare_main([
            *((f"ask-held (inspect-held (held, {request}))", "None") for request in invalid),
            ("ask-held (inspect-held (retired, (56, ticket)))", "None"),
            ("ask-held (inspect-held (small, (56, ticket)))", "None"),
            ("wrong ticket", "None"),
            ("wrong bytes", "None"),
            ("overflow bytes", "None"),
            ("end selection", display(Some(KEY))),
            ("end ticket", display(Some((5, 102, 42, 4040, 56)))),
            ("end bytes", "Some Empty"),
            ("empty bytes", "Some Empty"),
        ], """
absent : Optional (Int, Int, Int, Int, Int) is None
small is retain ((main, other, key), grant with (capacity is 4))
wrong is answer-held (inspect-held (held, (56, Some (5, 101, 41, 120, 56))))
overflow is answer-held (inspect-held (held, (56, Some (5, 102, 42, 4041, 56))))
end is answer-held (inspect-held (held, (56, Some (5, 102, 42, 4040, 56))))
empty is answer-held (inspect-held (held, (1, Some (5, 102, 42, 0, 0))))
""", source=PIECES)

    def test_confirmation(self):
        self.compare_main([
            ("old bytes", "None"),
            ("early bytes", "None"),
            ("changed bytes", "None"),
            ("overlap ticket", "None"),
            ("overlap bytes", "None"),
            ("cancelled bytes", "None"),
            ("dropped", "RangeRetentionReleased"),
            ("late selection", "None"),
            ("late ticket", "None"),
            ("late bytes", "None"),
            ("report-held (dropped, tail)", "(None, None, None)"),
            ("release dropped", NONE),
        ], """
stale is Some (backing, 117, right)
old is answer-held (advance-held ((half, tail), (Some (41, 115, 5), tail, done)))
early is answer-held (advance-held ((initial, front), (origin-key, front, done)))
changed is answer-held (advance-held ((half, stale), (origin-key, stale, done)))
overlap is answer-held (inspect-held (whole, (56, ticket)))
cancelled is answer-held (advance-held ((stop-held half, tail), (origin-key, tail, done)))
dropped is release half
late is answer-held (advance-held ((dropped, tail), (origin-key, tail, done)))
""", source=PIECES)


if __name__ == "__main__":
    unittest.main()
