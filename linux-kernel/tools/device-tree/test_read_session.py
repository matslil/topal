"""TK-DEC-859. One ordered read with fixed, synthetic observations."""

import unittest

from published_directory import PublishedComparison
from test_block_read import BLOCK, DRIVERS, SECTORS, TRANSPORT, VIRTIO
from test_device_tree import Some, display


START = """
installed is Some ((7, 3, 25165824, 512, 512), (42, 256, 4096, 254, 513), (9, 31, 32, 33))
region is (7, 3, 1048576, 2097152, 512, 512)
selection is Some (region, (7, 2048, 1, 1))
access is (installed, selection)
port is transport virtio-block open-installed-port (installed, (0, 0))
block is drivers block-read selected-read selection
"""

ADMIT = """
open-session is transport virtio-block read-session
poll-session is transport virtio-block session-poll
step-session is transport virtio-block session-return
hold-session is transport virtio-block session-handoff
next-session : Function is { (state, buffers, publish, notice, collect) } state
need : Function is { (state, buffers, publish, notice, collect) } buffers
publication : Function is { (state, buffers, publish, notice, collect) } publish
notification : Function is { (state, buffers, publish, notice, collect) } notice
collection : Function is { (state, buffers, publish, notice, collect) } collect
provide is transport virtio-block buffer-supply
supplied is transport virtio-block session-supply
published-field is transport virtio-block session-publication
channel is transport virtio-block handoff-port
phase is transport virtio-block port-phase
active-session is open-session (port, access)
first-turn is poll-session (active-session, access)
labels is provide (installed, (need first-turn, 34, 35))
supplied-session is step-session ((next-session first-turn, supplied labels), access)
building is poll-session (supplied-session, access)
"""

WITHDRAW = """
absent : Optional ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)) is None
declined is open-session (port, (installed, absent))
changed is Some ((7, 3, 25165824, 512, 512), (42, 256, 4096, 254, 513), (9, 31, 32, 38))
larger is (installed, Some (region, (7, 2048, 1, 2)))
withdrawn is poll-session (supplied-session, (changed, selection))
receipt is published-field (publication building, true)
lost is step-session ((next-session building, receipt), larger)
late is step-session ((next-session withdrawn, receipt), access)
drain is transport virtio-block port-drain
release is transport virtio-block installed-release
"""

# One 512-byte block. Byte 98 is requested. Neither its neighbour
# nor the device status belongs in the response.
PUBLISH = """
turns is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 24))
published-session is turns fold supplied-session { state, i } step-session ((state, published-field (publication (poll-session (state, access)), true)), access)
flags-turn is poll-session (published-session, access)
flags is notification flags-turn
suppressed : List Int is Entry (1, Entry (0, Empty))
notice-reply is transport virtio-block session-notice (flags, suppressed, true)
sent-session is step-session ((next-session flags-turn, notice-reply), access)
signal-turn is poll-session (sent-session, access)
signal-reply is transport virtio-block session-signal (collection signal-turn, Some (true, true))
joint-session is step-session ((next-session signal-turn, signal-reply), access)
review-turn is poll-session (joint-session, access)
review-request is transport virtio-block recheck-request (collection review-turn)
review-reply is transport virtio-block session-configuration (collection review-turn, review-request)
receiving0 is step-session ((next-session review-turn, review-reply), access)
"""


COLLECT = """
# Control, used index, head, length, table, available, header,
# reply and rearm. The four-byte little-endian length is 513.
collected-field is transport virtio-block session-collection
no-bytes : List Int is Empty
used-index : List Int is Entry (1, Entry (0, Empty))
zero-head : List Int is Entry (0, Entry (0, Entry (0, Entry (0, Empty))))
length-word : List Int is Entry (1, Entry (2, Entry (0, Entry (0, Empty))))
empty-fields : List List Int is Empty
used-fields is ((empty-fields append no-bytes) append used-index) append zero-head
seen-fields is ((used-fields append length-word) append no-bytes) append no-bytes
all-fields is ((seen-fields append no-bytes) append no-bytes) append no-bytes
receiving9 is all-fields fold receiving0 { state, data } step-session ((state, collected-field (collection (poll-session (state, access)), data, true)), access)
"""
BEFORE_COPY = PUBLISH + COLLECT + SECTORS + """
copy-turn is poll-session (receiving9, access)
pair-bytes : List Int is Entry (98, Entry (99, Empty))
payload is pair-bytes concat (bytes8 select-index (0 .. 510))
copied-field is collected-field (collection copy-turn, payload append 0, true)
"""
REPLY = BEFORE_COPY + """
completed-session is step-session ((next-session copy-turn, copied-field), access)
session-answer is hold-session completed-session
"""


