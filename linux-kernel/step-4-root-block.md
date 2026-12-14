# Root storage on the x86-64 reference board

[TK-DEC-450 to 455](design/root-block.md) connect an identified partition
to an ordinary Topal read and a preliminary filesystem observation. This
is hosted evidence with invented contents. No disk or VM was opened.

## Which disk supplies the root

The [manifest](labs/qemu/x86_64/manifest.json) places a 12 GiB disk
at PCI 00:03.0. Its serial is `topal-root`. The seed occupies 00:06.0.
The [two saved Linux inventories](labs/qemu/x86_64/results/verification.json)
identify the root as ext4 on `/dev/vda1`. The rounded size in the report
cannot supply its start or exact extent. The [board comparison](tools/device-tree/test_block_read.py)
checks those records as data. The [selector](kernel/arch/x86_64/board/q35-root.t)
requires matching device and generation observations and partition one.
The seed slot fails even with a matching serial and capacity.

## Following one read

The [byte reader](kernel/drivers/block-read.t) admits only an in-range
request with room for its result. The [virtio conversion](kernel/transport/virtio-block.t)
uses the [protocol sector](knowledge/common/driver-frameworks.md#lk-driver-block-001--partition-reads-over-modern-virtio).
For an invented partition starting at sector 2048 and a 512-byte
transfer limit, a request for five bytes at offset 510 takes two replies.

| Reply | Absolute byte start | Sector | Bytes kept | Visible result |
| --- | ---: | ---: | --- | --- |
| First | 1048576 | 2048 | 11, 12 | Pending |
| Second | 1049088 | 2049 | 13, 14, 15 | 11, 12, 13, 14, 15 |

Changing any request field leaves the original transfer pending. A
matching I/O error terminates it without returning a prefix. A missing
status, short success or invalid octet yields no bytes. The three-part
comparison returns the original relative start of seven and length of
fourteen after skipping the initial padding and trimming the final part.

The first hosted build rejected a remainder expression because the
nonzero divisor check occurred in another function. Keeping the proof
beside the operation resolved the mismatch. The first sector conversion
also needed a local projection of the integer division pair.

The [isolated compiler test](../src/topal-compiler/src/systems_word_predicate.rs)
verified the LLVM for `block-range?` under
[TOPAL-SYSTEMS-NUMERIC-RUNTIME-001](../spec/systems-profile.md#topal-systems-numeric-runtime-001--owned-temporary-numeric-runtime).
Two unsigned 64-bit inputs can require a 65-bit sum. The compiler
reported 320 bytes for source evaluation, 72 for three arguments and
32 for the header, or 424 bytes in all. This check covers one predicate
on x86-64. It does not publish or execute a freestanding reader.

## Primary ext4 record

The [filesystem comparison](tools/device-tree/test_ext4.py) sends the
[primary read](kernel/filesystems/ext4.t) through the board, partition
and transfer modules. With 512-byte logical blocks the two reads start
at sectors 2050 and 2051. With 4096-byte logical blocks one read starts
at sector 2048 and only bytes 1024 through 2047 reach the decoder.
Both return a preliminary layout of 512 blocks of 4096 bytes each,
four groups, 64 inodes per group, 256-byte inodes and 64-byte group
descriptors. The supplied records differ in device geometry. Returning
the right bytes for the wrong region, range or ticket gives no layout.

The [field checks](knowledge/common/kernel-design.md#lk-core-ext4-001--primary-ext4-geometry)
include the original inode layout, a partial last group and a 64-bit
block count. Setting a high count without its feature leaves the low
count unchanged. A different signature, inconsistent dimensions and
a bigalloc layout give separate outcomes. No checksum, feature
compatibility or journal decision follows from the reported geometry.

## Validation and remaining work

The first grouped run stopped with exit code 241 during `test_groups`
after five passing cases. Its report does not identify the cause or
the last tool in that case. The field comparisons now use at most
three complete records in each fresh application. All six group rows
and all six inode and descriptor rows passed in these batches. The
original six-record application remains unverified.

All [18 reader and nine filesystem cases](tools/device-tree/README.md#check-a-root-partition-read)
passed with the same 512 MiB budget and swap disabled. Each comparison
ran through the directory and file interpreters and hosted x86-64
compiler at `-O0` and `-O2`. The isolated compiler test passed against
the final reader with the approved 1455 MiB cap, swap disabled. The
changed Rust file passed its formatting check.

I treated the change as high risk and reviewed unit conversion, end
bounds, stale completions, visibility after failure, provenance and
feature-dependent widths. This was self-review. Live partition
discovery, transport and buffer ownership, cancellation, metadata
integrity, filesystem recovery, writes and mounting remain open.
The [private diagnostic](step-4-status.md#diagnostic-handoff) remains
paused. The comparison depends on no outputs from that operation.
