"""TK-EXT4-PATH-001. Resolve synthetic delegated suffixes as byte lists."""

import unittest

from test_device_tree import Some, display
from test_ext4_directory import DirectoryComparison


def route(tail):
    return display(Some((7, 9, False, True, 40, tail)))


PATH = """
route is filesystems ext4-directory open-route
first-name is filesystems ext4-directory relative-name
next-name is filesystems ext4-directory next-name
empty : List Int is Empty
"""


class Ext4Path(DirectoryComparison):
    show_stages = True

    def test_components(self):
        setup = (self.bind("full", b"usr///bin//sh/") + self.bind("parent", b"usr")
                 + self.bind("bin", b"usr/bin") + self.bind("shell", b"usr/bin/sh")
                 + self.bind("ordinary", b"usr/bin/sh/") + self.bind("other", b"usr/lib")
                 + self.bind("partial", b"usr/bi") + self.bind("short", b"usr/bin/sh") + PATH)
        self.compare_directory([
            ("route ((empty, Some q), q)", route(b"usr///bin//sh/")),
            ("route ((parent, Some q), q)", route(b"///bin//sh/")),
            ("route ((bin, Some q), q)", route(b"//sh/")),
            ("route ((shell, Some q), q)", route(b"/")),
            ("route ((shell, Some exact), exact)", route(b"")),
            ("route ((partial, Some q), q)", "None"),
            ("route ((other, Some q), q)", "None"),
            ("route ((shell, Some q), changed)", "None"),
            ("route ((shell, Some shorter), shorter)", "None"),
        ], setup + """
q is (7, Some full, 9, false, false, true, 40)
exact is (7, Some short, 9, false, false, true, 40)
changed is (7, Some ordinary, 9, false, false, true, 40)
shorter is (7, Some bin, 9, false, false, true, 40)
""")

    def test_refusals(self):
        setup = self.bind("key", b"sh") + PATH
        checks = []
        for i, expression in enumerate(("empty", "key prepend 47", "key append 0",
                                        "key append 256", "key append (-1)", "key")):
            setup += f"q{i} is (7, Some ({expression}), 9, false, false, true, 40)\n"
            checks.append((f"route ((key, Some q{i}), q{i})", "None" if i < 5 else route(b"")))
        self.compare_directory(checks, setup)

    def test_next(self):
        setup = PATH
        checks = []
        for i, (text, name) in enumerate((
            (b"bin//sh", b"bin"), (b"///bin/sh", b"bin"), (b"/x\xff/", b"x\xff"),
            (b"/bin/..", b"bin"), (b"../bin", None), (b".", None), (b"///", None),
            (b"sh", b"sh"), (b"", None), (b"bad\0name", None),
        )):
            setup += self.bind(f"name{i}", text)
            expected = "None" if name is None else display(Some(name))
            checks.append((f"next-name name{i}", expected))
            checks.append((f"first-name name{i}", "None" if text.startswith(b"/") else expected))
        self.compare_directory(checks, setup)


if __name__ == "__main__":
    unittest.main()
