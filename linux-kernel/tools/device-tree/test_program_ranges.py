"""TK-VFS-PROGRAM-RANGES-001. One positional ticket across private descriptions."""

import unittest

from test_device_tree import Some, display
from test_range_main import BACKING, MainComparison, OPEN, SUBMITTED
from test_range_retention import CHOICE, KEY, PEER


READERS = """
single-file is vfs immutable-file range-program-direct
both-files is vfs immutable-file range-program-pair
keys is vfs immutable-file range-program-keys
begin-read is vfs immutable-file range-program-window
ask-read is vfs immutable-file range-program-request
offer-read is vfs immutable-file range-program-report
confirm-read is vfs immutable-file range-program-advance
answer-read is vfs immutable-file range-program-answer
stop-read is vfs immutable-file range-program-stop
close-files is vfs immutable-file range-program-release
closed-keys is vfs immutable-file range-program-closed-keys
peer-answer is vfs immutable-file range-program-interpreter
"""
SETUP = CHOICE + READERS + """
direct is single-file main
pair is both-files ((main, other, key), grant)
primary is (5, Some (7, 101, 41, 0, 5))
secondary is (5, Some (8, 102, 42, 115, 5))
first is begin-read (pair, primary)
second is begin-read (pair, secondary)
empty-ticket : Optional (Int, Int, Int, Int, Int) is None
done : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
"""
MAIN = display(Some((41, BACKING, 0, 5)))
OTHER = display(Some((42, PEER, 115, 5)))
CLOSED = "ProgramCloseResults (RangeMainReleased, RangeRetentionReleased)"
IMAGE_WINDOW = """
start-window is vfs immutable-file image-read-begin
ask-window is vfs immutable-file image-read-request
remaining-window is vfs immutable-file image-read-remaining
offer-window is vfs immutable-file image-read-report
advance-window is vfs immutable-file image-read-advance
answer-window is vfs immutable-file image-read-answer
stop-window is vfs immutable-file image-read-stop
"""
WINDOW = SETUP + IMAGE_WINDOW + f"""
empty : List (Int, Int, Int) is Empty
one is empty append (101, 41, 5)
both is one append (102, 42, 120)
wanted is (files is both, ticket is Some (8, 102, 42, 115, 5))
reading is start-window ((pair, 5), wanted)
left : List Int is {display(b"ab")}
right : List Int is {display(b"cde")}
front is Some (peer, 115, left)
tail is Some (peer, 117, right)
origin-key is Some (42, 115, 5)
rest is Some (peer, 117, 3)
partial is advance-window ((reading, front), (origin-key, front, rest))
complete is advance-window ((partial, tail), (origin-key, tail, done))
"""


