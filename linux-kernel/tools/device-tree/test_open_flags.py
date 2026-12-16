"""TK-X64-OPEN-FLAGS-001. The application receives only fixed integers."""

import itertools
import unittest
from unittest.mock import patch

from published_directory import PublishedComparison, VFS_LIBRARY
from test_compiled_policy import KERNEL
from test_descriptors import TABLE, answers
from test_device_tree import Some, display
from test_immutable_file import FILE, data
from test_namespace import BOOT, TREE
from test_open_path import DECIDE, FILES, LIBRARIES, OPEN, POLICY


FLAGS = KERNEL / "kernel/arch/x86_64/vfs/open-flags.t"
DECODE = """
decode is vfs open-flags boot-open-flags
intent is vfs open-flags boot-open-intent
status is vfs open-flags boot-open-status
"""
ADMIT = OPEN + DECIDE + DECODE + """
prepare is vfs namespace namespace-request
select-slot is vfs namespace namespace-slot-request
check is vfs namespace namespace-open-request
"""

# Linux 7.2.9, include/uapi/asm-generic/fcntl.h. Use explicit UAPI
# values here, independent of the host Python platform.
NOCTTY, NONBLOCK, LARGEFILE = 0x100, 0x800, 0x8000
DIRECTORY, NOFOLLOW, CLOEXEC = 0x10000, 0x20000, 0x80000
MODIFIERS = (NOCTTY, NONBLOCK, LARGEFILE, DIRECTORY, NOFOLLOW, CLOEXEC)
OUTSIDE = "(OutsideOpenProfile, None, None)"
INVALID = "(InvalidFlagWord, None, None)"


def expected(mode, modifiers):
    if mode == 3:
        return OUTSIDE
    directory = bool(modifiers & DIRECTORY)
    close = bool(modifiers & CLOEXEC)
    request = display(Some((mode != 0, directory, close)))
    if mode == 0:
        status = LARGEFILE | (modifiers & (DIRECTORY | NOFOLLOW | NONBLOCK))
        return answers("ReadOnlyOpen " + display((directory, close, status)), request, f"Some {status}")
    kind = "WriteOnlyOpen" if mode == 1 else "ReadWriteOpen"
    return answers(kind + " " + display((directory, close)), request, "None")


