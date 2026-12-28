"""Use temporary Git objects to check binary detection and history coverage."""

import base64
from contextlib import chdir
import gzip
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

if __package__:
    from . import check_text_files
else:
    import check_text_files


CHECK = Path(__file__).with_name("check_text_files.py").resolve()


class TextFiles(unittest.TestCase):
    def setUp(self):
        # A caller's index or object directory must never receive test data.
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.repo = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.git("init", "--quiet")
        self.git("config", "user.name", "Text check")
        self.git("config", "user.email", "text-check@example.invalid")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def stage(self, name, data):
        (self.repo / name).write_bytes(data)
        self.git("add", "--force", "--", name)

    def commit(self, *parents):
        ancestry = [item for parent in parents for item in ("-p", parent)]
        return self.git("commit-tree", self.git("write-tree"), *ancestry, "-m", "fixture")

    def run_checker(self, *args):
        return subprocess.run([sys.executable, "-B", str(CHECK), *args],
                              cwd=self.repo, capture_output=True, text=True)

    def check(self, *args, rejected=()):
        result = self.run_checker(*args)
        self.assertEqual(result.returncode, int(bool(rejected)), result.stderr)
        self.assertIn(f"Rejected {len(rejected)} paths.", result.stdout)
        for name in rejected:
            self.assertIn(repr(name), result.stderr)

    def state(self):
        # Include unreachable objects. An empty diff alone cannot establish
        # that a rejected path never entered the object database.
        return (self.git("ls-files", "--stage", "-z"),
                self.git("cat-file", "--batch-all-objects", "--batch-check"))

    def test_batch_refusal_writes_nothing(self):
        self.stage("unrelated", b"existing work")
        (self.repo / "good").write_text("new text\n")
        before = self.state()
        encoded = base64.b64encode(gzip.compress(b"synthetic", mtime=0))
        for name, data in [
            ("misnamed", gzip.compress(b"test", mtime=0)),
            ("invalid", b"truncated\xc3"), ("late", b"x" * 65536 + b"\0"),
            ("executable", b"\x7fELF"), ("archive.ZIP", b"text"),
            ("object.O", b"text"), ("log.gz", b"text"),
            ("static-library", b"!<arch>\n"),
            ("encoded", b" " * 65534 + encoded),
        ]:
            with self.subTest(path=name):
                (self.repo / name).write_bytes(data)
                result = self.run_checker("--stage", "--", "good", name)
                self.assertEqual(result.returncode, 1)
                self.assertIn(repr(name), result.stderr)
                self.assertEqual(self.state(), before)

    def test_preview_and_literal_staging(self):
        self.stage("unrelated", b"other edits")
        (self.repo / "note*").write_text("literal")
        (self.repo / "notes").write_bytes(b"\0")
        script = self.repo / "-new script"
        script.write_text("a" * 65535 + "λ\n")
        script.chmod(0o755)
        paths = ("--", "note*", "-new script")
        before = self.state()
        result = self.run_checker("--files", *paths)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.state(), before)
        result = self.run_checker("--stage", *paths)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git("ls-files").splitlines(), ["-new script", "note*", "unrelated"])
        self.assertEqual(self.git("show", ":note*"), "literal")
        self.assertEqual(self.git("show", ":-new script"), script.read_text().strip())
        self.assertTrue(self.git("ls-files", "--stage", "--", "-new script").startswith("100755 "))
        self.assertEqual(self.git("show", ":unrelated"), "other edits")
        self.check()

    def test_conflict_resolution(self):
        # Model the three index stages of a text conflict in this temporary repo.
        entries = []
        for stage, text in enumerate(("base", "ours", "theirs"), 1):
            self.stage(text, text.encode())
            oid = self.git("rev-parse", ":" + text)
            entries.append(f"100644 {oid} {stage}\tconflict\n")
        subprocess.run(["git", "update-index", "--index-info"], input="".join(entries),
                       text=True, cwd=self.repo, check=True)
        before = self.state()
        path = self.repo / "conflict"
        path.write_bytes(b"binary\0")
        self.assertEqual(self.run_checker("--stage", "--", "conflict").returncode, 1)
        self.assertEqual(self.state(), before)
        path.write_text("resolved\n")
        result = self.run_checker("--stage", "--", "conflict")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.git("ls-files", "--unmerged"), "")
        self.assertEqual(self.git("show", ":conflict"), "resolved")

    def test_stage_uses_checked_bytes(self):
        path = self.repo / "report"
        path.write_text("checked\n")
        stage_snapshots = check_text_files.stage_snapshots

        def replace_then_stage(snapshots):
            path.write_bytes(b"replacement\0")
            stage_snapshots(snapshots)

        with chdir(self.repo), patch.object(check_text_files, "stage_snapshots", replace_then_stage):
            check_text_files.worktree(["report"], stage=True)
        self.assertEqual(self.git("show", ":report"), "checked")
        self.assertEqual(self.git("cat-file", "--batch-all-objects", "--batch-check").count("blob"), 1)

    def test_reject_unsafe_selection(self):
        self.stage("partial", b"keep staged")
        (self.repo / "partial").write_text("working copy")
        (self.repo / ".gitignore").write_text("ignored\n")
        (self.repo / ".gitattributes").write_text("filtered filter=example\n")
        (self.repo / "dir").mkdir()
        (self.repo / "link").symlink_to("dir")
        for name in ("ignored", "filtered", "dir/file"):
            (self.repo / name).write_text("text")
        before = self.state()
        for name in ("dir", "link", "link/file", "ignored", "filtered", "partial",
                     ".git/config", "../outside", str(self.repo / "dir/file")):
            with self.subTest(path=name):
                result = self.run_checker("--stage", "--", name)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(repr(name), result.stderr)
                self.assertEqual(self.state(), before)
        for args in [("--stage",), ("--files",), ("dir/file",), ("--stage", "--files", "dir/file")]:
            self.assertEqual(self.run_checker(*args).returncode, 2)
            self.assertEqual(self.state(), before)

    def test_index(self):
        self.stage("split character", b"a" * 65535 + "λ".encode())
        self.stage("empty", b"")
        self.stage("same", b"")
        self.stage("notes", b"valid\n")
        self.stage("terminal.log", b"\x1b[0mtext\n")
        (self.repo / "notes").write_bytes(b"\0")
        self.check()
        self.stage("binary", b"text" * 20000 + b"\0")
        self.stage("truncated", b"\xc3")
        self.stage("log.GZ", b"valid\n")
        self.stage("misnamed", b"\x1f\x8b\x08")
        (self.repo / "binary").write_text("replacement")
        self.check(rejected=("binary", "truncated", "log.GZ", "misnamed"))

    def test_history(self):
        self.stage("removed", b"\0")
        root = self.commit()
        self.git("rm", "--cached", "--force", "--", "removed")
        self.stage("source", b"plain")
        clean = self.commit(root)
        self.check()
        self.check("--history", clean, rejected=("removed",))
        self.check("--history", f"{root}..{clean}")
        self.stage("later", b"\xff")
        other = self.commit(root)
        self.stage("merge-only", b"\0")
        merged = self.commit(clean, other)
        self.check("--history", f"{root}..{merged}", rejected=("later", "merge-only"))

    def test_compressed_recipe(self):
        self.stage("notes", b"An example prefix is H4sI.\n")
        self.stage("manifest", b'{"external_payload": true}')
        self.check()
        encoded = base64.b64encode(gzip.compress(b"synthetic", mtime=0))
        start = b'{"literal_gzip_base64": "'
        # Split the signature across two reads and include a full copy.
        self.stage("recipe", start + encoded + b'"}')
        self.stage("split", start.rjust(65534) + encoded + b'"}')
        self.check(rejected=("recipe", "split"))
        root = self.commit()
        self.git("rm", "--cached", "--force", "--", "recipe", "split")
        clean = self.commit(root)
        self.check()
        self.check("--history", clean, rejected=("recipe", "split"))


if __name__ == "__main__":
    unittest.main()
