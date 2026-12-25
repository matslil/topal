use language (version is v0.1)
use library memory (version is v0.1)
use library policy (version is v0.1)
use library startup (version is v0.1)
use library std (version is v0.1)
use library vfs (version is v0.1)

# TK-DEC-650, TK-DEC-651, TK-DEC-652. A synthetic program and interpreter share
# one reservation with the stack. Each reply carries at most one
# transfer, construction request or descriptor decision.
empty : List Int is Empty
zeros is empty append 0 append 0
pad4 is zeros concat zeros
pad8 is pad4 concat pad4
pad16 is pad8 concat pad8
pad32 is pad16 concat pad16
pad64 is pad32 concat pad32
pad128 is pad64 concat pad64
pad256 is pad128 concat pad128
pad512 is pad256 concat pad256
pad1024 is pad512 concat pad512
pad2048 is pad1024 concat pad1024
blank is pad2048 concat pad2048
clear is pad64 concat blank

# The test supplies one row per observed record. A negative count
# denotes that many observed zero bytes. Check the full expanded size
# and never borrow a missing byte from a subsequent record.
extend is fn (bytes : List Int, value : Int) -> List Int
  value < 0
    true then bytes concat (clear select-index (0 .. (0 - value)))
    false then bytes append value

expand is fn ((valid : Boolean, bytes : List Int), value : Int) -> (Boolean, List Int)
  valid and ((value >= -4160) and (value <= 255))
    false then (false, bytes)
    true then (true, extend (bytes, value))

complete is fn ((valid : Boolean, bytes : List Int), size : Int) -> List Int
  valid and ((entry-count bytes) = size)
    false then empty
    true then bytes

decode is fn (row : List Int) -> List Int
  complete ((row fold (true, empty) { state, value } expand (state, value)), 4160)

at is fn (records : List List Int, index : Int) -> List Int
  first (records select-index (index .. (index + 1)))
    None then empty
    Some bytes then bytes

# The file provider supplies ordinary text through two private readers.
source is (31, 7, 42, 42, 5, 2024544)
submitted is empty append 47 append 98 append 105 append 110 append 47 append 100 append 101 append 109 append 111
loader is empty append 47 append 108 append 105 append 98 append 47 append 108 append 100
demo is empty append 100 append 101 append 109 append 111
ld is empty append 108 append 100
primary is (5, 3, 1048576, 2097152, 13, 27, 32768, 493, 2)
secondary is (5, 3, 1048576, 2097152, 14, 28, 4096, 365, 1)
primary-query is (7, demo, true, 40)
secondary-query is (9, ld, true, 40)
times is (0, 0, 0, 0, 0, 0)
main-stat is Some (primary-query, 8, primary, (10, 11, 1024, 64), times)
peer-stat is Some (secondary-query, 8, secondary, (10, 11, 1024, 8), times)
pin is vfs immutable-file range-pin-member
member is pin (main-stat, Some (Some (31, 7, submitted), primary-query, 8, primary, 8))
other-member is pin (peer-stat, Some (Some (8, 41, loader), secondary-query, 8, secondary, 5))
main-grant is Some (source, submitted, 8, 32768, 493, 41)
allowed is Some (8, 41, loader, 5, 4096, 365, 42)
grant is (confirmed is main-grant, query is primary-query, view is primary, maximum is 65536, capacity is 256)
other-grant is (confirmed is allowed, query is secondary-query, view is secondary, maximum is 65536, capacity is 256)
original-file is vfs immutable-file range-open-main ((member, main-grant), grant)
readers is vfs immutable-file range-program-pair ((original-file, other-member, allowed), other-grant)
keys is vfs immutable-file range-program-keys
read-file is vfs immutable-file range-program-image-read
advance is vfs immutable-file range-program-advance
answer is vfs immutable-file range-program-answer
stop is vfs immutable-file range-program-stop
done : Optional ((Int, Int, Int, Int, Int, Int, Int, Int, Int), Int, Int) is None

