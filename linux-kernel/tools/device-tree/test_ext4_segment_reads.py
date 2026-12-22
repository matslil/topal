"""TK-LINUX-ELF-SEGMENTS-001. Compare two read-only rows on synthetic ext4."""

import unittest
from textwrap import indent

from published_directory import VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_interpreter import FILE, POLICY, SELECTION, TABLE
from test_elf_loads import LOADS
from test_elf_placement import pages, source_rows
from test_exec_lookup import CALLER, LOOKUP, TREE
from test_ext4 import REGION
from test_ext4_inode import GENERATION
from test_ext4_interpreter import VIEW
from test_ext4_interpreter_acquire import SELECTION_KEY
from test_ext4_program_files import (
    BACKED_INPUTS, DIRECTORY, PEER, InspectedVolumeComparison, ProgramVolumeComparison,
    load_windows, search_replies, volume_window,
)
from test_program_ranges import CLOSED


APP = (*VIEW[:4], 13, GENERATION, 187, 0o755, 2)
MAIN_INFO = (101, 41, 187, 3, 0, 64, 2)
PEER_INFO = (102, 42, 120, 3, 0, 64, 1)
VERSIONS = [(101, 41, 187), (102, 42, 120)]


def acquire():
    # The format and namespace decisions are supplied here. Both
    # component searches and the five storage windows still run.
    return """
app is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, data)))
peer-query is (7, shell, true, 40)
other-walk is start-stat (entry, (Some peer-query, Some (peer-query, root-id)))
other-start is begin (other-walk, (24, 27, 1024))
""" + search_replies("other", "other-start", 24, 10752, "second") + f"""
inspect-stat is filesystems ext4 component-stat
fields is filesystems ext4 path-stat-fields
pin is vfs immutable-file range-pin-member
app-stat is inspect-stat ((app, Some q), (Some file-id, true))
peer-stat is inspect-stat ((other, Some peer-query), (Some other-view, true))
file-pin is pin (fields app-stat, Some (Some (31, 7, submitted), q, 8, file-id, 101))
peer-pin is pin (fields peer-stat, Some (Some (101, 41, spelling), peer-query, 8, other-view, 102))
approved is Some ({display(CALLER)}, submitted, 101, 187, 493, 41)
retained is Some (101, 41, spelling, 102, 120, 365, 42)
owner is (confirmed is approved, query is q, view is file-id, maximum is 4096, capacity is 256)
grant is (confirmed is retained, query is peer-query, view is other-view, maximum is 4096, capacity is 256)
main is vfs immutable-file range-open-main ((file-pin, approved), owner)
readers is both-files ((main, peer-pin, retained), grant)
program is filesystems ext4 component-program-file
store is filesystems ext4 program-storage
left is program (app, (Some (q, 41, file-id), true))
right is program (other, (Some (peer-query, 42, other-view), true))
stores is filesystems ext4 program-storage-pair (store (left, (101, 18, 24, 1024)), store (right, (102, 27, 31, 1024)))
"""


def metadata(windows):
    steps = ["no-steps : List ((Int, Int, Int, Int, Int), Int, Int, List Int) is Empty"]
    prior = "no-steps"
    for (label, ticket, _), block in zip(windows, (18, 20, 22, 27, 29), strict=True):
        source = "27, app-block" if ticket[1] == 101 else "30, payload"
        steps.append(f"{label} is {prior} append ({display(ticket)}, {block}, {source})")
        prior = label
    delivery = volume_window("part", "held", "available", "Some request-key", "number",
                             physical="physical", payload="contents")
    return "\n".join(steps) + f"""
no-answers : List (Optional (Int, Int, Int, Int, Int), Optional List Int) is Empty
read-metadata is {prior} fold (readers, as-idle stores, no-answers) {{ (held, available, answers), (request-key, number, physical, contents) }} {{
{indent(delivery.strip(), "  ")}
  receipt is (part-answer ticket, part-answer bytes)
  (stop-read part-next, part-idle, answers append receipt)
}}
report : Function is {{ (r, s, a) }} (files is r, grants is s, replies is a)
before is report read-metadata
idle is before files
spent is before grants
"""


