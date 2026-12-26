"""TK-DEC-565 and TK-DEC-567. Continue a metadata query on fixed ext4 records."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_component_continue import CHILD
from test_ext4_descent import SEED
from test_ext4_directory import record, sealed_leaf
from test_ext4_extents import leaf
from test_ext4_follow import DESTINATION, NAMES
from test_ext4_inode import GENERATION, inode
from test_ext4_iteration import plan
from test_ext4_link import link_inode
from test_ext4_path_stat import END, OBSERVE, StatComparison


LINK = """
follow-link is filesystems ext4 component-stat-follow
redirect is filesystems ext4 stat-follow-request
resume-link is filesystems ext4 stat-follow-load
link-error is filesystems ext4 stat-follow-error
reply is filesystems ext4 stat-continuation
grant is Some (q, link-id)
step is follow-link (linked, (grant, true))
restarted is resume-link step
updated is redirect step
"""
AGAIN = """
confirmed is accept (restarted, (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap)))
matched is accept (confirmed, (waiting is false, delivered is Some (facts, 19, 25600, 1024, first)))
"""


def version(text):
    return (*REGION[:4], 13, GENERATION, len(text), 0o777, 1)


class Ext4StatFollow(StatComparison):
    def follow(self, cases, extra="", *, text=b"busybox", path=b"sh", follow=True,
               allowance=1, stop=21):
        setup = self.bind("link-data", link_inode(text)) + OBSERVE + f"""
link-id is {display(version(text))}
linked is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, link-data)))
""" + LINK
        self.compare_path([("phase linked", "ComponentReady"), *cases], setup + extra,
                          block=NAMES, path=path, follow=follow, allowance=allowance, stop=stop)

    def target(self):
        data = inode(11, mode=0o100755, size=5, links=1, sectors=2, mapping=leaf((0, 1, 30)))
        return self.bind("destination", data) + AGAIN + f"""
dest-id is {display(DESTINATION)}
selected is accept (matched, (waiting is false, delivered is Some (facts, 20, 10752, 256, destination)))
"""

    def test_target(self):
        request = (7, b"busybox", True, 0)
        details = (request, 8, DESTINATION, (0, 0, 1024, 2), (0,) * 6)
        self.follow([
            ("updated", display(Some(request))),
            ("link-error (step, -40)", "None"),
            ("query restarted", plan(18, 3)),
            ("query (accept (restarted, waiting))", plan(18, 3)),
            ("query confirmed", plan(19, 25)),
            ("query matched", display(Some((REGION, (20, 10752, 256, 1024))))),
            ("request selected", display(Some(request))),
            ("opening selected", "None"),
            ("stat-fields received", display(Some(details))),
            ("stat-error (received, stat-codes)", "None"),
            ("inspect-stat ((selected, Some q), (Some dest-id, true))", "UnavailablePathStat"),
            ("inspect-stat ((selected, updated), (Some link-id, true))", "UnavailablePathStat"),
            ("inspect-stat ((selected, updated), (no-grant, true))", "UnavailablePathStat"),
            ("redirect (follow-link (selected, (Some (next-q, dest-id), true)))", "None"),
        ], self.target() + self.bind("name", b"busybox") + """
next-q is (7, name, true, 0)
received is inspect-stat ((selected, updated), (Some dest-id, true))
""")

    def test_trailing(self):
        # A trailing separator requires traversal and a directory.
        self.follow([
            ("updated", display(Some((7, b"busybox///", False, 0)))),
            ("link-error (step, -40)", "None"),
            ("stat-error (received, stat-codes)", "Some -20"),
            ("stat-fields received", "None"),
        ], self.target() + """
received is inspect-stat ((selected, updated), (no-grant, true))
""", path=b"sh///", follow=False)

    def test_child(self):
        # A link in bin restarts at bin's block 27. The root has no
        # role in the second search. Preserve both slashes after sh.
        block = sealed_leaf(record(11, b".", 2) + record(2, b"..", 2)
                            + record(13, b"sh", 7, 988), SEED)
        text = b"gone"
        request = display(Some((7, b"bin/gone//x", False, 0)))
        setup = (self.folder() + self.bind_block("second", block)
                 + self.bind("file-data", link_inode(text)) + CHILD + END + OBSERVE)
        self.compare_path([
            ("updated", request),
            ("reply step", display(Some(((7, b"bin//sh//x", False, 1), b"bin/gone", b"//x")))),
            ("query restarted", plan(21, 3)),
            ("query confirmed", plan(22, 27)),
            ("phase finished", "ComponentMissing"),
            ("request finished", request),
            ("stat-error (received, stat-codes)", "Some -2"),
            ("stat-fields received", "None"),
            ("inspect-stat ((finished, Some q), (no-grant, true))", "UnavailablePathStat"),
        ], setup + f"""
