use language (version is v0.1)
use library policy (version is v0.1)

# LK-X64-WAIT4-001. A status offer binds the child's PID and lifetime
# to the restored parent generation, destination and four reported bytes.
# Only WaitNumber and ChildReaped have application return values.
pub WaitReply is Union
  DifferentOperation
  UnconfirmedWait
  WaitNumber : Int
  WaitPark : (Int, Int)
  StatusOffer : (Int, Int, Int, Int, (Int, Int, Int, Int))
  ChildReaped : Int

word? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 18446744073709551616)

signed-low is fn (low : Int) -> Int
  low >= 2147483648
    true then low - 4294967296
    false then low

# The only child inherits the parent's group. No other group selector
# can match the positive child PID in this profile.
selected-child is fn (low : Int) -> Optional Int
  any-child : Optional Int is None
  (low = 0) or (low = 4294967295)
    true then any-child
    false then Some (signed-low low)

offer is fn (
  (pid : Int, lifetime : Int, code : Int),
  (destination : Int, generation : Int, capacity : Int)
) -> WaitReply
  capacity < 4
    true then WaitNumber (-14)
    false then StatusOffer (pid, lifetime, generation, destination, (0, code, 0, 0))

measured is fn (
  child : (Int, Int, Int),
  (destination : Int, generation : Int, capacity : Int)
) -> WaitReply
  (generation > 0) and (word? capacity)
    false then UnconfirmedWait
    true then offer (child, (destination, generation, capacity))

prepare-status is fn (
  (pid : Int, lifetime : Int, code : Int),
  (destination : Int, generation : Int, writable : Optional Int)
) -> WaitReply
  destination
    = 0 then ChildReaped pid
    otherwise measure ((pid, lifetime, code), (destination, generation, writable))

measure is fn (
  child : (Int, Int, Int),
  (destination : Int, generation : Int, writable : Optional Int)
) -> WaitReply
  writable
    None then UnconfirmedWait
    Some capacity then measured (child, (destination, generation, capacity))

wait-plan is fn (
  view : Record (active : Optional Int, child : Optional (Int, Int, Optional Int)),
  (selector : Int, poll : Boolean, output : (Int, Int, Optional Int))
) -> WaitReply
  selected is selected-child (selector % 4294967296)
  policy child-wait plan-child-wait (view, (selected, poll))
    InvalidWaitState then UnconfirmedWait
    NoMatchingChild then WaitNumber (-10)
    ChildRunning then WaitNumber 0
    ParkForChild relationship then WaitPark relationship
    CollectChild data then prepare-status (data, output)

admit is fn (
  view : Record (active : Optional Int, child : Optional (Int, Int, Optional Int)),
  (selector : Int, options : Int, usage : Int, output : (Int, Int, Optional Int))
) -> WaitReply
  options > 1
    true then WaitNumber (-22)
    false then accounting (view, (selector, options = 1, usage, output))

accounting is fn (
  view : Record (active : Optional Int, child : Optional (Int, Int, Optional Int)),
  (selector : Int, poll : Boolean, usage : Int, output : (Int, Int, Optional Int))
) -> WaitReply
  usage = 0
    false then WaitNumber (-38)
    true then wait-plan (view, (selector, poll, output))

arguments is fn (
  view : Record (active : Optional Int, child : Optional (Int, Int, Optional Int)),
  (selector : Int, destination : Int, options : Int, usage : Int, generation : Int, writable : Optional Int)
) -> WaitReply
  inputs is (word? selector) and (word? options)
  outputs is (word? destination) and (word? usage)
  inputs and outputs
    false then UnconfirmedWait
    true then admit (view, (selector, options % 4294967296, usage, (destination, generation, writable)))

dispatch is fn (
  view : Record (active : Optional Int, child : Optional (Int, Int, Optional Int)),
  (number : Nat, fields : (Int, Int, Int, Int, Int, Optional Int))
) -> WaitReply
  policy static-linux-dispatch-v6 select-operation number
    Wait then arguments (view, fields)
    otherwise DifferentOperation

prepare is fn (
  view : Record (active : Optional Int, child : Optional (Int, Int, Optional Int)),
  (number : Int, fields : (Int, Int, Int, Int, Int, Optional Int))
) -> WaitReply
  word? number
    false then UnconfirmedWait
    true then dispatch (view, (Nat (number % 4294967296), fields))

confirm is fn (
  (pid : Int, lifetime : Int, generation : Int, destination : Int, bytes : (Int, Int, Int, Int)),
  receipt : (Int, Int, Int, Int, (Int, Int, Int, Int))
) -> WaitReply
  (pid, lifetime, generation, destination, bytes) = receipt
    false then UnconfirmedWait
    true then ChildReaped pid

received is fn (reply : WaitReply, receipt : (Int, Int, Int, Int, (Int, Int, Int, Int))) -> WaitReply
  reply
    StatusOffer data then confirm (data, receipt)
    DifferentOperation then DifferentOperation
    otherwise UnconfirmedWait

resolve is fn (reply : WaitReply, receipt : Optional (Int, Int, Int, Int, (Int, Int, Int, Int))) -> WaitReply
  receipt
    None then reply
    Some delivered then received (reply, delivered)

remaining is fn (child : Optional (Int, Int, Optional Int), reply : WaitReply) -> Optional (Int, Int, Optional Int)
  vacant : Optional (Int, Int, Optional Int) is None
  reply
    ChildReaped pid then vacant
    otherwise child

pub WaitTransition is Union
  WaitResult : (WaitReply, Optional (Int, Int, Optional Int))

result-reply is fn ((reply : WaitReply, child : Optional (Int, Int, Optional Int))) -> WaitReply
  reply

result-child is fn ((reply : WaitReply, child : Optional (Int, Int, Optional Int))) -> Optional (Int, Int, Optional Int)
  child

pub wait-reply is fn (result : WaitTransition) -> WaitReply
  result
    WaitResult pair then result-reply pair

pub wait-child is fn (result : WaitTransition) -> Optional (Int, Int, Optional Int)
  result
    WaitResult pair then result-child pair

# All words and delivery facts are data. The owner supplies one snapshot
# for a decision, then replaces it before a retry in a new generation.
pub wait-once is fn (
  view : Record (active : Optional Int, child : Optional (Int, Int, Optional Int)),
  (
    call : Record (number : Int, selector : Int, status : Int, options : Int, usage : Int),
    delivery : Record (generation : Int, writable : Optional Int, receipt : Optional (Int, Int, Int, Int, (Int, Int, Int, Int)))
  )
) -> WaitTransition
  fields is (call selector, call status, call options, call usage, delivery generation, delivery writable)
  planned is prepare (view, (call number, fields))
  reply is resolve (planned, delivery receipt)
  WaitResult (reply, remaining (view child, reply))
