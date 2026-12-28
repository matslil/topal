"""Run fixed Topal callers with separate source modules and check compiler inputs."""

import hashlib
from pathlib import Path
import tempfile

from test_compiled_policy import CACHE, TARGET, TOPAL, TOPALC, BytesComparison
from test_device_tree import CLOSE, END, NOP, blob, display, node, prop
from test_dirent64 import PREAMBLE


VFS_LIBRARY = "use library vfs (version is v0.1)\n"
FIRMWARE_LIBRARY = "use library firmware (version is v0.1)\n"
LINUX_LIBRARY = "use library linux (version is v0.1)\n"


def module_identity(module):
    return f"{module.parent.name}.{module.stem}"


class PublishedComparison(BytesComparison):
    def setUp(self):
        self.new_workspace()

    def new_workspace(self):
        # A later batch needs fresh application, library and output paths.
        # Keep each workspace registered for cleanup through the test case.
        CACHE.mkdir(parents=True, exist_ok=True)
        self.work = Path(self.enterContext(tempfile.TemporaryDirectory(
            dir=CACHE, prefix="published-directory-",
        )))
        self.app = self.work / "app"
        self.app.mkdir()

    def compiler_command(self, level, output, source):
        return [
            TOPALC, f"-O{level}", "--target", TARGET, "--library-root", self.app,
            "-o", output, source,
        ]

    def stage_module(self, module):
        relative = Path(module.parent.name) / module.name
        data = module.read_bytes()
        self.assertTrue(data.startswith(PREAMBLE.encode()), f"review the declaration in {module}")
        (self.app / relative.parent).mkdir(exist_ok=True)
        (self.app / relative).write_bytes(data)
        return {
            "identity": module_identity(module),
            "sha256": hashlib.sha256(data).hexdigest(),
        }

    def compare_application(self, body, libraries, modules, answer):
        self.compare_text(body, libraries, modules, display(answer))

    def compare_text(self, body, libraries, modules, answer, *, check_file=False, separate_libraries=False):
        # TOPAL-INTP-SUBSET-244 uses a directory application. The compiler
        # selects an explicit library under TOPAL-COMPILER-LIBRARY-SOURCE-001.
        expected = (answer + "\n").encode()
        # A directory application evaluates siblings, including modules the
        # caller never names. Never reuse a previous comparison's inputs.
        self.assertEqual(list(self.app.iterdir()), [], "unexpected application inputs")
        directory = self.app
        if separate_libraries:
            # Resolve shared nominal types once through the caller's imports.
            # A second copy as an application sibling has a distinct identity.
            directory = self.work / "caller"
            # Require a fresh caller before copying any dependency.
            directory.mkdir()
        dependencies = self.stage_modules(modules)
        imports = libraries if separate_libraries else ""
        (directory / "application.t").write_text(PREAMBLE + imports + body, encoding="utf-8")
        command = [TOPAL, "--library-root", self.app]
        self.assertEqual(self.output([*command, directory]), expected)
        self.checked("directory result")
        if check_file:
            script = self.work / "caller.t"
            script.write_text(PREAMBLE + libraries + body, encoding="utf-8")
            self.assertEqual(self.output([*command, script]), expected)
            self.checked("file result")
        self.compare_profiles(body, libraries, dependencies, expected)

    def stage_modules(self, modules):
        modules = list(modules)
        identities = [module_identity(module) for module in modules]
        self.assertEqual(identities, sorted(set(identities)),
                         "expected modules must appear once in identity order")
        return [self.stage_module(module) for module in modules]

    def compare_profiles(self, body, libraries, dependencies, expected):
        self.run_profiles(self.work / "records.t", PREAMBLE + libraries + body, dependencies, expected)

    def bind_rows(self, label, rows):
        # Only fixed examples in the tests become caller literals.
        previous = f"{label}-empty"
        bindings = [f"{previous} : List (Int, Int, Int, List Int) is Empty"]
        for i, (inode, cookie, kind, name) in enumerate(rows):
            key = self.bind_bytes(f"{label}x{i}", name, bindings)
            current = f"{label}-row{i}"
            bindings.append(f"{current} is {previous} append ({inode}, {cookie}, {kind}, {key})")
            previous = current
        bindings.append(f"{label} is {previous}")
        return "\n".join(bindings)

    def snapshot_source(self):
        block = NOP + node() + prop(b"") + prop(b"\0", 5)
        tree = blob(block + node(b"port@2") + CLOSE + CLOSE + END, b"flag\0zero\0")
        bindings = []
        sample = self.bind_bytes(0, tree, bindings)
        return "\n".join(bindings) + f"""
decode is firmware device-tree decode
assign is vfs firmware-identities firmware-identities
rows is vfs firmware-identities directory-identities
tree is decode {sample}
index is assign (tree, (101, 105, 20))
short is assign (tree, (101, 104, 20))
"""

    def bound_snapshot(self):
        return self.snapshot_source() + self.page_reader() + """
listing is firmware device-tree firmware-list

list-root is fn (snapshot : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)), ids : Optional List (Int, List Int, Int, Int)) -> Optional List (Int, Int, Int, List Int)
  parts : List List Int is Empty
  missing : Optional List (Int, Int, Int, List Int) is None
  listing (snapshot, parts)
    DirectoryEntries data then bind-rows (data, ids)
    otherwise missing

bound is list-root (tree, rows (index, 4))
"""

    @staticmethod
    def page_reader():
        return """
bind is linux firmware-directory firmware-dirents
widths is vfs dirent64 dirent64-widths
plan is vfs directory plan-directory
encode is vfs dirent64 encode-dirents64

bind-rows is fn ((owner : Int, entries : List (Int, List Int, Optional Int)), ids : Optional List (Int, List Int, Int, Int)) -> Optional List (Int, Int, Int, List Int)
  missing : Optional List (Int, Int, Int, List Int) is None
  ids
    None then missing
    Some keys then bind ((owner, entries), (owner, keys))

pack is fn (items : List (Int, Int, Int, List Int), (start : Int, end : Int, count : Int)) -> Optional List Int
  encode (items, start, end, count)

select-page is fn (items : List (Int, Int, Int, List Int), (sizes : List Int, start : Int, count : Int)) -> Optional List Int
  missing : Optional List Int is None
  plan (sizes, start, count, 128)
    RecordSpan span then pack (items, span)
    otherwise missing

page is fn (items : List (Int, Int, Int, List Int), (start : Int, count : Int)) -> Optional List Int
  missing : Optional List Int is None
  widths items
    None then missing
    Some sizes then select-page (items, (sizes, start, count))

read-page is fn (bound : Optional List (Int, Int, Int, List Int), request : (Int, Int)) -> Optional List Int
  missing : Optional List Int is None
  bound
    None then missing
    Some items then page (items, request)
"""
