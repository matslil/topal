"""TK-X64-EXEC-AUXILIARY-001. Fixed records for the bounded x86-64 ABI."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import display
from test_exec_vectors import AUXILIARY, POLICY


# TK-DEC-245 reservations and the retained static file. Keep these
# expectations separate from the provider table and the Topal functions.
ENTRY = 0x7FF800
ARGUMENTS = 0x7FFA20
ENVIRONMENT = 0x7FFB20
PLATFORM = 0x7FFF20
RANDOM = 0x7FFF30
FILENAME = 0x7FFF40
LIMIT = 0x800000
PAIRS = [
    (6, 4096), (9, 0x4A6580), (3, 0x400040), (4, 56), (5, 11),
    (31, FILENAME), (11, 0), (12, 0), (13, 0), (14, 0), (23, 0),
    (17, 100), (15, PLATFORM), (16, 0x178BFBFD), (26, 0),
    (7, 0), (8, 0), (25, RANDOM), (0, 0),
]


class ExecStartup(PublishedComparison):
    def test_profile(self):
        offsets = tuple(address - ENTRY for address in
                        (ARGUMENTS, ENVIRONMENT, PLATFORM, RANDOM, FILENAME, LIMIT))
        self.compare_text("""
area is policy exec-auxiliary regions ()
pairs is policy exec-auxiliary auxiliary ()
platform is policy exec-auxiliary platform-name ()
size is policy exec-auxiliary auxiliary-size ()
(
  area base, (area arguments, area environment, area platform, area random, area filename, area limit),
  platform, size, pairs
)
""", POLICY, [AUXILIARY], display((ENTRY, offsets, b"x86_64\0", 304, PAIRS)), check_file=True)


if __name__ == "__main__":
    unittest.main()
