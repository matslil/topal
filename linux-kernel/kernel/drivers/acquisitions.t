use language (version is v0.1)
use library std (version is v0.1)
# TK-DRIVER-ACQUISITION-001. One binding attempt, serialized by its owner.
# Each receipt is (service, generation, ticket). These are records only.
pub Ledger is Union
  Planning : List (Int, Int)
  Collecting : (List (Int, Int), List (Int, Int, Int))
  Releasing : List (Int, Int, Int)
  Transferred : List (Int, Int, Int)
  RolledBack

pub Event is Union
  Request : (Int, Int)
  Begin
  Acquired : (Int, Int, Int)
  Succeeded
  Failed
  Released : (Int, Int, Int)

pub Problem is Enum (UnexpectedEvent, InvalidIdentity, MixedGenerations, NoRequest, WrongSupplier, ReusedTicket, IncompletePlan, WrongRelease, MalformedInput)

pub Change is Union
  Advanced : Ledger
  Refused : (Ledger, Problem)

no-requests : List (Int, Int) is Empty
pub initial : Ledger is Planning no-requests

consistent-request is fn ((plan : List (Int, Int), service : Int, generation : Int)) -> Change
  agrees is plan fold true { valid, (s, g) } valid and ((not (s = service)) or (g = generation))
  agrees
    true then Advanced (Planning (plan append (service, generation)))
    false then Refused (Planning plan, MixedGenerations)

add-request is fn (plan : List (Int, Int), (service : Int, generation : Int)) -> Change
  (service >= 0) and (generation >= 0)
    true then consistent-request (plan, service, generation)
    false then Refused (Planning plan, InvalidIdentity)

prepare is fn (plan : List (Int, Int), event : Event) -> Change
  empty : List (Int, Int, Int) is Empty
  event
    Request pair then add-request (plan, pair)
    Begin then Advanced (Collecting (plan, empty))
    otherwise Refused (Planning plan, UnexpectedEvent)

# Match before consuming a request. Service identities may repeat but
# each successful acquisition has a distinct ticket within the attempt.
accept-ticket is fn ((pending : List (Int, Int), held : List (Int, Int, Int), receipt : (Int, Int, Int), used : Boolean)) -> Change
  used
    true then Refused (Collecting (pending, held), ReusedTicket)
    false then Advanced (Collecting (pending drop 1, held prepend receipt))

check-service is fn ((pending : List (Int, Int), held : List (Int, Int, Int), expected : (Int, Int)), (service : Int, generation : Int, ticket : Int)) -> Change
  used is held fold false { found, (s, g, t) } found or (t = ticket)
  expected = (service, generation)
    true then accept-ticket (pending, held, (service, generation, ticket), used)
    false then Refused (Collecting (pending, held), WrongSupplier)

match-request is fn ((pending : List (Int, Int), held : List (Int, Int, Int), receipt : (Int, Int, Int))) -> Change
  first pending
    None then Refused (Collecting (pending, held), NoRequest)
    Some expected then check-service ((pending, held, expected), receipt)

acquire is fn ((pending : List (Int, Int), held : List (Int, Int, Int)), (service : Int, generation : Int, ticket : Int)) -> Change
  ((service >= 0) and (generation >= 0)) and (ticket >= 0)
    true then match-request (pending, held, (service, generation, ticket))
    false then Refused (Collecting (pending, held), InvalidIdentity)

rollback is fn (held : List (Int, Int, Int)) -> Change
  empty? held
    true then Advanced RolledBack
    false then Advanced (Releasing held)

transfer is fn (pending : List (Int, Int), held : List (Int, Int, Int)) -> Change
  empty? pending
    true then Advanced (Transferred held)
    false then Refused (Collecting (pending, held), IncompletePlan)

collect-event is fn ((pending : List (Int, Int), held : List (Int, Int, Int)), event : Event) -> Change
  event
    Acquired receipt then acquire ((pending, held), receipt)
    Succeeded then transfer (pending, held)
    Failed then rollback held
    otherwise Refused (Collecting (pending, held), UnexpectedEvent)

release is fn (held : List (Int, Int, Int), receipt : (Int, Int, Int)) -> Change
  (first held) = (Some receipt)
    true then rollback (held drop 1)
    false then Refused (Releasing held, WrongRelease)

release-event is fn (held : List (Int, Int, Int), event : Event) -> Change
  event
    Released receipt then release (held, receipt)
    otherwise Refused (Releasing held, UnexpectedEvent)

pub advance is fn (ledger : Ledger, event : Event) -> Change
  ledger
    Planning plan then prepare (plan, event)
    Collecting state then collect-event (state, event)
    Releasing held then release-event (held, event)
    otherwise Refused (ledger, UnexpectedEvent)

# Hosted replay of a single attempt. Stop at the first refusal and show
# the unmodified ledger so outstanding work remains visible.
lines is std text lines
words is std text words
parse-int is std parse int

append-number is fn (values : List Int, item : Optional Int) -> List Int
  item
    None then values
    Some n then values append n

field is fn (values : List Int, index : Int) -> Int
  first (values drop index)
    None then -1
    Some value then value

from-receipt is fn ((ledger : Ledger, action : String, receipt : (Int, Int, Int))) -> Change
  action
    = "acquired" then advance (ledger, Acquired receipt)
    = "released" then advance (ledger, Released receipt)
    otherwise Refused (ledger, MalformedInput)

from-pair is fn ((ledger : Ledger, action : String, request : (Int, Int))) -> Change
  action = "request"
    true then advance (ledger, Request request)
    false then Refused (ledger, MalformedInput)

from-action is fn (ledger : Ledger, action : String) -> Change
  action
    = "begin" then advance (ledger, Begin)
    = "succeeded" then advance (ledger, Succeeded)
    = "failed" then advance (ledger, Failed)
    otherwise Refused (ledger, MalformedInput)

from-values is fn ((ledger : Ledger, action : String, values : List Int)) -> Change
  entry-count values
    = 0 then from-action (ledger, action)
    = 2 then from-pair (ledger, action, (field (values, 0), field (values, 1)))
    = 3 then from-receipt (ledger, action, (field (values, 0), field (values, 1), field (values, 2)))
    otherwise Refused (ledger, MalformedInput)

read-arguments is fn ((ledger : Ledger, action : String, arguments : List String)) -> Change
  empty : List Int is Empty
  values is arguments fold empty { ids, word } append-number (ids, parse-int word)
  (entry-count values) = (entry-count arguments)
    true then from-values (ledger, action, values)
    false then Refused (ledger, MalformedInput)

read-record is fn (ledger : Ledger, fields : List String) -> Change
  first fields
    None then Advanced ledger
    Some action then read-arguments (ledger, action, fields drop 1)

replay is fn (previous : Change, line : String) -> Change
  previous
    Advanced ledger then read-record (ledger, words line)
    Refused reason then previous

solve is fn (input : String) -> Change
  (lines input) fold (Advanced initial) { previous, line } replay (previous, line)
