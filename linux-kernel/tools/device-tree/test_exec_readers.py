"""TK-X64-EXEC-READERS-001. Synthetic copy, decisions and reader keys."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_exec_image import FAILURES, LIBRARIES, MODULES, PROGRAM_INPUT, SAMPLE, SOURCE, TARGET


MAIN = (SOURCE, b"/bin/demo", 8, 32768, 0o755, 41)
PEER = (8, 41, b"/lib/ld", 5, 4096, 0o555, 42)
VERSIONS = [TARGET, (5, 42, 4096)]


def selection(key):
    fields = []
    for item in key:
        if isinstance(item, bytes):
            fields.append("(empty" + "".join(f" append {byte}" for byte in item) + ")")
        else:
            fields.append(display(item))
    return "Some (" + ", ".join(fields) + ")"


SETUP = SAMPLE + PROGRAM_INPUT + f"""
observe is startup exec request-owners
primary is {selection(MAIN)}
secondary is {selection(PEER)}
no-main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int) is None
no-peer : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
missing : Optional (Int, Int, Int, Int, Int, Int) is None
unknown : Optional (Int, Int) is None
neither : List (Int, Int, Int) is Empty
one is neither append (8, 41, 32768)
both is one append (5, 42, 4096)
fresh is Some (31, 8)
direct is (main is primary, retained is no-peer, versions is one)
pair is (main is primary, retained is secondary, versions is both)
held is (main is primary, retained is secondary)
alone is held with (retained is no-peer)
ready is (program, pair)
now is (held, original, fresh)
"""


class ExecReaders(PublishedComparison):
    show_stages = True

    def compare_owners(self, refused, extra=""):
        # Check all three fields on every rejection, including partial loss.
        calls = ["observe ((program, direct), (alone, original, fresh))", "observe (ready, now)", *refused]
        bindings = [SETUP, extra]
        fields, expected = [], []
        for i, call in enumerate(calls):
            bindings.append(f"result{i} is {call}")
            fields.append(f"(result{i} running, result{i} successor, result{i} files)")
            expected.append(display((Some(SOURCE), Some((31, 8)), VERSIONS[:i + 1]))
                            if i < 2 else "(None, None, Empty)")
        body = "\n".join(bindings) + "\n(\n  " + ",\n  ".join(fields) + "\n)\n"
        self.compare_text(body, LIBRARIES, MODULES, "(" + ", ".join(expected) + ")", check_file=True)

    def test_decisions(self):
        self.compare_owners([
            "observe ((program, direct), now)",
            "observe (ready, (alone, original, fresh))",
            "observe ((program, pair with (retained is no-peer)), (alone, original, fresh))",
            "observe ((program, pair with (main is no-main)), now)",
            "observe (ready, (held with (main is no-main), original, fresh))",
            "observe ((program, pair with (versions is one)), now)",
            "observe ((program, pair with (versions is reversed)), now)",
            "observe ((program, pair with (versions is neither)), now)",
            "observe ((program, pair with (retained is foreign)), (held with (retained is foreign), original, fresh))",
            "observe ((program, shared), (held with (retained is same), original, fresh))",
        ], f"""
reversed is neither append (5, 42, 4096) append (8, 41, 32768)
foreign is {selection((8, 43, *PEER[2:]))}
same is {selection((*PEER[:-1], 41))}
shared is pair with (retained is same, versions is one append (5, 41, 4096))
""")

    def test_copy(self):
        self.compare_owners([
            "observe ((bad, pair), now)",
            "observe ((lost, pair), now)",
            "observe ((renamed, pair), now)",
            "observe ((switched, pair), now)",
            "observe ((earlier, pair), now)",
            "observe (ready, (held, missing, fresh))",
            "observe (ready, (held, original, unknown))",
            "observe (ready, (held, changed, fresh))",
            "observe (ready, (held, original, Some (31, 7)))",
            "observe (ready, (held, original, Some (32, 8)))",
        ], FAILURES + f"""
alias : List Int is {display(b"/bin//demo" + bytes(1))}
renamed is submit (accepted with (filename is alias), (argv, envp))
named is accepted with (filename is path)
switched is submit (named with (target is Some (8, 43, 32768)), (argv, envp))
changed is Some (31, 7, 42, 43, 5, 2024544)
earlier is submit (named with (source is changed), (argv, envp))
""")

    def test_keys(self):
        edits = []
        for field, key in [("main", MAIN), ("retained", PEER)]:
            for i, value in enumerate(key):
                if isinstance(value, bytes):
                    replacement = b"/" + value
                elif isinstance(value, tuple):
                    replacement = (*value[:3], 43, *value[4:])
                else:
                    replacement = value + 1
                other = (*key[:i], replacement, *key[i + 1:])
                report = f"held with ({field} is {selection(other)})"
                edits.append(f"observe (ready, ({report}, original, fresh))")
        self.compare_owners(edits)


if __name__ == "__main__":
    unittest.main()
