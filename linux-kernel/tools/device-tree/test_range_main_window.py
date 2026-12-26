"""TK-VFS-RANGE-MAIN-WINDOW-001. A private window over five invented bytes."""

import unittest

from test_device_tree import Some, display
from test_range_main import BACKING, MainComparison, OPEN


TICKET = (6, 101, 41, 0, 256)
FIRST = (Some((41, 0, 5)), Some((BACKING, 0, b"ab")), Some((BACKING, 2, 3)))
FINAL = (Some((41, 0, 5)), Some((BACKING, 2, b"cde")), None)
WINDOW = """
begin is vfs immutable-file range-main-window
ask is vfs immutable-file range-main-request
report is vfs immutable-file range-main-report
advance is vfs immutable-file range-main-advance
answer is vfs immutable-file range-main-answer
stop is vfs immutable-file range-main-stop
ticket is Some (6, 101, 41, 0, 256)
initial is begin (main, (256, ticket))
empty : List Int is Empty
"""
PIECES = WINDOW + f"""
left : List Int is {display(b"ab")}
right : List Int is {display(b"cde")}
front is Some (backing, 0, left)
tail is Some (backing, 2, right)
origin-key is Some (41, 0, 5)
rest is Some (backing, 2, 3)
done : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
half is advance ((initial, front), (origin-key, front, rest))
whole is advance ((half, tail), (origin-key, tail, done))
"""


class RangeMainWindow(MainComparison):
    def test_pieces(self):
        self.compare_main([
            ("ask initial", display(Some((41, BACKING, 0, 5)))),
            ("report (initial, front)", display(FIRST)),
            ("before ticket", display(Some(TICKET))),
            ("before bytes", "None"),
            ("ask half", "None"),
            ("partial bytes", "None"),
            ("report (half, tail)", display(FINAL)),
            ("result ticket", display(Some(TICKET))),
            ("result bytes", display(Some(b"abcde"))),
            ("ask whole", "None"),
            ("identity whole", OPEN),
            ("drop whole", "RangeMainReleased"),
        ], PIECES + """
before is answer initial
partial is answer half
result is answer whole
""")

    def test_bounds(self):
        invalid = ["(255, ticket)", "(0, ticket)", "(256, absent)"]
        for i, value in [(1, 13), (2, 42), (3, -1), (3, 3841), (4, -1)]:
            changed = (*TICKET[:i], value, *TICKET[i + 1:])
            invalid.append(f"(256, {display(Some(changed))})")
        self.compare_main([
            *((f"ask (begin (main, {request}))", "None") for request in invalid),
            ("ask (begin (closed, (256, ticket)))", "None"),
            ("ask (begin (small, (256, ticket)))", "None"),
            ("ask (begin (exact, (256, ticket)))", display(Some((41, BACKING, 0, 5)))),
            ("ask (begin (small, (256, Some (8, 101, 41, 3, 256))))", display(Some((41, BACKING, 3, 2)))),
            ("end ticket", display(Some((7, 101, 41, 3840, 256)))),
            ("end bytes", "Some Empty"),
            ("no-count bytes", "Some Empty"),
            ("overflow bytes", "None"),
            ("short bytes", "None"),
            ("wrong bytes", "None"),
            ("too-small bytes", "None"),
        ], WINDOW + """
absent : Optional (Int, Int, Int, Int, Int) is None
small is acquire ((member, approved), owner with (capacity is 4))
exact is acquire ((member, approved), owner with (capacity is 5))
end is answer (begin (main, (256, Some (7, 101, 41, 3840, 256))))
no-count is answer (begin (main, (1, Some (8, 101, 41, 2, 0))))
overflow is answer (begin (main, (256, Some (8, 101, 41, 3841, 256))))
short is answer (begin (small, (256, ticket)))
wrong is answer (begin (main, (256, Some (8, 101, 42, 5, 256))))
too-small is answer (begin (main, (255, Some (8, 101, 41, 5, 256))))
""")

    def test_receipts(self):
        failed = [
            ("initial", "front", "(Some (42, 0, 5), front, rest)"),
            ("initial", "front", "(origin-key, front, done)"),
            ("initial", "front", "(origin-key, tail, rest)"),
            ("initial", "front", "(origin-key, front, Some (backing, 1, 4))"),
            ("initial", "stale", "(origin-key, stale, rest)"),
            ("initial", "missing", "(origin-key, missing, done)"),
            ("half", "tail", "(Some (41, 2, 3), tail, done)"),
            ("half", "bad", "(origin-key, bad, done)"),
            ("half", "long", "(origin-key, long, done)"),
            ("half", "front", "(origin-key, front, done)"),
        ]
        setup = PIECES + f"""
missing : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
other is {display((*BACKING[:5], 28, *BACKING[6:]))}
stale is Some (other, 0, left)
bad is Some (backing, 2, left append 256)
long is Some (backing, 2, left concat left)
extra is answer (advance ((whole, tail), (origin-key, tail, done)))
"""
        cases = []
        for i, (state, piece, confirmation) in enumerate(failed):
            setup += f"failed{i} is advance (({state}, {piece}), {confirmation})\n"
            setup += f"early{i} is answer failed{i}\n"
            setup += f"late{i} is answer (advance ((failed{i}, tail), (origin-key, tail, done)))\n"
            cases.extend([(f"ask failed{i}", "None"), (f"early{i} bytes", "None"), (f"late{i} bytes", "None")])
        self.compare_main(cases + [("extra bytes", "None")], setup)

    def test_retirement(self):
        self.compare_main([
            ("identity cancelled", OPEN),
            ("old bytes", "None"),
            ("late bytes", "None"),
            ("ask overlap", "None"),
            ("stale bytes", "None"),
            ("identity overlap", OPEN),
            ("ask again", display(Some((41, BACKING, 1, 2)))),
            ("new-answer ticket", display(Some((9, 101, 41, 1, 2)))),
            ("new-answer bytes", display(Some(b"bc"))),
            ("retired", "RangeMainReleased"),
            ("identity retired", "None"),
            ("released bytes", "None"),
            ("drop retired", "NoRangeMain"),
        ], PIECES + f"""
cancelled is stop half
old is answer cancelled
late is answer (advance ((cancelled, tail), (origin-key, tail, done)))
overlap is begin (whole, (256, ticket))
stale is answer overlap
again is begin (stop whole, (2, Some (9, 101, 41, 1, 2)))
two : List Int is {display(b"bc")}
piece is Some (backing, 1, two)
new-answer is answer (advance ((again, piece), (Some (41, 1, 2), piece, done)))
retired is drop half
released is answer (advance ((retired, tail), (origin-key, tail, done)))
""")


if __name__ == "__main__":
    unittest.main()
