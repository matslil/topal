"""TK-VFS-IMAGE-INSTALLATION-001. Synthetic descriptor and construction records."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_device_tree import Some, display
from test_exec_commit import BASE, DESCRIPTORS, DROP, KEY, MARKED, NEW, ORIGINAL


OWNER = (31, 8, 11, 73, 91)
SETUP = BASE + f"""
key is {display(Some(KEY))}
owner is {display(OWNER)}
before is (initial, saved)
prepare-install is vfs descriptors slots-prepare-installation
offered is vfs descriptors slots-installation-releases
install is vfs descriptors slots-finish-installation
start is vfs descriptors slots-confirm-installation
held is prepare-install (before, (key, owner))
seen is Some owner
result is install (before, (held, closed, key, seen))
waiting is after result
filtered is plan result
"""


def different(index, value):
    return OWNER[:index] + (value,) + OWNER[index + 1:]


class Installation(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, extra=""):
        calls, answers = zip(*cases, strict=True)
        body = SETUP + extra + "\n(" + ",\n".join(calls) + ")\n"
        values = [answer if isinstance(answer, str) else display(answer) for answer in answers]
        self.compare_text(body, VFS_LIBRARY, [DESCRIPTORS],
                          "(" + ", ".join(values) + ")", check_file=True)

    def test_prepare(self):
        wrong = [different(0, 32), different(1, 9)]
        wrong += [different(i, value) for i in range(2, 5) for value in (0, 2**64)]
        self.compare_rows([
            ("offered held", DROP),
            ("offered (prepare-install (before, (unknown, owner)))", []),
            *((f"offered (prepare-install (before, (key, {display(row)})))", [])
              for row in wrong),
            ("offered (prepare-install (before, (key, (31, 8, 11, 73, 18446744073709551615))))", DROP),
            ("offered (prepare-install ((waiting, saved), (key, owner)))", []),
        ])

    def test_finish(self):
        cases = []
        mismatches = [display(Some(different(i, 99))) for i in range(5)]
        for observed in [*mismatches, "missing-decision"]:
            rejected = f"install (before, (held, closed, key, {observed}))"
            cases.append((f"answer (plan ({rejected}))", "OwnerMismatch"))
        for label in ("crossed", "unapproved", "incomplete", "switched"):
            cases.extend([
                (f"visible (after {label})", ORIGINAL),
                (f"drops (plan {label})", []),
                (f"entry (table (plan {label}), 0)", MARKED),
            ])
        self.compare_rows([*cases,
            ("answer (plan stale)", "OwnerMismatch"),
            ("entry (table (plan stale), 0)", Some((0, 1, 1, False))),
            ("drops (plan stale)", []),
            ("answer filtered", "ImageReplaced"),
            ("drops filtered", DROP),
            ("entry (table filtered, 0)", None),
        ], """
previous is (31, 8, 11, 73, 90)
old is prepare-install (before, (key, previous))
crossed is install (before, (old, closed, key, seen))
unapproved is install (before, (held, closed, unknown, seen))
incomplete is install (before, (held, unchanged, key, seen))
other is Some ((31, 7, 42, 42, 5, 2024544), 8, 99, 32768, 8)
switched is install (before, (held, closed, other, seen))
modified is table (vfs descriptors slots-set-flag (saved, (0, false)))
stale is install ((initial, modified), (held, closed, key, seen))
""")

    def test_start(self):
        cases = []
        for i in range(5):
            crossed = f"start (waiting, ({display(different(i, 99))}, true))"
            cases.append((f"visible ({crossed})", None))
        self.compare_rows([*cases,
            ("visible initial", ORIGINAL),
            ("visible waiting", None),
            ("transition waiting", None),
            ("visible short", None),
            ("visible (start (short, (owner, true)))", NEW),
            ("visible (start (late, (owner, true)))", NEW),
            ("failed", "EndedImage"),
            ("start (failed, (owner, true))", "EndedImage"),
            ("visible running", NEW),
            ("visible (start (running, (owner, false)))", NEW),
            ("answer (plan replay)", "OwnerMismatch"),
            ("drops (plan replay)", []),
            ("visible (start (after replay, (owner, true)))", NEW),
            ("visible (start (unbound, (owner, true)))", None),
            ("visible (confirm (unbound, (31, 8, true)))", NEW),
        ], """
short is confirm (waiting, (31, 8, true))
late is start (waiting, ((31, 8, 11, 73, 90), false))
failed is start (waiting, (owner, false))
running is start (waiting, (owner, true))
replay is install ((waiting, table filtered), (held, closed, key, seen))
unbound is after (finish (before, (offer (before, key), closed, key)))
""")


if __name__ == "__main__":
    unittest.main()
