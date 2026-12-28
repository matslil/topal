"""Exercise the published Topal modules without joining their source texts."""

import hashlib
import json
import subprocess
import unittest
from unittest.mock import call, patch

from published_directory import (
    FIRMWARE_LIBRARY, LINUX_LIBRARY, TARGET, VFS_LIBRARY, PublishedComparison,
)
from test_compiled_policy import ROOT, TOPAL
from test_device_tree import SOURCE as FIRMWARE, Some
from test_dirent64 import CURSOR, PREAMBLE, SOURCE as ENCODER, record
from test_firmware_directory import SOURCE as BINDING
from test_firmware_identities import SOURCE as IDENTITIES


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


class PublishedDirectory(PublishedComparison):
    def test_module_declaration(self):
        # Inspect the reviewed declaration before staging any dependency.
        original = self.work / "vfs/sample.t"
        original.parent.mkdir()
        staged = self.app / "vfs/sample.t"
        with patch.object(self, "output") as run:
            original.write_bytes(b"use language (version is v0.2)\n42\n")
            with self.assertRaisesRegex(AssertionError, "review the declaration"):
                self.stage_module(original)
            self.assertFalse(staged.exists())
            expected = (PREAMBLE + "42\n").encode()
            original.write_bytes(expected)
            self.assertEqual(self.stage_module(original), {
                "identity": "vfs.sample", "sha256": hashlib.sha256(expected).hexdigest(),
            })
            self.assertEqual(staged.read_bytes(), expected)
            run.assert_not_called()

    def test_fixture_order(self):
        # A bad expectation should be diagnosed before invoking either tool.
        first = self.work / "linux/sample.t"
        second = self.work / "vfs/sample.t"
        for module in (first, second):
            module.parent.mkdir()
            module.write_text(PREAMBLE + "pub answer is 42\n", encoding="utf-8")
        with patch.object(self, "output") as run:
            for modules in ([second, first], [first, first]):
                with self.subTest(modules=modules):
                    with self.assertRaisesRegex(AssertionError, "identity order"):
                        self.compare_text("42\n", LINUX_LIBRARY + VFS_LIBRARY, modules, "42")
                    self.assertFalse(any(self.app.iterdir()))
            run.assert_not_called()

    def test_unexpected_sibling_stops_before_staging(self):
        extra = self.app / "sibling.t"
        extra.write_text(PREAMBLE + "1\n", encoding="utf-8")
        with patch.object(self, "output") as run:
            with self.assertRaisesRegex(AssertionError, "unexpected application inputs"):
                self.compare_text("42\n", "", [], "42", check_file=True)
            run.assert_not_called()
            self.assertEqual(list(self.app.iterdir()), [extra])

    def test_existing_caller_stops_before_staging(self):
        directory = self.work / "caller"
        directory.mkdir()
        extra = directory / "sibling.t"
        extra.write_text(PREAMBLE + "1\n", encoding="utf-8")
        with patch.object(self, "stage_modules") as stage, patch.object(self, "output") as run:
            with self.assertRaises(FileExistsError):
                self.compare_text("42\n", "", [], "42", separate_libraries=True)
            stage.assert_not_called()
            run.assert_not_called()
        self.assertEqual(list(directory.iterdir()), [extra])
        self.assertFalse(any(self.app.iterdir()))

    def test_separate_library_callers(self):
        module = self.work / "vfs/sample.t"
        module.parent.mkdir()
        module.write_text(PREAMBLE + "pub answer is 42\n", encoding="utf-8")
        body = "vfs sample answer\n"
        directory = self.work / "caller"
        script = self.work / "caller.t"
        command = [TOPAL, "--library-root", self.app]
        with patch.object(self, "output", side_effect=[b"42\n", b"41\n"]) as run:
            with self.assertRaises(AssertionError):
                self.compare_text(body, VFS_LIBRARY, [module], "42", check_file=True, separate_libraries=True)
            self.assertEqual(run.call_args_list, [call([*command, directory]), call([*command, script])])
        entry = directory / "application.t"
        self.assertEqual(list(directory.iterdir()), [entry])
        self.assertEqual(entry.read_text(encoding="utf-8"), PREAMBLE + VFS_LIBRARY + body)
        self.assertEqual(entry.read_bytes(), script.read_bytes())
        self.assertEqual((self.app / "vfs/sample.t").read_bytes(), module.read_bytes())
        self.assertFalse((self.app / "application.t").exists())
        self.assertFalse((self.work / "records.t").exists())

    def test_interpreter_disagreement_stops_comparison(self):
        # A combined check must never fall back to a compiler-only comparison.
        with patch.object(self, "output", return_value=b"41\n") as run:
            with self.assertRaises(AssertionError):
                self.compare_text("42\n", "", [], "42")
            run.assert_called_once_with([TOPAL, "--library-root", self.app, self.app])
            self.assertFalse((self.work / "records.t").exists())

    def test_file_disagreement_stops_before_compilation(self):
        with patch.object(self, "output", side_effect=[b"42\n", b"41\n"]) as run:
            with self.assertRaises(AssertionError):
                self.compare_text("42\n", "", [], "42", check_file=True)
            command = [TOPAL, "--library-root", self.app]
            self.assertEqual(run.call_args_list, [
                call([*command, self.app]), call([*command, self.work / "caller.t"]),
            ])
            self.assertFalse((self.work / "records.t").exists())

    def test_missing_metadata_stops_later_profiles(self):
        # A compiler mock reports success but never supplies its build record.
        source = self.work / "records.t"
        output = self.work / "records-O0"
        with patch.object(self, "output", return_value=b"") as run:
            with self.assertRaises(FileNotFoundError) as failure:
                self.compare_profiles("42\n", "", [], b"42\n")
            run.assert_called_once_with(self.compiler_command(0, output, source))
            self.assertIn("hosted comparison stopped at -O0", failure.exception.__notes__)

    def test_metadata_before_execution(self):
        # Synthetic metadata and a mock. No tool or application is started.
        source_digest = hashlib.sha256((PREAMBLE + "42\n").encode()).hexdigest()
        output = self.work / "sample"
        fixture = b"plain text"
        output.write_bytes(fixture)
        executable = {"kind": "executable", "sha256": hashlib.sha256(fixture).hexdigest()}
        record_path = output.with_suffix(".topal.json")
        deps = [
            {"identity": "linux.boot-namespace", "sha256": "1" * 64},
            {"identity": "vfs.descriptor-arguments", "sha256": "2" * 64},
        ]
        complete = {
            "schema": "topal.native-artifact/1", "target_triple": TARGET, "optimization": 0,
            "source_sha256": source_digest, "dependencies": deps, "native_slices": [executable],
        }
        with patch.object(self, "output", return_value=b"42\n") as run:
            with self.assertRaises(FileNotFoundError):
                self.check_output(output, source_digest, deps, 0, b"42\n")
            for change in (
                {"schema": "future"}, {"target_triple": "other"}, {"optimization": 2},
                {"optimization": False}, {"native_slices": [executable, executable]},
                {"native_slices": [dict(executable, kind="object")]},
                {"native_slices": [dict(executable, sha256="0" * 64)]},
                {"source_sha256": "0" * 64}, {"dependencies": []},
                {"dependencies": deps[::-1]},
                {"dependencies": [deps[0], deps[0]]},
                {"dependencies": [deps[0], dict(deps[1], sha256="3" * 64)]},
            ):
                with self.subTest(change=change):
                    record_path.write_text(json.dumps(complete | change), encoding="utf-8")
                    with self.assertRaises(AssertionError):
                        self.check_output(output, source_digest, deps, 0, b"42\n")
            run.assert_not_called()
            record_path.write_text(json.dumps(complete), encoding="utf-8")
            self.check_output(output, source_digest, deps, 0, b"42\n")
            run.assert_called_once_with([output])

    def test_record_module(self):
        here = record(102, 1, 4, b".")
        parent = record(101, 2, 4, b"..")
        self.compare_application(RECORDS, VFS_LIBRARY, [ENCODER], (
            Some([24, 24]), Some(here + parent), Some(parent), None,
        ))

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

    def test_published_page(self):
        # Keep the application, decoder, VFS, personality and target adapter
        # separate. The host fixture stages both VFS source roots together.
        modules = [FIRMWARE, BINDING, CURSOR, ENCODER, IDENTITIES]
        libraries = FIRMWARE_LIBRARY + LINUX_LIBRARY + VFS_LIBRARY
        body = self.bound_snapshot() + """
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
        self.stage_module(ENCODER)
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
