"""TK-VFS-RANGE-RETAINED-001. Two private files in one synthetic view."""

import unittest

from test_device_tree import Some, display
from test_range_main import BACKING, MainComparison, OPEN, SAMPLE


PATH = b"/tmp/link"
PEER = (*BACKING[:4], 14, 28, 120, 0o555, 1)
KEY = (101, 41, PATH, 102, 120, 0o555, 42)
NONE = "NoRangeRetention"
RETAIN = """
retain is vfs immutable-file range-retain
held-key is vfs immutable-file range-retained-key
release is vfs immutable-file range-release-retained
grant is (confirmed is key, query is final, view is peer, maximum is 4096, capacity is 64)
held is retain ((main, other, key), grant)
retired is release held
"""
CHOICE = SAMPLE + f"""
spelling : List Int is {display(PATH)}
source is Some (101, 41, spelling)
final is (7, suffix, true, 39)
peer is {display(PEER)}
observed is Some (final, 8, peer, storage, times)
other is pin (observed, Some (source, final, 8, peer, 102))
key is Some (101, 41, spelling, 102, 120, 365, 42)
""" + RETAIN


class RangeRetention(MainComparison):
    def compare_hold(self, cases, setup=""):
        self.compare_main(cases, setup, source=CHOICE)

    def test_acquire(self):
        self.compare_hold([
            ("held-key held", display(Some(KEY))),
            ("identity main", OPEN),
            ("retired", "RangeRetentionReleased"),
            ("held-key retired", "None"),
            ("release retired", NONE),
            ("retain ((closed, other, key), grant)", NONE),
            ("retain ((busy, other, key), grant)", NONE),
            ("held-key (retain ((idle, other, key), grant))", display(Some(KEY))),
            ("drop idle", "RangeMainReleased"),
        ], """
busy is vfs immutable-file range-main-window (main, (256, Some (6, 101, 41, 0, 256)))
idle is vfs immutable-file range-main-stop busy
""")

    def test_confirmation(self):
        edits = ["maximum is 119", "capacity is 0", "confirmed is absent", "query is (8, suffix, true, 39)",
                 "query is (7, spelling, true, 39)", "query is (7, suffix, false, 39)", "query is (7, suffix, true, 38)"]
        for i, value in enumerate(PEER):
            edits.append("view is " + display((*PEER[:i], value + 1, *PEER[i + 1:])))
        for i, replacement in enumerate((111, 40, "suffix", 14, 119, 420, 43)):
            fields = [*KEY[:2], "spelling", *KEY[3:]]
            fields[i] = replacement
            edits.append("confirmed is Some (" + ", ".join(map(str, fields)) + ")")
        self.compare_hold([
            *((f"retain ((main, other, key), grant with ({edit}))", NONE) for edit in edits),
            ("retain ((main, other, absent), grant)", NONE),
            ("held-key held", display(Some(KEY))),
        ], """
absent : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
""")

    def test_source(self):
        # Two agreeing owners still need the same live main file and pin.
        setup = """
directory is pin (Some (final, 4, peer, storage, times), Some (source, final, 4, peer, 102))
missing is pin (observed, Some (source, final, 4, peer, 102))
"""
        cases = []
        for i, replacement in enumerate((111, 40, "suffix", 14, 119, 420, 41, 0)):
            fields = [*KEY[:2], "spelling", *KEY[3:]]
            fields[min(6, i)] = replacement
            setup += f"wrong{i} is Some (" + ", ".join(map(str, fields)) + ")\n"
            cases.append((f"retain ((main, other, wrong{i}), grant with (confirmed is wrong{i}))", NONE))
            if i < 2:
                # The pin agrees too. Only the original file can reject this key.
                origin = ", ".join(map(str, fields[:3]))
                setup += f"changed{i} is pin (observed, Some (Some ({origin}), final, 8, peer, 102))\n"
                cases.append((f"retain ((main, changed{i}, wrong{i}), grant with (confirmed is wrong{i}))", NONE))
        self.compare_hold(cases + [
            ("retain ((main, directory, key), grant)", NONE),
            ("retain ((main, missing, key), grant)", NONE),
            ("held-key held", display(Some(KEY))),
        ], setup)

    def test_alias(self):
        self.compare_hold([
            ("held-key same", display(Some((*KEY[:3], 101, 5, 493, 42)))),
            ("release same", "RangeRetentionReleased"),
            ("retain ((main, different, alias-key), same-grant with (view is changed))", NONE),
            ("retain ((main, conflict, key), grant with (view is disputed))", NONE),
            ("held-key held", display(Some(KEY))),
        ], f"""
alias-key is Some (101, 41, spelling, 101, 5, 493, 42)
same-grant is grant with (confirmed is alias-key, view is backing)
alias is pin (seen, Some (source, final, 8, backing, 101))
same is retain ((main, alias, alias-key), same-grant)
changed is {display((*BACKING[:5], 28, *BACKING[6:]))}
different is pin (Some (final, 8, changed, storage, times), Some (source, final, 8, changed, 101))
disputed is {display((*BACKING[:6], *PEER[6:]))}
conflict is pin (Some (final, 8, disputed, storage, times), Some (source, final, 8, disputed, 102))
""")


if __name__ == "__main__":
    unittest.main()