link-id is {display(version(text))}
linked is complete
""" + LINK + """
confirmed is accept (restarted, (waiting is false, delivered is Some (facts, 21, 3072, 1024, bitmap)))
finished is accept (confirmed, (waiting is false, delivered is Some (facts, 22, 27648, 1024, second)))
received is inspect-stat ((finished, updated), (no-grant, true))
""", path=b"bin//sh//x", allowance=1, stop=23)

    def test_self(self):
        self.follow([
            ("updated", display(Some((7, b"sh", True, 0)))),
            ("link-error (step, -40)", "None"),
            ("request again", display(Some((7, b"sh", True, 0)))),
            ("link-error (old, -40)", "None"),
            ("link-error (limit, -40)", "Some -40"),
            ("reply limit", "None"),
            ("redirect limit", "None"),
            ("query (resume-link limit)", "None"),
        ], AGAIN + """
again is accept (matched, (waiting is false, delivered is Some (facts, 20, 11264, 256, link-data)))
old is follow-link (again, (grant, true))
limit is follow-link (again, (Some ((7, path, true, 0), link-id), true))
""", text=b"sh")

    def test_binding(self):
        self.follow([
            ("query restarted", plan(18, 3)),
            ("follow-link (linked, (none, true))", "NoStatFollow"),
            ("follow-link (linked, (grant, false))", "NoStatFollow"),
            ("follow-link (linked, (Some (q, file-id), true))", "NoStatFollow"),
            ("follow-link (linked, (Some ((8, path, true, 1), link-id), true))", "NoStatFollow"),
            ("follow-link (linked, (Some ((7, path, true, 0), link-id), true))", "NoStatFollow"),
            ("follow-link (linked, (Some ((7, path, false, 1), link-id), true))", "NoStatFollow"),
            ("follow-link (searched, (grant, true))", "NoStatFollow"),
            ("follow-link (cancel searched, (grant, true))", "NoStatFollow"),
        ], """
none : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
""")

    def test_no_follow(self):
        self.follow([("step", "NoStatFollow"), ("link-error (step, -40)", "None")],
                    follow=False, allowance=0)

    def test_no_ticket(self):
        self.follow([("step", "NoStatFollow"), ("link-error (step, -40)", "None")], stop=18)

    def test_absolute(self):
        text = b"/bin/busybox"
        self.follow([
            ("reply step", display(Some(((7, b"sh", True, 1), text, b"")))),
            ("updated", "None"),
            ("query restarted", "None"),
            ("link-error (step, -40)", "None"),
            ("reply (follow-link (linked, (grant, false)))", "None"),
            ("reply (follow-link (linked, (Some (q, file-id), true)))", "None"),
        ], text=text)

    def test_root_grant(self):
        text = b"//usr/\xff"
        self.follow([
            ("reply step", display(Some(((7, b"sh//ld", False, 3), text, b"//ld")))),
            ("query (begin (valid, (14, 21, 1024)))", "None"),
            ("query (begin (valid, (16, 21, 1024)))", "None"),
            ("query (begin (valid, (17, 21, 1024)))", "None"),
            ("query (begin (valid, (24, 26, 1024)))", "None"),
            ("query (begin (valid, (18, 21, 1024)))", plan(18, 3)),
            ("blocked", display([True] * 4 + [False])),
            ("again ((step, entry), (Some good, missing-grant))", "UnavailableWalk"),
            ("again ((step, entry), (Some good, Some (good, link-id)))", "UnavailableWalk"),
            ("again ((step, entry), (Some good, Some (q, root-id)))", "UnavailableWalk"),
        ], self.bind("new-name", b"\xff//ld") + """
again is filesystems ext4 stat-restart-root
failed? is filesystems ext4 root-walk-failed?
good is (8, new-name, false, 1)
other-root is load-root ((observed, 24, 256), Some (facts, 24, 8448, 256, item))
valid is again ((step, other-root), (Some good, Some (good, root-id)))
missing-grant : Optional ((Int, List Int, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
choices : List (Int, List Int, Boolean, Int) is Empty
flags is choices append (8, new-name, true, 1) append (8, new-name, false, 3)
counts is flags append (8, new-name, false, -1) append (0, new-name, false, 1) append good
results : List Boolean is Empty
blocked is counts fold results { seen, next } seen append (failed? (again ((step, entry), (Some next, Some (next, root-id)))))
""", text=text, path=b"sh//ld", follow=False, allowance=3)


if __name__ == "__main__":
    unittest.main()
