"""Exercise the published Topal modules without joining their source texts."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from test_compiled_policy import CACHE, ROOT, TOPAL, TOPALC, BytesComparison
from test_device_tree import CLOSE, END, NOP, SOURCE as FIRMWARE, Some, blob, display, node, prop
from test_dirent64 import CURSOR, PREAMBLE, SOURCE as ENCODER, record
from test_firmware_directory import SOURCE as BINDING
from test_firmware_identities import SOURCE as IDENTITIES


TARGET = "x86_64-unknown-linux-gnu"
VFS_LIBRARY = "use library vfs (version is v0.1)\n"
FIRMWARE_LIBRARY = "use library firmware (version is v0.1)\n"
LINUX_LIBRARY = "use library linux (version is v0.1)\n"
DESCRIPTIONS = """
begin is vfs directory directory-open
duplicate is vfs directory directory-duplicate
read is vfs directory directory-read
close is vfs directory directory-close
state is vfs directory directory-state
reply is vfs directory directory-reply
sizes : List Int is Entry (24, Entry (24, Entry (24, Entry (24, Entry (32, Empty)))))
"""
# Both application forms call the published interface on the same fixed rows.
RECORDS = """
widths is vfs dirent64 dirent64-widths
encode is vfs dirent64 encode-dirents64
empty : List Int is Empty
dot is empty append 46
rows : List (Int, Int, Int, List Int) is Empty
here is rows append (102, 1, 4, dot)
both is here append (101, 2, 4, dot append 46)
(
  widths both,
  encode (both, 0, 2, 48),
  encode (both, 1, 2, 24),
  encode (both, 0, 2, 47)
)
"""


class PublishedDirectory(BytesComparison):
    def setUp(self):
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

    def compare_application(self, body, libraries, modules, answer):
        self.compare_text(body, libraries, modules, display(answer))

    def compare_text(self, body, libraries, modules, answer):
        # TOPAL-INTP-SUBSET-244 uses a directory application. The compiler
        # selects an explicit library under TOPAL-COMPILER-LIBRARY-SOURCE-001.
        expected = (answer + "\n").encode()
        dependencies = []
        for module in modules:
            relative = Path(module.parent.name) / module.name
            (self.app / relative.parent).mkdir(exist_ok=True)
            shutil.copyfile(module, self.app / relative)
            dependencies.append({
                "identity": ".".join(relative.with_suffix("").parts),
                "sha256": hashlib.sha256(module.read_bytes()).hexdigest(),
            })
        (self.app / "application.t").write_text(PREAMBLE + body, encoding="utf-8")
        self.assertEqual(self.output([TOPAL, self.app]), expected)
        source = self.work / "records.t"
        source.write_text(PREAMBLE + libraries + body, encoding="utf-8")
        for level in (0, 2):
            with self.subTest(level=level):
                output = self.work / f"records-O{level}"
                self.assertEqual(self.output(self.compiler_command(level, output, source)), b"")
                self.check_output(output, source, dependencies, level, expected)

    def check_output(self, output, source, dependencies, level, expected):
        metadata = json.loads(output.with_suffix(".topal.json").read_bytes())
        self.assertEqual(metadata["schema"], "topal.native-artifact/1")
        self.assertEqual(metadata["target_triple"], TARGET)
        self.assertEqual(metadata["optimization"], level)
        self.assertEqual(metadata["source_sha256"], hashlib.sha256(source.read_bytes()).hexdigest())
        self.assertEqual(metadata["dependencies"], dependencies)
        self.assertEqual(self.output([output]), expected)

    def test_metadata_before_execution(self):
        # Synthetic metadata and a mock. No tool or application is started.
        source = self.app / "application.t"
        source.write_text(PREAMBLE + "42\n", encoding="utf-8")
        output = self.work / "sample"
        record_path = output.with_suffix(".topal.json")
        deps = [{"identity": "vfs.dirent64", "sha256": "1" * 64}]
        complete = {
            "schema": "topal.native-artifact/1", "target_triple": TARGET, "optimization": 0,
            "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "dependencies": deps,
        }
        with patch.object(self, "output", return_value=b"42\n") as run:
            with self.assertRaises(FileNotFoundError):
                self.check_output(output, source, deps, 0, b"42\n")
            for change in (
                {"schema": "future"}, {"target_triple": "other"}, {"optimization": 2},
                {"source_sha256": "0" * 64}, {"dependencies": []},
                {"dependencies": [dict(deps[0], sha256="2" * 64)]},
            ):
                with self.subTest(change=change):
                    record_path.write_text(json.dumps(complete | change), encoding="utf-8")
                    with self.assertRaises(AssertionError):
                        self.check_output(output, source, deps, 0, b"42\n")
            run.assert_not_called()
            record_path.write_text(json.dumps(complete), encoding="utf-8")
            self.check_output(output, source, deps, 0, b"42\n")
            run.assert_called_once_with([output])

    def test_record_module(self):
        here = record(102, 1, 4, b".")
        parent = record(101, 2, 4, b"..")
        self.compare_application(RECORDS, VFS_LIBRARY, [ENCODER], (
            Some([24, 24]), Some(here + parent), Some(parent), None,
        ))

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

    def test_snapshot_modules(self):
        body = self.snapshot_source() + """
