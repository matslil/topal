use language (version is v0.1)
use library drivers (version is v0.1)

# TK-DEC-864. Ask for the minimum device access for each part of
# this split queue. No device access occurs during creation.
pub Role is Enum (DescriptorTable, AvailableRing, UsedRing, CommandHeader, CommandReply)
pub Part is Union
  DeviceReads : (Role, (Int, Int, Int), (Int, Int, Int, Int))
  DeviceWrites : (Role, (Int, Int, Int), (Int, Int, Int, Int))

pub Action is Union
  Idle
  Create : Part
  CancelSlot : Part
  ReleaseCpu : Part

# Retain the single checked assignment through every transition.
# The cursor counts created parts. During cancellation, first-unused
# also marks the exclusive end of the CPU-owned prefix.
Plan is Union
  Assignment : ((Int, Int, Int), List (Int, Int, Int, Int))

pub Batch is Union
  Refused
  Creating : (Plan, Int)
  Complete : Plan
  Cancelling : (Plan, Int, Int)
  Releasing : (Plan, Int)
  Undone
  Unresolved : (Action, Plan, Int, Int)

role-at is fn (queue : Boolean, index : Int) -> Role
  (queue, index)
    = (true, 0) then DescriptorTable
    = (true, 1) then AvailableRing
    = (true, 2) then UsedRing
    = (false, 0) then CommandHeader
    otherwise CommandReply

part is fn (
  role : Role, (owner : (Int, Int, Int), claim : (Int, Int, Int, Int))
) -> Part
  role
    UsedRing then DeviceWrites (role, owner, claim)
    CommandReply then DeviceWrites (role, owner, claim)
    otherwise DeviceReads (role, owner, claim)

# Compare the actual assignment with the transport's original plan.
# The pool owns label and slot uniqueness across all live batches.
distinct? is fn (claims : List (Int, Int, Int, Int)) -> Boolean
  names : List Int is Empty
  labels is claims fold names { seen, (label, slot, length, alignment) } seen append label
  slots is claims fold names { seen, (label, slot, length, alignment) } seen append slot
  claims fold true { ok, (label, slot, length, alignment) } ok and ((unique? (labels, label)) and (unique? (slots, slot)))

unique? is fn (names : List Int, name : Int) -> Boolean
  matches is names select { candidate } candidate = name
  (name > 0) and ((entry-count matches) = 1)

start is fn (
  (queue : Boolean, owner : (Int, Int, Int), shapes : List (Int, Int)),
  (source : (Int, Int, Int), claims : List (Int, Int, Int, Int))
) -> Batch
  count is entry-count claims
  expected is (queue and (count = 3)) or ((not queue) and (count = 2))
  (owner = source) and (expected and ((entry-count shapes) = count))
    false then Refused
    true then check-shapes ((source, claims), shapes)

check-shapes is fn (
  (source : (Int, Int, Int), claims : List (Int, Int, Int, Int)), shapes : List (Int, Int)
) -> Batch
  sizes : List (Int, Int) is Empty
  actual is claims fold sizes { prior, (label, slot, length, alignment) } prior append (length, alignment)
  (actual = shapes) and (distinct? claims)
    false then Refused
    true then Creating (Assignment (source, claims), 0)

match-plan is fn (
  (queue : Boolean, assignment : Optional ((Int, Int, Int), List (Int, Int, Int, Int))),
  (owner : (Int, Int, Int), shapes : List (Int, Int))
) -> Batch
  assignment
    None then Refused
    Some data then start ((queue, owner, shapes), data)

begin is fn (
  queue : Boolean,
  (plan : Optional ((Int, Int, Int), List (Int, Int)), assignment : Optional ((Int, Int, Int), List (Int, Int, Int, Int)))
) -> Batch
  plan
    None then Refused
    Some data then match-plan ((queue, assignment), data)

pub queue-batch is fn (
  plan : Optional ((Int, Int, Int), List (Int, Int)), assignment : Optional ((Int, Int, Int), List (Int, Int, Int, Int))
) -> Batch
  begin (true, (plan, assignment))

pub command-batch is fn (
  plan : Optional ((Int, Int, Int), List (Int, Int)), assignment : Optional ((Int, Int, Int), List (Int, Int, Int, Int))
) -> Batch
  begin (false, (plan, assignment))

ActionKind is Enum (Allocate, Cancel, Free)

