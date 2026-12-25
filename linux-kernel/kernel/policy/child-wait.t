use language (version is v0.1)

# TK-LINUX-CHILD-WAIT-001. A retained relationship carries the child
# PID, its lifetime and an optional exit byte. A live child has no byte.
pub ChildWaitPlan is Union
  InvalidWaitState
  NoMatchingChild
  ChildRunning
  ParkForChild : (Int, Int)
  CollectChild : (Int, Int, Int)

matches-child? is fn (pid : Int, selected : Optional Int) -> Boolean
  selected
    None then true
    Some wanted then pid = wanted

live-wait is fn ((pid : Int, lifetime : Int), poll : Boolean) -> ChildWaitPlan
  poll
    true then ChildRunning
    false then ParkForChild (pid, lifetime)

matched-wait is fn (
  (pid : Int, lifetime : Int, status : Optional Int),
  poll : Boolean
) -> ChildWaitPlan
  status
    None then live-wait ((pid, lifetime), poll)
    Some code then CollectChild (pid, lifetime, code)

valid-exit? is fn (status : Optional Int, active : Int) -> Boolean
  status
    None then true
    Some code then (active = 1) and ((code >= 0) and (code < 256))

select-child is fn (
  (pid : Int, lifetime : Int, status : Optional Int),
  (active : Int, selected : Optional Int, poll : Boolean)
) -> ChildWaitPlan
  (active = 1) and (matches-child? (pid, selected))
    false then NoMatchingChild
    true then matched-wait ((pid, lifetime, status), poll)

with-child is fn (
  (pid : Int, lifetime : Int, status : Optional Int),
  (active : Int, selected : Optional Int, poll : Boolean)
) -> ChildWaitPlan
  valid is ((pid >= 2) and (pid <= 2147483647)) and (lifetime > 0)
  owner is (active = 1) or (active = pid)
  valid and (owner and (valid-exit? (status, active)))
    false then InvalidWaitState
    true then select-child ((pid, lifetime, status), (active, selected, poll))

without-child is fn (active : Int) -> ChildWaitPlan
  active = 1
    true then NoMatchingChild
    false then InvalidWaitState

owned-wait is fn (
  (active : Int, child : Optional (Int, Int, Optional Int)),
  (selected : Optional Int, poll : Boolean)
) -> ChildWaitPlan
  child
    None then without-child active
    Some relationship then with-child (relationship, (active, selected, poll))

# The binding has already reduced selectors to any child or one PID.
pub plan-child-wait is fn (
  view : Record (active : Optional Int, child : Optional (Int, Int, Optional Int)),
  request : (Optional Int, Boolean)
) -> ChildWaitPlan
  view active
    None then InvalidWaitState
    Some active then owned-wait ((active, view child), request)
