use language (version is v0.1)
use library board (version is v0.1)
use library transport (version is v0.1)

# TK-DEC-746. Keep one function and its confirmed queue together.
# The bus and device providers supply observations, never a ready disk.
pub RootStorage is Union
  StorageAbsent
  ActiveStorage : ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))

keep-storage is fn (
  source : (Int, Int, Int, Int, Int, Int, Int),
  (session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int))
) -> RootStorage
  ActiveStorage (source, session, budget)

confirmed-storage is fn (
  source : (Int, Int, Int, Int, Int, Int, Int),
  layout : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
) -> RootStorage
  layout
    None then StorageAbsent
    Some fields then keep-storage (source, fields)

accepted-storage is fn (
  source : Optional (Int, Int, Int, Int, Int, Int, Int),
  layout : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
) -> RootStorage
  source
    None then StorageAbsent
    Some fields then confirmed-storage (fields, layout)

pub root-storage is fn (
  (source : Optional (Int, Int, Int, Int, Int, Int, Int),
    candidate : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)),
    offer : (Int, Int, Int, Int, Int, Boolean), acceptance : (Int, Int, Int, Int, Int),
    sample : (Int, Int, Int, Int, Int, List (Int, Int)), resources : (Int, Int, Int)),
  (table : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int),
    available : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int),
    used : (((Int, Int, Int, Int, Int, Int), Int, Int, Int), Int),
    enabled : ((Int, Int, Int, Int, Int, Int), Int), ready : ((Int, Int, Int, Int, Int, Int), Int))
) -> RootStorage
  controller is board q35-root root-controller source
  features is transport virtio-config pci-setup (controller, offer)
  accepted is transport virtio-config pci-confirm (features, acceptance)
  limits is transport virtio-config pci-limits (accepted, sample)
  selected is board q35-root root-queue (controller, candidate)
  queue is transport virtio-config plan-pci-queue ((limits, selected), resources)
  first is transport virtio-config queue-installed (queue, table)
  second is transport virtio-config queue-installed (first, available)
  populated is transport virtio-config queue-installed (second, used)
  confirmed is transport virtio-config pci-queue-enabled (populated, enabled)
  running is transport virtio-config queue-ready (confirmed, ready)
  accepted-storage (source, transport virtio-config active-layout running)

port-layout is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), budget : (Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  Some (session, budget)

pub storage-layout is fn (
  storage : RootStorage
) -> Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int))
  absent : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int)) is None
  storage
    StorageAbsent then absent
    ActiveStorage fields then port-layout fields
