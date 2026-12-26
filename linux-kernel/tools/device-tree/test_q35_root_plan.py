"""TK-X64-Q35-ROOT-001. One root assignment on a synthetic queue."""

import unittest

from test_block_read import BLOCK, BOARD, DRIVERS, PROFILE, TRANSPORT, VIRTIO
from test_block_tickets import TICKETS
from test_device_tree import Some, display
from test_gpt import GptComparison
from test_virtio_message import field
from test_virtio_port import INQUIRY
from test_virtio_root import DISK, PARTITION


SESSION = (7, 3, 25165824, 512, 512)
REQUEST = (7, 3, 55, 74, 90)
SCAN = display(Some((DISK, 1, 56, 74, 1024)))
PROBE_TEMPLATE = """
session is {session}
address is (0, 3, 0)
source is (Some session, address)
proposal is {request}
reserve is drivers block-tickets reserve-on-device
assignment is reserve ((7, 3, 55, 90), Some proposal)
begin is board q35-root root-probe
choose is board q35-root root-inquiry
identify is transport virtio-block selected-identity
inspect is transport virtio-block port-frame
phase is transport virtio-block port-phase
open is transport virtio-block open-port
port is open (Some (session, (42, 256, 4096, 254, 513)), (0, 0))
grant is (proposal, assignment receipt, 1024)
probe is begin (source, grant)
selection is choose probe
order is identify (port, selection)
"""
PROBE = PROBE_TEMPLATE.format(session=display(SESSION), request=display(REQUEST))
REPLY = field("name", b"topal-root".ljust(20, b"\0")) + """
submit is transport virtio-block port-posted
used is transport virtio-block port-used
copy is transport virtio-block port-reclaimed
observation is transport virtio-block selected-identity-reply
release is transport virtio-block port-consumed
bind is board q35-root root-plan
scan is board q35-root root-discovery
tag is (7, 3, 42, 1)
posted is submit (order, (tag, (0, 1, 0), (0, 4096, 20)))
seen is used (posted, (tag, 1, Some (0, 0, 21)))
reclaimed is copy (seen, (tag, name append 0))
answer is observation (reclaimed, selection)
bound is bind (probe, answer)
port1 is release (reclaimed, tag)
"""
PUBLISH = """
select-source is board q35-root root-table-source
publish is board q35-root root-selection
active is (bound, Some session)
"""


class Q35RootPlan(GptComparison):
    def compare_plan(self, cases, setup):
        # Select the partition validator's block arithmetic explicitly.
        control = ("drivers block-read block-range? (0, 25165824, 25165824)", "true")
        calls, expected = zip(control, *cases, strict=True)
        body = PROBE + setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, PROFILE + DRIVERS + TRANSPORT, [BOARD, BLOCK, TICKETS, VIRTIO],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_identity(self):
        self.compare_plan([
            ("assignment remaining", display((7, 3, 74, 90))),
            ("selection", display(Some((SESSION, 55)))),
            ("inspect order", INQUIRY),
            ("phase port1", "Idle"),
            ("answer", display(Some((SESSION, (7, 3, 55, b"topal-root"))))),
            ("scan bound", SCAN),
            ("scan (bind (probe, observation (seen, selection)))", "None"),
            ("scan (bind (probe, Some (session, (7, 3, 56, label))))", "None"),
            ("scan (bind (probe, Some (session, (7, 3, 55, label append 45))))", "None"),
        ], REPLY + "label is name select-index (0 .. 10)\n")

    def test_assignment(self):
        cases = []
        for i in range(len(REQUEST)):
            different = list(REQUEST)
            different[i] += 1
            cases.append((f"choose (begin (source, (proposal, Some {display(tuple(different))}, 1024)))",
                          "None"))
        for proposal in [(7, 3, 0, 74, 90), (7, 3, 55, 62, 90), (7, 3, 55, 91, 90),
                         (8, 3, 55, 74, 90), (7, 4, 55, 74, 90)]:
            row = display(proposal)
            cases.append((f"choose (begin (source, ({row}, Some {row}, 1024)))", "None"))
        self.compare_plan(cases + [
            ("choose (begin (source, (proposal, refused receipt, 1024)))", "None"),
            ("choose (begin (source, (proposal, assignment receipt, 1023)))", "None"),
            ("choose (begin (source, (minimum, Some minimum, 1024)))", display(Some((SESSION, 55)))),
        ], """
refused is reserve (assignment remaining, Some proposal)
minimum is (7, 3, 55, 63, 63)
""")

    def test_session(self):
        cases = []
        for i, value in enumerate((8, 4, 25165823, 1024, 1024)):
            different = list(SESSION)
            different[i] = value
            selected = f"Some ({display(tuple(different))}, 55)"
            cases.append((f"phase (identify (port, {selected}))", "Idle"))
            cases.append((f"observation (reclaimed, {selected})", "None"))
        self.compare_plan(cases + [
            ("choose (begin ((absent, address), grant))", "None"),
            ("choose (begin ((Some session, (0, 6, 0)), grant))", "None"),
            ("choose (begin ((Some wide, address), grant))", "None"),
            ("phase (identify (port, missing))", "Idle"),
            ("phase (identify (posted, selection))", "Posted"),
            ("observation (reclaimed, missing)", "None"),
            ("observation (reclaimed, Some (session, 56))", "None"),
            ("observation (port1, selection)", "None"),
            ("scan (bind (changed, answer))", "None"),
        ], REPLY + """
absent : Optional (Int, Int, Int, Int, Int) is None
wide is (7, 3, 25165824, 4096, 4096)
changed is begin ((Some (7, 3, 25165824, 512, 1024), address), grant)
missing : Optional ((Int, Int, Int, Int, Int), Int) is None
""")

    def test_return(self):
        location = (7, 3, 6144, 4096)
        partition = (DISK, 1, location)
        grant = (56, 59, 74, 1024)
        cases = []
        for limits in [(55, 59, 74, 1024), (56, 58, 74, 1024), (56, 75, 74, 1024),
                       (56, 59, 90, 1024), (56, 59, 74, 2048)]:
            cases.append((f"publish (active, {display(Some((partition, limits)))})", "None"))
        for altered in [(DISK, 2, location), (DISK, 1, (7, 4, 6144, 4096)),
                        (DISK, 1, (7, 3, 25165823, 2)), ((*DISK[:-1], 1024), 1, location)]:
            cases.append((f"publish (active, {display(Some((altered, grant)))})", "None"))
        self.compare_plan(cases + [
            ("select-source active", display((Some(DISK), 1))),
            ("select-source stale", "(None, 1)"),
            ("publish (stale, result)", "None"),
            ("publish ((bound, absent), result)", "None"),
            ("publish (active, result)", display(Some((PARTITION, 59, 74, 1024)))),
        ], REPLY + PUBLISH + f"""
result is {display(Some((partition, grant)))}
absent : Optional (Int, Int, Int, Int, Int) is None
stale is (bound, Some (7, 3, 25165824, 512, 1024))
""")


if __name__ == "__main__":
    unittest.main()
