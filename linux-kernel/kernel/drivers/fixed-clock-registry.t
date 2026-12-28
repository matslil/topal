use language (version is v0.1)
use library std (version is v0.1)
# TK-DRIVER-CLOCK-REGISTRY-001. One serialized owner, one board instance.
# Slot = (origin, service, generation, Hz, accuracy in ppb, open).
# Holding = (service, generation, ticket, consumer).
pub Registry is Union
  State : (List (Int, Int, Int, Int, Optional Int, Boolean), List (Int, Int, Int, Int), Int)
  Quiescing : (List (Int, Int, Int, Int, Optional Int, Boolean), List (Int, Int, Int, Int), Int)
  Detached

pub Request is Union
  Publish : (Int, Int, Optional Int)
  Observe : Int
  Acquire : (Int, Int, Int)
  ReadRate : (Int, Int, Int, Int)
  Release : (Int, Int, Int, Int)
  Retire : (Int, Int)
  Shutdown

pub Reply is Union
  Ready : (Int, Int)
  Waiting
  Retiring
  Acquired : (Int, Int, Int)
  Rate : (Int, Optional Int)
  Released : (Int, Int, Int)
  Closed
  AlreadyPublished
  UnknownService
  StaleGeneration
  NotHeld
  InvalidValue
  InvalidInput
  Draining : Int
  Drained
  BoardStopped

pub Transition is Union
  ResultState : (Registry, Reply)

pub new-registry is fn () -> Registry
  slots : List (Int, Int, Int, Int, Optional Int, Boolean) is Empty
  holders : List (Int, Int, Int, Int) is Empty
  State (slots, holders, 1)

pub initial : Registry is new-registry ()

# Include closed slots in both lookups. Replacing a drained service
# preserves its number but must advance the generation.
find-slot is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), key : Int, by-origin : Boolean)) -> Optional (Int, Int, Int, Int, Optional Int, Boolean)
  matches is slots select { (origin, service, generation, hz, accuracy, open) } ((origin = key) and by-origin) or ((service = key) and (not by-origin))
  first matches

in-use? is fn (holders : List (Int, Int, Int, Int), service : Int) -> Boolean
  holders fold false { found, (s, generation, ticket, consumer) } found or (s = service)

closed-status is fn (holders : List (Int, Int, Int, Int), service : Int) -> Reply
  in-use? (holders, service)
    true then Retiring
    false then Waiting

slot-status is fn ((origin : Int, service : Int, generation : Int, hz : Int, accuracy : Optional Int, open : Boolean), holders : List (Int, Int, Int, Int)) -> Reply
  open
    true then Ready (service, generation)
    false then closed-status (holders, service)

observe is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), origin : Int)) -> Reply
  find-slot (slots, origin, true)
    None then Waiting
    Some slot then slot-status (slot, holders)

accuracy-valid? is fn (accuracy : Optional Int) -> Boolean
  accuracy
    None then true
    Some ppb then (ppb >= 0) and (ppb < 4294967296)

install is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int), (origin : Int, service : Int, generation : Int, hz : Int, accuracy : Optional Int, open : Boolean)) -> Transition
  retained is slots select { (o, s, g, rate, ppb, active) } not (s = service)
  new is retained append (origin, service, generation, hz, accuracy, open)
  registry is State (new, holders, next)
  open
    true then ResultState (registry, Ready (service, generation))
    false then ResultState (registry, Closed)

replace-slot is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int, hz : Int, accuracy : Optional Int), (origin : Int, service : Int, generation : Int, rate : Int, ppb : Optional Int, open : Boolean)) -> Transition
  registry is State (slots, holders, next)
  (open, in-use? (holders, service))
    = (false, false) then install ((slots, holders, next), (origin, service, generation + 1, hz, accuracy, true))
    = (false, true) then ResultState (registry, Retiring)
    otherwise ResultState (registry, AlreadyPublished)

publish is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int), (origin : Int, hz : Int, accuracy : Optional Int)) -> Transition
  service is (entry-count slots) + 1
  find-slot (slots, origin, true)
    None then install ((slots, holders, next), (origin, service, 1, hz, accuracy, true))
    Some slot then replace-slot ((slots, holders, next, hz, accuracy), slot)

