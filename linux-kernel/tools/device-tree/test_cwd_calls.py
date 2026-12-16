"""TOPAL-SYSTEMS-STATIC-PROCESS-CWD-001 with immutable Topal values."""

import unittest

from published_directory import FIRMWARE_LIBRARY, LINUX_LIBRARY, PublishedComparison
from test_descriptor_arguments import ADAPTER, HIGH, MAX as WORD
from test_descriptor_handoff import INITIAL
from test_descriptors import DIRECTORIES, TABLE
from test_device_tree import display
from test_dirent64 import CURSOR, SOURCE as ENCODER
from test_firmware_namespace import BASE, FIRMWARE, IDENTITIES, MOUNT
from test_immutable_file import FILE, MAX
from test_namespace import BOOT, LIBRARIES, OBSERVE, PREPARE, TREE
from test_open_flags import FLAGS
from test_open_path import COPY, DECIDE, LIBRARIES as OPEN_LIBRARIES, POLICY
from test_working_directory import CWD, answers, path


CALLS = CWD + """
target is vfs namespace cwd-permission-target
finish-cwd is vfs namespace cwd-finish
updated is vfs namespace cwd-after
number is vfs namespace cwd-number
refusal is linux boot-namespace boot-cwd-denied
denied is refusal ()
unknown : Optional (Int, Boolean) is None
"""
PATH = PREPARE + CALLS + f"""
copy-name is vfs namespace namespace-copy
by-path is vfs namespace cwd-by-path
encoding is vfs descriptor-arguments descriptor-results
errors is vfs open-flags boot-open-errors
codes is encoding ()
path-errors is errors (codes bad-descriptor)
home is start mounted
bin : List Int is {display(b"bin")}
copied is copy-name (bin append 0, 4096)
request is by-path (home, (copied, path-errors))
entered is finish-cwd (request, (Some (4, true), denied))
position is updated entered
"""
PATH_MODULES = [BOOT, ADAPTER, TREE, FLAGS]
SLOTS = INITIAL + CALLS + """
origins is vfs descriptors slots-inherited-descriptions
decode-fd is vfs descriptor-arguments decode-descriptor
check-fd is vfs descriptors slots-io-source
select-cwd is vfs descriptor-arguments descriptor-cwd
by-fd is vfs namespace cwd-by-descriptor
no-directory : Optional (Int, Int, Int) is None
unclaimed is (no-ref, no-directory)
done is inherit ((original, limit), (statuses, receipts))
live is after done
initial-owners is origins (done, limit)
"""
OPEN = PREPARE + OBSERVE + SLOTS + DIRECTORIES + """
observed is vfs directory directory-cwd-observation
identity is linux boot-namespace boot-cwd-identity
sized is vfs dirent64 measure-listing64
listing is sized (entries (children (initial, observe (initial, Some 4))))
first-plan is allocate (live, (false, 0))
opened is open-dir (opening first-plan, listing)
installed is table (commit (live, (first-plan, report (dir-acquired opened))))
current is ref (installed, 4)
directory is dir-state opened
source is check-fd ((installed, limit), (decode-fd 4, current))
checked is identity (observed (directory, (current, listing)))
home is start initial
"""
FD_MODULES = [BOOT, ADAPTER, TABLE, CURSOR, ENCODER, TREE]
DELIVERY = """
size is vfs descriptor-arguments decode-cwd-size
plan-name is linux boot-namespace boot-cwd-plan
needed is linux boot-namespace boot-cwd-required
offer is linux boot-namespace boot-cwd-offer
transfer is linux boot-namespace boot-cwd-transfer
returned is linux boot-namespace boot-cwd-result
none : Optional List Int is None
"""