class ProgramRanges(MainComparison):
    def test_image_window(self):
        # TK-DEC-667. Two provider pieces share one loader ticket.
        ticket = display(Some((8, 102, 42, 115, 5)))
        self.compare_main([
            ("ask-window reading", OTHER),
            ("remaining-window reading", display(Some((PEER, 115, 5)))),
            ("offer-window (reading, front)", display((Some((42, 115, 5)), Some((PEER, 115, b"ab")),
                                                       Some((PEER, 117, 3))))),
            ("pending ticket", ticket),
            ("pending bytes", "None"),
            ("ask-window partial", "None"),
            ("remaining-window partial", display(Some((PEER, 117, 3)))),
            ("waiting ticket", ticket),
            ("waiting bytes", "None"),
            ("offer-window (partial, tail)", display((Some((42, 115, 5)), Some((PEER, 117, b"cde")), None))),
            ("ask-window complete", "None"),
            ("remaining-window complete", "None"),
            ("received ticket", ticket),
            ("received bytes", display(Some(b"abcde"))),
            ("stopped-answer ticket", "None"),
            ("stopped-answer bytes", "None"),
            ("current main", OPEN),
            ("current retained", display(Some(KEY))),
            ("ask-window next", MAIN),
            ("direct-answer ticket", display(Some((9, 101, 41, 0, 5)))),
            ("direct-answer bytes", display(Some(b"hello"))),
            ("close-files (stop-window partial)", CLOSED),
            ("close-files idle", CLOSED),
        ], f"""
pending is answer-window reading
waiting is answer-window partial
received is answer-window complete
idle is stop-window complete
stopped-answer is answer-read idle
current is keys idle
main-request is (files is both, ticket is Some (9, 101, 41, 0, 5))
next is start-window ((idle, 5), main-request)
single is start-window ((direct, 5), main-request with (files is one))
data : List Int is {display(b"hello")}
piece is Some (backing, 0, data)
direct-answer is answer-window (advance-window ((single, piece), (Some (41, 0, 5), piece, done)))
""", source=WINDOW)

    def test_image_window_refusal(self):
        # A failed or superseded read cannot expose a prefix, accept
        # a later suffix or lose either reference needed for close.
        cancelled = "(None, None, None, None)"
        examples = [
            "changed-files", "busy", "short-limit", "too-late", "wrong-reader",
            "wrong-piece", "wrong-offset", "wrong-rest", "lost", "again",
            "trailing", "absent", "invalid-byte", "wrong-length", "missing-tail",
        ]
        self.compare_main([
            *((f"result ((ask-window {case}, remaining-window {case}), answer-window {case})",
               cancelled) for case in examples),
            ("close-files (stop-window busy)", CLOSED),
            ("close-files (stop-window again)", CLOSED),
            ("close-files (stop-window trailing)", CLOSED),
            ("offer-window (lost, front)", "(None, None, None)"),
            ("ask-window restart", OTHER),
            ("main-rest", display(Some((BACKING, 2, 3)))),
            ("main-reply bytes", display(Some(b"abcde"))),
        ], """
result : Function is { (first, rest), reply } (first, rest, reply ticket, reply bytes)
changed-files is start-window ((pair, 5), wanted with (files is one))
busy is start-window ((first, 5), wanted)
short-limit is start-window ((pair, 4), wanted)
too-late is start-window ((pair, 5), wanted with (ticket is Some (8, 102, 42, 116, 5)))
wrong-reader is advance-window ((reading, front), (Some (41, 115, 5), front, rest))
wrong-piece is advance-window ((reading, front), (origin-key, tail, rest))
wrong-offset is advance-window ((reading, tail), (origin-key, tail, done))
wrong-rest is advance-window ((reading, front), (origin-key, front, Some (peer, 118, 2)))
lost is advance-window ((reading, front), (origin-key, front, done))
again is advance-window ((lost, tail), (origin-key, tail, done))
trailing is advance-window ((complete, tail), (origin-key, tail, done))
missing : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
absent is advance-window ((reading, missing), (origin-key, missing, done))
invalid is Some (peer, 115, left append 256)
invalid-byte is advance-window ((reading, invalid), (origin-key, invalid, Some (peer, 118, 2)))
wrong-length is advance-window ((partial, tail), (Some (42, 115, 4), tail, done))
missing-tail is advance-window ((partial, missing), (origin-key, missing, done))
restart is start-window ((stop-window lost, 5), wanted)
main-read is start-window ((direct, 5), (files is one, ticket is Some (9, 101, 41, 0, 5)))
main-front is Some (backing, 0, left)
main-tail is Some (backing, 2, right)
main-origin is Some (41, 0, 5)
more is advance-window ((main-read, main-front), (main-origin, main-front, Some (backing, 2, 3)))
main-rest is remaining-window more
main-reply is answer-window (advance-window ((more, main-tail), (main-origin, main-tail, done)))
""", source=WINDOW)

    def test_image(self):
        # TK-DEC-641. Both versions must match even when the ticket
        # addresses just one reader. Preserve ordinary short reads.
        bad = [
            "files is empty", "files is one", "files is reversed", "files is wrong-peer",
            "files is both append (102, 42, 120)", "ticket is empty-ticket",
            "ticket is Some (0, 101, 41, 0, 5)", "ticket is Some (7, 101, 42, 0, 5)",
            "ticket is Some (7, 101, 41, 0, 0)", "ticket is Some (7, 101, 41, 0 - 1, 5)",
            "ticket is Some (7, 101, 41, 1, 5)", "ticket is Some (7, 101, 41, 5, 1)",
            "ticket is Some (7, 102, 42, 116, 5)",
            "ticket is Some (7, 101, 41, 18446744073709551615, 2)",
        ]
        self.compare_main([
            ("ask-read (dispatch ((direct, 5), front with (files is one)))", MAIN),
            ("ask-read (dispatch ((direct, 5), front))", "None"),
            ("ask-read (dispatch ((pair, 5), front))", MAIN),
            ("ask-read (dispatch ((pair, 5), end))", OTHER),
            ("ask-read (dispatch ((pair, 4), end))", "None"),
            ("ask-read (dispatch ((pair, 65), large))", "None"),
            ("ask-read (dispatch ((aliases, 5), shared))", display(Some((42, BACKING, 0, 5)))),
            ("ask-read (dispatch ((aliases, 5), end))", "None"),
            ("ask-read (dispatch ((single-file closed, 5), front))", "None"),
            ("ask-read short", display(Some((41, BACKING, 1, 4)))),
            *((f"ask-read (dispatch ((pair, 5), front with ({edit})))", "None") for edit in bad),
            ("ask-read cancelled", "None"),
            ("cancelled-answer ticket", "None"),
            ("cancelled-keys main", OPEN),
            ("cancelled-keys retained", display(Some(KEY))),
            ("ask-read (dispatch ((cancelled, 5), end))", OTHER),
            ("close-files cancelled", CLOSED),
        ], """
dispatch is vfs immutable-file range-program-image-read
empty : List (Int, Int, Int) is Empty
one is empty append (101, 41, 5)
both is one append (102, 42, 120)
reversed is empty append (102, 42, 120) append (101, 41, 5)
wrong-peer is one append (102, 42, 119)
front is (files is both, ticket is Some (7, 101, 41, 0, 5))
end is (files is both, ticket is Some (8, 102, 42, 115, 5))
large is (files is both, ticket is Some (8, 102, 42, 0, 65))
short is begin-read (pair, (5, Some (7, 101, 41, 1, 5)))
alias is pin (seen, Some (source, final, 8, backing, 101))
request is Some (101, 41, spelling, 101, 5, 493, 42)
aliases is both-files ((main, alias, request), grant with (confirmed is request, view is backing))
shared is (files is one append (101, 42, 5), ticket is Some (8, 101, 42, 0, 5))
cancelled is dispatch ((first, 5), end)
cancelled-keys is keys cancelled
cancelled-answer is answer-read cancelled
""", source=SETUP)

    def test_observation(self):
        # TK-DEC-617. A key can identify a busy reader for its consumer.
        # Only a complete idle observation can identify files to storage.
        main = [(101, 41, BACKING)]
        peer = (102, 42, PEER)
        alias = (101, 42, BACKING)
        other = (101, 41, KEY[2], 101, 5, 493, 42)
        cases = []
        bindings = []
        for label, readers, original, retained, views in (
            ("one", "direct", OPEN, None, main),
            ("both", "pair", OPEN, Some(KEY), [*main, peer]),
            ("unavailable", "(single-file closed)", "None", None, []),
            ("on-main", "first", "None", None, []),
            ("on-peer", "second", "None", None, []),
            ("reply", "whole", "None", None, []),
            ("idle", "(stop-read whole)", OPEN, Some(other), [*main, alias]),
        ):
            bindings.append(f"sample-{label} is observe {readers}\n{label}-keys is sample-{label} keys")
            cases.extend([
                (f"{label}-keys main", original),
                (f"{label}-keys retained", display(retained)),
                (f"sample-{label} views", display(views)),
            ])
        self.compare_main([
            *cases,
            ("busy-keys main", OPEN),
            ("busy-keys retained", display(Some(KEY))),
            ("pending-peer", OTHER),
            ("received bytes", display(Some(b"hello"))),
        ], f"""
observe is vfs immutable-file range-program-observation
alias is pin (seen, Some (source, final, 8, backing, 101))
request is Some (101, 41, spelling, 101, 5, 493, 42)
aliases is both-files ((main, alias, request), grant with (confirmed is request, view is backing))
next is begin-read (aliases, (5, Some (8, 101, 42, 0, 5)))
data : List Int is {display(b"hello")}
piece is Some (backing, 0, data)
whole is confirm-read ((next, piece), (Some (42, 0, 5), piece, done))
""" + "\n".join(bindings) + """
busy-keys is keys second
pending-peer is ask-read second
received is answer-read whole
""", source=SETUP)

    def test_provider(self):
        # Two names can have the same object and view. Keep the two
        # different mount paths even across retirement of a window.
        original = Some((31, 7, SUBMITTED))
        origin = Some(KEY[:3])
        query = (7, b"ld", True, 39)
        main = display(Some((original, query, 101, 41, BACKING)))
        other = display(Some((origin, query, 102, 42, PEER)))
        alias = display(Some((origin, (8, b"target", True, 38), 101, 42, BACKING)))
        # TK-VFS-PROGRAM-VIEWS-001. A read on either description must
        # withhold both views until the consumer retires the window.
        original_view = (101, 41, BACKING)
        paired = display([original_view, (102, 42, PEER)])
        shared = display([original_view, (101, 42, BACKING)])
        self.compare_main([
            ("views direct", display([original_view])),
            ("views pair", paired),
            ("views aliases", shared),
            ("views (single-file closed)", "Empty"),
            ("views first", "Empty"),
            ("views second", "Empty"),
            ("views whole", "Empty"),
            ("views (stop-read first)", paired),
            ("views (stop-read whole)", shared),
            ("provider (direct, 41)", main),
            ("provider (direct, 42)", "None"),
            ("provider (single-file closed, 41)", "None"),
            ("provider (pair, 41)", main),
            ("provider (pair, 42)", other),
            ("provider (pair, 43)", "None"),
            ("provider (pair, 0)", "None"),
            ("provider (aliases, 41)", main),
            ("provider (aliases, 42)", alias),
            *[(f"provider ({state}, {number})", "None")
              for state in ("first", "second", "whole") for number in (41, 42)],
            ("provider (stop-read first, 42)", other),
            ("provider (stop-read whole, 41)", main),
            ("provider (stop-read whole, 42)", alias),
            ("close-files whole", CLOSED),
        ], f"""
provider is vfs immutable-file range-program-provider
views is vfs immutable-file range-program-views
target : List Int is {display(b"target")}
dest is (8, target, true, 38)
alt is pin (Some (dest, 8, backing, storage, times), Some (source, dest, 8, backing, 101))
request is Some (101, 41, spelling, 101, 5, 493, 42)
permit is grant with (confirmed is request, query is dest, view is backing)
aliases is both-files ((main, alt, request), permit)
next is begin-read (aliases, (5, Some (8, 101, 42, 0, 5)))
data : List Int is {display(b"hello")}
piece is Some (backing, 0, data)
whole is confirm-read ((next, piece), (Some (42, 0, 5), piece, done))
""", source=SETUP)

    def test_attach(self):
        chosen = (101, 41, b"/lib", 102, 120, 0o555, 42)
        refused = "NoProgramRanges"
        self.compare_main([
            ("ask-read reading", MAIN),
            ("answer bytes", display(Some(b"/lib\0"))),
            ("joined main", OPEN),
            ("joined retained", display(Some(chosen))),
            ("provider (attached, 42)", display(Some((Some(chosen[:3]), (7, b"ld", True, 39),
                                                     102, 42, PEER)))),
            ("ask-read attached", "None"),
            ("idle ticket", "None"),
            ("idle bytes", "None"),
            ("ask-read (begin-read (attached, secondary))", OTHER),
            ("ask-read (begin-read (attached, primary))", MAIN),
            ("attach ((direct, pinned, choice), (answer, permit))", refused),
            ("attach ((reading, pinned, choice), (answer, permit))", refused),
            ("attach ((partial, pinned, choice), (answer, permit))", refused),
            ("attach ((stop-read whole, pinned, choice), (answer, permit))", refused),
            ("attach ((eof, pinned, choice), (answer-read eof, permit))", refused),
            ("attach ((whole, pinned, choice), (changed, permit))", refused),
            ("attach ((whole, pinned, choice), (moved, permit))", refused),
            ("attach ((whole, pinned, choice), (lost, permit))", refused),
            ("attach ((whole, pinned, choice), (idle, permit))", refused),
            ("attach ((whole, pinned, choice), (answer, grant))", refused),
            ("attach ((whole, other, choice), (answer, permit))", refused),
            ("attach ((again, pinned, choice), (answer, permit))", refused),
            ("close-files attached", CLOSED),
            ("close-files whole", "ProgramCloseResults (RangeMainReleased, NoRangeRetention)"),
        ], f"""
attach is vfs immutable-file range-program-attach
provider is vfs immutable-file range-program-provider
path : List Int is {display(chosen[2])}
choice is Some (101, 41, path, 102, 120, 365, 42)
pinned is pin (observed, Some (Some (101, 41, path), final, 8, peer, 102))
permit is grant with (confirmed is choice)
reading is begin-read (direct, primary)
piece is Some (backing, 0, path append 0)
front is Some (backing, 0, path)
origin-key is Some (41, 0, 5)
partial is confirm-read ((reading, front), (origin-key, front, Some (backing, 4, 1)))
whole is confirm-read ((reading, piece), (origin-key, piece, done))
answer is answer-read whole
attached is attach ((whole, pinned, choice), (answer, permit))
joined is keys attached
idle is answer-read attached
eof is begin-read (direct, (5, Some (7, 101, 41, 5, 5)))
changed is answer with (bytes is Some (path append 1))
moved is answer with (ticket is Some (7, 101, 41, 0, 6))
lost is answer with (ticket is empty-ticket)
again is confirm-read ((begin-read (attached, primary), piece), (origin-key, piece, done))
""", source=SETUP)

    def test_selection(self):
        self.compare_main([
            ("direct-keys main", OPEN),
            ("direct-keys retained", "None"),
            ("paired-keys main", OPEN),
            ("paired-keys retained", display(Some(KEY))),
            ("ask-read (begin-read (direct, primary))", MAIN),
            ("ask-read (begin-read (direct, secondary))", "None"),
            ("ask-read first", MAIN),
            ("ask-read second", OTHER),
            ("ask-read (begin-read (pair, (5, Some (7, 101, 42, 0, 5))))", "None"),
            ("ask-read (begin-read (pair, (5, Some (7, 102, 41, 0, 5))))", "None"),
            ("ask-read (begin-read (pair, (4, Some (7, 101, 41, 0, 5))))", "None"),
            ("ask-read (begin-read (pair, (5, empty-ticket)))", "None"),
            ("both-files ((busy, other, key), grant)", "NoProgramRanges"),
            ("single-file busy", "NoProgramRanges"),
            ("single-file closed", "NoProgramRanges"),
            ("failed", "NoProgramRanges"),
            ("ask-read (begin-read (failed, primary))", "None"),
            ("close-files direct", "ProgramCloseResults (RangeMainReleased, NoRangeRetention)"),
            ("close-files first", CLOSED),
            ("close-files second", CLOSED),
        ], """
direct-keys is keys direct
paired-keys is keys second
busy is vfs immutable-file range-main-window (main, primary)
failed is both-files ((main, other, key), grant with (view is backing))
""", source=SETUP)

    def test_alias(self):
        self.compare_main([
            ("ask-read (begin-read (aliases, primary))", MAIN),
            ("ask-read next", display(Some((42, BACKING, 0, 5)))),
            ("wrong bytes", "None"),
            ("right ticket", display(Some((8, 101, 42, 0, 5)))),
            ("right bytes", display(Some(b"hello"))),
            ("close-files aliases", CLOSED),
        ], f"""
alias is pin (seen, Some (source, final, 8, backing, 101))
request is Some (101, 41, spelling, 101, 5, 493, 42)
aliases is both-files ((main, alias, request), grant with (confirmed is request, view is backing))
next is begin-read (aliases, (5, Some (8, 101, 42, 0, 5)))
data : List Int is {display(b"hello")}
piece is Some (backing, 0, data)
wrong is answer-read (confirm-read ((next, piece), (Some (41, 0, 5), piece, done)))
right is answer-read (confirm-read ((next, piece), (Some (42, 0, 5), piece, done)))
""", source=SETUP)

    def test_delivery(self):
        self.compare_main([
            ("offer-read (first, start)", display((Some((41, 0, 5)), Some((BACKING, 0, b"hello")), None))),
            ("answer ticket", display(Some((7, 101, 41, 0, 5)))),
            ("answer bytes", display(Some(b"hello"))),
            ("unrelated selection", display(Some(KEY))),
            ("unrelated ticket", "None"),
            ("unrelated bytes", "None"),
            ("ask-read next", OTHER),
            ("offer-read (next, front)", display((Some((42, 115, 5)), Some((PEER, 115, b"ab")),
                                                 Some((PEER, 117, 3))))),
            ("ask-read partial", "None"),
            ("waiting bytes", "None"),
            ("received ticket", display(Some((8, 102, 42, 115, 5)))),
            ("received bytes", display(Some(b"abcde"))),
            ("selected selection", display(Some(KEY))),
            ("selected ticket", display(Some((8, 102, 42, 115, 5)))),
            ("selected bytes", display(Some(b"abcde"))),
            ("lost ticket", "None"),
            ("lost bytes", "None"),
            ("cancelled ticket", "None"),
            ("cancelled bytes", "None"),
            ("late bytes", "None"),
            ("close-files partial", CLOSED),
            ("close-files complete", CLOSED),
            ("retired-keys main", "None"),
            ("retired-keys retained", "None"),
        ], f"""
initial : List Int is {display(b"hello")}
start is Some (backing, 0, initial)
whole is confirm-read ((first, start), (Some (41, 0, 5), start, done))
answer is answer-read whole
unrelated is peer-answer whole
next is begin-read (stop-read whole, secondary)
left : List Int is {display(b"ab")}
right : List Int is {display(b"cde")}
front is Some (peer, 115, left)
tail is Some (peer, 117, right)
origin-key is Some (42, 115, 5)
rest is Some (peer, 117, 3)
partial is confirm-read ((next, front), (origin-key, front, rest))
waiting is answer-read partial
complete is confirm-read ((partial, tail), (origin-key, tail, done))
received is answer-read complete
selected is peer-answer complete
retired-keys is closed-keys (close-files complete)
lost is answer-read (begin-read (whole, secondary))
interrupted is begin-read (partial, primary)
cancelled is answer-read interrupted
late is answer-read (confirm-read ((interrupted, tail), (origin-key, tail, done)))
""", source=SETUP)


if __name__ == "__main__":
    unittest.main()