class OpenFlags(PublishedComparison):
    def test_linked_intent(self):
        high = 0xFFFFFFFF00000000
        words, replies = [], []
        for mode, directory, nofollow in itertools.product(range(3), (0, DIRECTORY), (0, NOFOLLOW)):
            words.append(high | mode | directory | nofollow | CLOEXEC)
            replies.append(display(Some((mode != 0, bool(directory), True, not nofollow))))
        words.extend([0, NOFOLLOW, -1, 1 << 64, 3, 0x200000 | NOFOLLOW, 0x40 | 1])
        replies.extend([display(Some((False, False, False, follow))) for follow in (True, False)])
        replies.extend(["None"] * 5)
        body = "linked is vfs open-flags boot-linked-intent\n"
        body += answers(*(f"linked ({word})" for word in words)) + "\n"
        self.compare_text(body, VFS_LIBRARY, [FLAGS], answers(*replies), check_file=True)

    def compare_batches(self, batches):
        for i, cases in enumerate(batches):
            if i:
                self.new_workspace()
            try:
                self.compare_words(cases)
            except Exception as error:
                error.add_note(f"open flag batch {i + 1}")
                raise

    def test_batch_isolation(self):
        # No tool starts. The second interpreter disagrees and stops the run.
        first = self.app
        batch = [(3, OUTSIDE)]
        expected = (answers(OUTSIDE) + "\n").encode()
        with patch.object(self, "output", side_effect=[expected, b"wrong\n"]) as run, \
                patch.object(self, "compare_profiles") as profiles:
            with self.assertRaises(AssertionError) as failure:
                self.compare_batches([batch, batch, batch])
        self.assertIn("open flag batch 2", failure.exception.__notes__)
        self.assertNotEqual(first.parent, self.app.parent)
        self.assertEqual([c.args[0][-1] for c in run.call_args_list], [first, self.app])
        profiles.assert_called_once()

    def compare_words(self, cases):
        bindings, observed, replies = [], [], []
        for i, (word, reply) in enumerate(cases):
            bindings.append(f"f{i} is decode ({word})")
            observed.append(f"(f{i}, intent f{i}, status f{i})")
            replies.append(reply)
        body = DECODE + "\n".join(bindings) + "\n" + answers(*observed) + "\n"
        self.compare_text(body, VFS_LIBRARY, [FLAGS], answers(*replies))

    def test_width(self):
        high = 0xFFFFFFFF00000000
        self.compare_words([
            (-1, INVALID), (1 << 64, INVALID), (0, expected(0, 0)),
            (high, expected(0, 0)), (high | 1, expected(1, 0)),
            (high | CLOEXEC | DIRECTORY | 2, expected(2, CLOEXEC | DIRECTORY)),
            (high | 3, OUTSIDE), ((1 << 64) - 1, OUTSIDE),
            (high | 0x40 | DIRECTORY, OUTSIDE), (high | 0x200000, OUTSIDE),
        ])

    def test_modes(self):
        # Exercise all 256 combinations, including the fourth access mode.
        groups = itertools.product((0, NONBLOCK), (0, LARGEFILE), (0, CLOEXEC))
        batches = []
        for nonblocking, large, close in groups:
            group = nonblocking | large | close
            cases = []
            rest = itertools.product((0, NOCTTY), (0, DIRECTORY), (0, NOFOLLOW))
            for tty, directory, follow in rest:
                mask = group | tty | directory | follow
                cases.extend((mode | mask, expected(mode, mask)) for mode in range(4))
            batches.append(cases)
        self.compare_batches(batches)

    def test_unknown_bits(self):
        allowed = 3 | sum(MODIFIERS)
        bits = [1 << i for i in range(32) if not allowed & (1 << i)]
        self.assertEqual(len(bits), 24)
        self.compare_batches([
            [(bit, OUTSIDE) for bit in bits],
            [(bit | sum(MODIFIERS) | 2, OUTSIDE) for bit in bits],
        ])

    def test_priority(self):
        # A refused mode cannot turn into a read even with a valid name
        # or a spurious offer. An admitted write still needs a copied name.
        lines, observed, replies = [], [], []
        for i, (word, source, slot, result) in enumerate((
            (3, "complete", "NoOpenRequest", "NoAccessRequest"),
            (0x40 | DIRECTORY, "partial", "NoOpenRequest", "NoAccessRequest"),
            (0x400, "complete", "NoOpenRequest", "NoAccessRequest"),
            (0x200000, "complete", "NoOpenRequest", "NoAccessRequest"),
            (1, "partial", "NoOpenRequest", "CopyFailure IncompletePath"),
            (1, "complete", "CheckOnly 1", "RejectReadOnly"),
            (2 | DIRECTORY, "complete", "CheckOnly 1", "RequireDirectory"),
            (2, "directory", "CheckOnly 1", "RejectDirectoryWrite"),
        )):
            lines += [
                f"mode{i} is decode {word}",
                f"q{i} is prepare (({source}, 4096), intent mode{i})",
                f"p{i} is plan ((base, status mode{i}), select-slot q{i})",
                f"t{i} is check ((initial, absent), (q{i}, opening p{i}))",
                f"a{i} is access (t{i}, offered? (inputs t{i}))",
            ]
            observed.append(f"(answer p{i}, inputs t{i}, a{i}, selected-id (access (t{i}, true)))")
            facts = "None"
            if slot != "NoOpenRequest":
                facts = display(Some((True, source == "directory", bool(word & DIRECTORY),
                                      False, True, False, False, False)))
            replies.append(answers(slot, facts, result, "None"))
        self.compare_text(ADMIT + f"""
partial : List Int is {display(b"/bin/busybox")}
complete is partial append 0
bin : List Int is {display(b"/bin")}
directory is bin append 0
""" + "\n".join(lines) + "\n" + answers(*observed) + "\n",
                          LIBRARIES, [BOOT, POLICY, TABLE, TREE, FLAGS], answers(*replies))

    def test_read(self):
        word = 0xFFFFFFFF00000000 | NOCTTY | NONBLOCK | NOFOLLOW | CLOEXEC
        self.compare_text(ADMIT + FILES + f"""
name : List Int is {display(b"busybox")}
mode is decode {word}
request is prepare ((name append 0, 4096), intent mode)
slot is plan ((base, status mode), select-slot request)
target is check ((tree, Some 4), (request, opening slot))
result is access (target, offered? (inputs target))
opened is open-file ((selected-id result, maximum, 256), backing (result, member))
after is commit (base, (slot, report (acquired opened)))
live is table after
a is read-file (owner opened, (ref (live, 0), 2, Some 2))
(
  status-of (live, 0), inputs target, answer after, entry (live, 0), reply a
)
""", LIBRARIES, [BOOT, POLICY, TABLE, FILE, TREE, FLAGS], answers(
            display(Some(LARGEFILE | NONBLOCK | NOFOLLOW)),
            display(Some((False, False, False, False, True, False, False, False))),
            "Assigned (0, 1, 1)", display(Some((0, 1, 1, True))), data(0, b"ab", 2),
        ))


if __name__ == "__main__":
    unittest.main()
