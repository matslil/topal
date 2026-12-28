"""TK-EXT4-PROGRAM-PAIR-001. Serve both VFS readers from the same ext4 member."""

import unittest

from published_directory import VFS_LIBRARY
from test_device_tree import Some, display
from test_exec_lookup import CALLER
from test_ext4_interpreter import DATA, PATH, VIEW
from test_ext4_iteration import plan
from test_ext4_storage import STORAGE, StorageComparison
from test_ext4_storage_pair import PAIR
from test_immutable_file import FILE as IMMUTABLE
from test_program_ranges import CLOSED, READERS


SUBMITTED = b"/disk/bin/shell"
MAIN = (CALLER, SUBMITTED, 101, 120, 0o555, 41)
OTHER = (101, 41, PATH, 101, 120, 0o555, 42)
ACQUIRE = PAIR + READERS + f"""
pin is vfs immutable-file range-pin-member
acquire is vfs immutable-file range-open-main
member-stat is filesystems ext4 component-stat ((complete, Some q), (Some file-id, true))
details is filesystems ext4 path-stat-fields member-stat
member is pin (details, Some (Some (31, 7, submitted), q, 8, file-id, 101))
other is pin (details, Some (Some (101, 41, spelling), q, 8, file-id, 101))
approved is Some ({display(CALLER)}, submitted, 101, 120, 365, 41)
key is Some (101, 41, spelling, 101, 120, 365, 42)
owner is (confirmed is approved, query is q, view is file-id, maximum is 4096, capacity is 256)
grant is (confirmed is key, query is q, view is file-id, maximum is 4096, capacity is 256)
main is acquire ((member, approved), owner)
readers is both-files ((main, other, key), grant)
stores is join-files (storage, second-store)
"""
NO_REPORTS = """
no-reports : List ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is Empty
"""
# The same storage protocol accepts an ordinary positional read or a
# full image interval. Only the image path retains the complete file set.
IMAGE_CALLS = """
single-file is vfs immutable-file range-program-direct
close-files is vfs immutable-file range-program-release
dispatch-read is vfs immutable-file image-read-begin
ask-read is vfs immutable-file image-read-request
remaining-read is vfs immutable-file image-read-remaining
offer-read is vfs immutable-file image-read-report
confirm-read is vfs immutable-file image-read-advance
answer-read is vfs immutable-file image-read-answer
stop-read is vfs immutable-file image-read-stop
"""
BLOCK_REPORTS = NO_REPORTS + """deliver-blocks is filesystems ext4 program-storage-deliveries
after-pair is filesystems ext4 program-delivery-storage
before-last is filesystems ext4 program-delivery-request
"""


def window_inputs(label, readers, ticket, block, physical, payload, *, image_limit=None):
    # All callers supply the same two kinds of completed report. The
    # file reader selects both requests and processes the deliveries.
    following = block + 1 if isinstance(block, int) else f"({block} + 1)"
    offset = physical * 1024 if isinstance(physical, int) else f"({physical} * 1024)"
    if image_limit is None:
        start = f"begin-read ({readers}, (256, {ticket}))"
    else:
        start = f"dispatch-read (({readers}, {image_limit}), {ticket})"
    request = f"""
{label}-read is {start}
{label}-request is ask-read {label}-read"""
    reports = (f"{label}-reports is no-reports append (facts, {block}, 3072, 1024, bitmap) "
               f"append (facts, {following}, {offset}, 1024, {payload})")
    return request, reports


def confirm_window(label, *, transfer=False):
    if transfer:
        collect, reply, finish = "take-receipt", "transfer-reply", "finish-transfer"
    else:
        collect, reply, finish = "collect-piece", "confirm", "finish"
    return f"""
{label}-collection is {collect} ({label}-offer, offer-read ({label}-read, {label}-piece))
{label}-next is confirm-read (({label}-read, {label}-piece), {reply} {label}-collection)
{label}-answer is answer-read {label}-next
{label}-idle is {finish} ({label}-collection, {label}-answer)
"""