# Copy the request, reserve the pair, and obtain the first 232 bytes
# from two observations of the main file.
request is (source is Some source, target is Some (8, 41, 32768), soft is 8388608, staging is 8388608, filename is submitted append 0)
vectors : List (List Int, Optional Boolean) is Empty
one-empty is vectors append (empty, Some true)
argv is Some (one-empty append (empty append 255 append 128, Some true), Some true)
envp is Some (vectors append (empty append 75 append 61 append 65, Some true) append (empty, Some true), Some true)
program is startup exec request-input (request, (argv, envp))
copied is startup exec request-load program
empty-rows : List (Int, Int, Int, Int, Int, Int, Int) is Empty
unused : List (Int, Int) is Empty
no-files : List (Int, Int, Int) is Empty
files is no-files append (8, 41, 32768) append (5, 42, 4096)
main-rows is empty-rows append (0, 4, 0, 4096, 232, 232, 4096) append (2, 5, 4097, 12289, 0, 2, 8192)
main is Some (8, 41, 32768, 3, 12289, 64, 3, main-rows)
peer is Some (5, 42, 4096, 3, 8194, 64, 1, empty-rows append (0, 5, 0, 8192, 2, 4, 4096))
inputs is (order is unused append (8, 41) append (5, 42), main is main, interpreter is peer, versions is files)
no-targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean) is Empty
guards is unused append (45056, 49152)
pinned is no-targets append (83, 201, 32768, 36864, true, false, true)
reserved-ranges is memory image-space exclusions (guards, pinned)
# The reservation starts a page below the occupied stack.
space is (main is Some (8, 41, 12288), interpreter is Some (5, 42, 28672), page is 4096, minimum is 4096, ceiling is 65536, occupied is reserved-ranges, low is 49152, high is 65536)
reserved is policy elf-loads reserve-program (inputs, space)
admitted is (program, (main is main-grant, retained is allowed, versions is files))
owners is startup exec request-owners
live is owners (admitted, (keys readers, Some source, Some (31, 8)))
session is policy elf-loads private-image-begin ((reserved, copied), (live, 11, 18, 256, 6))
read is policy elf-loads private-image-read
stage is policy elf-loads private-image-stage
fill is policy elf-loads private-image-zero
confirm is policy elf-loads private-image-stored
offer is policy elf-loads private-image-words
front is read-file ((readers, 256), read (session, live))
eight is empty append 97 append 98 append 99 append 100 append 101 append 102 append 103 append 104
sixteen is eight concat eight
chunk is sixteen concat sixteen
block is chunk concat chunk
left is Some (primary, 0, block concat block)
right is Some (primary, 128, (block concat chunk) concat eight)
start is Some (41, 0, 232)
more is Some (primary, 128, 104)
partial is advance ((front, left), (start, left, more))
whole is advance ((partial, right), (start, right, done))
first-live is owners (admitted, (keys whole, Some source, Some (31, 8)))
a is stage ((session, first-live), (answer whole, ((31, 8, 11, 12288), blank)))
main-tail is stop whole
second-live is owners (admitted, (keys main-tail, Some source, Some (31, 8)))
peer-data is Some (secondary, 0, empty append 111 append 107)
tail-key is (31, 8, 13, 28672)
layout : List (Int, Int, Int, Int, Int, Int, Int, Int, Int) is Empty
header is (8, 41, 0, 0, 232, 232, 12288, 4096, 4)
zero is (8, 41, 2, 4097, 0, 2, 20481, 4096, 5)
other is (5, 42, 0, 0, 2, 4, 28672, 4096, 5)
segments is layout append header append zero append other

# Independent expected access, slot coverage and descriptor decision.
cpu is Some (2147483649, 2, 4096, Some 32768, true)
ids is Some (101, 102, 103, 104, true, true, Some 0)
entropy is collect (0 iterate ({ i } i + 1) take-while ({ i } i < 16))
machine is (owner is (31, 8), adjustment is 8191, machine is cpu, task is ids, entropy is entropy)
key0 is (31, 8, 15, 53248)
key1 is (31, 8, 16, 57344)
key2 is (31, 8, 17, 61440)
no-access : List (Int, Int, Boolean, Boolean, Boolean) is Empty
file-access is no-access append (12288, 16384, true, false, false) append (20480, 24576, true, false, true) append (28672, 32768, true, false, true)
access is file-access append (53248, 65536, true, true, false)
granted is Some (source, 8, 41, 32768, 8)

