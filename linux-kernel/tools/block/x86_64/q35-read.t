use language (version is v0.1)
use library board (version is v0.1)
use library drivers (version is v0.1)
use library transport (version is v0.1)

# TK-X64-Q35-ROOT-001, TK-BLOCK-READ-001. These are ordinary
# observations. No device, guest or partition image is opened.
select-volume is board q35-root root-partition
read is drivers block-read block-read
ask is drivers block-read block-request
result is drivers block-read block-result
finish is drivers block-read block-complete
project is transport virtio-block virtio-read
receive is transport virtio-block virtio-return

empty : List Int is Empty
serial is (unicode-scalar-characters "topal-root") fold empty { bytes, c } bytes append (unicode-scalar-value c)
device is (7, 3, 0, 3, 0, serial)
disk is (7, 3, 25165824, 512, 512)
location is (7, 3, 2048, 4096)
selection is (disk, 1, location)
volume is select-volume (device, selection)
owner is (7, 3, 11)

controller is board q35-root root-controller
queue is board q35-root root-queue
source is (7, 3, 0, 0, 3, 0, 4096)
seed is (8, 3, 0, 0, 6, 0, 4096)
current is controller (Some source)
notification is (1, 0, 0, 2, 0, 2)
report is ((1, 0, 256, 0), notification)

# Two bytes end the first sector. Three begin the next. A stale
# reply cannot advance the request waiting on the second sector.
steps is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 9))
zeros is steps fold (empty append 0) { bytes, i } bytes concat bytes
left is (zeros select-index (0 .. 510)) concat (empty append 11 append 12)
right is (empty append 13 append 14 append 15) concat (zeros select-index (0 .. 509))
window is read (volume, (11, 510, 5, 5))
initial is ask window
range-one is project initial
progress is finish (window, receive ((initial, range-one), (Some 0, left)))
following is ask progress
range-two is project following
correct is receive ((following, range-two), (Some 0, right))
done is finish (progress, correct)
stale is Some (7, 2, 11, 2049, 1)
delayed is finish (progress, receive ((following, stale), (Some 0, right)))

# The last two 4 KiB units of the 12 GiB disk.
large-disk is (7, 3, 25165824, 4096, 65536)
large is select-volume (device, (large-disk, 1, (7, 3, 25165808, 16)))
tail is read (large, (11, 8191, 1, 1))
past is read (large, (11, 8191, 2, 2))
empty-read is read (large, (11, 8192, 0, 0))

(
  (volume,
   select-volume ((7, 3, 0, 6, 0, serial), selection),
   select-volume ((7, 3, 1, 3, 0, serial), selection),
   select-volume ((7, 3, 0, 3, 1, serial), selection),
   select-volume ((7, 3, 0, 3, 0, serial append 1), selection),
   select-volume (device, (disk, 2, location)),
   project (ask (read (volume, (11, 0, 1, 1))))),
  (volume,
   select-volume ((8, 3, 0, 3, 0, serial), selection),
   select-volume ((7, 4, 0, 3, 0, serial), selection),
   select-volume (device, (disk, 1, (8, 3, 2048, 4096))),
   select-volume (device, (disk, 1, (7, 2, 2048, 4096))),
   select-volume (device, ((7, 3, 25165823, 512, 512), 1, location)),
   select-volume (device, (disk, 1, (7, 3, 25165823, 2))),
   project (ask (read (volume, (11, 512, 1, 1))))),
  (range-one, range-two, result (progress, owner), result (done, owner),
   result (done, (7, 4, 11)), ask delayed, result (finish (delayed, correct), owner)),
  (project (ask tail), ask past, result (past, owner), result (empty-read, owner),
   project (ask (read (large, (11, 1024, 1024, 1024))))),
  (current, controller (Some seed), queue (current, Some (source, report)),
   queue (current, Some (seed, report)),
   queue (current, Some (source, ((1, 1, 256, 0), notification))),
   queue (current, Some (source, ((1, 0, 128, 0), notification))),
   queue (current, Some (source, ((1, 0, 256, 1), notification))))
)
