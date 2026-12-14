"""TK-VFS-RANGE-READ-001 on fixed observations and private byte lists."""

import unittest

from published_directory import VFS_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_immutable_file import FILE, MAX, data, replies


VIEW = (7, 3, 1048576, 2097152, 13, 0, 5, 0o644, 2)
OPEN = f"""
start is vfs immutable-file range-open
duplicate is vfs immutable-file range-duplicate
close is vfs immutable-file range-close
state is vfs immutable-file range-state
answer is vfs immutable-file range-reply
limits is (11, {MAX}, 4)
view is {display(VIEW)}
grant is Some view
opened is start (limits, (grant, grant))
"""


class RangeFile(PublishedComparison):
    def compare_ranges(self, body, *expected):
        self.show_stages = True
        self.compare_text(OPEN + body, VFS_LIBRARY, [FILE], replies(*expected), check_file=True)

    def test_aliases(self):
        self.compare_ranges("""
b is duplicate (state opened, (11, 1))
c is close (state b, (11, 1))
d is duplicate (state c, (11, 1))
e is close (state d, (12, 2))
f is duplicate (state e, (11, 2))
g is close (state f, (11, 2))
h is close (state g, (11, 3))
i is duplicate (state h, (11, 3))
(answer opened, answer b, answer c, answer d, answer e, answer f, answer g, answer h, answer i)
""", "FileReference (11, 1)", "FileReference (11, 2)", "FileClosed",
                            "NoFileReference", "NoFileReference", "FileReference (11, 3)",
                            "FileClosed", "FileReleased", "NoFileReference")

    def test_grant(self):
        cases = []
        for i in range(len(VIEW)):
            other = VIEW[:i] + (VIEW[i] + 1,) + VIEW[i + 1:]
            cases.append(f"answer (start (limits, (grant, Some {display(other)})))")
        self.compare_ranges("""
absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
(answer (start (limits, (absent, absent))), answer (start (limits, (grant, absent))),
 answer (start (limits, (absent, grant))),
 """ + ",\n ".join(cases) + ")", "InvalidBacking", "NoFileReference", "InvalidBacking",
                            *(["NoFileReference"] * len(cases)))

    def test_metadata(self):
        invalid = []
        for i, value in enumerate((0, 0, -1, 0, 0, -1, -1, 4096, 0)):
            bad = display(Some(VIEW[:i] + (value,) + VIEW[i + 1:]))
            invalid.append(f"answer (start (limits, ({bad}, {bad})))")
        self.compare_ranges("""
(answer (start ((0, 5, 1), (grant, grant))),
 answer (start ((11, 5, 0), (grant, grant))),
 answer (start ((11, 4, 1), (grant, grant))),
 answer (start ((11, 5, 1), (grant, grant))),
 """ + ",\n ".join(invalid) + ")", *(["InvalidBacking"] * 3),
                            "FileReference (11, 1)", *(["InvalidBacking"] * 9))


if __name__ == "__main__":
    unittest.main()