work is fn (kind : ActionKind, target : Part) -> Action
  kind
    Allocate then Create target
    Cancel then CancelSlot target
    Free then ReleaseCpu target

action-at is fn (
  (owner : (Int, Int, Int), claims : List (Int, Int, Int, Int)), (index : Int, kind : ActionKind)
) -> Action
  role is role-at ((entry-count claims) = 3, index)
  first (claims select-index (index .. (index + 1)))
    None then Idle
    Some claim then work (kind, part (role, (owner, claim)))

selected is fn (plan : Plan, (index : Int, kind : ActionKind)) -> Action
  plan
    Assignment data then action-at (data, (index, kind))

next-create is fn ((plan : Plan, cursor : Int)) -> Action
  selected (plan, (cursor, Allocate))

next-cancel is fn ((plan : Plan, first-unused : Int, cursor : Int)) -> Action
  selected (plan, (cursor, Cancel))

next-release is fn ((plan : Plan, count : Int)) -> Action
  selected (plan, (count - 1, Free))

pending is fn (batch : Batch) -> Action
  batch
    Creating state then next-create state
    Cancelling state then next-cancel state
    Releasing state then next-release state
    otherwise Idle

# TK-DEC-869. Keep the whole batch live until handoff. During
# rollback already returned slots can be absent.
current? is fn (pool : (Pool : Type), plan : Plan) -> Boolean
  plan
    Assignment data then drivers dma-pool holds? (pool, data)

reservation is fn (
  (role : Role, owner : (Int, Int, Int), claim : (Int, Int, Int, Int))
) -> ((Int, Int, Int), (Int, Int, Int, Int))
  (owner, claim)

claim-of is fn (item : Part) -> ((Int, Int, Int), (Int, Int, Int, Int))
  item
    DeviceReads data then reservation data
    DeviceWrites data then reservation data

no-backing : Optional (Int, Int, Int, Int) is None

bound is fn (
  pool : (Pool : Type), (action : Action, item : Part)
) -> (Action, Optional (Int, Int, Int, Int))
  row is drivers dma-pool backing-for (pool, claim-of item)
  row
    None then (Idle, no-backing)
    Some slot then (action, row)

offer is fn (pool : (Pool : Type), action : Action) -> (Action, Optional (Int, Int, Int, Int))
  action
    Idle then (Idle, no-backing)
    Create item then bound (pool, (action, item))
    CancelSlot item then bound (pool, (action, item))
    ReleaseCpu item then bound (pool, (action, item))

create-offer is fn (pool : (Pool : Type), (plan : Plan, cursor : Int)) -> (Action, Optional (Int, Int, Int, Int))
  current? (pool, plan)
    false then (Idle, no-backing)
    true then offer (pool, next-create (plan, cursor))

pub next-action is fn (pool : (Pool : Type), batch : Batch) -> (Action, Optional (Int, Int, Int, Int))
  batch
    Creating state then create-offer (pool, state)
    otherwise offer (pool, pending batch)

# TOPAL-SYSTEMS-DMA-SPLIT-READ-001. Preserve the actual access
# selected by the transport. Never infer it again from the slot.
pub Direction is Enum (MemoryToDevice, DeviceToMemory)

describe is fn (
  direction : Direction, (role : Role, owner : (Int, Int, Int), claim : (Int, Int, Int, Int))
) -> Optional (Role, Direction, (Int, Int, Int), (Int, Int, Int, Int))
  Some (role, direction, owner, claim)

describe-part is fn (item : Part) -> Optional (Role, Direction, (Int, Int, Int), (Int, Int, Int, Int))
  item
    DeviceReads data then describe (MemoryToDevice, data)
    DeviceWrites data then describe (DeviceToMemory, data)

pub creation-request is fn (action : Action) -> Optional (Role, Direction, (Int, Int, Int), (Int, Int, Int, Int))
  missing : Optional (Role, Direction, (Int, Int, Int), (Int, Int, Int, Int)) is None
  action
    Create item then describe-part item
    otherwise missing

failure is fn ((action : Action, plan : Plan, count : Int, cursor : Int)) -> Action
  action

pub failed-action is fn (batch : Batch) -> Action
  batch
    Unresolved state then failure state
    otherwise Idle

pub Report is Enum (CpuReady, NoStorage, SlotCancelled, CpuReleased, Uncertain)
pub unavailable : Report is NoStorage
pub cancelled : Report is SlotCancelled
pub released : Report is CpuReleased
pub uncertain : Report is Uncertain

