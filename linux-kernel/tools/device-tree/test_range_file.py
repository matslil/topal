"""TK-VFS-RANGE-READ-001 on fixed observations and private byte lists."""

import unittest

from published_directory import VFS_LIBRARY, PublishedComparison
from test_device_tree import Some, display
from test_immutable_file import FILE, MAX, data, replies


VIEW = (7, 3, 1048576, 2097152, 13, 0, 5, 0o644, 2)
OPEN = f"""
start is vfs immutable-file range-open
duplicate is vfs immutable-file range-duplicate
close is vfs immutable-file range-close
state is vfs immutable-file range-state
answer is vfs immutable-file range-reply
limits is (11, {MAX}, 4)
view is {display(VIEW)}
grant is Some view
opened is start (limits, (grant, grant))
"""
READ = f"""
prepare is vfs immutable-file range-prepare
request is vfs immutable-file range-request
accept is vfs immutable-file range-receive
offer is vfs immutable-file range-transfer
finish is vfs immutable-file range-finish
sequential : Optional Int is None
missing : Optional List Int is None
left : List Int is {display(b"ab")}
right : List Int is {display(b"cd")}
last : List Int is {display(b"e")}
full is left concat right
shared is duplicate (state opened, (11, 1))
first is prepare (state shared, ((11, 1), sequential, 10, Some 4))
half is accept (first, Some (view, 0, left))
ready is accept (half, Some (view, 2, right))
"""


