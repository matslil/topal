"""TK-LINUX-ELF-INACTIVE-SPACE-001. Compare inert application intervals."""

import unittest

from published_directory import PublishedComparison
from test_compiled_policy import KERNEL
from test_device_tree import display


SPACE = KERNEL / "kernel/memory/image-space.t"
OWNER = (31, 8, 11, 73, 91)
FILE = (73, 101, 48, 56, True, False, True)
STACK = (73, 102, 16, 24, True, True, False)
SYSTEM = (83, 102, 32, 40, True, False, True)
GUARD = (8, 16)


def hole(low, high):
    return (0, 0, low, high, False, False, False)


WALK = [hole(0, 16), STACK, hole(24, 32), SYSTEM, hole(40, 48), FILE, hole(56, 64)]


def case(*, walk=WALK, targets=(FILE, STACK), pinned=(SYSTEM,), guards=(GUARD,),
         owner=OWNER, observed=None, inactive=True, width=8, minimum=0, ceiling=64, ok=False):
    # These are fixed synthetic rows. No external records become source.
    def rows(name, values):
        return name + "".join(" append " + display(value) for value in values)

    plan = (f"(owner is {display(owner)}, width is {width}, minimum is {minimum}, "
            f"ceiling is {ceiling}, guards is {rows('ranges', guards)}, "
            f"pinned is {rows('none', pinned)}, targets is {rows('none', targets)})")
    key = owner if observed is None else observed
    report = (f"(owner is {display(key)}, inactive is {display(inactive)}, "
              f"spans is {rows('none', walk)})")
    return f"verify ({plan}, {report})", list(targets) if ok else []


def replace(index, *rows):
    return WALK[:index] + list(rows) + WALK[index + 1:]


class ImageSpace(PublishedComparison):
    show_stages = True

    def compare_cases(self, cases):
        calls, answers = zip(*cases)
        body = """
verify is memory image-space verified-targets
none : List (Int, Int, Int, Int, Boolean, Boolean, Boolean) is Empty
ranges : List (Int, Int) is Empty
excluded is memory image-space exclusions (ranges append (8, 16), none append (83, 102, 32, 40, true, false, true))
""" + "(excluded,\n" + ",\n".join(calls) + ")\n"
        expected = ([GUARD, (32, 40)], *answers)
        self.compare_text(body, "use library memory (version is v0.1)\n", [SPACE],
                          display(expected), check_file=True)

    def test_coverage(self):
        extra = (73, 103, 8, 16, True, False, False)
        split = replace(0, hole(0, 8), hole(8, 16))
        inside_guard = replace(0, hole(0, 8), extra)
        self.compare_cases([
            case(ok=True),  # Stack precedes file in address order only.
            case(walk=split, ok=True),
            case(walk=WALK[1:]),
            case(walk=WALK[:-1]),
            case(walk=replace(2)),
            case(walk=replace(2, hole(16, 32))),
            case(walk=replace(2, hole(24, 24), hole(24, 32))),
            case(walk=replace(2, hole(24, 27), hole(27, 32))),
            case(walk=replace(3, hole(32, 40))),
            case(walk=replace(5, hole(48, 56))),
            case(walk=inside_guard),
            case(walk=inside_guard, targets=(FILE, STACK, extra)),
            case(guards=((8, 16), (32, 40))),
            case(pinned=()),
        ])

    def test_identity(self):
        alias = (73, 102, *SYSTEM[2:])
        writable = (*FILE[:5], True, True)
        foreign = (83, *FILE[1:])
        self.compare_cases([
            case(ok=True),
            case(inactive=False),
            *(case(observed=OWNER[:i] + (99,) + OWNER[i + 1:]) for i in range(5)),
            case(owner=(*OWNER[:4], 0)),
            case(owner=(*OWNER[:4], 2**64)),
            case(walk=replace(3, alias), pinned=(alias,)),
            case(walk=replace(5, writable), targets=(writable, STACK)),
            case(walk=replace(5, foreign), targets=(foreign, STACK)),
            case(targets=(FILE, STACK, FILE)),
            case(walk=replace(5, (*FILE[:6], False))),
            case(walk=replace(0, (0, 1, 0, 16, False, False, False))),
            case(walk=replace(0, (0, 0, 0, 16, True, False, False))),
        ])

    def test_geometry(self):
        top = 2**62
        last = (73, 101, top - 16384, top, True, False, False)
        spans = [hole(0, top - 16384), last]

        def exact(width):
            page = (73, 101, 0, width, True, False, False)
            return case(width=width, targets=(page,), pinned=(), guards=(), ceiling=width,
                        walk=[page], ok=width == 4096)

        unnamed = (83, 0, *SYSTEM[2:])
        double = (83, 102, 32, 48, True, False, True)
        self.compare_cases([
            case(width=16384, targets=(last,), pinned=(), guards=(), ceiling=top,
                 walk=spans, ok=True),
            exact(4096), exact(0), exact(4), exact(24),
            case(minimum=1), case(ceiling=63), case(ceiling=2**64),
            case(guards=((1, 16),)), case(guards=((8, 72),)),
            case(guards=((8, 8),)),
            case(walk=replace(6, hole(56, 72))),
            case(walk=replace(3, unnamed), pinned=(unnamed,)),
            case(walk=WALK[:3] + [double] + WALK[5:], pinned=(double,)),
        ])


if __name__ == "__main__":
    unittest.main()
