use language (version is v0.1)
use library drivers (version is v0.1)
use library transport (version is v0.1)

# TK-DEC-866/869. Two synthetic sizing requests. No queue activation,
# physical allocation, addresses or device access.
controller is Some (7, 3, 4096)
features is (7, 3, 3, 4164, 5, false)
selection is (7, 3, 68, 1, 11)
empty : List (Int, Int) is Empty
words is empty append (0, 25165824) append (4, 0) append (12, 254) append (20, 512)
sample is (7, 3, 11, 42, 42, words)
chosen is Some (7, 3, 0, 256, 0)
receipts : List (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int) is Empty
population is transport virtio-config pci-population ((controller, features, selection, sample), (chosen, (4096, 513, 9), receipts))
controls is transport virtio-config queue-allocation population

layout is Some ((7, 3, 25165824, 512, 512), (42, 256, 4096, 254, 513))
port is transport virtio-block open-port (layout, (0, 0))
held is transport virtio-block reserve-read (port, Some (7, 3, 7, 2052 * 512, 512))
buffers is transport virtio-block port-buffers
message is transport virtio-block message-allocation

# The inventory supplies capacities independently of the requests.
owner is (7, 3, 9)
none-free : List (Int, Int, Int) is Empty
rings is none-free append (81, 4096, 16) append (37, 518, 2) append (91, 2054, 4)
# The reply requests alignment 1. Its backing guarantees 16.
slots is rings append (63, 16, 8) append (15, 4096, 16)
initial is drivers dma-pool open-pool (owner, (31, 39, slots))
reserve is drivers dma-pool reserve
first-of : Function is { (value, other) } value
assignment : Function is { (pool, batch) } batch
parts is reserve (initial, controls)
queue is first-of parts
command is message (buffers (held, 9))
pair is reserve (queue, command)
full is first-of pair
foreign is first-of (reserve (queue, message (buffers (held, 10))))

# Get each extent from the exact action for that part. Supply successful
# observations to advance the synthetic provider to its next request.
dispatch is transport virtio-storage next-action
observe is transport virtio-storage observe
proof is transport virtio-storage created (cpu is true, disjoint is true, cleared is true, managed is true, capacity is true, aligned is true)
row : Function is { (action, backing) } backing
advance : Function is { pool, batch, offer } first-of (observe ((pool, batch), (offer, proof)))
table is transport virtio-storage queue-batch (controls, assignment parts)
for-table is dispatch (queue, table)
available is advance (queue, table, for-table)
for-available is dispatch (queue, available)
used is advance (queue, available, for-available)
for-used is dispatch (queue, used)
header is transport virtio-storage command-batch (command, assignment pair)
for-header is dispatch (full, header)
reply is advance (full, header, for-header)
for-reply is dispatch (full, reply)

include is fn (rows : List (Int, Int, Int, Int), candidate : Optional (Int, Int, Int, Int)) -> List (Int, Int, Int, Int)
  candidate
    None then rows
    Some extent then rows append extent

none : List (Int, Int, Int, Int) is Empty
first-row is include (none, row for-table)
second-row is include (first-row, row for-available)
third-row is include (second-row, row for-used)
fourth-row is include (third-row, row for-header)
fifth-row is include (fourth-row, row for-reply)

# This inventory is in request order. Keep the independent full-pool
# check so an omitted proposal cannot become a smaller object.
checked is fn (rows : List (Int, Int, Int, Int), inventory : Optional List (Int, Int, Int, Int)) -> Optional List (Int, Int, Int, Int)
  missing : Optional List (Int, Int, Int, Int) is None
  ((entry-count rows) = 5) and ((Some rows) = inventory)
    true then Some rows
    false then missing

# Return the first batch and reserve it last.
release is drivers dma-pool released
one is release (full, Some (owner, 31))
two is release (one, Some (owner, 32))
three is release (two, Some (owner, 33))
reused is first-of (reserve (three, controls))
plan is drivers dma-pool backing-plan

# TK-DEC-870. Keep the owner's live claims and inventory independent
# of the ordered transport requests. These are data, never addresses.
declare : Function is { (action, backing) } (transport virtio-storage creation-request action, backing)
requests is (declare for-table, declare for-available, declare for-used, declare for-header, declare for-reply)
proposals is (owner, drivers dma-pool live-claims full, requests)
(checked (fifth-row, plan full), plan initial, plan queue, plan foreign, plan one, plan reused, proposals)