(rows (index, 40), rows (index, 4), rows (short, 4))
"""
        libraries = FIRMWARE_LIBRARY + VFS_LIBRARY
        self.compare_application(body, libraries, [FIRMWARE, IDENTITIES], (
            Some([(40, b".", 102, 1), (40, b"..", 101, 2)]),
            Some([(4, b".", 101, 1), (4, b"..", 20, 2), (4, b"flag", 103, 3),
                  (4, b"zero", 104, 4), (40, b"port@2", 102, 5)]),
            None,
        ))

    def test_shared_position(self):
        # TK-VFS-DIRECTORY-DESCRIPTION-001. Independent open 12 sees the
        # same widths. References 1 and 2 on open 11 share one position.
        self.compare_text(DESCRIPTIONS + """
opened is begin (11, sizes)
other is begin (12, sizes)
shared is duplicate (state opened, (11, 1))
first is read (state shared, ((11, 1), (95, 128, true)))
failed is read (state first, ((11, 2), (56, 128, false)))
short is read (state failed, ((11, 1), (23, 128, true)))
closed is close (state short, (11, 1))
stale is read (state closed, ((11, 1), (56, 128, true)))
last is read (state stale, ((11, 2), (56, 128, true)))
eof is read (state last, ((11, 2), (128, 128, true)))
fresh is read (state other, ((12, 1), (128, 128, true)))
done is close (state eof, (11, 2))
(
  reply opened, reply shared, reply first, reply failed, reply short,
  reply closed, reply stale, reply last, reply eof, reply fresh, done
)
""", VFS_LIBRARY, [CURSOR], (
            "(DirectoryReference (11, 1), DirectoryReference (11, 2), "
            "DirectoryRead Advanced (RecordSpan (0, 3, 72), 3), "
            "DirectoryRead Retained (RecordSpan (3, 5, 56), 3), "
            "DirectoryRead Retained (ShortRequest, 3), ReferenceClosed, NoDirectoryReference, "
            "DirectoryRead Advanced (RecordSpan (3, 5, 56), 5), "
            "DirectoryRead Retained (DirectoryEnd, 5), "
            "DirectoryRead Advanced (RecordSpan (0, 5, 128), 5), "
            "DirectoryResult (InactiveDirectory, DirectoryReleased))"
        ))

    def test_reference_lifetime(self):
        # A foreign serial, an old serial and a final release must never
        # change which reference owns the remaining records.
        self.compare_text(DESCRIPTIONS + """
