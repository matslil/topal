"""TK-LINUX-ELF-INACTIVE-SPACE-001. Check one reservation across all reports."""

import struct
import unittest

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import Some, display


MEMORY = KERNEL / "kernel/memory"
MODULES = [MEMORY / f"image-{part}.t" for part in ("frames", "handoff", "space")]
LOADS = KERNEL / "kernel/policy/elf-loads.t"
LIBRARIES = "use library memory (version is v0.1)\nuse library policy (version is v0.1)\n"
OWNER = (31, 8, 11, 73, 91)
FILE = (73, 101, 128, 136, True, False, True)
TAIL = (73, 102, 136, 144, True, False, True)
STACK = (73, 103, 104, 112, True, True, False)
PIN = (83, 101, 112, 120, True, False, True)
GUARD = (0, 0, 96, 104, False, False, False)
GAP = (0, 0, 120, 128, False, False, False)
WALK = [GUARD, STACK, PIN, GAP, FILE, TAIL]
TARGETS = [FILE, TAIL, STACK]


def pages(rows):
    return "none" + "".join(" append " + display(row) for row in rows)


def case(*, owner=OWNER, observed=OWNER, files=2, stack=1, walk=WALK,
         targets=TARGETS, rows="current", inactive=True, rights="requested"):
    # All literals below are local synthetic fixture data.
    plan = (f"(owner is {display(owner)}, width is 8, minimum is 96, ceiling is 144, "
            f"guards is guards, pinned is pinned, files is {files}, stack is {stack}, "
            f"access is {rights})")
    report = (f"(owner is {display(observed)}, inactive is {display(inactive)}, "
              f"spans is {pages(walk)}, targets is {pages(targets)}, rows is {rows})")
    return f"result (check ({plan}, {report}))"


