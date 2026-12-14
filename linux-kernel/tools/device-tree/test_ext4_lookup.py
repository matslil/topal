"""TK-EXT4-LOOKUP-001. Fixed ordinary names and checksummed inode slots."""

import unittest

from test_device_tree import display
from test_ext4_descriptor import SEED
from test_ext4_directory import DirectoryComparison
from test_ext4_integrity import checksummed, sealed


PRIMARY = """
primary is decode (current, Some (facts, 11, 1024, 1024, header))
ordinary? is filesystems ext4 ordinary-inode?
"""


class Ext4Lookup(DirectoryComparison):
    def test_reserved(self):
        protected = (17, 26, 19, 255, 173, 51)
        fields = dict(zip((84, 224, 576, 580, 620, 640), protected, strict=True))
        self.compare_headers([
            ("primary", checksummed(SEED, bounds=protected)),
            *[(f"ordinary? (primary, {n})", "false")
              for n in (0, 2, 11, 16, 26, 19, 255, 173, 51, 257)],
            *[(f"ordinary? (primary, {n})", "true") for n in (17, 18, 256)],
        ], PRIMARY, fields={"header": sealed(fields)})

    def test_revision(self):
        # The first ordinary number is fixed at 11 in the old revision.
        self.compare_headers([
            ("ordinary? (primary, 10)", "false"),
            ("ordinary? (primary, 11)", "true"),
            ("ordinary? (primary, 16)", "true"),
        ], PRIMARY, fields={"header": sealed({76: 0, 84: 17})})

    def test_coverage(self):
        # Replacing a protected number invalidates the original checksum.
        self.compare_headers([
            ("primary", "BadPrimaryChecksum"),
            ("ordinary? (primary, 13)", "false"),
        ], PRIMARY, fields={"header": sealed({640: 13}) | {640: 0}})


if __name__ == "__main__":
    unittest.main()
