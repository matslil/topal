#!/usr/bin/env python3
"""Check staged Git blobs or a commit range for binary content."""

import argparse
import codecs
import os
import re
import subprocess
import sys


# A Base64 gzip member starts with the magic bytes, deflate method
# and a flags byte with its three reserved bits clear. Look for a
# member long enough to contain the header, stream and trailer.
GZIP_BASE64 = re.compile(rb"H4sI[A-H][A-Za-z0-9+/]{21}")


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


def text_blob(reader, oid):
    reader.stdin.write(oid + b"\n")
    reader.stdin.flush()
    name, kind, size = reader.stdout.readline().split()
    if kind != b"blob" or name != oid:
        raise ValueError("unexpected Git object")
    decode = codecs.getincrementaldecoder("utf-8")()
    valid = True
    tail = b""
    left = int(size)
    while left:
        data = reader.stdout.read(min(left, 65536))
        if not data:
            raise ValueError("truncated Git blob")
        left -= len(data)
        if valid:
            try:
                decode.decode(data, final=left == 0)
                window = tail + data
                valid = b"\0" not in data and not GZIP_BASE64.search(window)
                tail = window[-25:]  # The 26-byte signature may cross a read boundary.
            except UnicodeDecodeError:
                valid = False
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
                if name.lower().endswith((b".gz", b".gzip", b".tgz")):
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", metavar="REVISION",
                        help="inspect a revision or range instead of the Git index")
    args = parser.parse_args()
    return check(history(args.history) if args.history is not None else staged())


if __name__ == "__main__":
    sys.exit(main())
