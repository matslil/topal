"""TK-EXT4-PROGRAM-STORAGE-001. Reuse an invented file across positional reads."""

import unittest

from test_device_tree import Some, display
from test_ext4_interpreter import DATA, VIEW
from test_ext4_iteration import plan
from test_ext4_path_stat import StatComparison


STORAGE_CALLS = """
absent? is filesystems ext4 program-storage-absent?
start-read is filesystems ext4 program-storage-start
load is filesystems ext4 program-storage-load
deliver is filesystems ext4 program-storage-return
collect-piece is filesystems ext4 program-storage-collect
confirm is filesystems ext4 program-storage-reply
finish is filesystems ext4 program-storage-finish
select-block is filesystems ext4 file-load-request
piece is filesystems ext4 file-load-piece
"""
STORAGE_SOURCE = """
program is filesystems ext4 component-program-file
store is filesystems ext4 program-storage""" + STORAGE_CALLS + """
provider is program (complete, (Some (q, 41, file-id), true))
"""
STORAGE = STORAGE_SOURCE + "storage is store (provider, (101, 21, 25, 1024))\n"
WINDOW_CALLS = """
read-blocks is filesystems ext4 program-storage-window
returned-store is filesystems ext4 program-window-storage
window-report is filesystems ext4 program-window-report
"""
IDLE_CALLS = """
as-idle is filesystems ext4 program-storage-idle
restore-files is filesystems ext4 program-idle-storage
idle-versions is filesystems ext4 program-idle-versions
finish-window is filesystems ext4 program-idle-finish
"""
TRANSFER_CALLS = """
read-idle is filesystems ext4 program-idle-window
active-transfer is filesystems ext4 program-window-transfer
take-receipt is filesystems ext4 program-transfer-collect
transfer-reply is filesystems ext4 program-transfer-reply
finish-transfer is filesystems ext4 program-transfer-finish
"""
START = """
no-bytes : Optional List Int is None
pending is (ticket is Some (6, 101, 41, 0, 256), bytes is no-bytes)
window is Some (41, file-id, 0, 120)
reading is start-read (storage, (pending, window))
"""
DELIVERY = """
blocks is deliver (reading, (waiting is false, delivered is Some (facts, 21, 3072, 1024, bitmap)))
earlier is (waiting is false, delivered is Some (facts, 22, 30720, 1024, payload))
offered is deliver (blocks, earlier)
no-more : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
observed-piece is piece (load offered)
collected is collect-piece (offered, (Some (41, 0, 120), observed-piece, no-more))
answer is pending with (bytes is Some (payload select-index (0 .. 120)))
resumed is finish (collected, answer)
later is pending with (ticket is Some (2, 101, 41, 64, 56))
tail-window is Some (41, file-id, 64, 56)
tail-read is start-read (resumed, (later, tail-window))
"""
REPORTS = """
none-sent : List ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is Empty
allocation is (facts, 21, 3072, 1024, bitmap)
contents is (facts, 22, 30720, 1024, payload)
one-report is none-sent append allocation
two-reports is one-report append contents
"""


def refusals(*expressions):
    # Check the failed state without rendering every possible file tree.
    return [(f"absent? ({expression})", "true") for expression in expressions]


class StorageComparison(StatComparison):
    def numbered_block(self):
        # Generate the sequence once in Topal. The Python oracle still
        # compares the delivered slices with independent byte strings.
        self.assertEqual(DATA, bytes(range(120)))
        return self.bind("beyond", b"TAIL") + """
numbered is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 120))
payload is (numbered concat beyond) concat (pad9 select-index (124 .. 1024))
"""

    def compare_storage(self, cases, extra):
        setup = self.child(mode=0o555, size=len(DATA)) + self.numbered_block()
        self.compare_path(cases, setup + STORAGE + extra, mount=8, follow=True,
                          allowance=40, file_id=VIEW)


