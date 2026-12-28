"""TK-EXT4-COMPONENT-CONTINUE-001. Follow one retained open on fixed records."""

import unittest

from test_device_tree import Some, display
from test_ext4 import REGION
from test_ext4_blocks import USED, marked
from test_ext4_component_load import LOAD, PAGE, RECORD
from test_ext4_descent import directory
from test_ext4_extents import leaf
from test_ext4_inode import GENERATION, inode
from test_ext4_iteration import plan
from test_ext4_link import link_inode
from test_ext4_lookup import MEMBERS, ONE, LookupComparison


ROOT = (*REGION[:4], 2, GENERATION, 1024, 0o755, 2)
FOLDER = (*REGION[:4], 11, GENERATION, 1024, 0o755, 2)
FILE = (*REGION[:4], 13, GENERATION, 5, 0o644, 2)
OPEN = """
delegation is filesystems ext4 component-delegation
descend is filesystems ext4 component-descend
follow-link is filesystems ext4 component-follow
pick is filesystems ext4 component-open
backing is filesystems ext4 open-backing
missed is filesystems ext4 missed-open
opening is filesystems ext4 open-root (entry, (Some q, Some (q, root-id)))
initial is begin (opening, budget)
"""
CHILD = """
child is descend (done, Some (q, folder-id))
checked is accept (child, (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap)))
found is accept (checked, (waiting is false, delivered is Some (facts, 19, 27648, 1024, second)))
"""


def request(path, allowance=0):
    return (7, Some(path), 9, False, False, False, allowance)