# TK-DEC-656. Descriptors 0 and 2 close on exec. Descriptor 1
# keeps the first file description alive. The release report is
# independent of the loader, the walk and the proposed releases.
construction is (31, 8, 11, 73, 91)
original is vfs descriptors slots-running-image (Some source, Some (5, false, 2024544, 493, 1))
table is vfs descriptors slots-state
commit is vfs descriptors slots-finish
acquired is vfs descriptors slots-report
allocate is vfs descriptors slots-open
base is vfs descriptors slots-empty 16
opened is allocate (base, (true, 0))
saved is table (commit (base, (opened, acquired (Some (1, 1)))))
alias is vfs descriptors slots-duplicate (saved, (0, 1, false))
shared is table (commit (saved, (alias, acquired (Some (1, 2)))))
third is allocate (shared, (true, 0))
before is (original, table (commit (shared, (third, acquired (Some (2, 1))))))
unassigned : Optional (Int, Int) is None
note is vfs descriptors slots-note
released is note (acquired unassigned, (0, Some (1, 1), Some false))
closed is note (released, (2, Some (2, 1), Some true))
entry is vfs descriptors slots-entry
visible is vfs descriptors slots-executable
startup-result is vfs descriptors slots-confirm-launch
no-entries : List Optional (Int, Int, Int, Boolean) is Empty
no-images : List Optional (Int, Int, Int, Int, Int, Int) is Empty
unobserved : Optional (List (Int, Int, Int, Boolean), List Optional (Int, Int, Int, Boolean), List Optional (Int, Int, Int, Int, Int, Int), Optional (Int, Int, List Int), Optional ((Int, Int, Int, Int, Int), Int, Int)) is None

write-stack is startup exec stack-stage
accept-stack is startup exec stack-stored
stack-words is startup exec stack-slot-words
no-facts : Optional (Int, Int, Int, Int, Int, Int, Int, Int) is None
no-words : List (Int, Int, Int) is Empty
no-transfer is (no-facts, no-words)
no-approval : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None

# Preserve the independently checked program decision in the reply.
program-of is fn (
  (key : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), space : (Int, Int, Int, Int, Int), initial : Int, position : Int, bytes : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  Some key

launch-key is fn (launch : Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, Int, List Int)) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  launch
    None then no-approval
    Some fields then program-of fields

# Each mapping row starts with eight retained fields and the observed
# provider and grant. Seven target fields precede the page read.
field is fn (row : List Int, index : Int) -> Int
  first (row select-index (index .. (index + 1)))
    Some value then value
    None then -1

binding is fn (row : List Int, record : List Int) -> ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int)
  key is (field (row, 0), field (row, 1), field (row, 2), field (row, 3), field (row, 4), field (row, 5), field (row, 6), field (row, 7))
  data is row select-index (17 .. (entry-count row))
  bytes is complete ((data fold (true, empty) { state, value } expand (state, value)), 4096)
  (key, record, field (row, 8), field (row, 9), bytes)

# TK-DEC-655. The final six page reads are followed by one space
# identity and the independent walk. Never coerce malformed rights.
bit? is fn (value : Int) -> Boolean
  (value = 0) or (value = 1)

span is fn (row : List Int) -> (Int, Int, Int, Int, Boolean, Boolean, Boolean)
  readable is field (row, 4)
  writable is field (row, 5)
  executable is field (row, 6)
  flags is (bit? readable) and ((bit? writable) and (bit? executable))
  flags and ((entry-count row) = 7)
    false then (0, 0, 0, 0, false, false, false)
    true then (field (row, 0), field (row, 1), field (row, 2), field (row, 3), readable = 1, writable = 1, executable = 1)

inventory is fn (
  current : List List Int, frames : List List Int
) -> Record (rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
  none : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int) is Empty
  reads is frames select-index (0 .. (entry-count current))
  rows is reads fold none { result, row } result append (binding (row, at (current, entry-count result)))
  proposed is reads fold no-targets { result, row } result append (span (row select-index (10 .. 17)))
  (rows is rows, targets is proposed)