# An incomplete proof leaves the outcome uncertain.
pub created is fn (
  proof : Record (cpu : Boolean, disjoint : Boolean, cleared : Boolean, managed : Boolean, capacity : Boolean, aligned : Boolean)
) -> Report
  storage is ((proof capacity) and (proof aligned)) and ((proof cpu) and (proof disjoint))
  storage and ((proof cleared) and (proof managed))
    true then CpuReady
    false then Uncertain

no-key : Optional ((Int, Int, Int), Int) is None

keep is fn (batch : Batch) -> (Batch, Optional ((Int, Int, Int), Int))
  (batch, no-key)

claims-of is fn ((owner : (Int, Int, Int), claims : List (Int, Int, Int, Int))) -> List (Int, Int, Int, Int)
  claims

ordered is fn (plan : Plan) -> List (Int, Int, Int, Int)
  plan
    Assignment data then claims-of data

acquired is fn (plan : Plan, count : Int) -> Batch
  count = (entry-count (ordered plan))
    true then Complete plan
    false then Creating (plan, count)

creation is fn (
  (plan : Plan, cursor : Int), (action : Action, report : Report)
) -> (Batch, Optional ((Int, Int, Int), Int))
  report
    CpuReady then keep (acquired (plan, cursor + 1))
    NoStorage then keep (Cancelling (plan, cursor, cursor))
    otherwise keep (Unresolved (action, plan, cursor, cursor))

label-of is fn ((label : Int, slot : Int, length : Int, alignment : Int)) -> Int
  label

key-of is fn ((owner : (Int, Int, Int), claim : (Int, Int, Int, Int))) -> ((Int, Int, Int), Int)
  (owner, label-of claim)

return-key is fn (action : Action) -> Optional ((Int, Int, Int), Int)
  action
    CancelSlot target then Some (key-of (claim-of target))
    ReleaseCpu target then Some (key-of (claim-of target))
    otherwise no-key

release-prefix is fn (plan : Plan, count : Int) -> Batch
  count = 0
    true then Undone
    false then Releasing (plan, count)

after-slot is fn (plan : Plan, (first-unused : Int, cursor : Int)) -> Batch
  cursor = (entry-count (ordered plan))
    true then release-prefix (plan, first-unused)
    false then Cancelling (plan, first-unused, cursor)

cancellation is fn (
  (plan : Plan, first-unused : Int, cursor : Int), (action : Action, report : Report)
) -> (Batch, Optional ((Int, Int, Int), Int))
  report
    SlotCancelled then (after-slot (plan, (first-unused, cursor + 1)), return-key action)
    otherwise keep (Unresolved (action, plan, first-unused, cursor))

release is fn (
  (plan : Plan, count : Int), (action : Action, report : Report)
) -> (Batch, Optional ((Int, Int, Int), Int))
  report
    CpuReleased then (release-prefix (plan, count - 1), return-key action)
    otherwise keep (Unresolved (action, plan, count, count - 1))

offered is fn ((action : Action, backing : Optional (Int, Int, Int, Int))) -> Action
  action

confirmed is fn (same : Boolean, report : Report) -> Report
  same
    true then report
    false then Uncertain

# A stale observation has no effect. Lost or changed backing on a
# reply for the exact outstanding action leaves ownership unresolved.
pub observe is fn (
  (pool : (Pool : Type), batch : Batch), (response : (Action, Optional (Int, Int, Int, Int)), report : Report)
) -> (Batch, Optional ((Int, Int, Int), Int))
  action is offered response
  (not (action = Idle)) and (action = (pending batch))
    false then keep batch
    true then accept (batch, (action, confirmed (response = (next-action (pool, batch)), report)))

accept is fn (batch : Batch, reply : (Action, Report)) -> (Batch, Optional ((Int, Int, Int), Int))
  batch
    Creating state then creation (state, reply)
    Cancelling state then cancellation (state, reply)
    Releasing state then release (state, reply)
    otherwise keep batch

live-labels is fn (pool : (Pool : Type), plan : Plan) -> List Int
  names : List Int is Empty
  current? (pool, plan)
    true then (ordered plan) fold names { prior, claim } prior append (label-of claim)
    false then names

pub ready-labels is fn (pool : (Pool : Type), batch : Batch) -> List Int
  batch
    Complete plan then live-labels (pool, plan)
    otherwise Empty Int