class Ext4ComponentContinue(LookupComparison):
    show_stages = True

    def compare_open(self, cases, extra, *, path=b"bin//shell", link=None, stop=21):
        setup = self.bind("path", path) + self.bind_block("first", ONE)
        allowance = 0 if link is None else 1
        setup += LOAD + f"""
q is (7, Some path, 9, false, false, false, {allowance})
budget is (15, {stop}, 1024)
root-id is {display(ROOT)}
folder-id is {display(FOLDER)}
file-id is {display(FILE)}
""" + OPEN + PAGE
        if link is None:
            folder = inode(11, size=1024, sectors=2, mapping=leaf((0, 1, 27)))
            setup += self.bind("directory", folder) + RECORD
        else:
            view = (*REGION[:4], 13, GENERATION, len(link), 0o777, 1)
            setup += self.bind("link-data", link_inode(link)) + f"""
done is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, link-data)))
permission is Some (q, {display(view)})
"""
        self.root_entry(cases, bits=MEMBERS, prefix=marked(USED | {27, 30}), extra=setup + extra)

    def test_descend(self):
        file = inode(13, mode=0o100644, size=5, sectors=2, mapping=leaf((0, 1, 30)))
        setup = self.bind_block("second", directory()) + self.bind("file-data", file)
        setup += self.bind("normalized", b"bin/shell")
        self.compare_open([
            ("delegation searched", "None"),
            ("delegation done", display(Some(request(b"bin//shell")))),
            ("query child", plan(18, 3)),
            ("query (accept (child, waiting))", plan(18, 3)),
            ("query checked", plan(19, 27)),
            ("query found", display(Some((REGION, (20, 11264, 256, 1024))))),
            ("phase complete", "ComponentReady"),
            ("filesystems ext4 target-path (target complete)", display(Some(b"bin/shell"))),
            ("delegation complete", display(Some(request(b"bin//shell")))),
            ("backing (pick (complete, Some (alternate, file-id)))", "None"),
            ("backing (pick (complete, Some (q, folder-id)))", "None"),
            ("backing (pick (complete, Some (q, file-id)))", display(Some((9, FILE, FILE)))),
        ], setup + CHILD + """
complete is accept (found, (waiting is false, delivered is Some (facts, 20, 11264, 256, file-data)))
alternate is (7, Some normalized, 9, false, false, false, 0)
""")

    def test_binding(self):
        # A plain search has the same selected inode. It has no opening request.
        self.compare_open([
            ("phase independent", "ComponentReady"),
            ("delegation independent", "None"),
            ("phase (descend (independent, permit))", "ComponentUnavailable"),
            ("phase (descend (cancel searched, permit))", "ComponentUnavailable"),
            ("phase (descend (searched, permit))", "ComponentUnavailable"),
            ("phase (descend (done, Some (q, root-id)))", "ComponentUnavailable"),
            ("phase (descend (done, Some (other, folder-id)))", "ComponentUnavailable"),
            ("phase (descend (done, Some (renamed, folder-id)))", "ComponentUnavailable"),
            ("phase (descend (done, absent))", "ComponentUnavailable"),
            ("query (descend (done, permit))", plan(18, 3)),
        ], self.bind("name", b"bin") + self.bind("shorter", b"bin/shell") + """
plain is begin (filesystems ext4 root-search (entry, name), budget)
independent is accept (accept (accept (plain, mask), page), receipt)
permit is Some (q, folder-id)
absent : Optional ((Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int), (Int, Int, Int, Int, Int, Int, Int, Int, Int)) is None
other is (7, Some path, 10, false, false, false, 0)
renamed is (7, Some shorter, 9, false, false, false, 0)
""")

    def test_exhaustion(self):
        self.compare_open([
            ("phase done", "ComponentReady"),
            ("delegation done", display(Some(request(b"bin//shell")))),
            ("phase child", "ComponentUnavailable"),
            ("query child", "None"),
            ("missed (miss child)", "None"),
        ], "child is descend (done, Some (q, folder-id))\n", stop=18)

    def test_miss(self):
        self.compare_open([
            ("phase checked", "SearchingDirectory"),
            ("missed (miss checked)", "None"),
            ("phase found", "ComponentMissing"),
            ("delegation found", "None"),
            ("missed (miss found)", display(Some(request(b"bin//missing")))),
            ("phase (descend (found, Some (q, folder-id)))", "ComponentUnavailable"),
        ], self.bind_block("second", directory()) + CHILD, path=b"bin//missing", stop=20)

    def test_relative(self):
        rewritten = request(b"missing//sh")
        self.compare_open([
            ("delegation done", display(Some(request(b"shell//sh", 1)))),
            ("filesystems ext4 open-redirect (pick (done, permission))", display(Some(rewritten))),
            ("phase (follow-link (done, Some (q, file-id)))", "ComponentUnavailable"),
            ("query restarted", plan(18, 3)),
            ("query checked", plan(19, 25)),
            ("phase finished", "ComponentMissing"),
            ("missed (miss finished)", display(Some(rewritten))),
        ], """
restarted is follow-link (done, permission)
checked is accept (restarted, (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap)))
finished is accept (checked, (waiting is false, delivered is Some (facts, 19, 25600, 1024, first)))
""", path=b"shell//sh", link=b"missing", stop=20)

    def test_redirected_directory(self):
        # A relative link selects bin in the original directory. Only a
        # fresh decision for the expanded suffix can start reading bin.
        folder = inode(11, size=1024, sectors=2, mapping=leaf((0, 1, 27)))
        setup = self.bind("folder-data", folder) + self.bind("expanded", b"bin//sh")
        self.compare_open([
            ("query restarted", plan(18, 3)),
            ("query checked", plan(19, 25)),
            ("query matched-name", display(Some((REGION, (20, 10752, 256, 1024))))),
            ("delegation selected", display(Some(request(b"bin//sh")))),
            ("phase (descend (selected, Some (q, folder-id)))", "ComponentUnavailable"),
            ("phase (descend (selected, Some (unspent, folder-id)))", "ComponentUnavailable"),
            ("query child", plan(21, 3)),
            ("query (accept (child, waiting))", plan(21, 3)),
        ], setup + """
restarted is follow-link (done, permission)
checked is accept (restarted, (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap)))
matched-name is accept (checked, (waiting is false, delivered is Some (facts, 19, 25600, 1024, first)))
selected is accept (matched-name, (waiting is false, delivered is Some (facts, 20, 10752, 256, folder-data)))
unspent is (7, Some expanded, 9, false, false, false, 1)
updated is (7, Some expanded, 9, false, false, false, 0)
child is descend (selected, Some (updated, folder-id))
""", path=b"shell//sh", link=b"bin", stop=22)

    def test_absolute(self):
        path, text = b"shell//sh", b"/bin"
        self.compare_open([
            ("filesystems ext4 open-continuation link-result",
             display(Some((request(path, 1), text, b"//sh")))),
            ("filesystems ext4 open-redirect link-result", "None"),
            ("backing link-result", "None"),
            ("phase local-load", "ComponentUnavailable"),
            ("query local-load", "None"),
            ("missed (miss local-load)", "None"),
        ], """
link-result is pick (done, permission)
local-load is follow-link (done, permission)
""", path=path, link=text)


if __name__ == "__main__":
    unittest.main()
