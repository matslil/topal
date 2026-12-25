"""TK-VFS-OPEN-LINK-001. All paths and observations are synthetic Topal values."""

import unittest

from published_directory import FIRMWARE_LIBRARY, PublishedComparison
from test_descriptor_arguments import ADAPTER
from test_descriptors import DIRECTORIES, TABLE, answers
from test_device_tree import Some, display
from test_device_tree_link import KEY, SETUP
from test_dirent64 import CURSOR, SOURCE as ENCODER
from test_firmware_namespace import BASE_ROWS, BOOT, FIRMWARE, IDENTITIES, MOUNT, TREE
from test_immutable_file import FILE, data
from test_open_flags import CLOEXEC, DIRECTORY, FLAGS, NOFOLLOW, NONBLOCK
from test_open_path import FILE_OWNER, LIBRARIES, POLICY, REQUEST
from test_open_results import COMPLETE
from test_openat import BASE, HIGH


LINKED = REQUEST + COMPLETE + BASE + """
linked is vfs open-flags boot-linked-intent
flags is vfs open-flags boot-open-flags
status is vfs open-flags boot-open-status
limit is linux boot-namespace boot-link-budget
loop-code is vfs descriptor-arguments link-loop-error
cwd-start is vfs namespace cwd-root
request is vfs namespace namespace-linked-request
slot-for is vfs namespace namespace-linked-slot
begin is vfs namespace namespace-begin-linked
needed is vfs namespace namespace-linked-base-slot
confirm is vfs descriptors slots-base-response
ready is vfs namespace namespace-prepare-linked
resolve-link is vfs namespace namespace-finish-linked
target-of is vfs namespace namespace-linked-target
remaining is vfs namespace namespace-linked-remaining
result-of is vfs namespace namespace-linked-outcome
home is cwd-start system
ignored is confirm ((live, absent), (no-ref, absent))
budget is limit ()
errors-for-open is (path-errors, loop-code ())
"""
MODULES = [FIRMWARE, BOOT, POLICY, ADAPTER, TABLE, IDENTITIES, TREE, FLAGS]
OPEN_DIRECTORY = DIRECTORIES + f"""
sized is vfs dirent64 measure-listing64
word is {DIRECTORY | NOFOLLOW}
trailing is (path concat slash) append 0
q is request ((trailing, 4096), linked word)
slot is plan ((live, status (flags word)), slot-for q)
a is begin ((home, q), (opening slot, ordinary ()))
prepared is ready (a, (ignored, mounted))
result is resolve-link (prepared, budget)
target is target-of result
permitted is access (target, offered? (inputs target))
choice is result-of (permitted, errors-for-open)
normalized is entries (listing permitted)
opened is open-dir (selected-id permitted, sized normalized)
receipt is report (dir-acquired opened)
done is finish ((live, slot, receipt), (choice, codes))
after is state done
first is read-dir (dir-state opened, (ref (after, 1), (48, 48, true)))
"""