# Only the confirmed plan knows the original file budget and the
# occupied stack. Keep the provider's report separate from both.
expected-plan is fn (
  (life : Int, generation : Int, first : Int, files : Int, stack : Int, requested : List (Int, Int, Boolean, Boolean, Boolean))
) -> Record (owner : (Int, Int, Int, Int, Int), width : Int, minimum : Int, ceiling : Int, guards : List (Int, Int), pinned : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), files : Int, stack : Int, access : List (Int, Int, Boolean, Boolean, Boolean))
  (owner is (life, generation, first, 73, 91), width is space page, minimum is space minimum, ceiling is space ceiling, guards is guards, pinned is pinned, files is files, stack is stack, access is requested)

current-pages is fn (
  records : List List Int, frames : List List Int
) -> Record (rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
  current is (records select-index (4 .. 7)) concat (records select-index (10 .. 13))
  inventory (current, frames)

# TK-DEC-660. The fresh stack inventory must match all three earlier
# confirmations. The file inventory already supplied the delivery.
no-construction : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int), List (Int, Int), List (Int, Int, Int, Int, Boolean, Boolean, Boolean), List (Int, Int, Int, Int, Boolean, Boolean, Boolean)) is None

requested-space is fn (value : Record (owner : Optional (Int, Int, Int, Int, Int), domain : (Int, Int, Int), guards : List (Int, Int), pinned : List (Int, Int, Int, Int, Boolean, Boolean, Boolean), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int), List (Int, Int), List (Int, Int, Int, Int, Boolean, Boolean, Boolean), List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
  value owner
    None then no-construction
    Some key then Some (key, value domain, value guards, value pinned, value targets)

construct is fn (
  requirements : Optional (Int, Int, Int, Int, Int, List (Int, Int, Boolean, Boolean, Boolean)),
  (records : List List Int, frames : List List Int)
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int), List (Int, Int), List (Int, Int, Int, Int, Boolean, Boolean, Boolean), List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
  same is (records select-index (7 .. 10)) = (records select-index (10 .. 13))
  same
    false then no-construction
    true then proposal-for (requirements, current-pages (records, frames))

proposal-for is fn (
  requirements : Optional (Int, Int, Int, Int, Int, List (Int, Int, Boolean, Boolean, Boolean)),
  pages : Record (rows : List ((Int, Int, Int, Int, Int, Int, Int, Int), List Int, Int, Int, List Int), targets : List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int), List (Int, Int), List (Int, Int, Int, Int, Boolean, Boolean, Boolean), List (Int, Int, Int, Int, Boolean, Boolean, Boolean))
  requirements
    None then no-construction
    Some fields then requested-space (memory image-handoff construction-request (expected-plan fields, pages))

handoff is fn (
  (life : Int, generation : Int, first : Int, files : Int, stack : Int, requested : List (Int, Int, Boolean, Boolean, Boolean)),
  (records : List List Int, frames : List List Int)
) -> Record (records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean), owner : Optional (Int, Int, Int, Int, Int))
  pages is current-pages (records, frames)
  count is files + stack
  context is at (frames, count)
  identity is (field (context, 0), field (context, 1), field (context, 2), field (context, 3), field (context, 4))
  held is ((entry-count context) = 6) and ((field (context, 5)) = 1)
  rows is frames select-index ((count + 1) .. (entry-count frames))
  spans is rows fold no-targets { result, row } result append (span row)
  expected is expected-plan (life, generation, first, files, stack, requested)
  observed is (owner is identity, inactive is held, spans is spans, targets is pages targets, rows is pages rows)
  memory image-handoff checked-image (expected, observed)

confirmed is fn (
  requirements : Optional (Int, Int, Int, Int, Int, List (Int, Int, Boolean, Boolean, Boolean)),
  observations : (List List Int, List List Int)
) -> Record (records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean), owner : Optional (Int, Int, Int, Int, Int))
  records : List List Int is Empty
  runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean) is Empty
  missing : Optional (Int, Int, Int, Int, Int) is None
  requirements
    None then (records is records, runs is runs, owner is missing)
    Some fields then handoff (fields, observations)

