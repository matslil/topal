"""TK-EXT4-OPEN-RESTART-001. Absolute links on synthetic directory records."""

import unittest

from published_directory import VFS_LIBRARY
from test_descriptor_arguments import ADAPTER
from test_descriptors import TABLE
from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_follow import FollowComparison, NAMES, checked_page, page
from test_ext4_inode import GENERATION
from test_ext4_iteration import plan
from test_ext4_link import link_inode
from test_ext4_lookup import MEMBERS, ONE, LookupComparison, request
from test_ext4_open import MOUNT
from test_ext4_path import ROOT_VIEW
from test_ext4_path_open import READ
from test_namespace import TREE
from test_open_flags import FLAGS, NOFOLLOW


CONTINUE = """
reply is filesystems ext4 open-continuation
"""


class Ext4Restart(FollowComparison):
    def test_absolute(self):
        text = b"//usr/\xff"
        request = (7, Some(b"sh"), 3, False, False, True, 1)
        self.listing([
            ("reply picked", display(Some((request, text, b"")))),
            ("failed? (restart picked)", "true"),
            ("next-request picked", "None"),
            ("backing picked", "None"),
            ("choice selected", "None"),
            ("choice lookup-error", "None"),
        ], self.link(text) + CONTINUE + """
initial is (7, Some key, 3, false, false, true, 1)
picked is select-member (link, (Some initial, Some (initial, version)))
choice is outcome (picked, (-40, -20))
""", data=NAMES)

    def test_checks(self):
        text = b"/"
        stale = (*REGION[:4], 13, GENERATION + 1, len(text), 0o777, 1)
        request = (7, Some(b"sh//"), 3, False, True, False, 1)
        self.listing([
            ("reply stopped", "None"),
            ("denied lookup-error", "Some -40"),
            ("reply refused", "None"),
            ("directory lookup-error", "Some -20"),
            ("reply limit", "None"),
            ("exhausted lookup-error", "Some -40"),
            ("reply expired", "None"),
            ("reply wrong", "None"),
            ("reply good", display(Some((request, text, b"//")))),
        ], self.link(text) + CONTINUE + f"""
direct is (7, Some key, 3, false, false, false, 1)
folder is (7, Some key, 3, false, true, false, 1)
spent is (7, Some key, 3, false, true, true, 0)
trailing is (7, Some (key append 47 append 47), 3, false, true, false, 1)
stopped is select-member (link, (Some direct, Some (direct, version)))
refused is select-member (link, (Some folder, Some (folder, version)))
limit is select-member (link, (Some spent, Some (spent, version)))
expired is select-member (link, (Some trailing, Some (trailing, {display(stale)})))
wrong is select-member (link, (Some trailing, Some (folder, version)))
good is select-member (link, (Some trailing, Some (trailing, version)))
denied is outcome (stopped, (-40, -20))
directory is outcome (refused, (-40, -20))
exhausted is outcome (limit, (-40, -20))
""", data=NAMES)


ROOT = f"""
initial is (7, Some key, 3, false, false, true, 3)
picked is select-member (link, (Some initial, Some (initial, version)))
again is filesystems ext4 restart-root
root-id is {display(ROOT_VIEW)}
mount-key : Optional List Int is None
"""