def read_window(label, readers, stores, ticket, block, *, physical=30, payload="payload"):
    # Keep the separate operations for callers that inspect the active
    # load before the bitmap arrives.
    request, reports = window_inputs(label, readers, ticket, block, physical, payload)
    return request + f"""
{label}-load is start-read ({stores}, (answer-read {label}-read, {label}-request))
{label}-allocation is select-block (load {label}-load)
{reports}
{label}-returned is deliver-blocks ({label}-load, {label}-reports)
{label}-offer is after-pair {label}-returned
{label}-piece is piece (load {label}-offer)""" + confirm_window(label)


class Ext4ProgramRanges(StorageComparison):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, IMMUTABLE],
                             answer, check_file=check_file)

    def test_interleave(self):
        # The second window repeats the same prefix through a different
        # description. Both readers must agree with the provider at each step.
        setup = self.bind("submitted", SUBMITTED) + self.bind("spelling", PATH) + ACQUIRE
        setup += BLOCK_REPORTS + """
views is vfs immutable-file range-program-views
snapshot is filesystems ext4 program-storage-versions
expected : List (Int, Int, Int) is Empty
versions is expected append (101, 41, 120) append (101, 42, 120)
"""
        versions = display([(101, 41, 120), (101, 42, 120)])
        cases = []
        readers, stores = "readers", "stores"
        for label, tag, description, offset, count, block in (
            ("front", 4, 41, 0, 64, 21),
            ("alias", 4, 42, 0, 64, 25),
            ("end", 5, 41, 64, 128, 23),
        ):
            ticket = (tag, 101, description, offset, count)
            data = DATA[offset:offset + count]
            setup += read_window(label, readers, stores, display(Some(ticket)), block)
            cases.extend([
                (f"{label}-request", display(Some((description, VIEW, offset, len(data))))),
                (f"{label}-allocation", plan(block, 3)),
                (f"before-last {label}-returned", plan(block + 1, 30)),
                (f"{label}-answer ticket", display(Some(ticket))),
                (f"{label}-answer bytes", display(Some(data))),
                (f"absent? {label}-idle", "false"),
            ])
            readers, stores = f"stop-read {label}-next", f"{label}-idle"
        self.compare_storage([
            *cases,
            ("snapshot (stores, (views readers, versions))", versions),
            ("snapshot (front-idle, (views front-next, versions))", "Empty"),
            ("snapshot (alias-load, (views (stop-read front-next), versions))", "Empty"),
            ("snapshot (alias-idle, (views (stop-read alias-next), versions))", versions),
            ("snapshot (end-idle, (views (stop-read end-next), versions))", versions),
            ("crossed bytes", "None"),
            ("interpreter selection", display(Some(OTHER))),
            ("interpreter bytes", display(Some(DATA[:64]))),
            ("last-keys main", display(Some(MAIN))),
            ("last-keys retained", display(Some(OTHER))),
            ("closed", CLOSED),
            ("released main", "None"),
            ("released retained", "None"),
        ], setup + """
crossed is answer-read (confirm-read ((alias-read, alias-piece), confirm front-collection))
interpreter is peer-answer alias-next
last-keys is keys end-next
closed is close-files end-next
released is closed-keys closed
""")

    def test_sparse_window(self):
        self.compare_sparse_window(image=False)

    def test_sparse_image(self):
        self.compare_sparse_window(image=True)

    def compare_sparse_window(self, *, image):
        # Only the first block is mapped. The remaining three bytes
        # belong to a hole at the end of the file.
        view = (*VIEW[:6], 1027, *VIEW[7:])
        ticket = (5, 101, 41, 1022, 5 if image else 64)
        key = Some((41, 1022, 5))
        first = Some((view, 1022, b"AB"))
        last = Some((view, 1024, bytes(3)))
        setup = self.child(mode=0o555, size=1027) + self.bind("submitted", SUBMITTED)
        setup += self.bind("suffix", b"AB") + STORAGE
        if image:
            setup += IMAGE_CALLS + """
empty-files : List (Int, Int, Int) is Empty
versions is empty-files append (101, 41, 1027)
"""
        else:
            setup += READERS

        def start(files, request):
            if image:
                return (f"dispatch-read (({files}, 64), "
                        f"(files is versions, ticket is Some {display(request)}))")
            return f"begin-read ({files}, (64, Some {display(request)}))"

        checks = [
            ("remaining-read continued", display(Some((view, 1024, 3)))),
            ("incomplete ticket", display(Some(ticket))),
            ("remaining-read received", "None"),
            ("wrong ticket", "None"),
            ("ask-read excessive", "None"),
            ("remaining-read excessive", "None"),
            ("absent? failed-store", "true"),
        ] if image else []
        overrun = f"""
excessive is {start("direct", (5, 101, 41, 1022, 64))}
failed-store is start-read (storage, (answer-read excessive, ask-read excessive))
""" if image else ""
        self.compare_path([
            ("ask-read window", display(Some((41, view, 1022, 5)))),
            ("select-block (load reading)", plan(21, 3)),
            ("select-block (load blocks)", plan(22, 30)),
            ("front", display(first)),
            ("confirm partial", display((key, first, Some((view, 1024, 3))))),
            ("ask-read continued", "None"),
            ("incomplete bytes", "None"),
            ("absent? (finish (partial, answer))", "true"),
            ("select-block (load partial)", "None"),
            ("tail", display(last)),
            ("confirm final", display((key, last, None))),
            ("answer ticket", display(Some(ticket))),
            ("answer bytes", display(Some(b"AB" + bytes(3)))),
            ("wrong bytes", "None"),
            ("absent? (finish (final, altered))", "true"),
            ("absent? (finish (final, short))", "true"),
            ("absent? resumed", "false"),
            ("select-block (load next-load)", plan(23, 3)),
            *checks,
        ], setup + f"""
pin is vfs immutable-file range-pin-member
acquire is vfs immutable-file range-open-main
member-stat is filesystems ext4 component-stat ((complete, Some q), (Some file-id, true))
details is filesystems ext4 path-stat-fields member-stat
member is pin (details, Some (Some (31, 7, submitted), q, 8, file-id, 101))
approved is Some ({display(CALLER)}, submitted, 101, 1027, 365, 41)
owner is (confirmed is approved, query is q, view is file-id, maximum is 4096, capacity is 256)
direct is single-file (acquire ((member, approved), owner))
window is {start("direct", ticket)}
reading is start-read (storage, (answer-read window, ask-read window))
blocks is deliver (reading, (waiting is false, delivered is Some (facts, 21, 3072, 1024, bitmap)))
payload is (pad9 select-index (0 .. 1022)) concat suffix
offered is deliver (blocks, (waiting is false, delivered is Some (facts, 22, 30720, 1024, payload)))
front is piece (load offered)
partial is collect-piece (offered, offer-read (window, front))
continued is confirm-read ((window, front), confirm partial)
incomplete is answer-read continued
tail is piece (load partial)
final is collect-piece (partial, offer-read (continued, tail))
received is confirm-read ((continued, tail), confirm final)
answer is answer-read received
wrong is answer-read (confirm-read ((continued, tail), confirm partial))
altered is answer with (bytes is Some ((suffix concat pad0) append 1))
short is answer with (bytes is Some (pad0 append 0))
resumed is finish (final, answer)
again is {start("stop-read received", (6, 101, 41, 0, 64))}
next-load is start-read (resumed, (answer-read again, ask-read again))
""" + overrun, mount=8, follow=True, allowance=40, file_id=view)


if __name__ == "__main__":
    unittest.main()