final-result is fn (
  (required : Optional (Int, Int, Int, Int, Int, List (Int, Int, Boolean, Boolean, Boolean)), records : List List Int, frames : List List Int),
  (approved : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), observed : Optional (List (Int, Int, Int, Boolean), List Optional (Int, Int, Int, Boolean), List Optional (Int, Int, Int, Int, Int, Int), Optional (Int, Int, List Int), Optional ((Int, Int, Int, Int, Int), Int, Int)))
) -> (((Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)), Optional (List (Int, Int, Int, Boolean), List Optional (Int, Int, Int, Boolean), List Optional (Int, Int, Int, Int, Int, Int), Optional (Int, Int, List Int), Optional ((Int, Int, Int, Int, Int), Int, Int)), Optional ((Int, Int, Int, Int, Int), (Int, Int, Int), List (Int, Int), List (Int, Int, Int, Int, Boolean, Boolean, Boolean), List (Int, Int, Int, Int, Boolean, Boolean, Boolean)))
  (entry-count frames) = 6
    true then ((no-transfer, no-approval), unobserved, construct (required, (records, frames)))
    false then ((no-transfer, approved), observed, no-construction)

# Four file confirmations, a current three-slot file inventory,
# up to three stack confirmations, then the separate stack inventory.
exchange is fn (records : List List Int, frames : List List Int) -> (((Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)), Optional (List (Int, Int, Int, Boolean), List Optional (Int, Int, Int, Boolean), List Optional (Int, Int, Int, Int, Int, Int), Optional (Int, Int, List Int), Optional ((Int, Int, Int, Int, Int), Int, Int)), Optional ((Int, Int, Int, Int, Int), (Int, Int, Int), List (Int, Int), List (Int, Int, Int, Int, Boolean, Boolean, Boolean), List (Int, Int, Int, Int, Boolean, Boolean, Boolean)))
  count is entry-count records
  after-a is confirm ((a, first-live), ((11, 8, 41, 0, 0, 232, false), (12288, 4096, 0, 4), at (records, 0)))
  b is fill ((after-a, second-live), ((31, 8, 12, 20480), blank))
  after-b is confirm ((b, second-live), ((12, 8, 41, 2, 0, 2, true), (20480, 4096, 1, 5), at (records, 1)))
  window is read-file ((main-tail, 256), read (after-b, second-live))
  short is advance ((window, peer-data), (Some (42, 0, 2), peer-data, done))
  third-live is owners (admitted, (keys short, Some source, Some (31, 8)))
  c is stage ((after-b, third-live), (answer short, (tail-key, blank)))
  after-c is confirm ((c, third-live), ((13, 5, 42, 0, 0, 2, false), (28672, 4096, 0, 5), at (records, 2)))
  prior is policy elf-loads observe-slot (4096, at (records, 2))
  final-live is owners (admitted, (keys (stop short), Some source, Some (31, 8)))
  d is fill ((after-c, final-live), (tail-key, prior bytes))
  after-d is confirm ((d, final-live), ((14, 5, 42, 0, 2, 2, true), (28672, 4096, 2, 5), at (records, 3)))
  prefix is inventory (records select-index (4 .. 7), frames)
  checked is memory image-frames checked-handoff ((31, 8, 11, 73, space page, 3), (prefix rows, prefix targets))
  stored is policy elf-loads private-slot-pages (space page, checked records)
  held is (receipt is Some (tail-key, 14, 49152, 65536), rows is segments, pages is stored)
  delivery is policy elf-loads private-image-delivery ((after-d, final-live), held)
  plan is startup exec plan-loaded-stack ((program, delivery), machine)
  proposal is startup exec stack-entry plan
  prepared is vfs descriptors slots-prepare-installation (before, (startup exec entry-key proposal, construction))
  initial is startup exec stack-begin plan
  bottom is write-stack ((initial, plan), (key0, blank))
  after-bottom is accept-stack ((bottom, plan), at (records, 7))
  middle is write-stack ((after-bottom, plan), (key1, blank))
  after-middle is accept-stack ((middle, plan), at (records, 8))
  top is write-stack ((after-middle, plan), (key2, blank))
  after-top is accept-stack ((top, plan), at (records, 9))
  required is startup exec stack-requirements (after-top, plan)
  verified is confirmed (required, (records, frames))
  # TK-DEC-657, TK-DEC-658. Supply the delivery prefix and the entire
  # final observation. Only the kernel splits the file and stack slots.
  report is (last is Some key2, access is access, files is checked records, approval is granted)
  launch is startup exec stack-launch ((after-top, plan), (report, verified))
  approved is launch-key launch
  outcome is vfs descriptors slots-finish-launch (before, (prepared, closed, launch))
  decision is vfs descriptors slots-result-plan outcome
  current is table decision
  slots is no-entries append (entry (current, 0)) append (entry (current, 1)) append (entry (current, 2))
  waiting is vfs descriptors slots-result-image outcome
  positions is vfs descriptors slots-launch-request waiting
  short-receipt is vfs descriptors slots-confirm-startup (waiting, (31, 8, true))
  crossed is startup-result (short-receipt, (((31, 8, 11, 73, 90), 28674, 56848), true))
  main-entry is startup-result (crossed, ((construction, 20481, 56848), true))
  moved is startup-result (main-entry, ((construction, 28674, 56832), false))
  running is startup-result (moved, ((construction, 28674, 56848), true))
  prior-images is no-images append (visible waiting) append (visible short-receipt) append (visible crossed)
  images is prior-images append (visible main-entry) append (visible moved) append (visible running)
  vector is vfs descriptors slots-launch-auxv running
  observed is Some (vfs descriptors slots-releases decision, slots, images, vector, positions)
  # Construct only the requested 512-word offer.
  count
    <= 0 then ((offer (a, first-live), no-approval), unobserved, no-construction)
    <= 1 then ((offer (b, second-live), no-approval), unobserved, no-construction)
    <= 2 then ((offer (c, third-live), no-approval), unobserved, no-construction)
    <= 3 then ((offer (d, final-live), no-approval), unobserved, no-construction)
    <= 6 then ((no-transfer, no-approval), unobserved, no-construction)
    <= 7 then ((stack-words (bottom, (plan, key0)), no-approval), unobserved, no-construction)
    <= 8 then ((stack-words (middle, (plan, key1)), no-approval), unobserved, no-construction)
    <= 9 then ((stack-words (top, (plan, key2)), no-approval), unobserved, no-construction)
    <= 12 then ((no-transfer, no-approval), unobserved, no-construction)
    <= 13 then final-result ((required, records, frames), (approved, observed))
    otherwise ((no-transfer, no-approval), unobserved, no-construction)

