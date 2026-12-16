"""TK-VFS-RETAINED-FILE-001. A private second file from one immutable view."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_interpreter import FILE


HOLD = """
hold is vfs immutable-file file-retain
held-key is vfs immutable-file file-retained-key
inspect-held is vfs immutable-file file-retained-window
release is vfs immutable-file file-release-retained
"""
KEY = (8, 41, b"ld", 5, 4, 365, 42)
OPEN = HOLD + f"""
acquire is vfs immutable-file file-open
snapshot is vfs immutable-file file-open-snapshot
share is vfs immutable-file file-duplicate
drop is vfs immutable-file file-close
seek is vfs immutable-file file-seek-start
take is vfs immutable-file file-read
state is vfs immutable-file file-state
reply is vfs immutable-file file-reply
blank : List Int is Empty
path : List Int is {display(KEY[2])}
contents : List Int is {display(b"abcd")}
other : List Int is {display(b"efgh")}
sequential : Optional Int is None
missing : Optional List Int is None
ref is (41, 1)
live is state (acquire ((41, 4096, 2), (Some (8, false, 4, 365, 1), Some other)))
offer is (reference is ref, selection is Some (8, 41, path, 5, 4, 365, 42), metadata is Some (5, false, 4, 365, 1), bytes is Some contents, maximum is 4096, quantum is 1)
ticket is Some (4, 5, 42, 0, 4)
"""


class RetainedFile(PublishedComparison):
    def compare_hold(self, body, expected):
        self.compare_text(OPEN + body, VFS_LIBRARY, [FILE], "(" + ", ".join(expected) + ")", check_file=True)

    def test_release(self):
        self.compare_hold("""
held is hold (live, offer)
before is inspect-held (held, (4, ticket))
closed is release held
after is inspect-held (closed, (4, ticket))
original is take (live, (ref, sequential, 4, Some 2))
(held-key held, before ticket, before bytes, closed, held-key closed, after bytes, release closed, reply original)
""", [display(Some(KEY)), display(Some((4, 5, 42, 0, 4))), display(Some(b"abcd")),
             "RetentionReleased", "None", "None", "NoRetention", "FileData " + display((0, b"ef", 2))])

    def test_origin(self):
        self.compare_hold("""
alias is (41, 2)
shifted is state (seek (state (share (live, ref)), (alias, 2)))
one is state (drop (shifted, ref))
closed is state (drop (one, alias))
second is offer with (reference is alias)
key is held-key (hold (one, second))
original is take (one, (alias, sequential, 2, Some 2))
generated is state (snapshot ((4096, 2), Some (41, 8, other)))
(
  key, reply original, hold (one, offer), hold (closed, second), hold (generated, offer),
  hold (live, offer with (reference is (43, 1))),
  hold (live, offer with (selection is Some (7, 41, path, 5, 4, 365, 42))),
  hold (live, offer with (selection is Some (8, 40, path, 5, 4, 365, 42))),
  hold (live, offer with (selection is Some (8, 41, path, 5, 4, 365, 41))),
  hold (live, offer with (selection is Some (8, 41, path, 5, 4, 365, 0)))
)
""", [display(Some(KEY)), "FileData " + display((2, b"gh", 4)), *(["NoRetention"] * 8)])

    def test_same_object(self):
        self.compare_hold("""
same is offer with (selection is Some (8, 41, path, 8, 4, 365, 42), metadata is Some (8, false, 4, 365, 1))
consistent is same with (bytes is Some other)
changed is consistent with (selection is Some (8, 41, path, 8, 4, 493, 42), metadata is Some (8, false, 4, 493, 1))
held is hold (live, consistent)
read is inspect-held (held, (4, Some (4, 8, 42, 0, 4)))
(
  held-key held, read bytes, release held,
  hold (live, same), hold (live, changed), reply (take (live, (ref, sequential, 2, Some 2)))
)
""", [display(Some((8, 41, b"ld", 8, 4, 365, 42))), display(Some(b"efgh")), "RetentionReleased",
             "NoRetention", "NoRetention", "FileData " + display((0, b"ef", 2))])

    def test_backing(self):
        edits = [
            "selection is no-key", "metadata is absent", "bytes is missing",
            "selection is Some (8, 41, blank, 5, 4, 365, 42)",
            "selection is Some (8, 41, path append 0, 5, 4, 365, 42)",
            "metadata is Some (7, false, 4, 365, 1)", "metadata is Some (5, true, 4, 365, 1)",
            "metadata is Some (5, false, 3, 365, 1)", "metadata is Some (5, false, 4, 420, 1)",
            "metadata is Some (5, false, 4, 365, 2)", "bytes is Some blank",
            "bytes is Some (bad append 256)", "maximum is 3", "quantum is 0",
        ]
        calls = [f"hold (live, offer with ({edit}))" for edit in edits]
        self.compare_hold("""
no-key : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
absent : Optional (Int, Boolean, Int, Int, Int) is None
bad is ((blank append 1) append 2) append 3
(
  held-key (hold (live, offer)),
  """ + ",\n  ".join(calls) + "\n)\n", [display(Some(KEY)), *(["NoRetention"] * len(edits))])

    def test_windows(self):
        self.compare_hold("""
held is hold (live, offer)
full is inspect-held (held, (4, ticket))
short is inspect-held (held, (4, Some (4, 5, 42, 2, 4)))
end is inspect-held (held, (4, Some (4, 5, 42, 4, 1)))
mismatch is inspect-held (held, (4, Some (4, 8, 42, 0, 4)))
old is inspect-held (held, (4, Some (4, 5, 41, 0, 4)))
limited is inspect-held (held, (3, ticket))
(
  full selection, full bytes, short bytes, end bytes, mismatch bytes, old bytes, limited bytes,
  release held
)
""", [display(Some(KEY)), display(Some(b"abcd")), display(Some(b"cd")), display(Some(b"")),
             "None", "None", "None", "RetentionReleased"])


if __name__ == "__main__":
    unittest.main()
