#!/usr/bin/env python3
"""Check text before staging, or audit the index or a commit range."""

import argparse
import codecs
from contextlib import ExitStack
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile


# A Base64 gzip member starts with the magic bytes, deflate method
# and a flags byte with its three reserved bits clear. Look for a
# member long enough to contain the header, stream and trailer.
GZIP_BASE64 = re.compile(rb"H4sI[A-H][A-Za-z0-9+/]{21}")
# Allow whitespace and ESC (terminal output in existing text logs).
NON_TEXT = re.compile(rb"[\x00-\x08\x0e-\x1a\x1c-\x1f\x7f]")
BINARY_NAME = re.compile(
    rb"\.(gz|gzip|tgz|xz|bz2|zst|zip|tar|7z|o|obj|a|so(?:\.[^/]*)?|bin|elf|ko|"
    rb"wasm|img|qcow2|raw|exe|dll|dylib|pyc|class|jar|pdf|png|jpe?g|gif|webp)\Z",
    re.IGNORECASE,
)


def git(*args, data=None):
    return subprocess.check_output(["git", *args], input=data)


def staged():
    for entry in git("ls-files", "--stage", "-z").split(b"\0"):
        if entry:
            header, name = entry.split(b"\t", 1)
            mode, oid, stage = header.split()
            if stage != b"0":
                raise ValueError("unresolved index entry")
            yield mode, oid, name


def history(revision):
    commits = git("rev-list", "--end-of-options", revision, "--")
    # Include introductions in merge results, root commits and changes
    # later deleted on this branch. Each entry supplies the new blob ID.
    raw = git("diff-tree", "--stdin", "--root", "-m", "-r", "--raw",
              "--diff-filter=AMT", "--no-commit-id", "--no-renames",
              "--no-abbrev", "-z", data=commits)
    fields = iter(raw.split(b"\0"))
    for header in fields:
        if header:
            _, mode, _, oid, _ = header.split()
            yield mode, oid, next(fields)


def text_stream(source, left, snapshot=None):
    """Consume exactly one blob, optionally retaining approved bytes for staging."""
    decode = codecs.getincrementaldecoder("utf-8")()
    valid = True
    tail = b""
    while left:
        data = source.read(min(left, 65536))
        if not data:
            raise ValueError("truncated input")
        left -= len(data)
        if not tail and data.startswith((b"!<arch>\n", b"!<thin>\n", b"%PDF-")):
            valid = False
        if valid:
            try:
                decode.decode(data, final=left == 0)
                window = tail + data
                valid = not NON_TEXT.search(data) and not GZIP_BASE64.search(window)
                tail = window[-25:]  # The 26-byte signature may cross a read boundary.
            except UnicodeDecodeError:
                valid = False
        if snapshot is not None:
            if not valid:
                return False
            snapshot.write(data)
    return valid


def text_blob(reader, oid):
    reader.stdin.write(oid + b"\n")
    reader.stdin.flush()
    name, kind, size = reader.stdout.readline().split()
    if kind != b"blob" or name != oid:
        raise ValueError("unexpected Git object")
    valid = text_stream(reader.stdout, int(size))
    if reader.stdout.read(1) != b"\n":
        raise ValueError("missing Git object separator")
    return valid


def check(entries):
    valid = {}
    failures = set()
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as reader:
        try:
            for mode, oid, name in entries:
                if mode == b"160000":  # A gitlink names a commit outside this tree.
                    continue
                if BINARY_NAME.search(name):
                    failures.add(name)
                    continue
                if oid not in valid:
                    valid[oid] = text_blob(reader, oid)
                if not valid[oid]:
                    failures.add(name)
        finally:
            reader.stdin.close()
        if reader.wait():
            raise ValueError("Git object reader failed")
    for name in sorted(failures)[:20]:
        print(f"Binary or compressed file: {os.fsdecode(name)!r}", file=sys.stderr)
    print(f"Checked {len(valid)} unique blobs. Rejected {len(failures)} paths.")
    return bool(failures)


