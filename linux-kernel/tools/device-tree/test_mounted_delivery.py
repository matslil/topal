"""TK-DEC-850/852/857. Test the delivery controller with a synthetic provider."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_compiled_policy import KERNEL
from test_descriptor_handoff import MODULES
from test_device_tree import Some, display
from test_dirent64 import PREAMBLE
from test_range_file import VIEW
from test_range_files import provider
from test_range_read import BINDING, OPENED, START


MOUNTED = BINDING.parents[1] / "startup/mounted-read.t"
BRIDGE = KERNEL / "kernel/filesystems/ext4-vfs.t"
LIBRARIES = ("use library filesystems (version is v0.1)\n"
             "use library startup (version is v0.1)\n" + VFS_LIBRARY)

# One fixed assignment. An offer has no reply until collection. The
# provider can withhold confirmation even after supplying a piece.
REPLIES = PREAMBLE + """
pub RootCollection is Union
  Silent
  Fetching : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  Offered : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
  Withheld : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
  Answer : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))

pub fixed is fn (
  reply : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> RootCollection
  Answer reply

pub stage is fn (
  piece : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), accept : Boolean
) -> RootCollection
  accept
    true then Offered piece
    false then Withheld piece

answer is fn (
  collection : RootCollection, missing : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  collection
    Answer reply then reply
    otherwise missing

selected? is fn (
  (mount : Int, source : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Boolean
  source
    None then false
    Some selection then (mount = 3) and (selection = ((7, 3, 1048576, 2097152, 512, 512), 1, 8, 4096))

pub root-collection-reply is fn (
  collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  no-origin : Optional (Int, Int, Int) is None
  no-piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
  no-window : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  selected? current
    true then answer (collection, (no-origin, no-piece, no-window))
    false then (no-origin, no-piece, no-window)

pub RootRead is Union
  Cursor : RootCollection

pub root-collection-read is fn (
  collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> RootRead
  selected? current
    true then Cursor collection
    false then Cursor Silent

contents is fn (read : RootRead) -> RootCollection
  read
    Cursor collection then collection

active is fn (read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))) -> RootCollection
  selected? current
    true then contents read
    false then Silent

pub root-read-piece is fn (
  read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
  active (read, current)
    Offered piece then Some piece
    Withheld piece then Some piece
    otherwise absent

pub root-read-collect is fn (
  (read : RootRead, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  report : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> RootCollection
  active (read, current)
    Offered piece then Answer report
    otherwise Silent

# After a confirmed prefix this double needs one more byte, at ticket 7.
remainder is fn (
  (key : Optional (Int, Int, Int), confirmed : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), remaining : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  remaining

pending is fn (collection : RootCollection) -> Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int)
  missing : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  collection
    Answer fields then remainder fields
    Fetching fields then Some fields
    otherwise missing

pub root-collection-request is fn (
  collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
  pending (active (Cursor collection, current))
    None then absent
    Some window then Some ((7, 3, 1048576, 2097152, 512, 512), (7, 2048, 1, 1))

answer-byte is fn (
  (view : (Int, Int, Int, Int, Int, Int, Int, Int, Int), offset : Int, count : Int),
  (region : (Int, Int, Int, Int, Int, Int), ticket : Int, at : Int, size : Int, data : List Int)
) -> RootCollection
  matches is (region = (7, 3, 1048576, 2097152, 512, 512)) and ((ticket, at, size) = (7, 2048, 1))
  expected : List Int is Entry (98, Empty)
  matches and (((offset = 1) and (count = 1)) and (data = expected))
    false then Silent
    true then Offered (view, offset, data)

apply-report is fn (
  window : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootCollection
  report waiting
    true then wait-for-byte (window, report delivered)
    false then finish-byte (window, report delivered)

wait-for-byte is fn (
  window : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int),
  supplied : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> RootCollection
  supplied
    None then Fetching window
    Some fields then Silent

finish-byte is fn (
  window : ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int),
  supplied : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int)
) -> RootCollection
  supplied
    None then Silent
    Some fields then answer-byte (window, fields)

pub root-collection-return is fn (
  (collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))),
  report : Record (waiting : Boolean, delivered : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int))
) -> RootCollection
  pending (active (Cursor collection, current))
    None then Silent
    Some window then apply-report (window, report)
"""

CALLER = OPENED + START + """
mounted-offer is startup mounted-read offer
mounted-finish is startup mounted-read finish
region is (7, 3, 1048576, 2097152, 512, 512)
selection-now is Some (region, 1, 8, 4096)
no-volume : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
mount is (3, selection-now)
save-source is filesystems ext4-vfs delivery-source
pending-read is vfs immutable-file ranges-await first
issuing is save-source (pending-read, mount)
other-choice is capture (process, (initial-owners, other-words))
other-read is vfs immutable-file ranges-await (start-read ((share-files, Some 2), other-choice))
other-file is save-source (other-read, mount)
later-choice is capture (process, (initial-owners, (4, 4096, 2, Some 1)))
later-read is vfs immutable-file ranges-await (start-read ((share-files, Some 2), later-choice))
later-file is save-source (later-read, mount)
open-read is filesystems ext4-vfs delivery-start
requested : Function is { (binding, window) } window
withdrawn is (3, no-volume)
receipt is Some (4096, head)
checked is (share-table, share-files, receipt, mount)
"""
BOUND = """
piece is Some (view, 0, head)
collection is filesystems ext4 fixed (Some (5, 0, 2), piece, complete)
replacement is (4, selection-now)
reassigned is (3, Some (region, 8, 16, 4096))
mount-reply is filesystems ext4 root-collection-reply (collection, mount)
held is vfs immutable-file ranges-hold (propose (first, piece), mount-reply)
delivery is (issuing, held, collection)
different is (issuing, held, filesystems ext4 fixed (Some (6, 0, 2), piece, complete))
other-mount is (save-source (pending-read, replacement), held, collection)
other-window is (save-source (pending-read, reassigned), held, collection)
other-limit is (save-source (pending-read, (3, Some (region, 1, 8, 2048))), held, collection)
missing-source is (save-source (pending-read, withdrawn), held, collection)
cross-file is (other-file, held, collection)
cross-offset is (later-file, held, collection)
lost is mounted-finish ((share-table, share-files, receipt, withdrawn), delivery)
success is mounted-finish (checked, delivery)
"""


def checked_double(test, module, text, names):
    """Compare public declarations as text and stage only the double."""
    def declaration(contents, name):
        start = contents.index(f"pub {name} is fn (")
        return contents[start:contents.index("\n", contents.index(") ->", start))].split()

    original = module.read_text(encoding="utf-8")
    for name in names:
        test.assertEqual(declaration(text, name), declaration(original, name))
    source = test.work / "double" / module.parent.name / module.name
    source.parent.mkdir(parents=True)
    source.write_text(text, encoding="utf-8")
    return source


def provider_double(test):
    return checked_double(test, BRIDGE.with_name("ext4.t"), REPLIES, (
        "root-collection-reply", "root-collection-read", "root-read-piece",
        "root-read-collect", "root-collection-request", "root-collection-return",
    ))


class MountedDelivery(PublishedComparison):
    show_stages = True

    def compare_delivery(self, setup, cases):
        modules = [provider_double(self), BRIDGE, MOUNTED, *MODULES, BINDING]
        calls, expected = zip(*cases, strict=True)
        body = CALLER + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, modules, "(" + ", ".join(expected) + ")",
                          check_file=True, separate_libraries=True)

    def test_binding(self):
        self.compare_delivery(BOUND, [
            ("requested (open-read ((17, issuing, pending-read), mount))", provider(5, 0)),
            ("requested (open-read ((17, issuing, pending-read), withdrawn))", "None"),
            ("requested (open-read ((17, issuing, other-read), mount))", "None"),
            ("requested (open-read ((17, issuing, later-read), mount))", "None"),
            ("requested (open-read ((17, issuing, held), mount))", "None"),
            ("mounted-offer ((share-table, share-files, mount), delivery)", display(Some((4096, b"ab")))),
            ("mounted-offer ((share-table, share-files, replacement), delivery)", "None"),
            ("mounted-offer ((share-table, share-files, reassigned), delivery)", "None"),
            ("mounted-offer ((share-table, share-files, withdrawn), delivery)", "None"),
            ("mounted-offer ((share-table, share-files, mount), different)", "None"),
            ("read-value (mounted-finish (checked, different))", "None"),
            # The collection would confirm each of these on the current mount.
            ("mounted-offer ((share-table, share-files, mount), other-mount)", "None"),
            ("mounted-offer ((share-table, share-files, mount), other-window)", "None"),
            ("mounted-offer ((share-table, share-files, mount), other-limit)", "None"),
            ("read-value (mounted-finish (checked, other-mount))", "None"),
            ("read-value (mounted-finish (checked, other-window))", "None"),
            ("read-value (mounted-finish (checked, missing-source))", "None"),
            ("mounted-offer ((share-table, share-files, mount), cross-file)", "None"),
            ("read-value (mounted-finish (checked, cross-offset))", "None"),
            ("read-value lost", "None"),
            ("window (begin (after-read lost, (alias-command, Some 2)))", provider(5, 0)),
            ("read-value success", "Some 2"),
            ("window (begin (after-read success, (alias-command, Some 2)))", provider(5, 2)),
        ])

    def test_schedule(self):
        request = display(Some(((7, 3, 1048576, 2097152, 512, 512), (7, 2048, 1, 1))))
        self.compare_delivery("""
inspect-request is filesystems ext4-vfs delivery-request
drive is filesystems ext4-vfs drive-delivery
respond is filesystems ext4-vfs return-delivery
state-of : Function is { (issuer, held, collection) } held
collection-of : Function is { (issuer, held, collection) } collection
prefix is filesystems ext4 stage ((view, 0, head select-index (0 .. 1)), true)
untouched is (issuing, pending-read, prefix)
no-data : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, List Int) is None
later is (waiting is true, delivered is no-data)
suffix is head select-index (1 .. 2)
answer-byte is (waiting is false, delivered is Some (region, 7, 2048, 1, suffix))
stale-byte is (waiting is false, delivered is Some (region, 6, 2048, 1, suffix))
early is respond (untouched, (mount, answer-byte))
partial is drive (early, mount)
pending is drive (partial, mount)
delayed is respond (pending, (mount, later))
wrong-read is (other-file, state-of delayed, collection-of delayed)
lost is respond (delayed, (withdrawn, later))
restored is respond (lost, (mount, answer-byte))
stale is respond (delayed, (mount, stale-byte))
refused is vfs immutable-file ranges-progress (state-of stale)
received-byte is respond (delayed, (mount, answer-byte))
late is drive (respond (received-byte, (mount, stale-byte)), mount)
success is mounted-finish (checked, late)
""", [
            ("inspect-request (early, mount)", "None"),
            ("inspect-request (partial, mount)", request),
            ("inspect-request (pending, mount)", request),
            ("inspect-request (delayed, mount)", request),
            ("inspect-request (delayed, withdrawn)", "None"),
            ("inspect-request (wrong-read, mount)", "None"),
            ("inspect-request (restored, mount)", "None"),
            ("mounted-offer ((share-table, share-files, mount), delayed)", "None"),
            ("read-value (mounted-finish (checked, restored))", "None"),
            ("(refused waiting, refused ready)", "(false, false)"),
            ("read-value (mounted-finish (checked, stale))", "None"),
            ("inspect-request (received-byte, mount)", "None"),
            ("mounted-offer ((share-table, share-files, mount), late)", display(Some((4096, b"ab")))),
            ("read-value success", "Some 2"),
            ("window (begin (after-read success, (alias-command, Some 2)))", provider(5, 2)),
        ])

    def test_exchange(self):
        self.compare_delivery("""
stage-piece is filesystems ext4 stage
exchange is filesystems ext4-vfs collect-delivery
source-value : Function is { (source, state, owner) } source
held-value : Function is { (source, state, owner) } state
root-value : Function is { (source, state, owner) } owner
prefix is stage-piece ((view, 0, head select-index (0 .. 1)), true)
suffix is (view, 1, head select-index (1 .. 2))
partial is exchange ((issuing, pending-read, prefix), mount)
prefix-reply is filesystems ext4 root-collection-reply (root-value partial, mount)
current is held-value partial
retained is source-value partial
delivery is exchange ((retained, current, stage-piece (suffix, true)), mount)
lost is exchange ((retained, current, stage-piece (suffix, true)), withdrawn)
denied is exchange ((retained, current, stage-piece (suffix, false)), mount)
other-source is save-source (pending-read, (3, Some (region, 2, 8, 4096)))
crossed is exchange ((other-source, current, stage-piece (suffix, true)), mount)
crossed-state is vfs immutable-file ranges-progress (held-value crossed)
wrong-file is exchange ((other-file, current, stage-piece (suffix, true)), mount)
wrong-state is vfs immutable-file ranges-progress (held-value wrong-file)
suffix-reply is filesystems ext4 root-collection-reply (root-value delivery, mount)
partial-state is vfs immutable-file ranges-progress current
held-state is vfs immutable-file ranges-progress (held-value delivery)
denied-state is vfs immutable-file ranges-progress (held-value denied)
success is mounted-finish (checked, delivery)
""", [
            ("prefix-reply", display((Some((5, 0, 2)), Some((VIEW, 0, b"a")), Some((VIEW, 1, 1))))),
            ("(partial-state waiting, partial-state ready)", "(true, false)"),
            ("requested (open-read ((17, retained, current), mount))", "None"),
            ("mounted-offer ((share-table, share-files, mount), partial)", "None"),
            ("suffix-reply", display((Some((5, 0, 2)), Some((VIEW, 1, b"b")), None))),
            ("(held-state waiting, held-state ready)", "(false, true)"),
            ("mounted-offer ((share-table, share-files, mount), delivery)", display(Some((4096, b"ab")))),
            ("read-value success", "Some 2"),
            ("window (begin (after-read success, (alias-command, Some 2)))", provider(5, 2)),
            ("read-value (mounted-finish (checked, lost))", "None"),
            ("(denied-state waiting, denied-state ready)", "(false, false)"),
            ("read-value (mounted-finish (checked, denied))", "None"),
            ("(crossed-state waiting, crossed-state ready)", "(false, false)"),
            ("read-value (mounted-finish (checked, crossed))", "None"),
            ("(wrong-state waiting, wrong-state ready)", "(false, false)"),
        ])


if __name__ == "__main__":
    unittest.main()