# TK-DEC-625. Each fixture has one read covering the whole file.
# Use the two versions in file order, independently of the content
# observations and the expected bitmap and data ticket numbers.
RENEW = """
views is vfs immutable-file range-program-views
cover is filesystems ext4 program-idle-cover-pair
evidence is (pins, file-versions)
no-window is ((0, 0), (0, 0))
planned is file-versions fold (no-window, no-window) { (prior, last), (object, description, size) } (last, ((object, description), (0, size)))
proposals : Function is { (one, two) } (one, two, 31, 35)
renewed is cover ((spent, evidence), proposals planned)
matched is idle-versions (renewed, evidence)
place is policy elf-loads place-program
ask is policy elf-loads segment-next
advance is policy elf-loads segment-confirm
placement is policy elf-loads segment-result
"""
SUPPLIED = f"""
pins is vfs immutable-file range-program-views idle
file-versions : List (Int, Int, Int) is {display(VERSIONS)}
empty-rows : List (Int, Int, Int, Int, Int, Int, Int) is Empty
main-input is {source_rows(MAIN_INFO, [(1, 4, 0, 0, 187, 300, 4096)])}
peer-input is {source_rows(PEER_INFO, [(0, 4, 0, 8192, 120, 120, 4096)])}
order : List (Int, Int) is {display([(101, 41), (102, 42)])}
"""
INSPECTED = BACKED_INPUTS + """
spent is last-end stores
file-versions is inputs versions
main-input is inputs main
peer-input is inputs interpreter
order is inputs order
main-copy is main-head concat (record concat raw-name)
peer-copy is peer-head concat peer-table
"""
PLACEMENT = RENEW + """
unused : List (Int, Int) is Empty
offers is (Some (101, 41, 4096), Some (102, 42, 8192), 4096, 4096, 12288, unused)
layout is place ((order, main-input, peer-input), offers)
initial-plan is policy elf-loads segment-start (layout, (matched, 7, 10, 256))
"""


def segments(*, inspected):
    def snapshot(name, grants, readers):
        # TK-DEC-617. Refresh the approval against keys from the same
        # observation as the views given to storage at this boundary.
        lines = []
        current = "file-versions"
        pins = f"views {readers}"
        if inspected:
            lines.append(f"{name}-files is observe-files {readers}")
            lines.append(f"{name}-keys is {name}-files keys")
            lines.append(f"{name}-approval is startup lookup program-current "
                         f"(opening, ({name}-keys main, caller))")
            current = f"versions (files, ({name}-approval, {name}-keys))"
            pins = f"{name}-files views"
        lines.append(f"{name} is idle-versions ({grants}, ({pins}, {current}))")
        return "\n".join(lines)

    # Each file supplies one content window and a list of zero lengths.
    # Only the main file has a zero tail. The policy supplies every ticket.
    # Keep both observations before retirement. A correct second refusal
    # must not hide a version exposed during the first outstanding reply.
    delivery = volume_window("body", "held", "grants", "piece-request read", "number",
                             physical="physical", payload="contents")
    return f"""
no-tails : List Int is Empty
no-sources : List (Int, Int, List Int, List Int, List Int) is Empty
app-source is no-sources append (31, 27, app-block, main-copy, no-tails append 113)
sources is app-source append (33, 30, payload, peer-copy, no-tails)
no-pieces : List (Optional (Int, Int, Int, Int, Int, Int, Boolean), Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), Optional List Int) is Empty
no-zeros : List (Optional (Int, Int, Int, Int, Int, Int, Boolean), Optional (Int, Int, Int, Int, Int), Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)) is Empty
no-stale : List (Int, Int, Int) is Empty
start-state is (idle, renewed, initial-plan, no-pieces, no-zeros, no-stale)
checked is sources fold start-state {{ (held, grants, plan, pieces, zeros, prior), (number, physical, contents, expected-bytes, tails) }} {{
{indent(snapshot("available", "grants", "held"), "  ")}
  piece-request is ask (plan, available)
{indent(delivery.strip(), "  ")}
  receipt is (part is piece-request part, ticket is body-answer ticket, bytes is body-answer bytes, observed is Some expected-bytes)
  item-seen is (piece-request part, body-request, body-report initial, body-report prior, body-answer bytes)
{indent(snapshot("outstanding", "body-idle", "body-next"), "  ")}
  retired is stop-read body-next
{indent(snapshot("after-read", "body-idle", "retired"), "  ")}
  next-plan is advance ((plan, after-read), receipt)
  following is ask (next-plan, after-read)
  zero-reader is tails fold retired {{ r, length }} begin-read (r, (256, following read))
  no-source is answer-read zero-reader
  observation is (following part, following read, ask-read zero-reader)
{indent(snapshot("after-zero", "body-idle", "zero-reader"), "  ")}
  done is tails fold next-plan {{ p, length }} advance ((p, after-zero), (part is following part, ticket is no-source ticket, bytes is no-source bytes, observed is Some (pad9 select-index (0 .. length))))
  seen is tails fold zeros {{ prior-zeros, length }} prior-zeros append observation
  stale-versions is outstanding fold prior {{ previous, version }} previous append version
  (zero-reader, body-idle, done, pieces append item-seen, seen, stale-versions)
}}
finish-result : Function is {{ (r, s, p, a, z, old) }} (files is r, grants is s, progress is p, reads is a, zeros is z, stale is old)
finished is finish-result checked
{snapshot("after-peer", "finished grants", "(finished files)")}
completed is finished progress
final is placement (completed, after-peer)
stale is finished stale
released is close-files (finished files)
"""