class LinkOpen(PublishedComparison):
    def compare_open(self, body, expected, modules=MODULES):
        source = self.snapshot_source() + MOUNT + SETUP + LINKED + body
        self.compare_text(source, FIRMWARE_LIBRARY + LIBRARIES, modules,
                          answers(*expected), check_file=True)

    def test_final(self):
        self.compare_open(f"""
word is {NOFOLLOW}
q is request ((path append 0, 4096), linked word)
slot is plan ((live, status (flags word)), slot-for q)
start-open is begin ((home, q), (opening slot, ordinary ()))
prepared is ready (start-open, (ignored, mounted))
result is resolve-link (prepared, budget)
target is target-of result
failed is access (target, offered? (inputs target))
choice is result-of (failed, errors-for-open)
done is finish ((live, slot, nothing), (choice, codes))
wrong is finish ((live, slot, report (Some (2, 1))), (choice, codes))
(
  needed start-open, inputs target, selected-id (access (target, true)),
  number done, entry (state done, 0), ref (state done, 1),
  answer (allocate (state done, (false, 0))), number wrong
)
""", ["None", "None", "None", "Some -40", "Some (0, 1, 1, true)",
      "None", "Assigned (1, 2, 1)", "None"])

    def test_property(self):
        # A final-component restriction permits a property below the link.
        word = HIGH | NOFOLLOW | CLOEXEC | NONBLOCK
        modules = [FIRMWARE, BOOT, POLICY, ADAPTER, TABLE, IDENTITIES, FILE, TREE, FLAGS]
        self.compare_open(FILE_OWNER + f"""
indexed is vfs firmware-identities indexed-member
word is {word}
suffix : List Int is {display(b"/zero")}
name is (path concat suffix) append 0
q is request ((name, 4096), linked word)
slot is plan ((live, status (flags word)), slot-for q)
start-open is begin ((home, q), (opening slot, at 999))
prepared is ready (start-open, (ignored, mounted))
result is resolve-link (prepared, budget)
target is target-of result
permitted is access (target, offered? (inputs target))
row is metadata permitted
choice is result-of (permitted, errors-for-open)
handle is (selected-id permitted, maximum, 256)
missing is open-file (handle, backing (permitted, indexed (short, row)))
declined is finish ((live, slot, report (acquired missing)), (choice, codes))
opened is open-file (handle, backing (permitted, indexed (index, row)))
good is finish ((state declined, slot, report (acquired opened)), (choice, codes))
after is state good
first is read-file (owner opened, (ref (after, 1), 2, Some 1))
(
  needed start-open, row, access (target, false),
  number declined, ref (state declined, 1), number good,
  entry (after, 1), status-of (after, 1), reply first
)
""", ["None", "Some (104, false, 1, 292, 1)", "InconsistentOpen",
      "None", "None", "Some 1", "Some (1, 2, 1, true)",
      f"Some {32768 | NOFOLLOW | NONBLOCK}", data(0, bytes(1), 1)], modules)

    def compare_paths(self, cases, setup="", current="live", observations=(), delegations=None):
        lines = ["handoff is vfs namespace namespace-open-delegation"]
        fields, expected = [], []
        delegations = delegations or {}
        for i, (word, name, view, limit, error, remaining) in enumerate(cases):
            lines.extend([
                f"q{i} is request (({name}, 4096), linked {word})",
                f"slot{i} is plan (({current}, status (flags {word})), slot-for q{i})",
                f"start{i} is begin ((home, q{i}), (opening slot{i}, at 1))",
                f"prepared{i} is ready (start{i}, (ignored, {view}))",
                f"result{i} is resolve-link (prepared{i}, {limit})",
                f"target{i} is target-of result{i}",
                f"access{i} is access (target{i}, offered? (inputs target{i}))",
                f"choice{i} is result-of (access{i}, errors-for-open)",
                f"done{i} is finish (({current}, slot{i}, nothing), (choice{i}, codes))",
            ])
            fields.extend([f"needed start{i}", f"remaining result{i}", f"number done{i}",
                           f"selected-id access{i}", f"entry (state done{i}, 0)"])
            expected.extend(["None", str(remaining), "None" if error is None else f"Some {-error}",
                             "None", "Some (0, 1, 1, true)"])
            fields.append(f"handoff result{i}")
            expected.append(display(delegations.get(i)))
            if i in delegations:
                # Even an unsolicited matching receipt must not commit a slot.
                lines.append(
                    f"extra{i} is finish (({current}, slot{i}, report (Some (2, 1))), (choice{i}, codes))"
                )
                fields.extend([f"number extra{i}", f"ref (state extra{i}, 1)",
                               f"answer (allocate (state done{i}, (false, 0)))"])
                expected.extend(["None", "None", "Assigned (1, 2, 1)"])
        for i, observation in observations:
            fields.append(f"access{i}")
            expected.append(observation)
        self.compare_open(setup + "\n".join(lines) + "\n" + answers(*fields) + "\n", expected)

    def test_order(self):
        self.compare_paths([
            (NOFOLLOW | DIRECTORY, "plain", "mounted", "budget", 20, 40),
            (NOFOLLOW | 1, "plain", "mounted", "budget", 40, 40),
            (NOFOLLOW | DIRECTORY | 2, "plain", "mounted", "budget", 20, 40),
            (1, "plain", "mounted", "budget", 21, 39),
            (NOFOLLOW | 2, "property", "mounted", "budget", 30, 39),
        ], f"""
plain is path append 0
suffix : List Int is {display(b"/zero")}
property is (path concat suffix) append 0
""")

    def test_budget(self):
        self.compare_paths([
            (NOFOLLOW, "plain", "mounted", "0", 40, 0),
            (NOFOLLOW | DIRECTORY, "plain", "mounted", "0", 20, 0),
            (DIRECTORY, "plain", "mounted", "0", 40, 0),
            (NOFOLLOW | DIRECTORY, "trailing", "mounted", "0", 40, 0),
            (NOFOLLOW, "child", "mounted", "1", 2, 0),
        ], f"""
plain is path append 0
trailing is (path concat slash) append 0
missing : List Int is {display(b"/missing")}
child is (path concat missing) append 0
""")

    def test_views(self):
        # The same names and IDs cannot establish snapshot identity.
        self.compare_paths([
            (NOFOLLOW, "plain", "other", "budget", None, 40),
            (NOFOLLOW, "plain", "shorter", "budget", None, 40),
            (NOFOLLOW, "plain", "invalid", "budget", None, 40),
            (NOFOLLOW, "plain", "unpublished", "budget", None, 40),
        ], """
plain is path append 0
changed is mount (objects (1, true), 7)
other-tree is validate (combine ((changed, 18, 19), subtree), 255)
other is bind (other-tree, binding)
limited is validate (combine ((prefix, 18, 19), subtree), 254)
shorter is bind (limited, binding)
invalid is bind (system, publish (7, Some 102))
unpublished is bind (system, publish (7, absent))
""", observations=[
            (0, "WalkResult UnavailableTree"),
            (1, "WalkResult UnavailableTree"),
            (2, "WalkResult UnavailableTree"),
            (3, f"WalkResult ExternalPath (7, {display(KEY)})"),
        ], delegations={3: Some((7, Some(KEY), 2, False, False, False, 40))})

    def test_delegation(self):
        suffix = b"item//../device-tree"
        self.compare_paths([
            (DIRECTORY | CLOEXEC, "proc", "mounted", "budget", None, 40),
            (NOFOLLOW | DIRECTORY | 2, "other", "mounted", "budget", None, 39),
            (0, "other", "mounted", "1", None, 0),
            (1, "other", "mounted", "0", 40, 0),
        ], f"""
directory : List Int is {display(b"/proc/")}
proc is directory append 0
tail : List Int is {display(b"/../../../../tmp/" + suffix)}
other is (path concat tail) append 0
""", observations=[
            (0, "WalkResult ExternalDirectory 7"),
            (1, f"WalkResult ExternalPath (6, {display(suffix)})"),
            (2, f"WalkResult ExternalPath (6, {display(suffix)})"),
            (3, "WalkResult LinkLimit"),
        ], delegations={
            0: Some((7, None, 2, False, True, True, 40)),
            1: Some((6, Some(suffix), 2, True, True, False, 39)),
            2: Some((6, Some(suffix), 2, False, False, True, 0)),
        })

    def test_priority(self):
        setup = ["t1 is live"]
        for i in range(1, 16):
            setup.append(f"t{i+1} is table (allocate (t{i}, (false, 0)))")
        setup.extend(["full is t16", "relative is key append 0", "invalid is bind (attached, binding)"])
        self.compare_paths([
            (0x200000 | NOFOLLOW, "key", "invalid", "budget", None, 40),
            (NOFOLLOW, "key", "invalid", "budget", 14, 40),
            (NOFOLLOW, "relative", "invalid", "budget", 24, 40),
        ], "\n".join(setup) + "\n", current="full")

    def test_relative(self):
        # The external directory owner reports procfs on the original slot.
        # A stale serial and a proposal for a previously absent slot differ.
        self.compare_open(f"""
select-base is vfs descriptors slots-base-reference
word is {HIGH | NOFOLLOW}
q is request ((key append 0, 4096), linked word)
slot is plan ((live, status (flags word)), slot-for q)
a is begin ((home, q), (opening slot, at {HIGH}))
asked is needed a
pair is select-base (live, asked)
confirmed is confirm ((live, asked), (pair, Some 7))
stale is confirm ((live, asked), (Some (1, 2), Some 7))
b is begin ((home, q), (opening slot, at 1))
missing is confirm ((live, needed b), (no-ref, absent))
c is begin ((home, q), (opening slot, ordinary ()))
good is ready (a, (confirmed, mounted))
bad is ready (a, (stale, mounted))
gone is ready (b, (missing, mounted))
local is ready (c, (ignored, mounted))
""" + self.refusals(["good", "bad", "gone", "local"]) + """
(
  asked, pair, needed b, needed c, number d0, number d1, number d2, number d3,
  ref (state d0, 0), ref (state d1, 1)
)
""", ["Some 0", "Some (1, 1)", "Some 1", "None", "Some -40", "None",
      "Some -9", "Some -2", "Some (1, 1)", "None"])

    @staticmethod
    def refusals(plans):
        return "".join(f"""
t{i} is target-of (resolve-link ({name}, budget))
a{i} is access (t{i}, offered? (inputs t{i}))
o{i} is result-of (a{i}, errors-for-open)
d{i} is finish ((live, slot, nothing), (o{i}, codes))
""" for i, name in enumerate(plans))

    def test_directory(self):
        # Both spellings select the same measured listing. NOFOLLOW
        # on the slash form still survives as a shared status flag.
        modules = [FIRMWARE, BOOT, POLICY, ADAPTER, TABLE, CURSOR, ENCODER, IDENTITIES, TREE, FLAGS]
        self.compare_open(OPEN_DIRECTORY + f"""
handoff is vfs namespace namespace-open-delegation
plain is request ((path append 0, 4096), linked {DIRECTORY})
proposal is plan ((live, status (flags {DIRECTORY})), slot-for plain)
b is begin ((home, plain), (opening proposal, ordinary ()))
other is ready (b, (ignored, mounted))
followed is target-of (resolve-link (other, budget))
also is access (followed, offered? (inputs followed))
(
  remaining result, number done, entry (after, 1), status-of (after, 1),
  dir-reply first, normalized, entries (listing also), handoff result
)
""", ["39", "Some 1", "Some (1, 2, 1, false)", f"Some {32768 | NOFOLLOW | DIRECTORY}",
      "DirectoryRead Advanced (RecordSpan (0, 2, 48), 2)",
      display(Some(BASE_ROWS)), display(Some(BASE_ROWS)), "None"], modules)

    def test_openat_property(self):
        # Resolve the next name using the acquired directory and its real
        # listing. Reading the property cannot rewind that directory.
        modules = [FIRMWARE, BOOT, POLICY, ADAPTER, TABLE, CURSOR, ENCODER,
                   IDENTITIES, FILE, TREE, FLAGS]
        self.compare_open(OPEN_DIRECTORY + FILE_OWNER + f"""
select-base is vfs descriptors slots-base-reference
observe is vfs directory directory-observe-slot
identity is linux boot-namespace boot-directory-object
indexed is vfs firmware-identities indexed-member
name : List Int is {display(b"zero")}
mode is {NOFOLLOW}
relative is request ((name append 0, 4096), linked mode)
p is plan ((after, status (flags mode)), slot-for relative)
step is begin ((home, relative), (opening p, at {HIGH | 1}))
asked is needed step
pair is select-base (after, asked)
cursor is dir-state first
object is identity (observe (cursor, (pair, sized normalized)))
response is confirm ((after, asked), (pair, object))
next is ready (step, (response, mounted))
resolved is resolve-link (next, budget)
local is target-of resolved
readable is access (local, offered? (inputs local))
member is indexed (index, metadata readable)
handle is (selected-id readable, maximum, 256)
file is open-file (handle, backing (readable, member))
acquisition is report (acquired file)
out is result-of (readable, errors-for-open)
completed is finish ((after, p, acquisition), (out, codes))
last is state completed
byte is read-file (owner file, (ref (last, 2), 1, Some 1))
more is read-dir (cursor, (ref (last, 1), (24, 24, true)))
(
  number done, asked, pair, object, remaining resolved, number completed,
  entry (last, 2), reply byte, dir-reply more
)
""", ["Some 1", "Some 1", "Some (2, 1)", "Some 101", "40", "Some 2",
      "Some (2, 3, 1, false)", data(0, bytes(1), 1),
      "DirectoryRead Advanced (RecordSpan (2, 3, 24), 3)"], modules)


if __name__ == "__main__":
    unittest.main()
