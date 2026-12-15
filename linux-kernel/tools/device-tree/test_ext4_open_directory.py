"""TK-EXT4-OPEN-DIR-001. Open a retained listing on invented ext4 media."""

import unittest

from test_ext4_directory import DirectoryComparison


IDENTITY = """
select-id is filesystems ext4-directory listing-id
mount-key : Optional List Int is None
empty : List Int is Empty
mount is (7, mount-key, 9, false, false, true, 0)
"""


class DirectoryEndpoint(DirectoryComparison):
    show_stages = True

    def test_mount(self):
        setup = IDENTITY + """
no-request : Optional (Int, Optional List Int, Int, Boolean, Boolean, Boolean, Int) is None
empty-path is (7, Some empty, 9, false, false, true, 0)
"""
        cases = [
            ("select-id ((mount-key, Some mount), mount)", "Some 9"),
            ("select-id ((mount-key, no-request), mount)", "None"),
            ("select-id ((mount-key, Some mount), empty-path)", "None"),
            ("select-id ((mount-key, Some empty-path), mount)", "None"),
            ("select-id ((mount-key, Some empty-path), empty-path)", "None"),
        ]
        for i, fields in enumerate((
            "0, mount-key, 9, false, false, true, 0",
            "7, mount-key, 0, false, false, true, 0",
            "7, mount-key, 9, true, false, true, 0",
            "7, mount-key, 9, false, false, true, -1",
        )):
            setup += f"bad{i} is ({fields})\n"
            cases.append((f"select-id ((mount-key, Some bad{i}), bad{i})", "None"))
        self.compare_directory(cases, setup)

    def test_grant(self):
        cases = []
        setup = IDENTITY
        for i, fields in enumerate((
            "8, mount-key, 9, false, false, true, 0",
            "7, mount-key, 8, false, false, true, 0",
            "7, mount-key, 9, false, true, true, 0",
            "7, mount-key, 9, false, false, false, 0",
            "7, mount-key, 9, false, false, true, 1",
        )):
            setup += f"q{i} is ({fields})\n"
            cases.append((f"select-id ((mount-key, Some q{i}), mount)", "None"))
            cases.append((f"select-id ((mount-key, Some q{i}), q{i})", "Some 8" if i == 1 else "Some 9"))
        self.compare_directory(cases, setup)

    def test_member(self):
        setup = self.bind("selected", b"usr/bin") + IDENTITY
        cases = []
        for i, path in enumerate((
            b"usr/bin", b"usr//bin/", b"usr/bin///", b"usr/bin/x", b"usr/bin/.",
            b"usr/bin//..", b"usr/binary", b"usr", b"/usr/bin", b"usr/bin/\0",
        )):
            setup += self.bind(f"path{i}", path)
            setup += f"q{i} is (7, Some path{i}, 9, false, true, false, 0)\n"
            cases.append((f"select-id ((Some selected, Some q{i}), q{i})", "Some 9" if i < 3 else "None"))
        self.compare_directory(cases + [
            ("select-id ((Some selected, Some q1), q0)", "None"),
            ("select-id ((Some selected, Some mount), mount)", "None"),
            ("select-id ((mount-key, Some q0), q0)", "None"),
            ("select-id ((Some empty, Some q0), q0)", "None"),
        ], setup)


if __name__ == "__main__":
    unittest.main()