def expected_read(tag, object_id, description, view, index, block, physical, data):
    return (
        Some((tag, object_id, description, index, 0, len(data), False)),
        Some((description, view, 0, len(data))),
        Some((REGION, (block, 3072, 1024, 1024))),
        Some((REGION, (block + 1, physical * 1024, 1024, 1024))),
        Some(data),
    )


def content_checks(main, peer):
    first = pages(MAIN_INFO, 4096, None, (4160, True),
                  [(1, 4, 0, 187, 4096, 4283, 4396, 4096, 8192, 4096)])
    second = pages(PEER_INFO, 0, None, (8256, True),
                   [(0, 4, 0, 120, 8192, 8312, 8312, 8192, 12288, 4096)])
    return [
        ("views idle", display([(101, 41, APP), (102, 42, PEER)])),
        ("matched", display(VERSIONS)),
        ("finished reads", display([
            expected_read(7, 101, 41, APP, 1, 31, 27, main),
            expected_read(9, 102, 42, PEER, 0, 33, 30, peer),
        ])),
        ("finished zeros", display([(Some((8, 101, 41, 1, 187, 113, True)), None, None)])),
        ("after-peer", display(VERSIONS)),
        ("final", f"PairedPages ({first}, {second})"),
        ("policy elf-loads program-startup final", "None"),
        ("stale", "Empty"),
        ("placement (completed, stale)", "UnconfirmedSegments"),
    ]


class Ext4SegmentReads(ProgramVolumeComparison):
    libraries = POLICY + VFS_LIBRARY
    sources = [LOADS, FILE]

    def test_contents(self):
        windows = load_windows()
        main, peer = windows[0][2], windows[3][2] + windows[4][2]
        # Provide separate observations for segment confirmation.
        setup = (self.records(windows) + self.bind("submitted", b"/tmp/app")
                 + self.bind("spelling", SELECTION_KEY[2]) + self.bind("main-copy", main)
                 + self.bind("peer-copy", peer) + self.operations + acquire()
                 + metadata(windows) + SUPPLIED + PLACEMENT + segments(inspected=False))
        self.compare_path([
            ("before replies", display([(Some(t), Some(data)) for _, t, data in windows])),
            *content_checks(main, peer),
            ("released", CLOSED),
        ], setup, path=b"app", block=DIRECTORY, stop=18, mount=7,
           follow=True, allowance=40, file_id=APP)


class Ext4InspectedSegments(InspectedVolumeComparison):
    sources = [TABLE, SELECTION, LOADS, LOOKUP, FILE, TREE]

    def test_from_name(self):
        windows = load_windows()
        main, peer = windows[0][2], windows[3][2] + windows[4][2]
        # Assemble observations from the fixed fixture fields before
        # delivery. Neither comes from the content reply. The Python
        # oracle checks every byte of metadata and content separately.
        finish = INSPECTED + PLACEMENT + segments(inspected=True) + """
closed is closed-keys released
expired is versions (files, (approved, closed))
"""
        self.compare_files(windows, finish, [
            ("confirmed", display(VERSIONS)),
            ("file-versions", display(VERSIONS)),
            *content_checks(main, peer),
            ("placement (completed, expired)", "UnconfirmedSegments"),
        ])


if __name__ == "__main__":
    unittest.main()