class ImageHandoff(PublishedComparison):
    show_stages = True

    def samples(self):
        # Two file pages share one requested range. All three pages have
        # identical bytes and the stack precedes the file in virtual order.
        bindings = []
        data = b"abc\0\xffdef"
        payload = self.bind_bytes("d", data, bindings)
        bindings.append("empty : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int) is Empty")
        previous = "empty"
        records = []
        for i, (name, base, grant) in enumerate((
            ("first-file", 128, 101), ("both-files", 136, 102), ("current", 104, 103),
        )):
            key = (31, 8, 11, i, 11 + i, base)
            record = struct.pack("<8Q", *key, 11 + i, 16) + data
            records.append(record)
            sample = self.bind_bytes(i, record, bindings)
            prefix = f"{previous} append ({display(key + (73, grant))}, {sample}, 73, {grant}, "
            bindings.append(f"{name} is {prefix}{payload})")
            if name == "current":
                bindings.append(f"short is {prefix}{payload} select-index (0 .. 7))")
            previous = name
        bindings.append("""
none : List (Int, Int, Int, Int, Boolean, Boolean, Boolean) is Empty
unused : List (Int, Int) is Empty
guards is unused append (96, 104)
segments : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
requested is policy elf-loads image-access (segments append (8, 41, 0, 0, 8, 16, 128, 8, 5), (8, 104, 112))
absent : List (Int, Int, Boolean, Boolean, Boolean) is Empty
check is memory image-handoff checked-image
result is fn (value : Record (records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean), owner : Optional (Int, Int, Int, Int, Int))) -> (List List Int, List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean), Optional (Int, Int, Int, Int, Int))
  (value records, value runs, value owner)
""")
        bindings.append("pinned is " + pages([PIN]))
        bindings.append("excluded is memory image-space exclusions (guards, pinned)")
        bindings.append("prefix is memory image-frames checked-records ((31, 8, 11, 73, 8, 2), both-files)")
        return bindings, records

    def test_construction(self):
        # TK-DEC-660. The request has no provider walk to rely on.
        bindings, _ = self.samples()
        bindings.append("""
prepare is memory image-handoff construction-request
request is fn (value : Record (owner : Optional (Int, Int, Int, Int, Int), domain : (Int, Int, Int), guards : List (Int, Int), pinned : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))) -> (Optional (Int, Int, Int, Int, Int), (Int, Int, Int), List (Int, Int), List (Int, Int, Int, Int, Boolean, Boolean, Boolean), List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
  (value owner, value domain, value guards, value pinned, value targets)
""")

        def request(*, owner=OWNER, targets=TARGETS, pins=(PIN,), guard=(96, 104),
                    width=8, ceiling=144, files=2, stack=1, rows="current", rights="requested"):
            plan = (f"(owner is {display(owner)}, width is {width}, minimum is 96, "
                    f"ceiling is {ceiling}, guards is unused append {display(guard)}, "
                    f"pinned is {pages(pins)}, files is {files}, stack is {stack}, "
                    f"access is {rights})")
            return f"request (prepare ({plan}, (rows is {rows}, targets is {pages(targets)})))"

        other = (*OWNER[:4], 92)
        calls = [
            request(),
            request(owner=other, pins=()),
            request(owner=(*OWNER[:4], 0)),
            request(owner=(31, 9, 11, 73, 91)),
            request(width=0),
            request(ceiling=136),
            request(guard=(96, 112)),
            request(guard=(112, 120)),
            request(guard=(97, 104)),
            request(pins=[(73, 102, *PIN[2:])]),
            request(pins=[(83, 101, *FILE[2:])]),
            request(pins=[PIN, (83, 102, *PIN[2:])]),
            request(pins=[(83, 0, *PIN[2:])]),
            request(pins=[(*PIN[:5], True, True)]),
            request(pins=[(83, 101, 112, 128, True, False, True)]),
            request(targets=[TAIL, FILE, STACK]),
            request(targets=[FILE, (73, 104, *TAIL[2:]), STACK]),
            request(targets=[FILE, (*TAIL[:6], False), STACK]),
            request(targets=[FILE, TAIL, (*STACK[:6], True)]),
            request(targets=[FILE, TAIL]),
            request(files=1, stack=2),
            request(rows="short"),
            request(rows="both-files"),
            request(rights="absent"),
        ]
        domain = (8, 96, 144)
        accepted = ((Some(OWNER), domain, [(96, 104)], [PIN], TARGETS),
                    (Some(other), domain, [(96, 104)], [], TARGETS))
        refused = (None, (0, 0, 0), [], [], [])
        expected = accepted + (refused,) * (len(calls) - len(accepted))
        body = "\n".join(bindings) + "\n(" + ",\n".join(calls) + ")\n"
        self.compare_text(body, LIBRARIES, [*MODULES, LOADS], display(expected), check_file=True)

    def test_reservation(self):
        bindings, records = self.samples()
        generation = (31, 9, 11, 73, 91)
        retry = (*OWNER[:4], 92)
        other = (73, 104, *TAIL[2:])
        read_only = (*TAIL[:6], False)
        calls = [
            case(),
            case(owner=retry, observed=retry),
            case(inactive=False),
            case(observed=(*OWNER[:4], 90)),
            case(owner=generation, observed=generation),
            case(files=1, stack=2),
            case(files=2, stack=2),
            case(walk=WALK[1:]),
            case(targets=[TAIL, FILE, STACK]),
            case(walk=WALK[:-1] + [other], targets=[FILE, other, STACK]),
            case(walk=WALK[:-1] + [read_only], targets=[FILE, read_only, STACK]),
            case(rows="short"),
            case(rows="both-files"),
            case(rights="absent"),
        ]
        runs = [(31, 8, 11, 0, 128, 136, True, False, True),
                (31, 8, 11, 1, 136, 144, True, False, True),
                (31, 8, 11, 2, 104, 112, True, True, False)]
        controls = ([(96, 104), (112, 120)], records[:2])
        accepted = ((records, runs, Some(OWNER)), (records, runs, Some(retry)))
        expected = (*controls, *accepted) + (([], [], None),) * (len(calls) - len(accepted))
        body = "\n".join(bindings) + "\n(excluded, prefix,\n" + ",\n".join(calls) + ")\n"
        self.compare_text(body, LIBRARIES, [*MODULES, LOADS], display(expected), check_file=True)


if __name__ == "__main__":
    unittest.main()
