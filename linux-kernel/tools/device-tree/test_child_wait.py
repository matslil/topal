"""TK-LINUX-CHILD-WAIT-001. Synthetic relationships and receipts only."""

import unittest

from published_directory import LINUX_LIBRARY, PublishedComparison
from test_compiled_policy import KERNEL


ROOT = KERNEL / "kernel"
PLAN = ROOT / "policy/child-wait.t"
ADAPTER = ROOT / "arch/x86_64/linux/wait4.t"
SELECTOR = ROOT / "arch/x86_64/policy/static-linux-dispatch-v6.t"
PREDICATE = ROOT / "support/syscall.t"
POLICY = "use library policy (version is v0.1)\n"
SUPPORT = "use library support (version is v0.1)\n"
STATES = """
plan is policy child-wait plan-child-wait
absent : Optional Int is None
vacant : Optional (Int, Int, Optional Int) is None
running is Some (42, 7, absent)
exited is Some (42, 7, Some 37)
parent is (active is Some 1, child is running)
child is (active is Some 42, child is running)
done is (active is Some 1, child is exited)
alone is (active is Some 1, child is vacant)
"""
CALLS = """
wait is linux wait4 wait-once
reply is linux wait4 wait-reply
retained is linux wait4 wait-child
choose is policy static-linux-dispatch-v6 select-operation
matches is support syscall matches-selector?
request is fn ((number : Int, selector : Int, status : Int, options : Int, usage : Int)) -> Record (number : Int, selector : Int, status : Int, options : Int, usage : Int)
  (number is number, selector is selector, status is status, options is options, usage is usage)

missing : Optional (Int, Int, Int, Int, (Int, Int, Int, Int)) is None
unknown is (generation is 9, writable is absent, receipt is missing)
short is (generation is 9, writable is Some 3, receipt is missing)
ready is (generation is 9, writable is Some 4, receipt is missing)
exact is (generation is 9, writable is Some 4, receipt is Some (42, 7, 9, 8, (0, 37, 0, 0)))
blocking is request (61, 4294967295, 8, 0, 0)
polling is request (61, 0, 8, 1, 0)
no-status is request (61, 42, 0, 0, 0)
"""
RETAINED = "Some (42, 7, Some 37)"
OFFER = "StatusOffer (42, 7, 9, 8, (0, 37, 0, 0))"


