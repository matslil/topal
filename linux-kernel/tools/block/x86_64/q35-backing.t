use language (version is v0.1)
use library drivers (version is v0.1)
use library transport (version is v0.1)

# TK-DEC-866. Two synthetic sizing requests. No queue activation,
# provider creation, addresses or device access.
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
remaining : Function is { (pool, assignment) } pool
queue is remaining (reserve (initial, controls))
full is remaining (reserve (queue, message (buffers (held, 9))))
foreign is remaining (reserve (queue, message (buffers (held, 10))))

# Return the first batch and reserve it last.
release is drivers dma-pool released
one is release (full, Some (owner, 31))
two is release (one, Some (owner, 32))
three is release (two, Some (owner, 33))
reused is remaining (reserve (three, controls))
plan is drivers dma-pool backing-plan
(plan full, plan initial, plan queue, plan foreign, plan one, plan reused)
