"""TK-DEC-850. Test the target binding with a single synthetic reply source."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_compiled_policy import KERNEL
from test_descriptor_handoff import MODULES
from test_device_tree import Some, display
from test_dirent64 import PREAMBLE
from test_range_files import provider
from test_range_read import BINDING, OPENED, START


MOUNTED = BINDING.parents[1] / "startup/mounted-read.t"
LIBRARIES = ("use library filesystems (version is v0.1)\n"
             "use library startup (version is v0.1)\n" + VFS_LIBRARY)

# Stand in for only root-collection-reply. The real filesystem owns the
# collection and its assignment checks. Neither a loader nor a volume
# participates in this comparison.
REPLIES = PREAMBLE + """
pub RootCollection is Union
  Answer : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))

pub fixed is fn (
  reply : (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
) -> RootCollection
  Answer reply

answer is fn (
  collection : RootCollection
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  collection
    Answer reply then reply

selected? is fn (
  (mount : Int, source : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> Boolean
  source
    None then false
    Some selection then (mount = 3) and (selection = ((7, 3, 1048576, 2097152, 0, 0), 1, 8, 4096))

pub root-collection-reply is fn (
  collection : RootCollection, current : (Int, Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int))
) -> (Optional (Int, Int, Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int), Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int))
  no-origin : Optional (Int, Int, Int) is None
  no-piece : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
  no-window : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None
  selected? current
    true then answer collection
    false then (no-origin, no-piece, no-window)
"""

CALLER = OPENED + START + """
mounted-offer is startup mounted-read offer
mounted-finish is startup mounted-read finish
piece is Some (view, 0, head)
collection is filesystems ext4 fixed (Some (5, 0, 2), piece, complete)
region is (7, 3, 1048576, 2097152, 0, 0)
selection-now is Some (region, 1, 8, 4096)
no-volume : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
mount is (3, selection-now)
replacement is (4, selection-now)
reassigned is (3, Some (region, 8, 16, 4096))
withdrawn is (3, no-volume)
mount-reply is filesystems ext4 root-collection-reply (collection, mount)
held is vfs immutable-file ranges-hold (propose (first, piece), mount-reply)
delivery is (held, collection)
different is (held, filesystems ext4 fixed (Some (6, 0, 2), piece, complete))
receipt is Some (4096, head)
checked is (share-table, share-files, receipt, mount)
lost is mounted-finish ((share-table, share-files, receipt, withdrawn), delivery)
success is mounted-finish (checked, delivery)
"""


class MountedDelivery(PublishedComparison):
    show_stages = True

    def test_binding(self):
        # Compare declarations as text before staging only the test double.
        def declaration(text):
            start = text.index("pub root-collection-reply is fn (")
            return text[start:text.index("\n", text.index(") ->", start))].split()

        ext4 = KERNEL / "kernel/filesystems/ext4.t"
        self.assertEqual(declaration(REPLIES), declaration(ext4.read_text(encoding="utf-8")))
        source = self.work / "double/filesystems/ext4.t"
        source.parent.mkdir(parents=True)
        source.write_text(REPLIES, encoding="utf-8")
        cases = [
            ("mounted-offer ((share-table, share-files, mount), delivery)", display(Some((4096, b"ab")))),
            ("mounted-offer ((share-table, share-files, replacement), delivery)", "None"),
            ("mounted-offer ((share-table, share-files, reassigned), delivery)", "None"),
            ("mounted-offer ((share-table, share-files, withdrawn), delivery)", "None"),
            ("mounted-offer ((share-table, share-files, mount), different)", "None"),
            ("read-value (mounted-finish (checked, different))", "None"),
            ("read-value lost", "None"),
            ("window (begin (after-read lost, (alias-command, Some 2)))", provider(5, 0)),
            ("read-value success", "Some 2"),
            ("window (begin (after-read success, (alias-command, Some 2)))", provider(5, 2)),
        ]
        calls, expected = zip(*cases, strict=True)
        body = CALLER + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, LIBRARIES, [source, MOUNTED, *MODULES, BINDING],
                          "(" + ", ".join(expected) + ")", check_file=True, separate_libraries=True)


if __name__ == "__main__":
    unittest.main()
