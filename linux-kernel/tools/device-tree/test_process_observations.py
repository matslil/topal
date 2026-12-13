"""TK-LINUX-PROCESS-OBSERVATION-001. Fixed scalar values in hosted Topal."""

import unittest

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import Some, display


ROOT = KERNEL / "kernel"
PROJECTION = ROOT / "policy/process-observations.t"
ALLOCATOR = ROOT / "policy/structured-process-identity.t"
HISTORY = ROOT / "support/identity-history.t"
CURSOR = ROOT / "support/process-identity.t"
POLICY = "use library policy (version is v0.1)\n"
SUPPORT = "use library support (version is v0.1)\n"
SNAPSHOTS = """
observe is policy process-observations retained-ids
missing : Optional Int is None
parent is (active is Some 1, live-child is missing)
parked is (active is Some 1, live-child is Some 42)
child is (active is Some 42, live-child is Some 42)
gone is (active is missing, live-child is missing)
stale is (active is Some 42, live-child is Some 43)
"""
INITIAL = Some((1, 1, 0))
CHILD = Some((42, 42, 1))


class ProcessObservations(PublishedComparison):
    def projection(self, source, expected):
        self.compare_text(SNAPSHOTS + source, POLICY, [PROJECTION],
                          display(expected), check_file=True)

    def test_selected_process(self):
        # The same immutable snapshots are reusable in either order.
        self.projection("""
first is (active is Some 2, live-child is Some 2)
last is (active is Some 2147483647, live-child is Some 2147483647)
(
  observe parent, observe first, observe parked, observe child,
  observe parked, observe child, observe last, observe parent, observe gone
)
""", (INITIAL, Some((2, 2, 1)), INITIAL, CHILD, INITIAL, CHILD,
      Some((2147483647, 2147483647, 1)), INITIAL, None))

    def test_incomplete_or_inconsistent(self):
        self.projection("""
attempt is fn (pid : Int, live : Optional Int) -> Optional (Int, Int, Int)
  observe (active is Some pid, live-child is live)

(
  observe gone, observe stale, attempt (42, missing),
  observe (active is missing, live-child is Some 42),
  attempt (0, missing), attempt ((-1), Some 42), attempt (0, Some 0),
  attempt (1, Some 1), attempt (1, Some 0), attempt (1, Some (-1)),
  attempt (2147483648, Some 2147483648), attempt (1, Some 2147483648),
  observe child, observe parent
)
""", (None,) * 12 + (CHILD, INITIAL))

    def test_creation_cursor_is_not_the_active_pid(self):
        # TOPAL-SYSTEMS-STRUCTURED-PROCESS-IDENTITY-001. Only admitted
        # inputs. The last result is exhausted and must never be advanced.
        source = SNAPSHOTS + """
allocate is policy structured-process-identity process-identity
start is support process-identity selected
increment is support identity-history following

snapshot is fn (pid : Int, live : Int) -> Optional (Int, Int, Int)
  observe (active is Some pid, live-child is Some live)

facts is fn ((count : Nat, wrapped : Boolean, cursor : Nat)) -> Record (history : Record (creations : Nat, wrapped : Boolean), next : Nat)
  (history is (creations is count, wrapped is wrapped), next is cursor)

initial is facts (0, false, 0)
created is allocate initial
created-state is created state
created-history is created-state history
control is increment (initial history, start (initial next))
before-wrap is facts (2147483645, false, 2147483647)
boundary is allocate before-wrap
boundary-state is boundary state
boundary-history is boundary-state history
again is allocate boundary-state
again-state is again state
again-history is again-state history
wide is allocate (facts (4294967295, true, 5))
full is allocate (facts (18446744073709551614, true, 16))
wide-state is wide state
wide-history is wide-state history
full-state is full state
full-history is full-state history
(
  created allocated, created-state next, created-history creations, created-history wrapped,
  control creations, control wrapped,
  snapshot (created allocated, created allocated), snapshot (created-state next, created allocated),
  boundary allocated, boundary-state next, boundary-history creations, boundary-history wrapped,
  snapshot (boundary allocated, boundary allocated), snapshot (boundary-state next, boundary allocated),
  snapshot (1, boundary allocated), observe parent,
  again allocated, again-state next, again-history creations, again-history wrapped,
  snapshot (again allocated, again allocated), snapshot (boundary allocated, again allocated),
  wide allocated, wide-state next, wide-history creations, wide-history wrapped,
  full allocated, full-state next, full-history creations, full-history wrapped,
  observe gone
)
"""
        two = Some((2, 2, 1))
        end = Some((2147483647, 2147483647, 1))
        expected = (
            2, 3, 1, False, 1, False, two, None,
            2147483647, 2, 2147483646, True, end, None, INITIAL, INITIAL,
            2, 3, 2147483647, True, two, None,
            5, 6, 1 << 32, True, 16, 17, (1 << 64) - 1, True, None,
        )
        self.compare_text(source, POLICY + SUPPORT, [PROJECTION, ALLOCATOR, HISTORY, CURSOR],
                          display(expected), check_file=True)


if __name__ == "__main__":
    unittest.main()