class Ext4RestartRoot(FollowComparison):
    def test_listing(self):
        # The second root has its own inode ticket. Neither root's
        # metadata nor the two first leaf reads may supply the next page.
        self.listing([
            ("refused", display([True] * 8)),
            ("ask (continued, (25, 1024))", plan(25, 3)),
            ("report selected", "Some 3"),
            ("report lookup-error", "None"),
        ], self.link(b"/other") + ROOT + """
new-entry is load-root ((observed, 24, 256), Some (facts, 24, 8448, 256, item))
mount is (8, mount-key, 3, false, false, true, 2)
continued is again ((picked, new-entry), (Some mount, Some (mount, root-id)))
candidates is transfers append 11 append 12 append 13 append 14 append 15 append 16 append 17 append 24
absent? is fn (item : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))) -> Boolean
  item
    None then true
    Some fields then false
answers : List Boolean is Empty
refused is candidates fold answers { seen, n } seen append (absent? (ask (continued, (n, 1024))))
""" + page("answered", "continued", 25, 25600, "first") + """
opened is filesystems ext4 listing-open (answered, (Some mount, Some 3))
report is outcome (opened, (-40, -20))
""", data=NAMES)

    def test_grants(self):
        # Each candidate has a matching approval. The previous request
        # still constrains the proposal, flags and shared link count.
        self.listing([
            ("blocked", display([True] * 6 + [False])),
            ("failed? (again ((picked, entry), (Some good, missing)))", "true"),
            ("failed? (again ((picked, entry), (Some good, stale)))", "true"),
            ("failed? (again ((picked, entry), (Some good, wrong)))", "true"),
        ], self.link(b"/other/bin") + ROOT + """
choices : List (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is Empty
ids is choices append (8, Some bin, 4, false, false, true, 2) append (8, Some bin, 3, true, false, true, 2)
flags is ids append (8, Some bin, 3, false, true, true, 2) append (8, Some bin, 3, false, false, false, 2)
counts is flags append (8, Some bin, 3, false, false, true, 3) append (8, Some bin, 3, false, false, true, -1)
good is (8, Some bin, 3, false, false, true, 2)
requests is counts append good
results : List Boolean is Empty
blocked is requests fold results { seen, q } seen append (failed? (again ((picked, entry), (Some q, Some (q, root-id)))))
missing : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
stale is Some (good, version)
wrong is Some ((8, Some key, 3, false, false, true, 2), root-id)
""", data=NAMES)


class Ext4NamespaceRestart(LookupComparison):
    show_stages = True

    def compare_text(self, body, libraries, modules, answer, *, check_file=False):
        super().compare_text(body, libraries + VFS_LIBRARY, [*modules, ADAPTER, TABLE, TREE, FLAGS],
                             answer, check_file=check_file)

    def test_return(self):
        # The table proposes just once. The second suffix must come
        # from resolving the absolute target on that same namespace.
        text = b"/disk/bin"
        prior = (7, Some(b"shell//sh"), 1, False, False, False, 1)
        current = (7, Some(b"bin//sh"), 1, False, False, False, 0)
        version = (*REGION[:4], 13, GENERATION, len(text), 0o777, 1)
        setup = (self.bind_block("first", ONE) + self.bind("link-data", link_inode(text))
                 + self.bind("mount", b"disk") + self.bind("path", b"/disk/shell//sh")
                 + self.bind("suffix", b"shell//sh") + self.bind("destination", b"bin//sh"))
        self.root_entry([
            ("delegated", display(Some(prior))),
            ("reply picked", display(Some((prior, text, b"//sh")))),
            ("forwarded", display(Some(current))),
            ("ask (continued, (17, 1024))", "None"),
            ("slot (result answered, (17, 256))", "None"),
            ("slot (result answered, (20, 256))", request(11, 20)),
        ], bits=MEMBERS, extra=setup + READ + CONTINUE + f"""
word is {NOFOLLOW}
budget is 1
""" + MOUNT + f"""
before is (7, Some suffix, 1, false, false, false, 1)
root-id is {display(ROOT_VIEW)}
pending is filesystems ext4 open-root (entry, (delegated, Some (before, root-id)))
""" + page("complete", "pending", 15, 25600, "first") + f"""
target is inspect-target ((result complete, 17, 256), Some (facts, 17, 11264, 256, link-data))
picked is select-member (target, (delegated, Some (before, {display(version)})))
next-open is vfs namespace namespace-resume-open (resolved, reply picked)
forwarded is vfs namespace namespace-open-delegation next-open
after is (7, Some destination, 1, false, false, false, 0)
continued is filesystems ext4 restart-root ((picked, entry), (forwarded, Some (after, root-id)))
""" + checked_page("answered", "continued", 18, 25600, "first"))


if __name__ == "__main__":
    unittest.main()
