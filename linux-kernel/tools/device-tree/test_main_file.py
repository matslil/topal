"""TK-VFS-MAIN-FILE-001. Only fixed process, file and permission records."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_elf_interpreter import FILE
from test_exec_lookup import CALLER, LIBRARIES, LINK, LOOKUP, TREE
from test_program_open import KEY, PENDING


PRIVATE = """
acquire is vfs immutable-file file-open-main
identity is vfs immutable-file file-main-key
inspect is vfs immutable-file file-main-window
drop is vfs immutable-file file-release-main
"""
BACKING = PRIVATE + f"""
piece : List Int is {display(b"abcd")}
eight is piece concat piece
sixteen is eight concat eight
half is sixteen concat sixteen
data is half concat half
backing is (description is 41, metadata is Some (5, false, 64, 365, 1), bytes is Some data, maximum is 4096, quantum is 1)
main is acquire (selection opening, backing)
"""
SAMPLE = (CALLER, LINK, 5, 4, 365, 41)
SMALL = PRIVATE + f"""
owner is {display(CALLER)}
path : List Int is {display(LINK)}
piece : List Int is {display(b"abcd")}
empty : List Int is Empty
approved is Some (owner, path, 5, 4, 365, 41)
backing is (description is 41, metadata is Some (5, false, 4, 365, 1), bytes is Some piece, maximum is 4096, quantum is 1)
main is acquire (approved, backing)
ticket is Some (6, 5, 41, 0, 256)
closed is drop main
"""
PEER = """
retain is vfs immutable-file file-main-interpreter
held-key is vfs immutable-file file-retained-key
read-peer is vfs immutable-file file-retained-window
release is vfs immutable-file file-release-retained
peer-path is (empty append 108) append 100
other is (empty append 101) append 102
peer is (selection is Some (5, 41, peer-path, 8, 2, 365, 42), metadata is Some (8, false, 2, 365, 1), bytes is Some other, maximum is 4096, quantum is 1)
held is retain (main, peer)
"""


class MainFile(PublishedComparison):
    def compare_main(self, body, expected):
        self.compare_text(SMALL + body, VFS_LIBRARY, [FILE],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_selection(self):
        body = PENDING + BACKING + """
denied is selection (authorize (request, refuse))
last is inspect (main, (4, Some (6, 5, 41, 62, 4)))
(identity main, last bytes, acquire (denied, backing), drop main)
"""
        expected = [display(Some(KEY)), display(Some(b"cd")), "NoMainFile", "MainReleased"]
        self.compare_text(body, LIBRARIES, [LOOKUP, FILE, TREE],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_backing(self):
        edits = ["description is 0", "description is 42", "metadata is unknown",
                 "bytes is missing", "bytes is Some empty", "bytes is Some invalid",
                 "maximum is 3", "quantum is 0"]
        edits.extend("metadata is Some " + display(facts) for facts in [
            (8, False, 4, 365, 1), (5, True, 4, 365, 1), (5, False, 3, 365, 1),
            (5, False, 4, 420, 1), (5, False, 4, 365, 2),
        ])
        cases = [f"acquire (approved, backing with ({edit}))" for edit in edits]
        cases += [f"acquire (Some (owner, {name}, 5, 4, 365, 41), backing)"
                  for name in ("empty", "nul", "invalid")]
        self.compare_main("""
unknown : Optional (Int, Boolean, Int, Int, Int) is None
missing : Optional List Int is None
invalid is (((empty append 256) append 2) append 3) append 4
nul is path append 0
(
  """ + ",\n  ".join(cases) + ",\n  identity main\n)\n",
                          ["NoMainFile"] * len(cases) + [display(Some(SAMPLE))])

    def test_windows(self):
        self.compare_main("""
full is inspect (main, (256, ticket))
partial is inspect (main, (3, Some (6, 5, 41, 1, 3)))
end is inspect (main, (4, Some (6, 5, 41, 4, 4)))
limited is inspect (main, (255, ticket))
wrong is inspect (main, (256, Some (6, 8, 41, 0, 256)))
stale is inspect (main, (256, Some (6, 5, 42, 0, 256)))
late is inspect (closed, (256, ticket))
(full ticket, full bytes, partial bytes, end bytes, limited bytes, wrong bytes,
 stale bytes, closed, identity closed, late ticket, late bytes, drop closed)
""", [display(Some((6, 5, 41, 0, 256))), display(Some(b"abcd")), display(Some(b"bcd")),
      "Some Empty", "None", "None", "None", "MainReleased", "None",
      display(Some((6, 5, 41, 0, 256))), "None", "NoMainFile"])

    def test_empty(self):
        self.compare_main("""
zero is Some (owner, path, 5, 0, 365, 41)
vacant is backing with (metadata is Some (5, false, 0, 365, 1), bytes is Some empty)
live is acquire (zero, vacant)
front is inspect (live, (256, ticket))
(front bytes, drop live, acquire (approved, vacant), acquire (zero, backing))
""", ["Some Empty", "MainReleased", "NoMainFile", "NoMainFile"])

    def test_peer(self):
        self.compare_main(PEER + """
result is read-peer (held, (2, Some (4, 8, 42, 0, 2)))
done is release held
stale is peer with (selection is Some (5, 40, peer-path, 8, 2, 365, 42))
alias is peer with (selection is Some (5, 41, peer-path, 8, 2, 365, 41))
(closed, retain (closed, peer), retain (main, stale), retain (main, alias),
 held-key held, result bytes, done, held-key done, identity main)
""", ["MainReleased", "NoRetention", "NoRetention", "NoRetention",
      display(Some((5, 41, b"ld", 8, 2, 365, 42))), display(Some(b"ef")),
      "RetentionReleased", "None", display(Some(SAMPLE))])

    def test_same_object(self):
        self.compare_main(PEER + """
same is peer with (selection is Some (5, 41, peer-path, 5, 4, 365, 42), metadata is backing metadata, bytes is Some piece)
changed is same with (bytes is Some (other concat other))
kept is retain (main, same)
(retain (main, changed), held-key kept, release kept, drop main)
""", ["NoRetention", display(Some((5, 41, b"ld", 5, 4, 365, 42))),
      "RetentionReleased", "MainReleased"])


if __name__ == "__main__":
    unittest.main()
