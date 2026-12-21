"""TK-X64-ELF-SEARCH-001. Follow one metadata row to synthetic ext4 records."""

import unittest

from published_directory import LINUX_LIBRARY, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_interpreter import POLICY, SELECTION, TABLE, row
from test_ext4_follow import NAMES
from test_ext4_iteration import plan
from test_ext4_link import link_inode
from test_ext4_program_search import ProgramSearchComparison, TREE
from test_ext4_stat_follow import version


RESOLVE = """
choose is linux elf64-programs interpreter-resolve
resolution is choose (step, result)
permission is linux elf64-programs interpreter-check resolution
retain is linux elf64-programs interpreter-retention-key
"""


def redirect(text):
    return f"""
link-id is {display(version(text))}
linked is accept (searched, (waiting is false, delivered is Some (facts, 17, 11264, 256, link-data)))
follow is filesystems ext4 program-search-redirect
reply is filesystems ext4 program-search-continuation
resume is filesystems ext4 program-search-resume
permit is Some (q, link-id)
redirected is follow ((linked, requested), (permit, true))
replacement is reply redirected
revised is vfs namespace namespace-resume-search (pending, replacement)
delegated is vfs namespace namespace-search-request revised
restarted is resume (redirected, delegated)
"""


class Ext4InterpreterSearch(ProgramSearchComparison):
    libraries = LINUX_LIBRARY + POLICY + VFS_LIBRARY
    sources = [TABLE, SELECTION, TREE]

    def metadata(self, path):
        # A single PT_INTERP row. No executable image or loadable segments.
        count = len(b"/tmp/" + path) + 1
        return self.bind("record", row(3, 120, count)) + f"""
select-name is policy elf-interpreter select-interpreter
table is linux elf64-programs program-table ((101, 41), (64, 56, 1))
receive is linux elf64-programs program-window
name is receive (table, (ticket is Some (2, 101, 41, 64, 56), bytes is Some record))
step is receive (name, (ticket is Some (3, 101, 41, 120, {count}), bytes is Some (spelling append 0)))
task is linux elf64-programs interpreter-search step
"""

    def test_missing(self):
        path = b"lost"
        origin = Some((101, 41, b"/tmp/lost"))
        self.compare_search(path, [
            ("task origin", display(origin)),
            ("decision request", display(Some((origin, 40, (7, path, True, 40))))),
            ("result selected", "None"),
            ("result error", "Some -2"),
            ("resolution", "InterpreterFailure -2"),
            ("permission", "None"),
            ("retain (resolution, 42)", "None"),
            ("choose (step, result with (origin is Some (101, 42, spelling)))", "UnknownResolution"),
            ("choose (step, result with (origin is Some (31, 7, spelling)))", "UnknownResolution"),
        ], "decision is observe (searched, stable)\n", start=self.metadata(path), finish=RESOLVE)

    def test_relative(self):
        path, text = b"sh//ld", b"gone"
        origin = Some((101, 41, b"/tmp/sh//ld"))
        prior = (7, path, True, 40)
        next_query = (7, b"gone//ld", True, 39)
        setup = self.bind("link-data", link_inode(text)) + redirect(text)
        setup += self.bind("redirected-path", next_query[1]) + """
changed is Some (Some (101, 42, spelling), 40, q)
other is Some (Some (101, 42, spelling), 40, (7, redirected-path, true, 39))
renewed is Some (task origin, 41, (7, redirected-path, true, 39))
different is Some (task origin, 40, (7, path, true, 39))
unconfirmed is observe (linked, (Some link-id, true))
read-again is accept (restarted, (waiting is false, delivered is Some (facts, 18, 3072, 1024, bitmap)))
checked is accept (read-again, (waiting is false, delivered is Some (facts, 19, 25600, 1024, first)))
decision is observe (checked, stable)
"""
        self.compare_search(path, [
            ("replacement", display(Some((prior, text, b"//ld")))),
            ("delegated", display(Some((origin, 40, next_query)))),
            ("unconfirmed request", "None"),
            ("reply (follow ((linked, changed), (permit, true)))", "None"),
            ("reply (follow ((linked, requested), (permit, false)))", "None"),
            ("reply (follow ((linked, requested), (root-grant, true)))", "None"),
            *[(f"query (load (resume (redirected, {key})))", "None")
              for key in ("requested", "other", "renewed", "different")],
            ("query (load restarted)", plan(18, 3)),
            ("query (load read-again)", plan(19, 25)),
            ("decision request", display(Some((origin, 40, next_query)))),
            ("result error", "None"),  # The first delegation cannot consume this miss.
            ("resolution", "UnknownResolution"),
            ("choose (step, answer)", "InterpreterFailure -2"),
        ], setup, start=self.metadata(path), block=NAMES, stop=20, finish=RESOLVE + """
returned is vfs namespace namespace-fail-search (revised, decision)
answer is vfs namespace namespace-end-search (returned, task)
""")


if __name__ == "__main__":
    unittest.main()