opened is begin (11, sizes)
wrong is duplicate (state opened, (12, 1))
unknown is close (state wrong, (11, 2))
copy is duplicate (state unknown, (11, 1))
progress is read (state copy, ((11, 2), (24, 128, true)))
closed is close (state progress, (11, 2))
twice is close (state closed, (11, 2))
again is duplicate (state twice, (11, 1))
old is duplicate (state again, (11, 2))
other is read (state old, ((12, 1), (-1, -1, false)))
kept is read (state other, ((11, 3), (128, 24, true)))
less is close (state kept, (11, 3))
last is close (state less, (11, 1))
extra is close (state last, (11, 1))
late is duplicate (state extra, (11, 1))
ended is read (state late, ((11, 3), (128, 128, true)))
(
  reply wrong, reply unknown, reply copy, reply progress, reply closed,
  reply twice, reply again, reply old, reply other, reply kept, reply less,
  reply last, reply extra, reply late, ended
)
""", VFS_LIBRARY, [CURSOR], (
            "(NoDirectoryReference, NoDirectoryReference, DirectoryReference (11, 2), "
            "DirectoryRead Advanced (RecordSpan (0, 1, 24), 1), ReferenceClosed, "
            "NoDirectoryReference, DirectoryReference (11, 3), NoDirectoryReference, "
            "NoDirectoryReference, DirectoryRead Advanced (RecordSpan (1, 2, 24), 2), "
            "ReferenceClosed, DirectoryReleased, NoDirectoryReference, NoDirectoryReference, "
            "DirectoryResult (InactiveDirectory, NoDirectoryReference))"
        ))

    def test_directory_open(self):
        self.compare_text(DESCRIPTIONS + """
none : List Int is Empty
empty is begin (9, none)
eof is read (state empty, ((9, 1), (0, 0, true)))
bad is begin (9, sizes append 0)
refused is read (state bad, ((9, 1), (24, 24, true)))
(
  reply empty, reply eof, bad, refused, begin (0, sizes),
  begin (-1, sizes), begin (9, sizes append -1)
)
""", VFS_LIBRARY, [CURSOR], (
            "(DirectoryReference (9, 1), DirectoryRead Retained (DirectoryEnd, 0), "
            "DirectoryResult (InactiveDirectory, InvalidSnapshot), "
            "DirectoryResult (InactiveDirectory, NoDirectoryReference), "
            "DirectoryResult (InactiveDirectory, InvalidSnapshot), "
            "DirectoryResult (InactiveDirectory, InvalidSnapshot), "
            "DirectoryResult (InactiveDirectory, InvalidSnapshot))"
        ))

    def test_cookie_positions(self):
        # TK-VFS-DIRECTORY-RESUME-001. No arithmetic on opaque cookies.
        self.compare_application("""
resume is vfs directory directory-resume
none : List Int is Empty
first is none append 93
second is first append 47
third is second append 301
fourth is third append -7
all is fourth append 713
repeat is all append 301
(
  resume (none, 0),
  resume (all, 93),
  resume (all, 47),
  resume (all, 301),
  resume (all, -7),
  resume (all, 713),
  resume (all, 3),
  resume (all, 72),
  resume (repeat, 301),
  resume (all append 0, 0),
  resume (all append 9223372036854775807, 9223372036854775807),
  resume (all append -9223372036854775808, -9223372036854775808)
)
""", VFS_LIBRARY, [CURSOR], (
            None, Some(1), Some(2), Some(3), Some(4), Some(5),
            None, None, None, Some(6), Some(6), Some(6),
        ))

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

    def test_published_page(self):
        # Keep the application, decoder, VFS, personality and target adapter
        # separate. The host fixture stages both VFS source roots together.
        modules = [FIRMWARE, BINDING, CURSOR, ENCODER, IDENTITIES]
        libraries = FIRMWARE_LIBRARY + LINUX_LIBRARY + VFS_LIBRARY
        body = self.snapshot_source() + self.page_reader() + """
listing is firmware device-tree firmware-list

list-root is fn (snapshot : Optional (Int, List (Int, Int), List (Int, Int, List Int), List (Int, List Int, List Int)), ids : Optional List (Int, List Int, Int, Int)) -> Optional List (Int, Int, Int, List Int)
  parts : List List Int is Empty
  missing : Optional List (Int, Int, Int, List Int) is None
  listing (snapshot, parts)
    DirectoryEntries data then bind-rows (data, ids)
    otherwise missing

bound is list-root (tree, rows (index, 4))
(
  read-page (bound, (0, 128)),
  read-page (bound, (0, 95)),
  read-page (bound, (3, 56)),
  read-page (bound, (4, 31))
)
"""
        data = b"".join(record(*row) for row in [
            (101, 1, 4, b"."), (20, 2, 4, b".."), (103, 3, 8, b"flag"),
            (104, 4, 8, b"zero"), (102, 5, 4, b"port@2"),
        ])
        self.assertEqual(len(data), 128)
        self.compare_application(body, libraries, modules, (
            Some(data), Some(data[:72]), Some(data[72:]), None,
        ))

    def test_cookie_pages(self):
        # A separate retained listing with nonconsecutive cookies. Use the
        # binder's output for both lookup and encoding, including dot entries.
        modules = [BINDING, CURSOR, ENCODER]
        body = self.page_reader() + """