register is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int), (origin : Int, hz : Int, accuracy : Optional Int)) -> Transition
  valid is ((origin >= 0) and (hz >= 0)) and ((hz < 18446744073709551616) and (accuracy-valid? accuracy))
  valid
    true then publish ((slots, holders, next), (origin, hz, accuracy))
    false then ResultState (State (slots, holders, next), InvalidValue)

# Only an open slot can issue new tickets. Retirement preserves the
# immutable value until the existing holdings have drained.
grant is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int, open : Boolean), (service : Int, generation : Int, consumer : Int)) -> Transition
  receipt is (service, generation, next)
  added is holders prepend (service, generation, next, consumer)
  open
    true then ResultState (State (slots, added, next + 1), Acquired receipt)
    false then ResultState (State (slots, holders, next), closed-status (holders, service))

read-rate is fn ((registry : Registry, holders : List (Int, Int, Int, Int), hz : Int, accuracy : Optional Int), holding : (Int, Int, Int, Int)) -> Transition
  holders contains-entry holding
    true then ResultState (registry, Rate (hz, accuracy))
    false then ResultState (registry, NotHeld)

release is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int), (service : Int, generation : Int, ticket : Int, consumer : Int)) -> Transition
  holding is (service, generation, ticket, consumer)
  remaining is holders select { row } not (row = holding)
  holders contains-entry holding
    true then ResultState (State (slots, remaining, next), Released (service, generation, ticket))
    false then ResultState (State (slots, holders, next), NotHeld)

retire is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int), (origin : Int, service : Int, generation : Int, hz : Int, accuracy : Optional Int, open : Boolean)) -> Transition
  open
    true then install ((slots, holders, next), (origin, service, generation, hz, accuracy, false))
    false then ResultState (State (slots, holders, next), closed-status (holders, service))

current is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int, request : Request), (origin : Int, service : Int, generation : Int, hz : Int, accuracy : Optional Int, open : Boolean)) -> Transition
  registry is State (slots, holders, next)
  request
    Acquire order then grant ((slots, holders, next, open), order)
    ReadRate holding then read-rate ((registry, holders, hz, accuracy), holding)
    Release holding then release ((slots, holders, next), holding)
    Retire pair then retire ((slots, holders, next), (origin, service, generation, hz, accuracy, open))
    otherwise ResultState (registry, InvalidInput)

check-generation is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int, request : Request, expected : Int), (origin : Int, service : Int, generation : Int, hz : Int, accuracy : Optional Int, open : Boolean)) -> Transition
  expected = generation
    true then current ((slots, holders, next, request), (origin, service, generation, hz, accuracy, open))
    false then ResultState (State (slots, holders, next), StaleGeneration)

dispatch is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int, request : Request), (service : Int, generation : Int)) -> Transition
  find-slot (slots, service, false)
    None then ResultState (State (slots, holders, next), UnknownService)
    Some slot then check-generation ((slots, holders, next, request, generation), slot)

for-consumer is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int, request : Request), (service : Int, generation : Int, consumer : Int)) -> Transition
  consumer >= 0
    true then dispatch ((slots, holders, next, request), (service, generation))
    false then ResultState (State (slots, holders, next), InvalidValue)

for-holder is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int, request : Request), (service : Int, generation : Int, ticket : Int, consumer : Int)) -> Transition
  for-consumer ((slots, holders, next, request), (service, generation, consumer))

lookup is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int), origin : Int) -> Transition
  registry is State (slots, holders, next)
  origin >= 0
    true then ResultState (registry, observe (slots, holders, origin))
    false then ResultState (registry, InvalidValue)

# TK-DRIVER-CLOCK-SHUTDOWN-001. Close all origins in one transition.
# Keep each holding until the registry accepts its exact release.
shutdown is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int)) -> Transition
  empty : List (Int, Int, Int, Int, Optional Int, Boolean) is Empty
  closed is slots fold empty { rows, (origin, service, generation, hz, accuracy, open) } rows append (origin, service, generation, hz, accuracy, false)
  empty? holders
    true then ResultState (Detached, Drained)
    false then ResultState (Quiescing (closed, holders, next), Draining (entry-count holders))

