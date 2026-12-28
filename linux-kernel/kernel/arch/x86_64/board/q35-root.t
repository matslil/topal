use language (version is v0.1)
use library transport (version is v0.1)

# TK-X64-Q35-ROOT-001. Board facts identify a bound block session.
# Only the partition owner knows its extent within the disk.
root-profile is fn () -> Record (address : (Int, Int, Int), sectors : Int, partition : Int, queue : Int, queue-size : Int)
  (address is (0, 3, 0), sectors is 25165824, partition is 1, queue is 0, queue-size is 256)

root-serial is fn () -> List Int
  empty : List Int is Empty
  (unicode-scalar-characters "topal-root") fold empty { bytes, c } bytes append (unicode-scalar-value c)

matches-disk? is fn (
  (device : Int, generation : Int, sectors : Int, unit : Int, limit : Int),
  (reported : Int, observed : Int)
) -> Boolean
  current is (device = reported) and (generation = observed)
  profile is root-profile ()
  current and (sectors = (profile sectors))

root-address? is fn ((bus : Int, slot : Int, function : Int)) -> Boolean
  profile is root-profile ()
  (bus, slot, function) = (profile address)

# TK-DEC-741. Exclude the seed before feature selection. The serial
# and capacity checks still apply to the resulting session.
at-root is fn (
  (device : Int, generation : Int, segment : Int, bus : Int, slot : Int, function : Int, length : Int)
) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  live is (device > 0) and (generation > 0)
  here is (segment = 0) and (root-address? (bus, slot, function))
  (live and here) and ((length >= 8) and (length < 4294967296))
    false then absent
    true then Some (device, generation, length)

pub root-controller is fn (
  candidate : Optional (Int, Int, Int, Int, Int, Int, Int)
) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  candidate
    None then absent
    Some fields then at-root fields

# TK-DEC-742. Check the observed function again before applying the
# manifest's single disabled queue geometry.
current-root? is fn (
  source : (Int, Int, Int, Int, Int, Int, Int), selected : (Int, Int, Int)
) -> Boolean
  at-root source
    None then false
    Some fields then fields = selected

manifest-queue? is fn ((facts : (Int, Int, Int, Int), field : (Int, Int, Int, Int, Int, Int))) -> Boolean
  profile is root-profile ()
  facts = (1, profile queue, profile queue-size, 0)

