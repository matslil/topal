"""TK-DEC-567. Return a checked ext4 stat reply to a synthetic namespace."""

import unittest

from published_directory import VFS_LIBRARY
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import USED, marked
from test_ext4_component_continue import ROOT
from test_ext4_component_load import LOAD, PAGE
from test_ext4_extents import leaf
from test_ext4_follow import DESTINATION, NAMES
from test_ext4_inode import inode
from test_ext4_iteration import plan
from test_ext4_link import link_inode
from test_ext4_lookup import MEMBERS, LookupComparison
from test_ext4_path_stat import OBSERVE
from test_ext4_stat_follow import LINK, version
from test_namespace import TREE
from test_open_restart import NAMESPACE


class Ext4StatRestart(LookupComparison):
    show_stages = True

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, TREE],
                             answer, check_file=check_file)

    def test_return(self):
        # Two mount names share one read-only synthetic volume. The link
        # at sh names //usr and the final follow choice applies to busybox.
        text = b"//usr"
        prior = (7, b"sh//busybox", False, 1)
        final = (8, b"busybox", False, 0)
        details = (final, 8, DESTINATION, (0, 0, 1024, 2), (0,) * 6)
        target = inode(11, mode=0o100755, size=5, links=1, sectors=2, mapping=leaf((0, 1, 30)))
        literals = (self.bind_block("first", NAMES) + self.bind("link-data", link_inode(text))
                    + self.bind("target-data", target) + self.bind("path", prior[1])
                    + self.bind("key", final[1]))
        setup = literals + NAMESPACE + LOAD + OBSERVE + f"""
absolute is ((slash concat disk) concat slash) concat path
no-file : Optional (Int, Boolean, Int, Int, Int) is None
options is Some (absent, false, true, true, false)
started is vfs namespace namespace-begin-linked-stat ((home, Some (absolute append 0), 4096), options)
prepared is vfs namespace namespace-prepare-linked-stat (started, (ignored, no-file, view))
pending is vfs namespace namespace-finish-linked-stat (prepared, 1)
handoff is vfs namespace namespace-stat-delegation
original is handoff pending
q is (7, path, false, 1)
root-id is {display(ROOT)}
walk is filesystems ext4 stat-root (entry, (original, Some (q, root-id)))
initial is begin (walk, (15, 18, 1024))
""" + PAGE + f"""
link-id is {display(version(text))}
linked is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, link-data)))
""" + LINK + f"""
resumed is vfs namespace namespace-resume-stat (pending, reply step)
forwarded is handoff resumed
after is (8, key, false, 0)
again is filesystems ext4 stat-restart-root
continued is again ((step, entry), (forwarded, Some (after, root-id)))
next-load is begin (continued, (18, 21, 1024))
confirmed is accept (next-load, (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap)))
matched is accept (confirmed, (waiting is false, delivered is Some (facts, 19, 25600, 1024, first)))
selected is accept (matched, (waiting is false, delivered is Some (facts, 20, 10752, 256, target-data)))
dest-id is {display(DESTINATION)}
received is inspect-stat ((selected, forwarded), (Some dest-id, true))
"""
        self.root_entry([
            ("original", display(Some(prior))),
            ("reply step", display(Some((prior, text, b"//busybox")))),
            ("query restarted", "None"),
            ("forwarded", display(Some(final))),
            ("again ((step, entry), (forwarded, Some (q, root-id)))", "UnavailableWalk"),
            ("query (begin (continued, (17, 21, 1024)))", "None"),
            ("query next-load", plan(18, 3)),
            ("query confirmed", plan(19, 25)),
            ("query matched", display(Some((REGION, (20, 10752, 256, 1024))))),
            ("filesystems ext4 component-stat-request selected", display(Some(final))),
            ("filesystems ext4 component-delegation selected", "None"),
            ("stat-fields received", display(Some(details))),
            ("stat-error (received, stat-codes)", "None"),
            ("inspect-stat ((selected, original), (Some dest-id, true))", "UnavailablePathStat"),
            ("inspect-stat ((selected, forwarded), (Some link-id, true))", "UnavailablePathStat"),
        ], bits=MEMBERS, prefix=marked(USED | {27, 30}), extra=setup)


if __name__ == "__main__":
    unittest.main()
