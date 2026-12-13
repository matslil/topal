"""TK-X64-OPENAT-BASE-001 and TK-VFS-OPENAT-BASE-001 on owned Topal values."""

import unittest

from published_directory import PublishedComparison, VFS_LIBRARY
from test_descriptor_arguments import ADAPTER
from test_descriptors import DIRECTORIES, TABLE, answers
from test_device_tree import display
from test_dirent64 import CURSOR, SOURCE as ENCODER
from test_immutable_file import FILE, data
from test_namespace import BOOT, TREE
from test_open_flags import FLAGS
from test_open_path import FILES, LIBRARIES, POLICY
from test_open_results import MODULES, RESULTS


BASE = """
ordinary is vfs open-flags boot-open-base
at is vfs open-flags boot-openat-base
"""
OPEN_AT = RESULTS + BASE + """
cwd-start is vfs namespace cwd-root
change is vfs namespace cwd-change
cwd is vfs namespace cwd-state
name-of is vfs namespace cwd-name
begin is vfs namespace namespace-begin-open
needed is vfs namespace namespace-base-slot
select-base is vfs descriptors slots-base-reference
complete is vfs descriptors slots-return
base-reply is vfs descriptors slots-base-response
resume is vfs namespace namespace-finish-open
none is base-reply ((start, absent), (no-ref, absent))
"""
DIRECTORY = DIRECTORIES + """
entries is linux boot-namespace boot-dirents
sized is vfs dirent64 measure-listing64
see is vfs directory directory-observe-slot
identity is linux boot-namespace boot-directory-object
"""
HERE = 0xFFFFFF9C
HIGH = 0xFFFFFFFF00000000