class CwdCalls(PublishedComparison):
    def test_permission(self):
        self.compare_text(PATH + f"""
busy : List Int is {display(b"busybox")}
reject is finish-cwd (request, (Some (4, false), denied))
absent-decision is finish-cwd (request, (unknown, denied))
other is finish-cwd (request, (Some (3, true), denied))
(
  target request, number reject, here (updated reject),
  number absent-decision, here (updated absent-decision),
  number other, here (updated other), number entered,
  here position, find (position, busy)
)
""", LIBRARIES, PATH_MODULES, answers(
            "Some 4", "Some -13", path(b"/"), "None", path(b"/"),
            "None", path(b"/"), "Some 0", path(b"/bin"), "LocalObject 5",
        ))

    def test_copy(self):
        lines, fields, expected = [], [], []
        for i, (prefix, limit, result) in enumerate((
            (b"/", 4096, "Some -14"), (b"/\0", 1, "Some -36"),
            (b"\0", 4096, "Some -2"), (b"x\0", 4096, "Some -2"),
            (b"busybox\0", 4096, "Some -20"), (b"busybox/\0", 4096, "Some -20"),
            (b"/tmp/x\0", 4096, "None"),
        )):
            lines += [
                f"p{i} : List Int is {display(prefix)}",
                f"r{i} is by-path (position, (copy-name (p{i}, {limit}), path-errors))",
                f"s{i} is finish-cwd (r{i}, (unknown, denied))",
            ]
            fields += [f"target r{i}", f"number s{i}", f"here (updated s{i})"]
            expected += ["None", result, path(b"/bin")]
        lines.append("extra is finish-cwd (r0, (Some (4, true), denied))")
        fields += ["number extra", "here (updated extra)"]
        self.compare_text(PATH + "\n".join(lines + [answers(*fields), ""]),
                          LIBRARIES, PATH_MODULES, answers(*expected, "None", path(b"/bin")))

    def test_relative(self):
        temporary = b"../tmp/\0x"
        parent = b"..\0"
        self.compare_text(PATH + f"""
tmp : List Int is {display(temporary)}
up : List Int is {display(parent)}
temporary is by-path (position, (copy-name (tmp, 4096), path-errors))
through is finish-cwd (temporary, (Some (6, true), denied))
back is by-path (updated through, (copy-name (up, 4096), path-errors))
returned is finish-cwd (back, (Some (3, true), denied))
(
  target temporary, number through, here (updated through),
  target back, number returned, here (updated returned)
)
""", LIBRARIES, PATH_MODULES, answers(
            "Some 6", "Some 0", path(b"/tmp"), "Some 3", "Some 0", path(b"/"),
        ))

    def test_descriptor(self):
        self.compare_text(OPEN + f"""
bound is select-cwd (({HIGH + 4}, initial-owners, source), (no-ref, checked))
plan is by-fd (home, bound)
ok is finish-cwd (plan, (Some (4, true), denied))
reject is finish-cwd (plan, (Some (4, false), denied))
other is finish-cwd (plan, (Some (3, true), denied))
busy : List Int is {display(b"busybox")}
(
  current, checked, target plan, number ok, here (updated ok),
  find (updated ok, busy), number reject, here (updated reject),
  number other, here (updated other)
)
""", LIBRARIES, FD_MODULES, answers(
            "Some (5, 1)", "Some (5, 1, 4)", "Some 4", "Some 0", path(b"/bin"),
            "LocalObject 5", "Some -13", path(b"/"), "None", path(b"/"),
        ))

    def test_absence(self):
        self.compare_text(PREPARE + SLOTS + f"""
home is state (resolve (start initial, Some 4))
bad is check-fd ((live, limit), (decode-fd 4294967196, no-ref))
stream is check-fd ((live, limit), (decode-fd 2, ref (live, 2)))
file is check-fd ((live, limit), (decode-fd 3, ref (live, 3)))
a is select-cwd ((4294967196, initial-owners, bad), unclaimed)
b is select-cwd ((2, initial-owners, stream), unclaimed)
c is select-cwd (({HIGH + 3}, initial-owners, file), unclaimed)
d is select-cwd (({WORD + 1}, initial-owners, stream), unclaimed)
e is select-cwd ((4294967196, initial-owners, bad), (Some (5, 1), no-directory))
f is select-cwd ((2, initial-owners, stream), (no-ref, Some (5, 1, 4)))
x is finish-cwd (by-fd (home, a), (unknown, denied))
y is finish-cwd (by-fd (updated x, b), (unknown, denied))
z is finish-cwd (by-fd (updated y, c), (unknown, denied))
(
  number x, number y, number z, here (updated z), d error, e error, f error
)
""", LIBRARIES, [BOOT, ADAPTER, TABLE, TREE], answers(
            "Some -9", "Some -20", "Some -20", path(b"/bin"), "None", "None", "None",
        ))

    def test_alias(self):
        # The close-on-exec alias is still live after a failed image change.
        # Selecting it after the dot entries must not rewind the cursor.
        self.compare_text(OPEN + f"""
prefix is read-dir (directory, (current, (48, 48, true)))
copied is copy (installed, (4, 0, true))
shared is share-dir (dir-state prefix, current)
both is table (commit (installed, (copied, report (dir-acquired shared))))
alias is ref (both, 5)
closed is close-dir (dir-state shared, current)
release-row is note (report no-ref, (4, current, dir-released closed))
remaining is table (commit (both, (release (both, 4), release-row)))
retained is table (commit (remaining, (replace-image (remaining, false), report no-ref)))
active is dir-state closed
seen is check-fd ((retained, limit), (decode-fd 5, alias))
record is identity (observed (active, (alias, listing)))
bound is select-cwd ((5, initial-owners, seen), (no-ref, record))
plan is by-fd (home, bound)
chosen is finish-cwd (plan, (Some (4, true), denied))
suffix is read-dir (active, (alias, (32, 32, true)))
last is close-dir (dir-state suffix, alias)
final-row is note (report no-ref, (5, alias, dir-released last))
new-image is table (commit (retained, (replace-image (retained, true), final-row)))
gone is check-fd ((new-image, limit), (decode-fd 5, ref (new-image, 5)))
missing is select-cwd ((5, initial-owners, gone), unclaimed)
rejected is finish-cwd (by-fd (updated chosen, missing), (unknown, denied))
busy : List Int is {display(b"busybox")}
(
  dir-reply prefix, ref (retained, 4), ref (retained, 5), record, number chosen,
  dir-reply suffix, dir-reply last, ref (new-image, 5), number rejected,
  here (updated rejected), find (updated rejected, busy)
)
""", LIBRARIES, FD_MODULES, answers(
            "DirectoryRead Advanced (RecordSpan (0, 2, 48), 2)", "None", "Some (5, 2)",
            "Some (5, 2, 4)", "Some 0", "DirectoryRead Advanced (RecordSpan (2, 3, 32), 3)",
            "DirectoryReleased", "None", "Some -9", path(b"/bin"), "LocalObject 5",
        ))

    def test_reuse(self):
        # A regular file reuses slot 4 and its first serial, with a new owner.
        self.compare_text(OPEN + f"""
open-file is vfs immutable-file file-open-slot
owner is vfs immutable-file file-state
acquired is vfs immutable-file file-acquired
file-ref is vfs immutable-file file-io-reference
bound is select-cwd ((4, initial-owners, source), (no-ref, checked))
selected is finish-cwd (by-fd (home, bound), (Some (4, true), denied))
closed is close-dir (directory, current)
row is note (report no-ref, (4, current, dir-released closed))
vacant is table (commit (installed, (release (installed, 4), row)))
next-plan is allocate (vacant, (false, 0))
bytes : List Int is {display(b"abcd")}
file is open-file ((opening next-plan, {MAX}, 256), (Some (5, false, 4, 493, 1), Some bytes))
reused is table (commit (vacant, (next-plan, report (acquired file))))
pair is ref (reused, 4)
verified-file is file-ref (owner file, pair)
seen is check-fd ((reused, limit), (decode-fd 4, pair))
stale is check-fd ((reused, limit), (decode-fd 4, current))
a is select-cwd ((4, initial-owners, stale), (no-ref, checked))
b is select-cwd ((4, initial-owners, seen), (no-ref, checked))
c is select-cwd ((4, initial-owners, seen), (verified-file, checked))
d is select-cwd ((4, initial-owners, seen), (verified-file, no-directory))
rejected is finish-cwd (by-fd (updated selected, d), (unknown, denied))
(
  current, pair, verified-file, a object, a error, b object, b error, c object, c error,
  number rejected, here (updated rejected)
)
""", LIBRARIES, [*FD_MODULES[:-1], FILE, TREE], answers(
            "Some (5, 1)", "Some (6, 1)", "Some (6, 1)", *(["None"] * 6),
            "Some -20", path(b"/bin"),
        ))

    def test_mismatch(self):
        self.compare_text(OPEN + """
wrong is sized (entries (children (initial, observe (initial, Some 3))))
conflict is identity (observed (directory, (current, wrong)))
a is select-cwd ((4, initial-owners, source), (no-ref, conflict))
b is select-cwd ((4, initial-owners, source), (no-ref, Some (5, 2, 4)))
c is select-cwd ((5, initial-owners, source), (no-ref, checked))
d is select-cwd ((4, empty, source), (no-ref, checked))
e is select-cwd ((4, initial-owners, source), (current, checked))
f is select-cwd ((4, initial-owners, source), (no-ref, Some (5, 1, 5)))
bad is by-fd (home, f)
refused is finish-cwd (bad, (Some (5, true), denied))
(
  conflict, a object, a error, b object, b error, c object, c error, d object, d error,
  e object, e error, target bad, number refused, here (updated refused)
)
""", LIBRARIES, FD_MODULES, answers(*(["None"] * 13), path(b"/")))

    def test_bad_reply(self):
        # A stopped change cannot report success even if its producer
        # labels a zero as an error or sends a permission reply as well.
        self.compare_text(OPEN + """
good is select-cwd ((4, initial-owners, source), (no-ref, checked))
plan is by-fd (home, good)
failed is by-fd (home, good with (object is absent, error is Some -9))
zero is by-fd (home, good with (object is absent, error is Some 0))
both is by-fd (home, good with (error is Some -9))
a is finish-cwd (failed, (unknown, denied))
b is finish-cwd (zero, (unknown, denied))
c is finish-cwd (plan, (Some (4, false), 0))
d is finish-cwd (both, (Some (4, true), denied))
e is finish-cwd (failed, (Some (4, true), denied))
(
  number a, number b, number c, number d, number e, here (updated b), here (updated c)
)
""", LIBRARIES, FD_MODULES, answers(
            "Some -9", "None", "None", "None", "None", path(b"/"), path(b"/"),
        ))

    def test_sizes(self):
        # The independent oracle uses strict inequality on the length
        # without its terminator. All values are plain integers.
        pairs = [
            (0, 0), (1, 1), (1, 2), (4, 4), (4, 5), (4, 1 << 32),
            (4095, 4095), (4095, 4096), (4096, 0), (4096, WORD),
            (WORD - 1, WORD), (WORD, WORD),
        ]
        lines = [
            "fits is linux boot-namespace boot-cwd-fits?",
            "error is linux boot-namespace boot-cwd-size-error",
        ]
        fields, expected = [], []
        for length, available in pairs:
            fields += [f"fits ({length}, {available})", f"error ({length}, {available})"]
            expected += [
                display(length < available),
                "Some -36" if length >= 4096 else "Some -34" if length >= available else "None",
            ]
        self.compare_text("\n".join(lines + [answers(*fields), ""]), LINUX_LIBRARY, [BOOT],
                          answers(*expected))

    def test_getcwd(self):
        self.compare_text(PATH + DELIVERY + f"""
name is here position
short is plan-name (name, size 4)
ok is plan-name (name, size 5)
large is plan-name (name, size 4294967296)
first is offer (short, absent)
second is offer (ok, size 4)
third is offer (ok, size 5)
full is offer (large, size {WORD})
slash is offer (plan-name (here home, size 2), size 2)
(
  needed short, transfer first, returned (first, none),
  needed ok, transfer second, returned (second, none),
  transfer third, returned (third, transfer third),
  needed large, returned (full, transfer full),
  transfer slash, returned (slash, transfer slash)
)
""", LIBRARIES, PATH_MODULES, answers(
            "None", "None", "Some -34", "Some 5", "None", "Some -14",
            path(b"/bin\0"), "Some 5", "Some 5", "Some 5", path(b"/\0"), "Some 2",
        ))

    def test_receipt(self):
        altered, truncated, extra = b"/tmp\0", b"/bin", b"/bin\0\0"
        self.compare_text(PATH + DELIVERY + f"""
name is here position
pending is plan-name (name, size 5)
ok is offer (pending, size 5)
short is offer (pending, size 3)
refused is offer (plan-name (name, size 4), size 0)
wrong : List Int is {display(altered)}
prefix : List Int is {display(truncated)}
long : List Int is {display(extra)}
(
  returned (ok, none), returned (ok, Some wrong), returned (ok, Some prefix),
  returned (ok, Some long), returned (short, transfer ok), returned (refused, transfer ok),
  returned (refused, none), returned (ok, transfer ok), here position
)
""", LIBRARIES, PATH_MODULES, answers(
            *(["None"] * 6), "Some -34", "Some 5", path(b"/bin"),
        ))

    def test_unavailable(self):
        self.compare_text(PATH + DELIVERY + f"""
name is here position
pending is plan-name (name, size 5)
a is offer (pending, absent)
b is offer (pending, size -1)
c is offer (pending, size {WORD + 1})
d is offer (plan-name (name, size {WORD + 1}), size 5)
e is offer (plan-name (none, size 0), size 0)
(
  transfer a, returned (a, none), returned (b, none),
  returned (c, none), returned (d, none), returned (e, none)
)
""", LIBRARIES, PATH_MODULES, answers(*(["None"] * 6)))

    def test_device_tree(self):
        # The selected firmware directory is identified independently
        # through pathname lookup and the opened description.
        nested = BASE + b"/port@2"
        length = len(nested) + 1
        source = self.snapshot_source() + MOUNT + COPY + DECIDE + SLOTS + DIRECTORIES
        modules = [FIRMWARE, BOOT, POLICY, ADAPTER, TABLE, CURSOR, ENCODER, IDENTITIES, TREE, FLAGS]
        self.compare_text(source + DELIVERY + f"""
propose is vfs descriptors slots-open-path
lookup-open is vfs namespace namespace-open
inputs is vfs namespace namespace-open-facts
access is vfs namespace namespace-access
selected-id is vfs namespace namespace-opening
visible is vfs namespace namespace-listing
sized is vfs dirent64 measure-listing64
observed is vfs directory directory-cwd-observation
identity is linux boot-namespace boot-cwd-identity
by-path is vfs namespace cwd-by-path
errors is vfs open-flags boot-open-errors
path-errors is errors (codes bad-descriptor)
path is copy-name (base-path append 0, 4096)
p is propose ((live, Some 32768), (ready? path, false))
candidate-open is lookup-open ((attached, absent, path), (opening p, false, false))
allowed is access (candidate-open, offered? (inputs candidate-open))
opened is open-dir (selected-id allowed, sized (entries (visible allowed)))
installed is commit (live, (p, report (dir-acquired opened)))
current is table installed
pair is ref (current, 4)
seen is check-fd ((current, limit), (decode-fd 4, pair))
expected is sized (entries (children (attached, base-object)))
checked is identity (observed (dir-state opened, (pair, expected)))
bound is select-cwd ((4, initial-owners, seen), (no-ref, checked))
selected is by-fd (start attached, bound)
entered is finish-cwd (selected, (Some (101, true), denied))
port : List Int is {display(b"port@2")}
file : List Int is {display(b"../zero")}
sub is by-path (updated entered, (copy-name (port append 0, 4096), path-errors))
next is finish-cwd (sub, (Some (102, true), denied))
bad is by-path (updated next, (copy-name (file append 0, 4096), path-errors))
unchanged is finish-cwd (bad, (unknown, denied))
name is plan-name (here (updated unchanged), size {length})
output is offer (name, size {length})
(
  answer installed, checked, number entered, number next, number unchanged,
  find (updated unchanged, file), transfer output, returned (output, transfer output)
)
""", FIRMWARE_LIBRARY + OPEN_LIBRARIES, modules, answers(
            "Assigned (4, 5, 1)", "Some (5, 1, 101)", "Some 0", "Some 0", "Some -20",
            "LocalObject 104", path(nested + b"\0"), f"Some {length}",
        ))


if __name__ == "__main__":
    unittest.main()