class ChildWait(PublishedComparison):
    def plans(self, calls, expected):
        self.assertEqual(len(calls), len(expected))
        body = STATES + "(\n  " + ",\n  ".join(calls) + "\n)\n"
        self.compare_text(body, POLICY, [PLAN],
                          "(" + ", ".join(expected) + ")", check_file=True)

    def test_owner_and_selection(self):
        self.plans([
            "plan (alone, (absent, true))", "plan (child, (Some 42, false))",
            "plan (child, (absent, true))", "plan (parent, (Some 1, false))",
            "plan (parent, (Some 42, true))", "plan (parent, (absent, false))",
            "plan (done, (Some 43, false))", "plan (done, (Some 42, false))",
            "plan (done, (absent, true))",
        ], ["NoMatchingChild"] * 4 + [
            "ChildRunning", "ParkForChild (42, 7)", "NoMatchingChild",
            "CollectChild (42, 7, 37)", "CollectChild (42, 7, 37)",
        ])

    def test_relationship_limits(self):
        cases = [
            ("absent", "vacant"), ("absent", "running"), ("Some 42", "vacant"),
            ("Some 42", "exited"), ("Some 43", "running"),
            ("Some 1", "Some (1, 7, absent)"), ("Some 1", "Some (2147483648, 7, absent)"),
            ("Some 1", "Some (42, 0, absent)"), ("Some 1", "Some (42, (-1), Some 37)"),
            ("Some 1", "Some (42, 7, Some (-1))"), ("Some 1", "Some (42, 7, Some 256)"),
            ("Some 1", "Some (2, 1, Some 0)"), ("Some 1", "Some (2147483647, 8, Some 255)"),
        ]
        self.plans([
            f"plan ((active is {active}, child is {relationship}), (absent, false))"
            for active, relationship in cases
        ], ["InvalidWaitState"] * 11 + [
            "CollectChild (2, 1, 0)", "CollectChild (2147483647, 8, 255)",
        ])


    def compare_wait(self, bindings, calls, expected):
        controls = ["matches (61, 61)", "choose 61", "plan (parent, (absent, true))"]
        self.assertEqual(len(calls), len(expected))
        body = STATES + CALLS + bindings + "(\n  " + ",\n  ".join(controls + calls) + "\n)\n"
        result = ["true", "Wait", "ChildRunning"] + expected
        self.compare_text(body, LINUX_LIBRARY + POLICY + SUPPORT,
                          [ADAPTER, PLAN, SELECTOR, PREDICATE],
                          "(" + ", ".join(result) + ")", check_file=True)

    def test_retry_and_second_wait(self):
        self.compare_wait("""
failed is wait (done, (blocking, short))
restored is (active is Some 1, child is retained failed)
copy is wait (restored, (blocking, ready))
offered is (active is Some 1, child is retained copy)
success is wait (offered, (blocking, exact))
collected is (active is Some 1, child is retained success)
again is wait (collected, (polling, unknown))
""", [
            "reply failed", "retained failed", "reply copy", "retained copy",
            "reply success", "retained success", "reply again", "retained again",
        ], [
            "WaitNumber -14", RETAINED, OFFER, RETAINED,
            "ChildReaped 42", "None", "WaitNumber -10", "None",
        ])

    def transitions(self, cases, extra=""):
        # Verify the retained relationship alongside every reply, including
        # errors. Each call starts from a fixed, independent snapshot.
        bindings, calls, expected = [extra], [], []
        for i, (state, request, evidence, result, after) in enumerate(cases):
            name = f"result{i}"
            bindings.append(f"{name} is wait ({state}, ({request}, {evidence}))\n")
            calls.extend([f"reply {name}", f"retained {name}"])
            expected.extend([result, after])
        self.compare_wait("".join(bindings), calls, expected)

    def test_live_and_null_output(self):
        live = "Some (42, 7, None)"
        self.transitions([
            ("parent", "blocking", "short", "WaitPark (42, 7)", live),
            ("parent", "polling", "unknown", "WaitNumber 0", live),
            ("parent", "no-status", "unknown", "WaitPark (42, 7)", live),
            ("child", "blocking", "ready", "WaitNumber -10", live),
            ("alone", "polling", "ready", "WaitNumber -10", "None"),
            ("done", "polling", "ready", OFFER, RETAINED),
            ("done", "no-status", "unknown", "ChildReaped 42", "None"),
            ("done", "blocking", "unknown", "UnconfirmedWait", RETAINED),
        ])

    def test_words_and_error_priority(self):
        upper = 1 << 32
        invalid = 1 << 64
        cases = [
            ((upper + 61, upper + 42, 8, upper, 0), OFFER),
            ((61, invalid - 1, 8, upper + 1, 0), OFFER),
            ((61, upper, upper, 0, 0), f"StatusOffer (42, 7, 9, {upper}, (0, 37, 0, 0))"),
            ((61, 43, 8, 2, upper), "WaitNumber -22"),
            ((61, 43, 8, 1, upper), "WaitNumber -38"),
            ((61, 43, 8, 0, 0), "WaitNumber -10"),
            ((61, upper - 42, 8, 0, 0), "WaitNumber -10"),
            # This narrower profile does not implement Linux group waits.
            ((61, 1 << 31, 8, 0, 0), "WaitNumber -10"),
            ((60, 42, 0, 0, 0), "DifferentOperation"),
            ((62, 42, 0, 0, 0), "DifferentOperation"),
            (((1 << 30) + 61, 42, 0, 0, 0), "DifferentOperation"),
        ]
        self.transitions([
            ("done", f"request {args}", "ready", result, RETAINED)
            for args, result in cases
        ])

    def test_invalid_word_or_extent(self):
        cases = []
        for index in range(5):
            words = [61, 42, 8, 0, 0]
            words[index] += 1 << 64
            cases.append(("done", f"request {tuple(words)}", "ready", "UnconfirmedWait", RETAINED))
        cases.append(("done", "request (61, (-1), 8, 0, 0)", "ready", "UnconfirmedWait", RETAINED))
        for generation, size in [(0, 4), (9, "(-1)"), (9, 1 << 64)]:
            facts = f"(generation is {generation}, writable is Some {size}, receipt is missing)"
            cases.append(("done", "blocking", facts, "UnconfirmedWait", RETAINED))
        self.transitions(cases)

    def test_receipt_must_match_each_field(self):
        cases = []
        for index in range(8):
            fields = [42, 7, 9, 8, 0, 37, 0, 0]
            fields[index] += 1
            receipt = (*fields[:4], tuple(fields[4:]))
            facts = f"(generation is 9, writable is Some 4, receipt is Some {receipt})"
            cases.append(("done", "blocking", facts, "UnconfirmedWait", RETAINED))
        cases.append(("done", "polling", "exact", "ChildReaped 42", "None"))
        self.transitions(cases)

    def test_reuse_and_contradictory_receipts(self):
        self.transitions([
            ("second", "blocking", "exact", "UnconfirmedWait", "Some (42, 8, Some 37)"),
            ("done", "blocking", "later", "UnconfirmedWait", RETAINED),
            ("done", "blocking", "too-short", "UnconfirmedWait", RETAINED),
            ("done", "no-status", "exact", "UnconfirmedWait", RETAINED),
            ("parent", "blocking", "exact", "UnconfirmedWait", "Some (42, 7, None)"),
            ("alone", "blocking", "exact", "UnconfirmedWait", "None"),
            ("done", "blocking", "exact", "ChildReaped 42", "None"),
        ], """
second is (active is Some 1, child is Some (42, 8, Some 37))
later is (generation is 10, writable is Some 4, receipt is exact receipt)
too-short is (generation is 9, writable is Some 3, receipt is exact receipt)
""")

    def test_exit_byte_extremes(self):
        cases = []
        for code in (0, 1, 128, 255):
            state = f"(active is Some 1, child is Some (42, 7, Some {code}))"
            octets = tuple((code << 8).to_bytes(4, "little"))
            offer = f"StatusOffer (42, 7, 9, 8, {octets})"
            cases.append((state, "blocking", "ready", offer, f"Some (42, 7, Some {code})"))
        self.transitions(cases)


if __name__ == "__main__":
    unittest.main()