resume is vfs directory directory-resume

after is fn (items : List (Int, Int, Int, List Int), (wanted : Int, count : Int)) -> Optional List Int
  missing : Optional List Int is None
  none : List Int is Empty
  cookies is items fold none { result, (inode, cookie, kind, name) } result append cookie
  resume (cookies, wanted)
    None then missing
    Some index then page (items, (index, count))

continue-page is fn (bound : Optional List (Int, Int, Int, List Int), request : (Int, Int)) -> Optional List Int
  missing : Optional List Int is None
  bound
    None then missing
    Some items then after (items, request)

flag : List Int is Entry (102, Entry (108, Entry (97, Entry (103, Empty))))
zero : List Int is Entry (122, Entry (101, Entry (114, Entry (111, Empty))))
port : List Int is Entry (112, Entry (111, Entry (114, Entry (116, Entry (64, Entry (50, Empty))))))
empty : List Int is Empty
dot is empty append 46
directory : Optional Int is None
start : List (Int, List Int, Optional Int) is Empty
one is start append (4, flag, Some 0)
two is one append (4, zero, Some 1)
entries is two append (40, port, directory)
none : List (Int, List Int, Int, Int) is Empty
here is none append (4, dot, 101, 93)
parent is here append (4, dot append 46, 20, 47)
first is parent append (4, flag, 103, 301)
second is first append (4, zero, 104, -7)
ids is second append (40, port, 102, 713)
bad is second append (40, port, 102, 301)
bound is bind-rows ((4, entries), Some ids)
duplicate is bind-rows ((4, entries), Some bad)
(
  read-page (bound, (0, 95)),
  continue-page (bound, (301, 56)),
  continue-page (bound, (-7, 32)),
  continue-page (bound, (47, 24)),
  continue-page (bound, (3, 56)),
  continue-page (bound, (72, 56)),
  continue-page (duplicate, (301, 56))
)
"""
        here, parent, flag, zero, port = (record(*row) for row in [
            (101, 93, 4, b"."), (20, 47, 4, b".."), (103, 301, 8, b"flag"),
            (104, -7, 8, b"zero"), (102, 713, 4, b"port@2"),
        ])
        self.assertEqual(len(here + parent + flag), 72)
        self.assertEqual(len(zero + port), 56)
        self.assertEqual(int.from_bytes(flag[8:16], "little", signed=True), 301)
        self.compare_application(body, LINUX_LIBRARY + VFS_LIBRARY, modules, (
            Some(here + parent + flag), Some(zero + port), Some(port), Some(flag),
            None, None, None,
        ))

    def test_private_helper(self):
        # The private helper participates in encoding but is not published.
        (self.app / "vfs").mkdir()
        shutil.copyfile(ENCODER, self.app / "vfs/dirent64.t")
        body = """
size is vfs dirent64 record-size
empty : List Int is Empty
size (empty append 46)
"""
        (self.app / "application.t").write_text(PREAMBLE + body, encoding="utf-8")
        interpreted = subprocess.run(
            [TOPAL, self.app], cwd=ROOT, capture_output=True, timeout=60,
        )
        self.assertNotEqual(interpreted.returncode, 0)
        self.assertIn(b"E-NAMESPACE-MEMBER-NOT-FOUND", interpreted.stderr)
        self.assertIn(b"record-size", interpreted.stderr)
        source = self.work / "private.t"
        source.write_text(PREAMBLE + VFS_LIBRARY + body, encoding="utf-8")
        output = self.work / "private"
        result = subprocess.run(
            self.compiler_command(0, output, source), cwd=ROOT, capture_output=True, timeout=60,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"E-COMPILER-UNSUPPORTED", result.stderr)
        self.assertIn(b"record-size", result.stderr)
        self.assertFalse(output.exists())
        self.assertFalse(output.with_suffix(".topal.json").exists())


if __name__ == "__main__":
    unittest.main()