class ReadSession(PublishedComparison):
    show_stages = True

    def compare_session(self, setup, cases):
        calls, expected = zip(*cases, strict=True)
        body = START + ADMIT + setup + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, DRIVERS + TRANSPORT, [BLOCK, VIRTIO],
                          "(" + ", ".join(expected) + ")", check_file=True, separate_libraries=True)

    def test_owner(self):
        token, key = (7, 3, 42, 1), (7, 3, 7, 2052, 1)
        buffers = "RequestBuffers " + display((token, 9, key, (16, 8), (513, 1)))
        obligation = display(Some((token, key)))
        self.compare_session(WITHDRAW, [
            ("drivers block-read block-request block", "Some (7, 3, 7, 1050624, 512)"),
            ("phase (transport virtio-block session-refused declined)", "Idle"),
            ("phase (transport virtio-block session-refused active-session)", "Unavailable"),
            ("need first-turn", buffers),
            ("(publication first-turn, notification first-turn, collection first-turn)",
             "(NoWork, NoNotice, NoWork)"),
            ("publication building", "Perform ((7, 3, 42, 1), (7, 3, 7, 2052, 1), (9, 31, 32, 33), "
             "34, 35, 0, ConfirmOwnership)"),
            ("(need building, notification building, collection building)", "(NoBuffers, NoNotice, NoWork)"),
            ("(need withdrawn, publication withdrawn, notification withdrawn, collection withdrawn)",
             "(NoBuffers, NoWork, NoNotice, NoWork)"),
            ("phase (channel (hold-session supplied-session))", "Unavailable"),
            ("drain (channel (hold-session late))", obligation),
            ("drain (channel (hold-session lost))", obligation),
            ("phase (channel (release (hold-session late, larger)))", "Unavailable"),
        ])

    def test_reply(self):
        answer = Some(((7, 3, 1048576, 2097152, 512, 512), 7, 2048, 1, b"b"))
        self.compare_session(REPLY + """
reported is transport virtio-block handoff-report
released is transport virtio-block installed-release
accepted is released (session-answer, access)
delivery is reported accepted
wrong is released (session-answer, (installed, Some (region, (7, 2048, 1, 2))))
early is reported (hold-session (next-session copy-turn))
error-field is collected-field (collection copy-turn, payload append 1, true)
failed is step-session ((next-session copy-turn, error-field), access)
failure is released (hold-session failed, access)
error-report is reported failure
""", [
            ("drivers block-read block-request block", "Some (7, 3, 7, 1050624, 512)"),
            ("flags", "ReadSuppression ((7, 3, 42, 1), 9, 33, 0, 2)"),
            ("review-request", "Some ((7, 3, 42, 1), (9, 31, 32, 33), (0, 34, 35, 1), true)"),
            ("collection copy-turn", "Perform ((7, 3, 42, 1), (7, 3, 7, 2052, 1), "
             "(9, 31, 32, 33), 34, 35, 11, CopyReply (35, 513))"),
            ("(early waiting, early delivered)", "(true, None)"),
            ("delivery delivered", display(answer)),
            ("phase (channel accepted)", "Idle"),
            ("phase (channel wrong)", "Unavailable"),
            ("(error-report waiting, error-report delivered)", "(false, None)"),
            ("phase (channel failure)", "Idle"),
        ])


if __name__ == "__main__":
    unittest.main()
