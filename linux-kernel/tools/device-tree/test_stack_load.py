"""TK-X64-EXEC-STACK-001. Independent observations of fixed stack lists."""

import unittest

from published_directory import PublishedComparison
from test_device_tree import Some, display
from test_exec_image import LIBRARIES, PLANS, PROGRAM
from test_exec_loaded import KEY
from test_stack_pages import ZERO_PAGE, expected_pages


OPERATIONS = """
begin-stack is startup exec stack-begin
ask-stack is startup exec stack-next
write-stack is startup exec stack-stage
show-stack is startup exec stack-offer
accept-stack is startup exec stack-confirm
approve-stack is startup exec stack-approval
"""
START = f"""
window is observed with (low is 56848, adjustment is 8191)
chosen is stage ((program, proposal), window)
initial is begin-stack (chosen, (71, 74))
granted is {display(KEY)}
lost : Optional (Int, Int, Int, Int) is None
unknown : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
"""
KEYS = [(31, 8, 71, 53248), (31, 8, 72, 57344), (31, 8, 73, 61440)]
FAILED = "NoStackLoad"
NO_CHANGE = "NoStackChange"


def bind_observation(case, label, page, bindings):
    """Keep long runs of outer zeros out of the generated caller literals."""
    assert len(page) == 4096
    if not any(page):
        return "pad4096"
    first = 4096 - len(page.lstrip(b"\0"))
    end = len(page.rstrip(b"\0"))
    data = case.bind_bytes(label, page[first:end], bindings)
    return (f"((pad4096 select-index (0 .. {first})) concat {data})"
            f" concat (pad4096 select-index ({end} .. 4096))")


class StackLoad(PublishedComparison):
    show_stages = True

    def compare_rows(self, cases, setup=""):
        calls, expected = zip(*cases, strict=True)
        bindings = [PROGRAM, ZERO_PAGE, OPERATIONS, START]
        first, stop, memory = expected_pages(0, 8192)
        self.assertEqual((first, stop), (53248, 65536))
        prior = "initial"
        for i, key in enumerate(KEYS):
            page = bytes(memory[i * 4096:(i + 1) * 4096])
            data = bind_observation(self, f"page{i}", page, bindings)
            bindings.extend([
                f"key{i} is {display(key)}",
                f"observed{i} is {data}",
                f"change{i} is write-stack (({prior}, chosen), (key{i}, pad4096))",
                f"after{i} is accept-stack ((change{i}, chosen), (key{i}, observed{i}))",
            ])
            prior = f"after{i}"
        bindings.append("approved is approve-stack ((after2, chosen), (Some key2, granted))")
        body = "\n".join(bindings) + setup + "\n(\n  " + ",\n  ".join(calls) + "\n)\n"
        results = [v if isinstance(v, str) else display(v) for v in expected]
        self.compare_text(body, LIBRARIES, PLANS, "(" + ", ".join(results) + ")", check_file=True)

    def test_delivery(self):
        self.compare_rows([
            ("ask-stack (initial, chosen)", Some(KEYS[0])),
            ("ask-stack (after0, chosen)", Some(KEYS[1])),
            ("ask-stack (after1, chosen)", Some(KEYS[2])),
            ("ask-stack (after2, chosen)", None),
            ("matches? (show-stack (change0, (chosen, key0)), observed0)", True),
            ("matches? (show-stack (change1, (chosen, key1)), pad4096)", True),
            ("matches? (show-stack (change2, (chosen, key2)), observed2)", True),
            ("matches? (show-stack (change0, (chosen, key0)), observed2)", False),
            ("approved", KEY),
        ], """
matches? is fn (page : Optional List Int, expected : List Int) -> Boolean
  page
    None then false
    Some bytes then bytes = expected
""")

    def test_receipt(self):
        self.compare_rows([
            ("accept-stack ((change0, chosen), (key1, observed0))", FAILED),
            ("accept-stack ((change1, chosen), (key1, dirty))", FAILED),
            ("accept-stack ((change1, chosen), (key1, short))", FAILED),
            ("accept-stack ((change1, chosen), (key1, pad4096 append 0))", FAILED),
            ("accept-stack ((change2, chosen), (key2, observed0))", FAILED),
            ("accept-stack ((change2, chosen), (key2, pad4096))", FAILED),
            ("accept-stack ((bad, chosen), (key1, observed1))", FAILED),
            ("show-stack (bad, (chosen, key1))", None),
            ("approved", KEY),
        ], """
short is pad4096 select-index (0 .. 4095)
dirty is short append 1
bad is write-stack ((after0, chosen), (key1, dirty))
""")

    def test_keys(self):
        self.compare_rows([
            ("begin-stack (chosen, (71, 73))", FAILED),
            ("begin-stack (chosen, (0, 4))", FAILED),
            ("begin-stack (failed, (71, 74))", FAILED),
            ("write-stack ((after0, chosen), (key0, pad4096))", NO_CHANGE),
            ("write-stack ((after0, chosen), (key2, pad4096))", NO_CHANGE),
            ("write-stack ((after0, chosen), ((31, 8, 72, 61440), pad4096))", NO_CHANGE),
            ("write-stack ((after0, chosen), ((31, 9, 72, 57344), pad4096))", NO_CHANGE),
            ("write-stack ((after2, chosen), (key2, pad4096))", NO_CHANGE),
            ("show-stack (change0, (chosen, key1))", None),
            ("approved", KEY),
        ], """
failed is stage ((program, proposal), window with (low is 56849))
""")

    def test_current(self):
        # Both entries have the same descriptor key and different layouts.
        self.compare_rows([
            ("key-of ready", KEY),
            ("key-of chosen", KEY),
            ("ask-stack (after0, ready)", None),
            ("write-stack ((after0, ready), (key1, pad4096))", NO_CHANGE),
            ("show-stack (change1, (ready, key1))", None),
            ("accept-stack ((change1, ready), (key1, observed1))", FAILED),
            ("approve-stack ((after2, ready), (Some key2, granted))", None),
            ("approve-stack ((after1, chosen), (Some key2, granted))", None),
            ("approve-stack ((after2, chosen), (Some key1, granted))", None),
            ("approve-stack ((after2, chosen), (lost, granted))", None),
            ("approve-stack ((after2, chosen), (Some key2, unknown))", None),
            ("approved", KEY),
        ], "\nkey-of is startup exec entry-key\n")


if __name__ == "__main__":
    unittest.main()