after-holder is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int)) -> Registry
  empty? holders
    true then Detached
    false then Quiescing (slots, holders, next)

retain-shutdown is fn (registry : Registry) -> Registry
  registry
    State data then after-holder data
    otherwise registry

retain-reply is fn ((registry : Registry, reply : Reply)) -> Transition
  ResultState (retain-shutdown registry, reply)

drain-result is fn (transition : Transition) -> Transition
  transition
    ResultState step then retain-reply step

drain is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int), request : Request) -> Transition
  registry is Quiescing (slots, holders, next)
  data is (slots, holders, next, request)
  request
    Shutdown then ResultState (registry, Draining (entry-count holders))
    ReadRate holding then drain-result (for-holder (data, holding))
    Release holding then drain-result (for-holder (data, holding))
    otherwise ResultState (registry, BoardStopped)

finished is fn (request : Request) -> Transition
  request
    Shutdown then ResultState (Detached, Drained)
    otherwise ResultState (Detached, BoardStopped)

execute is fn ((slots : List (Int, Int, Int, Int, Optional Int, Boolean), holders : List (Int, Int, Int, Int), next : Int), request : Request) -> Transition
  data is (slots, holders, next, request)
  request
    Publish description then register ((slots, holders, next), description)
    Observe origin then lookup ((slots, holders, next), origin)
    Acquire order then for-consumer (data, order)
    ReadRate holding then for-holder (data, holding)
    Release holding then for-holder (data, holding)
    Retire pair then dispatch (data, pair)
    Shutdown then shutdown (slots, holders, next)

pub apply is fn (registry : Registry, request : Request) -> Transition
  registry
    State data then execute (data, request)
    Quiescing data then drain (data, request)
    Detached then finished request

# TK-DEC-868. The service owner constructs the requests. Both typed
# callers and the text adapter use the same transitions.
pub publish-clock is fn (registry : Registry, description : (Int, Int, Optional Int)) -> Transition
  apply (registry, Publish description)

pub observe-clock is fn (registry : Registry, origin : Int) -> Transition
  apply (registry, Observe origin)

pub acquire-clock is fn (registry : Registry, order : (Int, Int, Int)) -> Transition
  apply (registry, Acquire order)

pub clock-rate is fn (registry : Registry, holding : (Int, Int, Int, Int)) -> Transition
  apply (registry, ReadRate holding)

pub release-clock is fn (registry : Registry, holding : (Int, Int, Int, Int)) -> Transition
  apply (registry, Release holding)

pub retire-clock is fn (registry : Registry, identity : (Int, Int)) -> Transition
  apply (registry, Retire identity)

pub stop-board is fn (registry : Registry) -> Transition
  apply (registry, Shutdown)

next-registry is fn ((registry : Registry, reply : Reply)) -> Registry
  registry

pub successor is fn (step : Transition) -> Registry
  step
    ResultState state then next-registry state

# Hosted replay. Keep a separate reply for every nonblank record. Bad
# records change no state and cannot silently turn into valid requests.
number is fn (values : List Int, parsed : Optional Int) -> List Int
  parsed
    None then values
    Some n then values append n

pair-input is fn ((registry : Registry, action : String, a : Int, b : Int)) -> Transition
  absent : Optional Int is None
  action
    = "publish" then publish-clock (registry, (a, b, absent))
    = "retire" then retire-clock (registry, (a, b))
    otherwise ResultState (registry, InvalidInput)

triple-input is fn ((registry : Registry, action : String, a : Int, b : Int, c : Int)) -> Transition
  action
    = "publish" then publish-clock (registry, (a, b, Some c))
    = "acquire" then acquire-clock (registry, (a, b, c))
    otherwise ResultState (registry, InvalidInput)

holding-input is fn ((registry : Registry, action : String, holding : (Int, Int, Int, Int))) -> Transition
  action
    = "rate" then clock-rate (registry, holding)
    = "release" then release-clock (registry, holding)
    otherwise ResultState (registry, InvalidInput)