class Ext4Storage(StorageComparison):
    def test_transfer(self):
        # TK-DEC-620. A transfer retains the receipt across a round trip
        # through storage, but cannot supply another window until confirmed.
        receipt = display((Some((41, 0, 120)), Some((VIEW, 0, DATA)), None))
        self.compare_storage([
            ("report initial", plan(21, 3)),
            ("report prior", plan(22, 30)),
            ("report piece", display(Some((VIEW, 0, DATA)))),
            ("transfer-reply collected", receipt),
            ("transfer-reply restored", receipt),
            ("confirm (as-store collected)", receipt),
            ("select-block (load following)", plan(23, 3)),
            ("select-block (load (as-store (as-transfer reading)))", plan(21, 3)),
            ("transfer-reply no-transfer", "(None, None, None)"),
            *refusals("as-store no-transfer", "restore-files (as-idle (as-store collected))",
                      "restore-files (finish-transfer (no-transfer, answer))",
                      "restore-files (finish-transfer (offered, answer))",
                      "restore-files (finish-transfer (collected, pending))",
                      "restore-files (finish-transfer (collected, crossed))",
                      "restore-files (finish-transfer (collected, short-answer))",
                      "restore-files (finish-transfer (rejected, answer))"),
        ], START + WINDOW_CALLS + REPORTS + IDLE_CALLS + TRANSFER_CALLS + """
as-transfer is filesystems ext4 program-storage-transfer
as-store is filesystems ext4 program-transfer-storage
no-transfer is as-transfer storage
returned is read-idle (as-idle storage, (pending, window, two-reports))
report is window-report returned
offered is active-transfer returned
no-more : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
collected is take-receipt (offered, (Some (41, 0, 120), report piece, no-more))
rejected is take-receipt (offered, (Some (42, 0, 120), report piece, no-more))
restored is as-transfer (as-store collected)
answer is pending with (bytes is Some (payload select-index (0 .. 120)))
crossed is answer with (ticket is Some (6, 101, 42, 0, 256))
short-answer is answer with (bytes is Some (payload select-index (0 .. 119)))
idle is finish-transfer (restored, answer)
following is start-read (restore-files idle, (pending, window))
""")

    def test_idle(self):
        # TK-DEC-619. An offered piece or even a final collection still
        # needs the matching VFS answer before storage becomes idle.
        self.compare_storage([
            ("select-block (load first-again)", plan(21, 3)),
            ("select-block (load following)", plan(23, 3)),
            ("select-block (load tail-read)", plan(23, 3)),
            ("idle-versions (held, observed-files)", display([(101, 41, 120)])),
            ("idle-versions (held, (pins, no-files))", "Empty"),
            ("idle-versions (as-idle collected, observed-files)", "Empty"),
            *refusals("restore-files (as-idle reading)",
                      "restore-files (as-idle blocks)",
                      "restore-files (as-idle offered)",
                      "restore-files (as-idle collected)",
                      "restore-files (as-idle failed)",
                      "restore-files (finish-window (collected, pending))",
                      "restore-files (finish-window (collected, wrong))",
                      "restore-files (finish-window (collected, changed))"),
        ], START + DELIVERY + IDLE_CALLS + """
first-again is start-read (restore-files (as-idle storage), (pending, window))
failed is deliver (reading, earlier)
held is finish-window (collected, answer)
following is start-read (restore-files held, (later, tail-window))
wrong is answer with (ticket is Some (7, 101, 41, 0, 256))
changed is answer with (bytes is Some (payload select-index (1 .. 121)))
no-pins : List (Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is Empty
pins is no-pins append (101, 41, file-id)
no-files : List (Int, Int, Int) is Empty
observed-files is (pins, no-files append (101, 41, 120))
""")

    def test_window_reports(self):
        # TK-DEC-618. Compare the requests and receipt with the single
        # delivery path. A partial batch must still accept its next block.
        self.compare_storage([
            ("empty initial", plan(21, 3)),
            ("empty prior", "None"),
            ("empty piece", "None"),
            ("select-block (load (returned-store started))", plan(21, 3)),
            ("partial prior", plan(21, 3)),
            ("partial piece", "None"),
            ("select-block (load (returned-store allocated))", plan(22, 30)),
            ("piece (load continued)", display(Some((VIEW, 0, DATA)))),
            ("complete-report initial", plan(21, 3)),
            ("complete-report prior", plan(22, 30)),
            ("complete-report piece", display(Some((VIEW, 0, DATA)))),
            ("observed-piece", display(Some((VIEW, 0, DATA)))),
            ("select-block (load next-window)", plan(23, 3)),
        ], START + DELIVERY + WINDOW_CALLS + REPORTS + """
started is read-blocks (storage, (pending, window, none-sent))
empty is window-report started
allocated is read-blocks (storage, (pending, window, one-report))
partial is window-report allocated
continued is deliver (returned-store allocated, earlier)
both is read-blocks (storage, (pending, window, two-reports))
complete-report is window-report both
accepted is collect-piece (returned-store both, (Some (41, 0, 120), complete-report piece, no-more))
next-window is start-read (finish (accepted, answer), (later, tail-window))
""")

    def test_window_refusals(self):
        # A bad last report preserves its request but withholds the
        # piece. A failed start must not even expose a block request.
        self.compare_storage([
            ("wrong prior", plan(22, 30)),
            ("wrong piece", "None"),
            ("refused initial", "None"),
            ("refused prior", "None"),
            ("refused piece", "None"),
            *refusals("returned-store crossed", "returned-store late", "returned-store busy",
                      "returned-store completed", "returned-store mismatch"),
        ], START + WINDOW_CALLS + REPORTS + """
answer is pending with (bytes is Some (payload select-index (0 .. 120)))
tail-window is Some (41, file-id, 64, 56)
crossed is read-blocks (storage, (pending, window, one-report append allocation))
wrong is window-report crossed
late is read-blocks (storage, (pending, window, one-report append allocation append contents))
busy is read-blocks (reading, (pending, window, two-reports))
completed is read-blocks (storage, (answer, window, two-reports))
mismatch is read-blocks (storage, (pending, tail-window, two-reports))
refused is window-report mismatch
""")

    def test_deliveries(self):
        # TK-DEC-616. Compare each boundary with the ordinary one-report
        # path. The observation identifies the request, never its success.
        self.compare_storage([
            ("prior empty", "None"),
            ("confirm (state empty)", display((Some((41, 0, 120)), Some((VIEW, 0, DATA)), None))),
            ("prior first-report", plan(21, 3)),
            ("select-block (load (state first-report))", plan(22, 30)),
            ("select-block (load blocks)", plan(22, 30)),
            ("prior both-reports", plan(22, 30)),
            ("piece (load (state both-reports))", display(Some((VIEW, 0, DATA)))),
            ("observed-piece", display(Some((VIEW, 0, DATA)))),
            ("select-block (load following-read)", plan(23, 3)),
            ("prior crossed", plan(22, 30)),
            ("prior extra", "None"),
            ("prior late", "None"),
            *refusals("state crossed", "state extra", "state late", "state idle-report"),
        ], START + DELIVERY + REPORTS + """
apply-reports is filesystems ext4 program-storage-deliveries
state is filesystems ext4 program-delivery-storage
prior is filesystems ext4 program-delivery-request
empty is apply-reports (collected, none-sent)
first-report is apply-reports (reading, one-report)
both-reports is apply-reports (reading, two-reports)
following-read is start-read (finish (state empty, answer), (later, tail-window))
crossed is apply-reports (reading, one-report append allocation)
late is apply-reports (reading, one-report append allocation append contents)
extra is apply-reports (reading, two-reports append contents)
idle-report is apply-reports (storage, one-report)
""")

    def test_windows(self):
        self.compare_storage([
            ("select-block (load reading)", plan(21, 3)),
            ("select-block (load (deliver (reading, waiting)))", plan(21, 3)),
            ("select-block (load blocks)", plan(22, 30)),
            ("observed-piece", display(Some((VIEW, 0, DATA)))),
            ("confirm collected", display((Some((41, 0, 120)), Some((VIEW, 0, DATA)), None))),
            ("select-block (load tail-read)", plan(23, 3)),
            ("select-block (load tail-blocks)", plan(24, 30)),
            ("piece (load stale)", "None"),
            ("tail-piece", display(Some((VIEW, 64, DATA[64:])))),
            ("confirm last", display((Some((41, 64, 56)), Some((VIEW, 64, DATA[64:])), None))),
            ("select-block (load (start-read (exhausted, (pending, window))))", "None"),
        ], START + DELIVERY + """
tail-blocks is deliver (tail-read, (waiting is false, delivered is Some (facts, 23, 3072, 1024, bitmap)))
stale is deliver (tail-blocks, earlier)
ready is deliver (tail-blocks, (waiting is false, delivered is Some (facts, 24, 30720, 1024, payload)))
tail-piece is piece (load ready)
last is collect-piece (ready, (Some (41, 64, 56), tail-piece, no-more))
exhausted is finish (last, later with (bytes is Some (payload select-index (64 .. 120))))
""")

    def test_selection(self):
        self.compare_storage([
            ("absent? storage", "false"),
            ("absent? reading", "false"),
            *refusals(
                "store (unstable, (101, 21, 25, 1024))",
                "store (provider, (0, 21, 25, 1024))",
                "store (provider, (101, 0, 25, 1024))",
                "store (provider, (101, 26, 25, 1024))",
                "store (provider, (101, 21, 25, -1))",
                "start-read (reading, (pending, window))",
                "start-read (storage, (completed, window))",
                "start-read (storage, (pending with (ticket is absent), window))",
                "start-read (storage, (pending, absent-window))",
                "start-read (storage, (wrong-object, window))",
                "start-read (storage, (wrong-id, window))",
                "start-read (storage, (pending, Some (42, file-id, 0, 120)))",
                "start-read (storage, (pending, Some (41, other-view, 0, 120)))",
                "start-read (storage, (pending, Some (41, file-id, 1, 119)))",
                "start-read (storage, (pending, Some (41, file-id, 0, 119)))",
                "start-read (storage, (shorter, window))",
                "start-read (storage, (empty, Some (41, file-id, 0, 0)))",
            ),
            ("select-block (load reading)", plan(21, 3)),
        ], START + f"""
unstable is program (complete, (Some (q, 41, file-id), false))
completed is pending with (bytes is Some payload)
absent : Optional (Int, Int, Int, Int, Int) is None
absent-window : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
wrong-object is pending with (ticket is Some (6, 102, 41, 0, 256))
wrong-id is pending with (ticket is Some (6, 101, 42, 0, 256))
other-view is {display((*VIEW[:5], VIEW[5] + 1, *VIEW[6:]))}
shorter is pending with (ticket is Some (6, 101, 41, 0, 119))
empty is pending with (ticket is Some (6, 101, 41, 0, 0))
""")

    def test_reply(self):
        self.compare_storage([
            ("absent? resumed", "false"),
            *refusals(
                "finish (storage, answer)",
                "finish (offered, answer)",
                "finish (deliver (reading, failure), answer)",
                "finish (crossed, answer)",
                "finish (collected, pending)",
                "finish (collected, answer with (ticket is absent))",
                "finish (collected, answer with (ticket is Some (7, 101, 41, 0, 256)))",
                "finish (collected, answer with (ticket is Some (6, 101, 41, 0, 120)))",
                "finish (collected, answer with (bytes is Some payload))",
                "finish (collected, answer with (bytes is Some (payload select-index (0 .. 119))))",
                "finish (collected, answer with (bytes is Some (payload select-index (1 .. 121))))",
                "finish (resumed, answer)",
            ),
            ("select-block (load tail-read)", plan(23, 3)),
        ], START + DELIVERY + """
crossed is collect-piece (offered, (Some (42, 0, 120), observed-piece, no-more))
absent : Optional (Int, Int, Int, Int, Int) is None
""")


if __name__ == "__main__":
    unittest.main()