class OpenAt(PublishedComparison):
    def test_words(self):
        lines, fields, expected = [], [], []
        for i, (word, current, fd) in enumerate((
            (None, True, None), (HERE, True, None), (HIGH | HERE, True, None),
            (0x1234567800000000 | HERE, True, None), (HIGH, False, 0),
            (HIGH | 15, False, 15), (HIGH | (HERE + 1), False, HERE + 1),
            ((1 << 64) - 1, False, 4294967295), (-1, False, None),
            (1 << 64, False, None),
        )):
            call = "ordinary ()" if word is None else f"at ({word})"
            lines.append(f"b{i} is {call}")
            fields += [f"b{i} current", f"b{i} descriptor"]
            expected += [display(current), "None" if fd is None else f"Some {fd}"]
        self.compare_text(BASE + "\n".join(lines) + "\n" + answers(*fields) + "\n",
                          VFS_LIBRARY, [FLAGS], answers(*expected))

    def test_routes(self):
        # The same relative path selects /bin from the cwd while a
        # descriptor naming the provisional slot must still be absent.
        self.compare_text(OPEN_AT + f"""
bin : List Int is {display(b"/bin")}
relative : List Int is {display(b"busybox")}
absolute : List Int is {display(b"/bin/busybox")}
home is cwd-start initial
here is cwd (change (home, bin))
flags is decode 1
request is prepare ((relative append 0, 4096), intent flags)
fixed is prepare ((absolute append 0, 4096), intent flags)
slot is plan ((start, status flags), select-slot request)
p is opening slot
a is begin ((here, request), (p, ordinary ()))
b is begin ((here, request), (p, at {HIGH | HERE}))
c is begin ((here, fixed), (p, at 999))
read is decode 0
local is prepare ((relative append 0, 4096), intent read)
proposed is plan ((start, status read), select-slot local)
d is begin ((here, local), (opening proposed, at 0))
e is begin ((here, request), (p, at {HERE + 1}))
base-d is base-reply ((start, needed d), (no-ref, absent))
base-e is base-reply ((start, needed e), (no-ref, absent))
td is resume (d, base-d)
failure is access (td, offered? (inputs td))
after is finish ((start, proposed, nothing), (outcome (failure, path-errors), codes))
(
  needed a, needed b, needed c, needed d, needed e,
  access (resume (a, none), false), access (resume (b, none), false),
  access (resume (c, none), false), failure, access (resume (e, base-e), false),
  answer proposed, number after, ref (state after, 0), name-of here
)
""", LIBRARIES, MODULES, answers(
            "None", "None", "None", "Some 0", f"Some {HERE + 1}",
            "RejectReadOnly", "RejectReadOnly", "RejectReadOnly",
            "WalkResult InvalidBase", "WalkResult InvalidBase", "Assigned (0, 1, 1)", "Some -9", "None",
            "Some " + display(b"/bin"),
        ))

    def test_file(self):
        # The file owner confirms a live reference. That permits a
        # type error instead of treating the slot as absent.
        self.compare_text(OPEN_AT + FILES + f"""
object-id is vfs immutable-file file-object-slot
p is allocate (start, (false, 32768))
opened is open-file ((opening p, maximum, 256), (Some (5, false, 4, 493, 1), Some bytes))
original is state (complete ((start, p, report (acquired opened)), codes))
relative : List Int is {display(b"missing")}
flags is decode 2
request is prepare ((relative append 0, 4096), intent flags)
slot is plan ((original, status flags), select-slot request)
base-check is begin ((cwd-start tree, request), (opening slot, at 0))
asked is needed base-check
pair is select-base (original, asked)
key is object-id (owner opened, pair)
correct is base-reply ((original, asked), (pair, key))
unknown is base-reply ((original, asked), (pair, absent))
wrong is base-reply ((original, asked), (Some (1, 2), key))
target is resume (base-check, correct)
failure is access (target, offered? (inputs target))
after is finish ((original, slot, nothing), (outcome (failure, path-errors), codes))
a is read-file (owner opened, (ref (state after, 0), 2, Some 2))
(
  asked, pair, key, failure, number after, reply a,
  access (resume (base-check, unknown), false), access (resume (base-check, wrong), false),
  object-id (owner opened, no-ref), object-id (owner opened, Some (1, 2))
)
""", LIBRARIES, [BOOT, POLICY, ADAPTER, TABLE, FILE, TREE, FLAGS], answers(
            "Some 0", "Some (1, 1)", "Some 5", "WalkResult NotDirectory",
            "Some -20", data(0, b"ab", 2), "WalkResult UnavailableTree",
            "WalkResult UnavailableTree", "None", "None",
        ))

    def test_directory(self):
        # Read both dot entries through the original, resolve a file
        # through the alias, then continue reading the original directory.
        self.compare_text(OPEN_AT + DIRECTORY + FILES + f"""
children is vfs namespace namespace-children
rows is sized (entries (children (tree, observe (tree, Some 4))))
p is allocate (start, (false, 98304))
opened is open-dir (opening p, rows)
one is state (complete ((start, p, report (dir-acquired opened)), codes))
q is copy (one, (0, 0, false))
alias is share-dir (dir-state opened, ref (one, 0))
original is state (complete ((one, q, report (dir-acquired alias)), codes))
a is read-dir (dir-state alias, (ref (original, 0), (48, 48, true)))
relative : List Int is {display(b"busybox")}
flags is decode 0
request is prepare ((relative append 0, 4096), intent flags)
slot is plan ((original, status flags), select-slot request)
here is cwd-start tree
step is begin ((here, request), (opening slot, at {HIGH | 1}))
asked is needed step
pair is select-base (original, asked)
key is identity (see (dir-state a, (pair, rows)))
response is base-reply ((original, asked), (pair, key))
target is resume (step, response)
choice is access (target, offered? (inputs target))
file is open-file ((selected-id choice, maximum, 256), backing (choice, member))
done is finish ((original, slot, report (acquired file)), (outcome (choice, path-errors), codes))
after is state done
b is read-file (owner file, (ref (after, 2), 2, Some 2))
c is read-dir (dir-state a, (ref (after, 0), (32, 32, true)))
(
  dir-reply a, asked, pair, key, number done, entry (after, 2),
  reply b, dir-reply c, name-of here
)
""", LIBRARIES, [BOOT, POLICY, ADAPTER, TABLE, CURSOR, ENCODER, FILE, TREE, FLAGS], answers(
            "DirectoryRead Advanced (RecordSpan (0, 2, 48), 2)", "Some 1", "Some (1, 2)",
            "Some 4", "Some 2", "Some (2, 2, 1, false)", data(0, b"ab", 2),
            "DirectoryRead Advanced (RecordSpan (2, 3, 32), 3)", "Some " + display(b"/"),
        ))

    def test_priority(self):
        self.compare_text(OPEN_AT + f"""
home is cwd-start initial
bytes : List Int is {display(b"bin")}
flags is decode 0
short is prepare ((bytes, 4096), intent flags)
request is prepare ((bytes append 0, 4096), intent flags)
unsupported is prepare ((bytes append 0, 4096), intent (decode 3))
selector is at 99
a is begin ((home, short), (absent, selector))
b is begin ((home, request), (absent, selector))
c is begin ((home, unsupported), (absent, selector))
d is begin ((home, request), (Some 1, selector with (current is true)))
e is begin ((home, short), (absent, at (-1)))
f is begin ((home, request), (Some 0, selector))
(
  needed a, needed b, needed c, needed d, needed e, needed f,
  access (resume (a, none), false), access (resume (b, none), false),
  access (resume (c, none), false), access (resume (d, none), false),
  access (resume (e, none), false), access (resume (f, none), false)
)
""", LIBRARIES, MODULES, answers(
            *(["None"] * 6), "CopyFailure IncompletePath", "NoOpening",
            "NoAccessRequest", "NoAccessRequest", "NoAccessRequest", "NoOpening",
        ))

    def test_closed(self):
        # Resolve against the confirmed close. Replaying a receipt for
        # the previous owner cannot make a replacement inherit its base.
        self.compare_text(OPEN_AT + DIRECTORY + f"""
children is vfs namespace namespace-children
rows is sized (entries (children (initial, observe (initial, Some 4))))
wrong-rows is sized (entries (children (initial, observe (initial, Some 3))))
p is allocate (start, (false, 98304))
opened is open-dir (opening p, rows)
one is state (complete ((start, p, report (dir-acquired opened)), codes))
old is ref (one, 0)
valid is identity (see (dir-state opened, (old, rows)))
different is identity (see (dir-state opened, (old, wrong-rows)))
closed is close-dir (dir-state opened, old)
receipt is note (nothing, (0, old, dir-released closed))
empty is state (complete ((one, release (one, 0), receipt), codes))
gone is identity (see (dir-state closed, (old, rows)))
relative : List Int is {display(b"busybox")}
flags is decode 0
request is prepare ((relative append 0, 4096), intent flags)
slot is plan ((empty, status flags), select-slot request)
step is begin ((cwd-start initial, request), (opening slot, at 0))
asked is needed step
pair is select-base (empty, asked)
confirmed is base-reply ((empty, asked), (pair, gone))
target is resume (step, confirmed)
failure is access (target, offered? (inputs target))
after is finish ((empty, slot, nothing), (outcome (failure, path-errors), codes))
later is table (allocate (empty, (false, 32768)))
stale is base-reply ((later, asked), (old, valid))
unexpected is base-reply ((empty, asked), (no-ref, valid))
other is base-reply ((empty, Some 1), (no-ref, absent))
missing is base-reply ((one, asked), (old, different))
outside is base-reply ((one, asked), (old, Some 66))
(
  valid, different, gone, asked, pair, number after, ref (state after, 0),
  ref (later, 0), access (resume (step, stale), false),
  access (resume (step, unexpected), false), access (resume (step, other), false),
  access (resume (step, missing), false), access (resume (step, outside), false)
)
""", LIBRARIES, [BOOT, POLICY, ADAPTER, TABLE, CURSOR, ENCODER, TREE, FLAGS], answers(
            "Some 4", "None", "None", "Some 0", "None", "Some -9",
            "None", "Some (2, 1)", *(["WalkResult UnavailableTree"] * 5),
        ))


if __name__ == "__main__":
    unittest.main()