observe-input is fn ((registry : Registry, action : String, origin : Int)) -> Transition
  action = "observe"
    true then observe-clock (registry, origin)
    false then ResultState (registry, InvalidInput)

# Read at most four numeric arguments. The caller verifies the exact
# count before dispatch so an invalid or extra field cannot disappear.
read-fourth is fn ((registry : Registry, action : String, a : Int, b : Int, c : Int, rest : List Int)) -> Transition
  rest
    Empty then triple-input (registry, action, a, b, c)
    Entry (d, tail) then holding-input (registry, action, (a, b, c, d))

read-third is fn ((registry : Registry, action : String, a : Int, b : Int, rest : List Int)) -> Transition
  rest
    Empty then pair-input (registry, action, a, b)
    Entry (c, tail) then read-fourth (registry, action, a, b, c, tail)

read-second is fn ((registry : Registry, action : String, a : Int, rest : List Int)) -> Transition
  rest
    Empty then observe-input (registry, action, a)
    Entry (b, tail) then read-third (registry, action, a, b, tail)

without-arguments is fn (registry : Registry, action : String) -> Transition
  action = "shutdown"
    true then stop-board registry
    false then ResultState (registry, InvalidInput)

from-values is fn ((registry : Registry, action : String, values : List Int)) -> Transition
  values
    Empty then without-arguments (registry, action)
    Entry (a, rest) then read-second (registry, action, a, rest)

from-record is fn ((registry : Registry, action : String, arguments : List String)) -> Transition
  values is arguments fold (Empty Int) { ids, word } number (ids, std parse int word)
  count is entry-count arguments
  (count <= 4) and ((entry-count values) = count)
    true then from-values (registry, action, values)
    false then ResultState (registry, InvalidInput)

pair is fn ((a : Int, b : Int)) -> List Int
  (Empty Int) append a append b

receipt is fn ((service : Int, generation : Int, ticket : Int)) -> List Int
  (pair (service, generation)) append ticket

rate-fields is fn ((frequency : Int, accuracy : Optional Int)) -> List Int
  accuracy
    None then (Empty Int) append frequency
    Some ppb then pair (frequency, ppb)

report is fn (reply : Reply) -> (String, List Int)
  no-fields : List Int is Empty
  reply
    Ready identity then ("ready", pair identity)
    Waiting then ("waiting", no-fields)
    Retiring then ("retiring", no-fields)
    Acquired grant then ("acquired", receipt grant)
    Released grant then ("released", receipt grant)
    Rate description then ("rate", rate-fields description)
    Closed then ("closed", no-fields)
    AlreadyPublished then ("already-published", no-fields)
    UnknownService then ("unknown-service", no-fields)
    StaleGeneration then ("stale-generation", no-fields)
    NotHeld then ("not-held", no-fields)
    InvalidValue then ("invalid-value", no-fields)
    InvalidInput then ("invalid-input", no-fields)
    Draining count then ("draining", no-fields append count)
    Drained then ("drained", no-fields)
    BoardStopped then ("board-stopped", no-fields)

History is Union
  Replay : (Registry, List (String, List Int))

save is fn ((registry : Registry, reply : Reply), rows : List (String, List Int)) -> History
  Replay (registry, rows append (report reply))

record is fn (transition : Transition, rows : List (String, List Int)) -> History
  transition
    ResultState step then save (step, rows)

read-fields is fn ((registry : Registry, rows : List (String, List Int)), fields : List String) -> History
  fields
    Empty then Replay (registry, rows)
    Entry (action, arguments) then record (from-record (registry, action, arguments), rows)

read-line is fn (history : History, line : String) -> History
  history
    Replay state then read-fields (state, std text words line)

output is fn ((registry : Registry, rows : List (String, List Int))) -> List (String, List Int)
  rows

pub solve is fn (input : String) -> List (String, List Int)
  empty : List (String, List Int) is Empty
  history is (std text lines input) fold (Replay (new-registry (), empty)) { previous, line } read-line (previous, line)
  history
    Replay state then output state
