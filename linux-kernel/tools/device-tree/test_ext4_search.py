"""TK-EXT4-SEARCH-001. Compare name search and iteration on invented records."""

import unittest

from test_ext4_directory import DirectoryComparison


class Ext4SearchPolicy(DirectoryComparison):
    show_stages = True

    def test_feature(self):
        setup = self.bind("name", b"bin") + """
iterate? is filesystems ext4-directory linear?
can-search? is filesystems ext4-directory searchable?
"""
        self.compare_directory([
            ("iterate? ((1024, 60, 66), (1024, 524288))", "false"),
            ("iterate? ((1024, 28, 66), (1024, 524288))", "true"),
            ("iterate? ((1024, 60, 66), (2048, 524288))", "true"),
            ("can-search? ((66, 524288), name)", "true"),
            ("can-search? ((64, 524288), name)", "false"),
            ("can-search? ((4162, 524288), name)", "false"),
            *[(f"can-search? ((66, {0x80000 | mask}), name)", "false")
              for mask in (0x800, 0x1000, 0x10000000, 0x40000000, 2**32)],
        ], setup)

    def test_match(self):
        rows = [(11, 24, 2, b"bin"), (13, 36, 1, b"shell"), (14, 48, 7, b"link")]
        setup = (self.bind_rows("rows", rows) + "\n" + self.bind_rows("again", rows + rows)
                 + "\nfind is filesystems ext4-directory search-starts\n")
        cases = []
        for i, (name, answer) in enumerate((
            (b"bin", "Some (true, 11, 4)"), (b"shell", "Some (true, 13, 8)"),
            (b"link", "Some (true, 14, 10)"), (b"Bin", "Some (false, 0, 0)"),
            (b"", "None"), (b".", "None"), (b"..", "None"),
            (b"bin/shell", "None"), (b"bin\0", "None"),
        )):
            setup += self.bind(f"name{i}", name)
            cases.append((f"find (rows, name{i})", answer))
        self.compare_directory(cases + [("find (again, name0)", "None")], setup)


if __name__ == "__main__":
    unittest.main()