request-rows is fn (rows : List List Int, count : Int) -> (((Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)), Optional (List (Int, Int, Int, Boolean), List Optional (Int, Int, Int, Boolean), List Optional (Int, Int, Int, Int, Int, Int), Optional (Int, Int, List Int), Optional ((Int, Int, Int, Int, Int), Int, Int)), Optional ((Int, Int, Int, Int, Int), (Int, Int, Int), List (Int, Int), List (Int, Int, Int, Int, Boolean, Boolean, Boolean), List (Int, Int, Int, Int, Boolean, Boolean, Boolean)))
  none : List List Int is Empty
  raw is rows select-index (0 .. count)
  records is raw fold none { result, row } result append (decode row)
  exchange (records, rows select-index (count .. (entry-count rows)))

solve is fn (text : String) -> (((Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int)), Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)), Optional (List (Int, Int, Int, Boolean), List Optional (Int, Int, Int, Boolean), List Optional (Int, Int, Int, Int, Int, Int), Optional (Int, Int, List Int), Optional ((Int, Int, Int, Int, Int), Int, Int)), Optional ((Int, Int, Int, Int, Int), (Int, Int, Int), List (Int, Int), List (Int, Int, Int, Int, Boolean, Boolean, Boolean), List (Int, Int, Int, Int, Boolean, Boolean, Boolean)))
  rows is std parse integer-rows text
  size is entry-count rows
  size
    <= 3 then request-rows (rows, size)
    <= 9 then ((no-transfer, no-approval), unobserved, no-construction)
    <= 12 then request-rows (rows, size - 3)
    <= 18 then ((no-transfer, no-approval), unobserved, no-construction)
    <= 19 then request-rows (rows, 13)
    <= 20 then ((no-transfer, no-approval), unobserved, no-construction)
    otherwise request-rows (rows, 13)
