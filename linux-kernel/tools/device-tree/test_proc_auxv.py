"""LK-PROC-AUXV-001. All process data, IDs and access reports are fixtures."""

import struct
import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_exec_descriptors import LIBRARIES, MODULES
from test_exec_startup import EMPTY_FIRST, PAIRS, REPLACE, SETUP
from test_exec_vectors import AUXILIARY, POLICY
from test_namespace import BOOT, TREE


def encoded(pairs):
    return b"".join(struct.pack("<QQ", tag, value) for tag, value in pairs)


VECTOR = encoded(PAIRS)
RESTORED = SETUP + EMPTY_FIRST + REPLACE + """
save is linux exec-layout exec-auxv
startup is start (inputs, received)
saved is save startup
running is confirm (waiting, (31, 8, true))
"""


class ProcAuxv(PublishedComparison):
    def test_encoding(self):
        # The value zero is ordinary data. References contribute just one word.
        self.compare_text("""
pairs is policy exec-auxiliary auxiliary ()
encode is policy exec-auxiliary encode-auxv
(encode pairs, policy exec-auxiliary auxiliary-size ())
""", POLICY, [AUXILIARY], display((Some(VECTOR), 304)), check_file=True)

    def test_boundaries(self):
        high = 2**64 - 1
        self.compare_text(f"""
encode is policy exec-auxiliary encode-auxv
empty : List (Int, Int) is Empty
finish is empty append (0, 0)
pair is empty append ({high}, 0) append (6, {high})
(
  encode empty, encode pair, encode (pair append (0, 1)),
  encode (finish append (6, 1)), encode (finish append (0, 0)),
  encode (empty append ((-1), 0) append (0, 0)),
  encode (empty append (1, (-1)) append (0, 0)),
  encode (empty append ({high + 1}, 0) append (0, 0)),
  encode (empty append (1, {high + 1}) append (0, 0)),
  encode (pair append (0, 0)), encode finish
)
""", POLICY, [AUXILIARY], display((*(None,) * 9, Some(encoded([(high, 0), (6, high), (0, 0)])),
                                    Some(bytes(16)))), check_file=True)

    def test_saved(self):
        self.compare_text(RESTORED + """
absent-report : Optional (Int, Int, List Int) is None
(save (start (inputs, absent-report)), saved, visible running)
""", LIBRARIES, [BOOT, *MODULES, TREE],
                          display((None, Some((31, 8, VECTOR)), Some((31, 8, 42, 42, 5, 2024544)))),
                          check_file=True)


if __name__ == "__main__":
    unittest.main()