check-root-queue is fn (
  (device : Int, generation : Int, length : Int),
  (source : (Int, Int, Int, Int, Int, Int, Int), report : ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  current is current-root? (source, (device, generation, length))
  profile is root-profile ()
  current and (manifest-queue? report)
    false then absent
    true then Some (device, generation, profile queue, profile queue-size, 0)

selected-queue is fn (
  selected : (Int, Int, Int),
  candidate : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  candidate
    None then absent
    Some observation then check-root-queue (selected, observation)

pub root-queue is fn (
  controller : Optional (Int, Int, Int),
  candidate : Optional ((Int, Int, Int, Int, Int, Int, Int), ((Int, Int, Int, Int), (Int, Int, Int, Int, Int, Int)))
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  controller
    None then absent
    Some selected then selected-queue (selected, candidate)

root-device? is fn (
  (device : Int, generation : Int, bus : Int, slot : Int, function : Int, serial : List Int),
  session : (Int, Int, Int, Int, Int)
) -> Boolean
  address is root-address? (bus, slot, function)
  (address and (serial = (root-serial ()))) and (matches-disk? (session, (device, generation)))

pub root-partition is fn (
  owner : (Int, Int, Int, Int, Int, List Int),
  (session : (Int, Int, Int, Int, Int), number : Int, location : (Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  profile is root-profile ()
  (number = (profile partition)) and (root-device? (owner, session))
    false then absent
    true then transport virtio-block virtio-partition (session, location)

# TK-DEC-517. Identify the whole disk before asking for the first
# partition record. Preserve the negotiated geometry across discovery.
pub root-disk is fn (
  owner : (Int, Int, Int, Int, Int, List Int),
  (device : Int, generation : Int, sectors : Int, unit : Int, maximum : Int)
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  session is (device, generation, sectors, unit, maximum)
  root-device? (owner, session)
    false then absent
    true then transport virtio-block virtio-partition (session, (device, generation, 0, sectors))

same-region? is fn (disk : Optional (Int, Int, Int, Int, Int, Int), expected : (Int, Int, Int, Int, Int, Int)) -> Boolean
  disk
    None then false
    Some region then region = expected

confirmed-root is fn (
  (owner : (Int, Int, Int, Int, Int, List Int), session : (Int, Int, Int, Int, Int)),
  (region : (Int, Int, Int, Int, Int, Int), slot : Int, location : (Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  same-region? (root-disk (owner, session), region)
    false then absent
    true then root-partition (owner, (session, slot, location))

pub root-from-table is fn (
  bound : ((Int, Int, Int, Int, Int, List Int), (Int, Int, Int, Int, Int)),
  partition : Optional ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  partition
    None then absent
    Some fields then confirmed-root (bound, fields)

# TK-DEC-521. Match the private identity ticket against the original
# PCI observation. Keep the same session through partition discovery.
pub RootBinding is Union
  NoRootBinding
  IdentifiedRoot : ((Int, Int, Int, Int, Int, List Int), (Int, Int, Int, Int, Int))

checked-owner is fn (
  (device : Int, generation : Int, ticket : Int, bus : Int, slot : Int, function : Int),
  (source : Int, observed : Int, serial : Int, name : List Int)
) -> Optional (Int, Int, Int, Int, Int, List Int)
  absent : Optional (Int, Int, Int, Int, Int, List Int) is None
  current is (device = source) and (generation = observed)
  current and ((ticket > 0) and (serial = ticket))
    false then absent
    true then Some (device, generation, bus, slot, function, name)

select-disk is fn (
  owner : (Int, Int, Int, Int, Int, List Int), session : (Int, Int, Int, Int, Int)
) -> RootBinding
  root-disk (owner, session)
    None then NoRootBinding
    Some region then IdentifiedRoot (owner, session)

bind-owner is fn (
  checked : Optional (Int, Int, Int, Int, Int, List Int), session : (Int, Int, Int, Int, Int)
) -> RootBinding
  checked
    None then NoRootBinding
    Some owner then select-disk (owner, session)

pub root-binding is fn (
  (candidate : (Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int)),
  observation : Optional (Int, Int, Int, List Int)
) -> RootBinding
  observation
    None then NoRootBinding
    Some reply then bind-owner (checked-owner (candidate, reply), session)

pub bound-disk is fn (binding : RootBinding) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  binding
    NoRootBinding then absent
    IdentifiedRoot bound then root-disk bound

pub bound-root is fn (
  binding : RootBinding, partition : Optional ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int))
) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  binding
    NoRootBinding then absent
    IdentifiedRoot bound then root-from-table (bound, partition)

# TK-DEC-525. Retain the limits that admitted the identity request.
pub session-binding is fn (
  (candidate : (Int, Int, Int, Int, Int, Int), session : Optional (Int, Int, Int, Int, Int)),
  observation : Optional (Int, Int, Int, List Int)
) -> RootBinding
  session
    None then NoRootBinding
    Some current then root-binding ((candidate, current), observation)

# TK-DEC-724. One reservation covers the identity ticket, table,
# root metadata and any subsequent lookup. Never spend the supply
# beyond the prefix returned to this consumer.
pub RootProbe is Union
  NoRootProbe
  ProbeRoot : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, Int)

session-space? is fn (
  (device : Int, generation : Int, sectors : Int, unit : Int, limit : Int), space : Int
) -> Boolean
  session is (device, generation, sectors, unit, limit)
  transport virtio-block virtio-partition (session, (device, generation, 0, sectors))
    None then false
    Some disk then (space >= 1024) and (space >= unit)

candidate-identity is fn (
  (device : Int, generation : Int, ticket : Int), (bus : Int, slot : Int, function : Int)
) -> (Int, Int, Int, Int, Int, Int)
  (device, generation, ticket, bus, slot, function)

admissible? is fn (
  (session : (Int, Int, Int, Int, Int), address : (Int, Int, Int), space : Int),
  (device : Int, generation : Int, first : Int, end : Int, stop : Int)
) -> Boolean
  current is ((device > 0) and (generation > 0)) and (matches-disk? (session, (device, generation)))
  enough is (first > 0) and (((end - first) >= 8) and (end <= stop))
  board is (root-address? address) and (session-space? (session, space))
  (current and enough) and board

admit-probe is fn (
  (session : (Int, Int, Int, Int, Int), address : (Int, Int, Int), space : Int, request : (Int, Int, Int, Int, Int)),
  (device : Int, generation : Int, first : Int, end : Int, stop : Int)
) -> RootProbe
  receipt is (device, generation, first, end, stop)
  (request = receipt) and (admissible? ((session, address, space), receipt))
    false then NoRootProbe
    true then ProbeRoot (candidate-identity ((device, generation, first), address), session, end, space)

check-assignment is fn (
  (session : (Int, Int, Int, Int, Int), address : (Int, Int, Int), space : Int),
  (request : (Int, Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int))
) -> RootProbe
  receipt
    None then NoRootProbe
    Some approved then admit-probe ((session, address, space, request), approved)

pub root-probe is fn (
  (session : Optional (Int, Int, Int, Int, Int), address : (Int, Int, Int)),
  (request : (Int, Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int), space : Int)
) -> RootProbe
  session
    None then NoRootProbe
    Some current then check-assignment ((current, address, space), (request, receipt))

# TK-DEC-743. The PCI path derives the address from the original
# function. Never substitute an address from a separate board lookup.
assigned-controller? is fn (
  (device : Int, generation : Int, length : Int), (requested : Int, epoch : Int, first : Int, end : Int, stop : Int)
) -> Boolean
  (device = requested) and (generation = epoch)

probe-controller is fn (
  source : (Int, Int, Int, Int, Int, Int, Int),
  (selected : Optional (Int, Int, Int), session : Optional (Int, Int, Int, Int, Int),
    grant : ((Int, Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int), Int))
) -> RootProbe
  selected
    None then NoRootProbe
    Some fields then probe-selected ((source, fields, session), grant)

probe-selected is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), fields : (Int, Int, Int), session : Optional (Int, Int, Int, Int, Int)),
  (request : (Int, Int, Int, Int, Int), receipt : Optional (Int, Int, Int, Int, Int), space : Int)
) -> RootProbe
  (current-root? (source, fields)) and (assigned-controller? (fields, request))
    false then NoRootProbe
    true then root-probe ((session, pci-address source), (request, receipt, space))

pci-address is fn (
  (device : Int, generation : Int, segment : Int, bus : Int, slot : Int, function : Int, length : Int)
) -> (Int, Int, Int)
  (bus, slot, function)

pub pci-root-probe is fn (
  (source : Optional (Int, Int, Int, Int, Int, Int, Int), controller : Optional (Int, Int, Int), session : Optional (Int, Int, Int, Int, Int)),
  grant : ((Int, Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int), Int)
) -> RootProbe
  source
    None then NoRootProbe
    Some fields then probe-controller (fields, (controller, session, grant))

# TK-DEC-747. Check the exact proposed prefix before reserving it.
prefix-for-root is fn (
  (device : Int, generation : Int, first : Int, stop : Int), count : Int
) -> (Int, Int, Int, Int, Int)
  (device, generation, first, first + count, stop)

pub root-request is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int)),
  (supply : (Int, Int, Int, Int), count : Int, space : Int)
) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  request is prefix-for-root (supply, count)
  valid is admissible? ((session, pci-address source, space), request)
  at-root source
    None then absent
    Some fields then proposed-root (valid and (assigned-controller? (fields, request)), request)

proposed-root is fn (valid : Boolean, request : (Int, Int, Int, Int, Int)) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  valid
    false then absent
    true then Some request

identity-ticket is fn (
  (device : Int, generation : Int, ticket : Int, bus : Int, slot : Int, function : Int)
) -> Int
  ticket

probe-selection is fn (
  (candidate : (Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), end : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int), Int)
  Some (session, identity-ticket candidate)

pub root-inquiry is fn (probe : RootProbe) -> Optional ((Int, Int, Int, Int, Int), Int)
  absent : Optional ((Int, Int, Int, Int, Int), Int) is None
  probe
    NoRootProbe then absent
    ProbeRoot data then probe-selection data

pub RootPlan is Union
  NoRootPlan
  PlannedRoot : (RootBinding, (Int, Int, Int, Int, Int, Int), Int, Int, Int)

plan-table is fn (binding : RootBinding, (first : Int, end : Int, space : Int)) -> RootPlan
  bound-disk binding
    None then NoRootPlan
    Some disk then PlannedRoot (binding, disk, first, end, space)

identified-plan is fn (
  (candidate : (Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int), end : Int, space : Int),
  (current : (Int, Int, Int, Int, Int), observation : (Int, Int, Int, List Int))
) -> RootPlan
  session = current
    false then NoRootPlan
    true then plan-table (root-binding ((candidate, session), Some observation), ((identity-ticket candidate) + 1, end, space))

probe-plan is fn (probe : RootProbe, observation : ((Int, Int, Int, Int, Int), (Int, Int, Int, List Int))) -> RootPlan
  probe
    NoRootProbe then NoRootPlan
    ProbeRoot data then identified-plan (data, observation)

pub root-plan is fn (probe : RootProbe, reply : Optional ((Int, Int, Int, Int, Int), (Int, Int, Int, List Int))) -> RootPlan
  reply
    None then NoRootPlan
    Some observation then probe-plan (probe, observation)

# TK-DEC-749. Reuse the same plan for discovery and publication.
observed-plan is fn (
  (source : (Int, Int, Int, Int, Int, Int, Int), session : (Int, Int, Int, Int, Int),
    receipt : (Int, Int, Int, Int, Int), space : Int, identity : (Int, Int, Int, List Int))
) -> RootPlan
  controller is root-controller (Some source)
  probe is pci-root-probe ((Some source, controller, Some session), (receipt, Some receipt, space))
  root-plan (probe, Some (session, identity))

pub storage-plan is fn (
  observation : Optional ((Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int, Int),
    (Int, Int, Int, Int, Int), Int, (Int, Int, Int, List Int))
) -> RootPlan
  observation
    None then NoRootPlan
    Some fields then observed-plan fields

table-selection is fn (
  (binding : RootBinding, disk : (Int, Int, Int, Int, Int, Int), first : Int, end : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  Some (disk, 1, first, end, space)

pub root-discovery is fn (plan : RootPlan) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
  plan
    NoRootPlan then absent
    PlannedRoot data then table-selection data

# TK-DEC-725. Recheck the live session on both sides of publication.
current-plan is fn (
  (binding : RootBinding, disk : (Int, Int, Int, Int, Int, Int), first : Int, end : Int, space : Int),
  (device : Int, generation : Int, sectors : Int, unit : Int, limit : Int)
) -> RootPlan
  session is (device, generation, sectors, unit, limit)
  whole is transport virtio-block virtio-partition (session, (device, generation, 0, sectors))
  same-region? (whole, disk)
    false then NoRootPlan
    true then PlannedRoot (binding, disk, first, end, space)

check-plan is fn (plan : RootPlan, current : (Int, Int, Int, Int, Int)) -> RootPlan
  plan
    NoRootPlan then NoRootPlan
    PlannedRoot data then current-plan (data, current)

live-plan is fn (plan : RootPlan, current : Optional (Int, Int, Int, Int, Int)) -> RootPlan
  current
    None then NoRootPlan
    Some session then check-plan (plan, session)

planned-source is fn (
  (binding : RootBinding, disk : (Int, Int, Int, Int, Int, Int), first : Int, end : Int, space : Int)
) -> (Optional (Int, Int, Int, Int, Int, Int), Int)
  (Some disk, 1)

pub root-table-source is fn (
  plan : RootPlan, current : Optional (Int, Int, Int, Int, Int)
) -> (Optional (Int, Int, Int, Int, Int, Int), Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  live-plan (plan, current)
    NoRootPlan then (absent, 1)
    PlannedRoot data then planned-source data

pub live-discovery is fn (
  plan : RootPlan, current : Optional (Int, Int, Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  root-discovery (live-plan (plan, current))

remaining-reads? is fn (
  (first : Int, end : Int, space : Int), (start : Int, next : Int, stop : Int, capacity : Int)
) -> Boolean
  matches is (first = start) and ((end = stop) and (space = capacity))
  matches and (((next - start) >= 3) and (next <= end))

select-grant is fn (
  volume : Optional (Int, Int, Int, Int, Int, Int), (first : Int, next : Int, end : Int, space : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  volume
    None then absent
    Some region then Some (region, next, end, space)

select-partition is fn (
  (binding : RootBinding, disk : (Int, Int, Int, Int, Int, Int), first : Int, end : Int, space : Int),
  (partition : ((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)), grant : (Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  remaining-reads? ((first, end, space), grant)
    false then absent
    true then select-grant (bound-root (binding, Some partition), grant)

assigned-partition is fn (
  plan : RootPlan, result : (((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)), (Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  plan
    NoRootPlan then absent
    PlannedRoot data then select-partition (data, result)

pub root-selection is fn (
  (plan : RootPlan, current : Optional (Int, Int, Int, Int, Int)),
  result : Optional (((Int, Int, Int, Int, Int, Int), Int, (Int, Int, Int, Int)), (Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  result
    None then absent
    Some fields then assigned-partition (live-plan (plan, current), fields)
