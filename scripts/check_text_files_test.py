"""Use temporary Git objects to check binary detection and history coverage."""

import base64
import gzip
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


CHECK = Path(__file__).with_name("check_text_files.py").resolve()


class TextFiles(unittest.TestCase):
    def setUp(self):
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

    def check(self, *args, rejected=()):
        result = subprocess.run([sys.executable, "-B", str(CHECK), *args],
                                cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(result.returncode, int(bool(rejected)), result.stderr)
        self.assertIn(f"Rejected {len(rejected)} paths.", result.stdout)
        for name in rejected:
            self.assertIn(repr(name), result.stderr)

    def test_index(self):
        self.stage("split character", b"a" * 65535 + "λ".encode())
        self.stage("empty", b"")
        self.stage("same", b"")
        self.stage("notes", b"valid\n")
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