def check_paths(paths):
    if git("rev-parse", "--show-prefix") != b"\n":
        raise ValueError("run from the repository root")
    for path in paths:
        if (any(part.lower() in ("", ".", "..", ".git") for part in path.split("/"))
                or Path(path).resolve() != Path.cwd() / path or not Path(path).is_file()):
            raise ValueError(f"expected a regular file without links: {path!r}")
        if BINARY_NAME.search(os.fsencode(path)):
            raise ValueError(f"binary or compressed file name: {path!r}")

    listed = git("--literal-pathspecs", "ls-files", "-z", "-v", "--cached",
                 "--others", "--exclude-standard", "--", *paths)
    # M denotes unmerged entries. A reviewed resolution can replace them,
    # but never overwrite an already staged edit or partial selection.
    eligible = {entry[2:] for entry in listed.split(b"\0")
                if entry.startswith((b"H ", b"? ", b"M "))}
    pending = git("--literal-pathspecs", "diff", "--cached", "--no-renames",
                  "--diff-filter=u", "--name-only", "-z", "--", *paths).split(b"\0")
    for path in paths:
        if os.fsencode(path) not in eligible or os.fsencode(path) in pending:
            raise ValueError(f"ignored, already staged or unavailable: {path!r}")

    # We store bytes verbatim. Refuse paths needing Git conversions rather
    # than invoking a filter on unchecked data or silently skipping one.
    attrs = git("check-attr", "-z", "filter", "working-tree-encoding", "ident",
                "binary", "text", "eol", "crlf", "--", *paths)
    fields = iter(attrs.split(b"\0")[:-1])
    for name, key, value in zip(fields, fields, fields, strict=True):
        if value != b"unspecified":
            raise ValueError(f"unsupported attribute {os.fsdecode(key)} on {os.fsdecode(name)!r}")
    if git("config", "--default", "false", "--get", "core.autocrlf").strip() != b"false":
        raise ValueError("verbatim staging requires core.autocrlf=false")


def stage_snapshots(snapshots):
    entries = []
    for path, mode, snapshot in snapshots:
        snapshot.seek(0)
        oid = subprocess.check_output(["git", "hash-object", "-w", "--stdin"],
                                      stdin=snapshot).strip()
        entries.append(mode + b" " + oid + b"\t" + os.fsencode(path) + b"\0")
    git("update-index", "-z", "--index-info", data=b"".join(entries))


def worktree(paths, stage):
    check_paths(paths)
    with ExitStack() as stack:
        snapshots = []
        for path in paths:
            snapshot = stack.enter_context(tempfile.TemporaryFile())
            with open(path, "rb") as source:
                info = os.fstat(source.fileno())
                if not text_stream(source, info.st_size, snapshot) or source.read(1):
                    raise ValueError(f"binary, compressed or changing file: {path!r}")
            mode = b"100755" if info.st_mode & stat.S_IXUSR else b"100644"
            snapshots.append((path, mode, snapshot))
        # No Git object writes until every candidate has passed. Never
        # reopen a working file that a concurrent build could replace.
        if stage:
            stage_snapshots(snapshots)
    print(f"{'Staged' if stage else 'Checked'} {len(paths)} text files.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--history", metavar="REVISION", help="inspect a revision or range")
    modes.add_argument("--files", action="store_true", help="preview explicit working files")
    modes.add_argument("--stage", action="store_true", help="validate all files, then stage them")
    parser.add_argument("paths", nargs="*")
    args = parser.parse_args()
    if bool(args.paths) != (args.files or args.stage):
        parser.error("provide explicit paths only with --files or --stage")
    try:
        if args.files or args.stage:
            return worktree(args.paths, args.stage)
        return check(history(args.history) if args.history is not None else staged())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Text check failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
