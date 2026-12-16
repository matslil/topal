"""TK-EXT4-OPEN-001. Follow one synthetic Q35 queue through a descriptor."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptor_arguments import ADAPTER
from test_descriptors import TABLE
from test_device_tree import Some, display
from test_ext4_integrity import sealed
from test_ext4_open import MOUNT_PROPOSAL, MOUNT_REQUEST
from test_ext4_queue_search import LOAD_COMPONENT, QueueComparison
from test_immutable_file import FILE
from test_namespace import TREE
from test_open_flags import FLAGS


NAME = b"shell"
DELEGATION = Some((7, Some(NAME), 5, False, False, True, 0))
INHERIT = """
profile is vfs descriptor-arguments descriptor-inheritance ()
limit is codes limit
vacant is vfs descriptors slots-empty limit
pairs : List (Int, Int) is Empty
streams is pairs append (1, 1) append (2, 1) append (3, 1)
stream-refs is vfs descriptor-arguments descriptor-inherited-owners (streams, Some (4, 1))
inherited is vfs descriptors slots-handoff ((vacant, limit), (profile statuses, stream-refs))
original is vfs descriptors slots-after-handoff inherited
origins is vfs descriptors slots-inherited-descriptions (inherited, limit)
"""

MOUNT = "word is 0\nbudget is 0\n" + MOUNT_REQUEST + INHERIT + MOUNT_PROPOSAL

# Test the two sides of the mount contract against the same fixed
# observation. Derive a fresh proposal from the actual inherited slots.
DELEGATED = "codes is vfs descriptor-arguments descriptor-results ()\n" + INHERIT + f"""
absent : Optional Int is None
proposal is vfs descriptors slots-open-path ((original, Some 32768), (true, false))
opening is vfs descriptors slots-opening proposal
suffix : List Int is {display(NAME)}
delegated is Some (7, Some suffix, 5, false, false, true, 0)
"""
OPEN = """
expected is (7, Some wanted, 5, false, false, true, 0)
slot-port is ack (slot-done, slot)
walk is filesystems ext4 open-root (entry, (delegated, Some (expected, root-id)))
""" + LOAD_COMPONENT + """
picked is pick (verified, (delegated, Some (expected, file-id)))
errors is vfs descriptor-arguments link-read-errors ()
lookup-result is filesystems ext4 open-outcome (picked, (errors exhausted, errors not-directory))
limits is vfs descriptor-arguments descriptor-read-open opening
acquire is vfs immutable-file range-open-member
opened is acquire (limits, backing picked)
acquired is vfs immutable-file range-acquired
confirmation is vfs descriptors slots-report (acquired opened)
commit-open is vfs descriptors slots-open-return
installed is commit-open ((original, proposal, confirmation), (lookup-result, codes))
number is vfs descriptors slots-return-value
committed is vfs descriptors slots-return-state installed
reference is vfs descriptors slots-reference
file is vfs immutable-file range-state opened
"""

READ = """
arguments is vfs descriptor-arguments decode-read (4, 0, 7, absent)
fd is vfs descriptor-arguments read-descriptor arguments
current is vfs descriptors slots-base-reference (committed, fd)
observed is vfs immutable-file range-io-reference (file, current)
io-source is vfs descriptors slots-io-source ((committed, limit), (fd, observed))
operation is vfs descriptor-arguments descriptor-read (arguments, (origins, io-source))
command is vfs descriptor-arguments descriptor-read-request operation
invoke is vfs immutable-file range-call
needed is vfs immutable-file range-call-request
planned is invoke (file, (command, Some 5))
"""


class MountDelegation(PublishedComparison):
    show_stages = True

    def test_request(self):
        body = f"""mount : List Int is {display(b"disk")}
path : List Int is {display(b"/disk/shell")}
""" + MOUNT + """
(status, vfs namespace namespace-linked-slot q, opening, delegated)
"""
        self.compare_text(body, VFS_LIBRARY, [ADAPTER, TABLE, TREE, FLAGS],
                          display((Some(32768), (True, False), Some(5), DELEGATION)),
                          check_file=True)


class Ext4QueueFile(QueueComparison):
    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, ADAPTER, TABLE, FILE],
                             answer, check_file=check_file)

    def open_file(self):
        setup, _, version = self.regular_records()
        return setup + DELEGATED + OPEN + READ, version

    def test_open(self):
        setup, version = self.open_file()
        self.compare_headers([
            ("opening", "Some 5"),
            ("delegated", display(DELEGATION)),
            ("backing picked", display(Some((5, version, version)))),
            ("acquired refused", "None"),
            ("number unconfirmed", "None"),
            ("reference (retained, 3)", "Some (4, 1)"),
            ("reference (retained, 4)", "None"),
            ("number installed", "Some 4"),
            ("reference (committed, 3)", "Some (4, 1)"),
            ("current", "Some (5, 1)"),
            ("needed planned", display(Some((version, 0, 5)))),
        ], setup + """
# Even a successful lookup cannot install the slot with a receipt
# from a mismatched grant.
wrong is pick (verified, (delegated, Some (expected, root-id)))
refused is acquire (limits, backing wrong)
missing is vfs descriptors slots-report (acquired refused)
unconfirmed is commit-open ((original, proposal, missing), (lookup-result, codes))
retained is vfs descriptors slots-return-state unconfirmed
""", fields={"header": sealed()}, board=True)


if __name__ == "__main__":
    unittest.main()