class RangeFile(PublishedComparison):
    def compare_ranges(self, body, *expected):
        self.show_stages = True
        self.compare_text(OPEN + body, VFS_LIBRARY, [FILE], replies(*expected), check_file=True)

    def test_aliases(self):
        self.compare_ranges("""
b is duplicate (state opened, (11, 1))
c is close (state b, (11, 1))
d is duplicate (state c, (11, 1))
e is close (state d, (12, 2))
f is duplicate (state e, (11, 2))
g is close (state f, (11, 2))
h is close (state g, (11, 3))
i is duplicate (state h, (11, 3))
(answer opened, answer b, answer c, answer d, answer e, answer f, answer g, answer h, answer i)
""", "FileReference (11, 1)", "FileReference (11, 2)", "FileClosed",
                            "NoFileReference", "NoFileReference", "FileReference (11, 3)",
                            "FileClosed", "FileReleased", "NoFileReference")

    def test_grant(self):
        cases = []
        for i in range(len(VIEW)):
            other = VIEW[:i] + (VIEW[i] + 1,) + VIEW[i + 1:]
            cases.append(f"answer (start (limits, (grant, Some {display(other)})))")
        self.compare_ranges("""
absent : Optional (Int, Int, Int, Int, Int, Int, Int, Int, Int) is None
(answer (start (limits, (absent, absent))), answer (start (limits, (grant, absent))),
 answer (start (limits, (absent, grant))),
 """ + ",\n ".join(cases) + ")", "InvalidBacking", "NoFileReference", "InvalidBacking",
                            *(["NoFileReference"] * len(cases)))

    def test_delivery(self):
        self.compare_ranges(READ + """
taken is finish (ready, Some full)
again is prepare (state taken, ((11, 2), sequential, 10, Some 1))
done is finish (accept (again, Some (view, 4, last)), Some last)
end is prepare (state done, ((11, 1), sequential, 1, sequential))
(request first, request half, request ready, offer half, offer ready,
 answer taken, request again, answer done, request end, answer (finish (end, missing)))
""", display(Some((VIEW, 0, 4))), display(Some((VIEW, 2, 2))), "None", "None",
                            display(Some(b"abcd")), data(0, b"abcd", 4), display(Some((VIEW, 4, 1))),
                            data(4, b"e", 5), "None", data(5, b"", 5))

    def test_position(self):
        self.compare_ranges(READ + """
taken is finish (ready, Some full)
positional is prepare (state taken, ((11, 2), Some 2, 2, Some 2))
read is finish (accept (positional, Some (view, 2, right)), Some right)
again is prepare (state read, ((11, 1), sequential, 90, Some 1))
(answer read, request again)
""", data(2, b"cd", 4), display(Some((VIEW, 4, 1))))

    def test_quantum(self):
        body = bytes(range(256))
        view = VIEW[:6] + (257,) + VIEW[7:]
        bindings = []
        block = self.bind_bytes(0, body, bindings)
        self.compare_ranges(READ + "\n".join(bindings) + f"""
large is {display(view)}
file is start ((13, {MAX}, 256), (Some large, Some large))
reading is prepare (state file, ((13, 1), sequential, {MAX}, Some 256))
received is accept (reading, Some (large, 0, {block}))
result is finish (received, Some {block})
overflow is prepare (state result, ((13, 1), sequential, {MAX}, Some 1))
remaining is prepare (state result, ((13, 1), sequential, 2, Some 1))
(request reading, answer result, answer (finish (overflow, missing)), request remaining)
""", display(Some((view, 0, 256))), data(0, body, 256),
                            "InvalidFileInterval", display(Some((view, 256, 1))))

    def test_receipt(self):
        self.compare_ranges(READ + """
bad is finish (ready, Some (right concat left))
again is prepare (state bad, ((11, 2), sequential, 10, Some 4))
(answer (finish (first, missing)), answer (finish (half, Some left)),
 answer (finish (ready, missing)), answer (finish (ready, Some left)),
 answer bad, request again)
""", *(["UnconfirmedFileRead"] * 5), display(Some((VIEW, 0, 4))))

    def test_storage(self):
        other = display((7, 3, 1048576, 2097152, 13, 1, 5, 0o644, 2))
        self.compare_ranges(READ + f"""
absent : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, List Int) is None
empty : List Int is Empty
extra is accept (ready, Some (view, 4, last))
bad is accept (half, Some ({other}, 2, right))
refusal is finish (bad, missing)
again is prepare (state refusal, ((11, 2), sequential, 10, Some 4))
(answer refusal, offer bad, request again,
 answer (finish (accept (half, absent), missing)),
 answer (finish (accept (half, Some (view, 1, right)), missing)),
 answer (finish (accept (half, Some (view, 2, empty)), missing)),
 answer (finish (accept (half, Some (view, 2, full)), missing)),
 answer (finish (accept (half, Some (view, 2, empty append 256)), missing)),
 answer (finish (accept (half, Some (view, 2, empty append -1)), missing)),
 answer (finish (extra, missing)))
""", "InvalidBacking", "None", display(Some((VIEW, 0, 4))), *(["InvalidBacking"] * 7))

    def test_admission(self):
        self.compare_ranges(READ + f"""
closed is close (state shared, (11, 1))
current is state closed
early is prepare (current, ((11, 1), Some -1, 1, Some 1))
stale is prepare (current, ((11, 1), Some 0, -1, sequential))
bad is prepare (current, ((11, 2), sequential, -1, Some 1))
overflow is prepare (current, ((11, 2), Some {MAX}, 1, Some 1))
short is prepare (current, ((11, 2), sequential, 5, Some 3))
unknown is prepare (current, ((11, 2), sequential, 1, sequential))
eof is prepare (current, ((11, 2), Some {MAX}, 0, sequential))
zero is prepare (current, ((11, 2), sequential, 0, sequential))
(answer (finish (early, missing)), answer (finish (stale, missing)),
 answer (finish (bad, missing)), answer (finish (overflow, missing)),
 request short, answer (finish (short, missing)), answer (finish (unknown, missing)),
 answer (finish (eof, missing)), request zero, answer (finish (zero, missing)),
 answer (finish (zero, Some left)))
""", "InvalidFileInterval", "NoFileReference", "InvalidFileInterval",
                            "InvalidFileInterval", "None", "TransferRefused", "UnconfirmedFileRead",
                            data(MAX, b"", 0), "None", data(0, b"", 0), "UnconfirmedFileRead")

    def test_path_stat(self):
        # TK-DEC-559. The mount number, storage owner, device number
        # and open description are independent.
        times = (-1, 999999999, 13, 4, 5, 6)
        expected = display(Some(((256, 13, 0o100644, 2, 1000, 1001, 5, 1024, 2), times)))
        self.compare_ranges(f"""
by-name is vfs immutable-file range-path-stat
by-slot is vfs immutable-file range-slot-stat
path : List Int is {display(b"bin//shell")}
query is (9, path, true, 3)
storage is (1000, 1001, 1024, 2)
times is {display(times)}
observation is Some (query, 8, view, storage, times)
permission is Some (query, 8, view, 256, 1000, 1001)
file-stat is Some (11, view, storage, times)
file-access is Some (11, view, 256, 1000, 1001)
named is by-name (observation, permission)
held is by-slot ((state opened, Some (11, 1)), (file-stat, file-access))
changed is {display((*VIEW[:5], 1, *VIEW[6:]))}
shorter : List Int is {display(b"bin/shell")}
absent : Optional ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
(named, held, by-name (observation, absent),
 by-name (observation, Some ((8, path, true, 3), 8, view, 256, 1000, 1001)),
 by-name (observation, Some ((9, shorter, true, 3), 8, view, 256, 1000, 1001)),
 by-name (observation, Some ((9, path, false, 3), 8, view, 256, 1000, 1001)),
 by-name (observation, Some ((9, path, true, 2), 8, view, 256, 1000, 1001)),
 by-name (observation, Some (query, 8, changed, 256, 1000, 1001)),
 by-name (observation, Some (query, 8, view, 256, 1000, 1002)),
 by-name (observation, Some (query, 4, view, 256, 1000, 1001)))
""", expected, expected, *(["None"] * 8))

    def test_directory_stat(self):
        # TK-DEC-560. The mode includes setgid and the separate directory type.
        times = (-1, 999999999, 13, 4, 5, 6)
        expected = display(Some(((256, 11, 0o42755, 3, 1000, 1001, 1024, 1024, 2), times)))
        self.compare_ranges(f"""
by-name is vfs immutable-file range-path-stat
path : List Int is {display(b"bin///")}
q is (9, path, false, 3)
folder is {display((*VIEW[:4], 11, 0, 1024, 0o2755, 3))}
storage is (1000, 1001, 1024, 2)
times is {display(times)}
observation is Some (q, 4, folder, storage, times)
permission is Some (q, 4, folder, 256, 1000, 1001)
(by-name (observation, permission),
 by-name (observation, Some (q, 8, folder, 256, 1000, 1001)),
 by-name (Some (q, 10, folder, storage, times), Some (q, 10, folder, 256, 1000, 1001)),
 by-name (observation, Some (q, 4, folder, 256, 1001, 1001)))
""", expected, "None", "None", "None")

    def test_link_stat(self):
        # TK-DEC-564. Both grants can agree and still be inapplicable.
        times = (-1, 999999999, 13, 4, 5, 6)
        fields = (256, 13, 0o120777, 1, 1000, 1001, 7, 1024, 0)
        expected = display(Some((fields, times)))
        link = (*VIEW[:6], 7, 0o777, 1)
        self.compare_ranges(f"""
by-name is vfs immutable-file range-path-stat
path : List Int is {display(b"bin//sh")}
q is (9, path, false, 0)
follow is (9, path, true, 0)
trailing is (9, path append 47, false, 0)
bad is (9, path append 0 append 120, false, 0)
link is {display(link)}
long is {display((*link[:6], 60, *link[7:]))}
zero is {display((*link[:6], 0, *link[7:]))}
storage is (1000, 1001, 1024, 0)
times is {display(times)}
observation is Some (q, 10, link, storage, times)
permission is Some (q, 10, link, 256, 1000, 1001)
(by-name (observation, permission),
 by-name (observation, Some (q, 8, link, 256, 1000, 1001)),
 by-name (observation, Some (q, 10, link, 256, 1001, 1001)),
 by-name (observation, Some ((9, path, false, 1), 10, link, 256, 1000, 1001)),
 by-name (Some (follow, 10, link, storage, times), Some (follow, 10, link, 256, 1000, 1001)),
 by-name (Some (trailing, 10, link, storage, times), Some (trailing, 10, link, 256, 1000, 1001)),
 by-name (Some (bad, 10, link, storage, times), Some (bad, 10, link, 256, 1000, 1001)),
 by-name (Some (q, 10, long, storage, times), Some (q, 10, long, 256, 1000, 1001)),
 by-name (Some (q, 10, zero, storage, times), Some (q, 10, zero, 256, 1000, 1001)),
 by-name (Some (q, 10, link, (1000, 1001, 1024, 1), times), permission))
""", expected, *(["None"] * 9))

    def test_root_stat(self):
        # TK-DEC-561. The selector, observation and grant are independent.
        root = (*VIEW[:4], 2, 17, 4096, 0o755, 3)
        times = (-1, 999999999, 13, 4, 5, 6)
        fields = (256, 2, 0o40755, 3, 1000, 1001, 4096, 4096, 8)
        self.compare_ranges(f"""
by-mount is vfs immutable-file range-root-stat
root-id is {display(root)}
stale is {display((*root[:5], 16, *root[6:]))}
bad is {display((*root[:7], 4096, 3))}
storage is (1000, 1001, 4096, 8)
times is {display(times)}
observation is Some ((9, root-id), storage, times)
permission is Some (9, root-id, 256, 1000, 1001)
none : Optional Int is None
missing : Optional ((Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int)), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
(by-mount (Some 9, (observation, permission)),
 by-mount (none, (observation, permission)),
 by-mount (Some 7, (observation, permission)),
 by-mount (Some 9, (missing, permission)),
 by-mount (Some 9, (observation, absent)),
 by-mount (Some 9, (Some ((7, root-id), storage, times), permission)),
 by-mount (Some 9, (observation, Some (7, root-id, 256, 1000, 1001))),
 by-mount (Some 9, (observation, Some (9, stale, 256, 1000, 1001))),
 by-mount (Some 9, (observation, Some (9, root-id, 256, 1000, 1002))),
 by-mount (Some 9, (Some ((9, bad), storage, times), Some (9, bad, 256, 1000, 1001))),
 by-mount (Some 0, (Some ((0, root-id), storage, times), Some (0, root-id, 256, 1000, 1001))))
""", display(Some((fields, times))), *(["None"] * 10))

    def test_listing_stat(self):
        # TK-DEC-562. The last row differs only in the component bytes.
        from test_dirent64 import CURSOR

        folder = (*VIEW[:4], 11, 17, 4096, 0o755, 3)
        times = (-1, 999999999, 13, 4, 5, 6)
        fields = (256, 11, 0o40755, 3, 1000, 1001, 4096, 4096, 8)
        expected = display(Some((fields, times)))
        self.show_stages = True
        self.compare_text(f"""
confirm is vfs directory directory-stat-observation
observe is vfs immutable-file range-directory-stat
folder is {display(folder)}
stale is {display((*folder[:5], 16, *folder[6:]))}
rows : List (Int, Int, Int, List Int) is Empty
dot : List Int is {display(b".")}
bin-name : List Int is {display(b"bin")}
lib-name : List Int is {display(b"lib")}
parent is rows append (11, 12, 4, dot) append (2, 24, 4, dot concat dot)
listing is parent append (15, 4096, 4, bin-name)
other is parent append (15, 4096, 4, lib-name)
storage is (1000, 1001, 4096, 8)
times is {display(times)}
facts is ((9, folder), storage, times)
permission is Some (9, folder, 256, 1000, 1001)
observation is Some (5, listing, facts)
pair is Some (5, 1)
checked is Some (5, 1, listing)
bound is (pair, checked)
current is confirm (bound, observation)
alias is Some (5, 2, listing)
none : Optional (Int, Int) is None
missing : Optional (Int, Int, List (Int, Int, Int, List Int)) is None
absent : Optional (Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
(observe (current, permission),
 observe (confirm ((Some (5, 2), alias), observation), permission),
 confirm ((pair, alias), observation),
 confirm ((none, checked), observation),
 confirm ((pair, missing), observation),
 confirm ((pair, Some (5, 1, other)), observation),
 confirm ((pair, Some (5, 1, parent)), observation),
 confirm (bound, Some (5, parent, facts)),
 confirm ((Some (5, 0), Some (5, 0, listing)), observation),
 confirm ((Some (6, 1), Some (6, 1, listing)), observation),
 observe (current, absent),
 observe (current, Some (7, folder, 256, 1000, 1001)),
 observe (current, Some (9, stale, 256, 1000, 1001)),
 observe (current, Some (9, folder, 256, 1000, 1002)))
""", VFS_LIBRARY, [CURSOR, FILE], replies(expected, expected, *(["None"] * 12)),
                          check_file=True)

    def test_path_stat_invalid(self):
        self.compare_ranges("""
by-name is vfs immutable-file range-path-stat
path : List Int is Entry (120, Empty)
blank : List Int is Empty
q is (9, path, true, 3)
zero is (0, path, true, 3)
negative is (9, path, true, -1)
missing is (9, blank, true, 3)
bad is (7, 3, 1048576, 2097152, 13, 0, 5, 4096, 2)
storage is (1000, 1001, 1024, 2)
times is (0, 0, 0, 0, 0, 0)
absent : Optional ((Int, List Int, Boolean, Int), Int, (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)) is None
(by-name (absent, Some (q, 8, view, 256, 1000, 1001)),
 by-name (Some (zero, 8, view, storage, times), Some (zero, 8, view, 256, 1000, 1001)),
 by-name (Some (negative, 8, view, storage, times), Some (negative, 8, view, 256, 1000, 1001)),
 by-name (Some (missing, 8, view, storage, times), Some (missing, 8, view, 256, 1000, 1001)),
 by-name (Some (q, 8, bad, storage, times), Some (q, 8, bad, 256, 1000, 1001)))
""", *(["None"] * 5))

    def test_metadata(self):
        invalid = []
        for i, value in enumerate((0, 0, -1, 0, 0, -1, -1, 4096, 0)):
            bad = display(Some(VIEW[:i] + (value,) + VIEW[i + 1:]))
            invalid.append(f"answer (start (limits, ({bad}, {bad})))")
        self.compare_ranges("""
(answer (start ((0, 5, 1), (grant, grant))),
 answer (start ((11, 5, 0), (grant, grant))),
 answer (start ((11, 4, 1), (grant, grant))),
 answer (start ((11, 5, 1), (grant, grant))),
 """ + ",\n ".join(invalid) + ")", *(["InvalidBacking"] * 3),
                            "FileReference (11, 1)", *(["InvalidBacking"] * 9))


if __name__ == "__main__":
    unittest.main()
