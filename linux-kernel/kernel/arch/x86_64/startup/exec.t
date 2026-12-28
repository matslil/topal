use language (version is v0.1)
use library linux (version is v0.1)
use library policy (version is v0.1)

# TK-X64-EXEC-INPUT-001. The caller selected ordinary execve and
# admitted the named file. Preserve the running source independently
# of the proposed object, private description and byte size.
pub OrdinaryRequest is Union
  UnconfirmedRequest
  RequestError : ((Int, Int, Int, Int, Int, Int), Int)
  CopiedRequest : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int), List Int, List Int, List Int)

source? is fn ((life : Int, generation : Int, pid : Int, tid : Int, object : Int, size : Int)) -> Boolean
  current is (life > 0) and (generation > 0)
  process is (pid > 0) and (tid > 0)
  (current and process) and ((object > 0) and (size > 0))

# Copying precedes the format decision, including for an empty file.
target? is fn ((object : Int, description : Int, size : Int)) -> Boolean
  ((object > 0) and (description > 0)) and (size >= 0)

keep-copy is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int)),
  (args : List Int, env : List Int, filename : List Int)
) -> OrdinaryRequest
  CopiedRequest (source, target, args, env, filename)

observed-copy is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), soft : Int, staging : Int, filename : List Int),
  vectors : (Optional (List (List Int, Optional Boolean), Optional Boolean), Optional (List (List Int, Optional Boolean), Optional Boolean))
) -> OrdinaryRequest
  policy exec-input copy-input (((8, 4096, soft, staging), filename), vectors)
    NoInputDecision then UnconfirmedRequest
    InputReadFailed then RequestError (source, -14)
    InputTooLarge then RequestError (source, -7)
    OwnedInput data then keep-copy ((source, target), data)

admitted-target is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), soft : Int, staging : Int, filename : List Int),
  vectors : (Optional (List (List Int, Optional Boolean), Optional Boolean), Optional (List (List Int, Optional Boolean), Optional Boolean))
) -> OrdinaryRequest
  (source? source) and (target? target)
    false then UnconfirmedRequest
    true then observed-copy ((source, target, soft, staging, filename), vectors)

admitted-source is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : Optional (Int, Int, Int), soft : Int, staging : Int, filename : List Int),
  vectors : (Optional (List (List Int, Optional Boolean), Optional Boolean), Optional (List (List Int, Optional Boolean), Optional Boolean))
) -> OrdinaryRequest
  target
    None then UnconfirmedRequest
    Some file then admitted-target ((source, file, soft, staging, filename), vectors)

pub request-input is fn (
  admission : Record (source : Optional (Int, Int, Int, Int, Int, Int), target : Optional (Int, Int, Int), soft : Int, staging : Int, filename : List Int),
  vectors : (Optional (List (List Int, Optional Boolean), Optional Boolean), Optional (List (List Int, Optional Boolean), Optional Boolean))
) -> OrdinaryRequest
  admission source
    None then UnconfirmedRequest
    Some identity then admitted-source ((identity, admission target, admission soft, admission staging, admission filename), vectors)

failed-decision is fn ((source : (Int, Int, Int, Int, Int, Int), error : Int)) -> Optional ((Int, Int, Int, Int, Int, Int), Boolean)
  Some (source, false)

copy-decision is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), args : List Int, env : List Int, filename : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Boolean)
  Some (source, true)

pub request-decision is fn (request : OrdinaryRequest) -> Optional ((Int, Int, Int, Int, Int, Int), Boolean)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Boolean) is None
  request
    UnconfirmedRequest then absent
    RequestError failure then failed-decision failure
    CopiedRequest data then copy-decision data

file-selection is fn (
  source : (Int, Int, Int, Int, Int, Int), (object : Int, description : Int, size : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  Some (source, object, description, size)

copy-selection is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), args : List Int, env : List Int, filename : List Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  file-selection (source, target)

pub request-selection is fn (request : OrdinaryRequest) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  request
    CopiedRequest data then copy-selection data
    otherwise absent

# A private proposal carries the initial entry separately from the
# main entry stored in the auxiliary bytes. No image is published here.
pub EntryProposal is Union
  NoEntryProposal
  PreparedEntry : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int), Int, ((Int, Int), Int, List Int, List Int, List (Int, List Int)))

initial-entry is fn (
  (life : Int, generation : Int, page : Int, main : Int, table : Int, count : Int, initial : Int, bias : Int)
) -> Int
  initial

assemble is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), args : List Int, env : List Int, filename : List Int),
  (facts : (Int, Int, Int, Int, Int, Int, Int, Int), report : Record (owner : (Int, Int), low : Int, high : Int, adjustment : Int, machine : Optional (Int, Int, Int, Optional Int, Boolean), task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int), entropy : List Int))
) -> EntryProposal
  window is (Some facts, report owner, report low, report high, report adjustment)
  copy is (machine is report machine, task is report task, arguments is args, environment is env, filename is filename, entropy is report entropy)
  linux elf64-auxiliary image-stack (window, copy)
    NoImageStack then NoEntryProposal
    StackImage data then PreparedEntry (source, target, initial-entry facts, data)

same-lifetime? is fn (
  (life : Int, old : Int, pid : Int, tid : Int, object : Int, size : Int),
  (owner : Int, fresh : Int)
) -> Boolean
  (life = owner) and ((fresh > 0) and (not (fresh = old)))

nonempty-file? is fn ((object : Int, description : Int, size : Int)) -> Boolean
  size > 0

matching-request is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), args : List Int, env : List Int, filename : List Int),
  (selected : (Int, Int, Int, Int, Int, Int), file : (Int, Int, Int), facts : (Int, Int, Int, Int, Int, Int, Int, Int), report : Record (owner : (Int, Int), low : Int, high : Int, adjustment : Int, machine : Optional (Int, Int, Int, Optional Int, Boolean), task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int), entropy : List Int))
) -> EntryProposal
  same is (source = selected) and (target = file)
  same and ((nonempty-file? file) and (same-lifetime? (source, report owner)))
    false then NoEntryProposal
    true then assemble ((source, target, args, env, filename), (facts, report))

with-placement is fn (
  (request : OrdinaryRequest, report : Record (owner : (Int, Int), low : Int, high : Int, adjustment : Int, machine : Optional (Int, Int, Int, Optional Int, Boolean), task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int), entropy : List Int)),
  (source : (Int, Int, Int, Int, Int, Int), object : Int, description : Int, size : Int, facts : (Int, Int, Int, Int, Int, Int, Int, Int))
) -> EntryProposal
  request
    CopiedRequest data then matching-request (data, (source, (object, description, size), facts, report))
    otherwise NoEntryProposal

pub plan-entry is fn (
  (request : OrdinaryRequest, proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int))),
  report : Record (owner : (Int, Int), low : Int, high : Int, adjustment : Int, machine : Optional (Int, Int, Int, Optional Int, Boolean), task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int), entropy : List Int)
) -> EntryProposal
  proposal
    None then NoEntryProposal
    Some data then with-placement ((request, report), data)

# TK-DEC-582. The load session retains the same three byte lists
# that the caller supplied to the copy and inspection checks.
load-copy is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), args : List Int, env : List Int, filename : List Int)
) -> Record (selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), arguments : List Int, environment : List Int, filename : List Int)
  (selection is file-selection (source, target), arguments is args, environment is env, filename is filename)

pub request-load is fn (
  request : OrdinaryRequest
) -> Record (selection : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int), arguments : List Int, environment : List Int, filename : List Int)
  empty : List Int is Empty
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int) is None
  request
    CopiedRequest data then load-copy data
    otherwise (selection is absent, arguments is empty, environment is empty, filename is empty)

same-load-copy? is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), args : List Int, env : List Int, filename : List Int),
  (original : List Int, variables : List Int, name : List Int)
) -> Boolean
  (args = original) and ((env = variables) and (filename = name))

loaded-request? is fn (request : OrdinaryRequest, copy : (List Int, List Int, List Int)) -> Boolean
  request
    CopiedRequest data then same-load-copy? (data, copy)
    otherwise false

pub plan-loaded-entry is fn (
  (request : OrdinaryRequest, loaded : Record (proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int)), low : Int, high : Int, arguments : List Int, environment : List Int, filename : List Int)),
  report : Record (owner : (Int, Int), adjustment : Int, machine : Optional (Int, Int, Int, Optional Int, Boolean), task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int), entropy : List Int)
) -> EntryProposal
  stack is (owner is report owner, low is loaded low, high is loaded high, adjustment is report adjustment, machine is report machine, task is report task, entropy is report entropy)
  loaded-request? (request, (loaded arguments, loaded environment, loaded filename))
    false then NoEntryProposal
    true then plan-entry ((request, loaded proposal), stack)

# TK-VFS-PROGRAM-IMAGE-001. A proposal identifies the change for the
# descriptor owner. An independent owner still has to approve it.
stack-owner is fn (
  (identity : (Int, Int), position : Int, words : List Int, bytes : List Int, payloads : List (Int, List Int))
) -> (Int, Int)
  identity

successor is fn ((life : Int, generation : Int)) -> Int
  generation

program-key is fn (
  (source : (Int, Int, Int, Int, Int, Int), fresh : Int),
  (object : Int, description : Int, size : Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  Some (source, object, description, size, fresh)

prepared-key is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), initial : Int, stack : ((Int, Int), Int, List Int, List Int, List (Int, List Int)))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  owner is stack-owner stack
  program-key ((source, successor owner), target)

pub entry-key is fn (proposal : EntryProposal) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
  proposal
    NoEntryProposal then absent
    PreparedEntry data then prepared-key data

# TK-DEC-583. A descriptor key omits the startup fields and bytes.
# Recheck the whole prepared entry before forwarding owner approval.
same-stack? is fn (
  (owner : (Int, Int), position : Int, words : List Int, vector : List Int, payloads : List (Int, List Int)),
  (current : (Int, Int), at : Int, entries : List Int, saved : List Int, data : List (Int, List Int))
) -> Boolean
  same is (owner = current) and (position = at)
  same and ((words = entries) and ((vector = saved) and (payloads = data)))

same-entry? is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), initial : Int, stack : ((Int, Int), Int, List Int, List Int, List (Int, List Int))),
  (running : (Int, Int, Int, Int, Int, Int), file : (Int, Int, Int), start : Int, observed : ((Int, Int), Int, List Int, List Int, List (Int, List Int)))
) -> Boolean
  same is (source = running) and (target = file)
  same and ((initial = start) and (same-stack? (stack, observed)))

current-entry? is fn (
  prepared : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int), Int, ((Int, Int), Int, List Int, List Int, List (Int, List Int))),
  current : EntryProposal
) -> Boolean
  current
    NoEntryProposal then false
    PreparedEntry observed then same-entry? (prepared, observed)

approved-key? is fn (
  prepared : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int),
  approved : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
) -> Boolean
  prepared
    None then false
    Some key then key = approved

matches-approval? is fn (
  (proposal : EntryProposal, current : EntryProposal),
  approved : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
) -> Boolean
  proposal
    NoEntryProposal then false
    PreparedEntry data then (approved-key? (prepared-key data, approved)) and (current-entry? (data, current))

pub entry-approval is fn (
  (proposal : EntryProposal, current : EntryProposal),
  approval : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
  approval
    None then absent
    Some key then keep-approval (key, matches-approval? ((proposal, current), key))

keep-approval is fn (
  key : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), same : Boolean
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
  same
    false then absent
    true then Some key

# TK-DEC-592. The final payload is the terminated filename. Use the
# computed bounds of this exact proposal, including any alignment gap.
end-of-payload is fn ((first : Int, stop : Int), (at : Int, data : List Int)) -> (Int, Int)
  top is (at + (entry-count data)) + 4095
  (first, top - (top % 4096))

stack-area is fn (
  (owner : (Int, Int), position : Int, words : List Int, vector : List Int, payloads : List (Int, List Int))
) -> (Int, Int)
  first is position - (position % 4096)
  payloads fold (first, first) { area, item } end-of-payload (area, item)

owned-area is fn ((life : Int, generation : Int), (first : Int, stop : Int)) -> Optional (Int, Int, Int, Int)
  Some (life, generation, first, stop)

entry-area is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), initial : Int, stack : ((Int, Int), Int, List Int, List Int, List (Int, List Int)))
) -> Optional (Int, Int, Int, Int)
  owned-area (stack-owner stack, stack-area stack)

pub entry-stack-pages is fn (entry : EntryProposal) -> Optional (Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int) is None
  entry
    NoEntryProposal then absent
    PreparedEntry fields then entry-area fields

in-stack? is fn ((first : Int, stop : Int), base : Int) -> Boolean
  ((base % 4096) = 0) and ((first <= base) and (base < stop))

clip-start is fn (at : Int, base : Int) -> Int
  at < base
    true then base
    false then at

clip-end is fn (end : Int, stop : Int) -> Int
  end > stop
    true then stop
    false then end

place-bytes is fn (
  (base : Int, page : List Int), (at : Int, data : List Int)
) -> (Int, List Int)
  low is clip-start (at, base)
  high is clip-end (at + (entry-count data), base + 4096)
  low < high
    false then (base, page)
    true then (base, replace-bytes ((page, low - base, high - base), (data, low - at, high - at)))

replace-bytes is fn (
  (page : List Int, first : Int, stop : Int), (data : List Int, start : Int, end : Int)
) -> List Int
  part is data select-index (start .. end)
  ((page select-index (0 .. first)) concat part) concat (page select-index (stop .. 4096))

page-data is fn ((base : Int, page : List Int)) -> Optional List Int
  Some page

fill-stack is fn (
  (base : Int, blank : List Int, prefix : (Int, List Int)),
  (at : Int, vector : List Int, payloads : List (Int, List Int))
) -> Optional List Int
  slots is place-bytes ((base, blank), prefix)
  saved is place-bytes (slots, (at, vector))
  result is payloads fold saved { state, item } place-bytes (state, item)
  page-data result

build-stack is fn (
  (owner : (Int, Int), position : Int, words : List Int, vector : List Int, payloads : List (Int, List Int)),
  (base : Int, blank : List Int)
) -> Optional List Int
  missing : Optional List Int is None
  at is position + (8 * (entry-count words))
  policy exec-auxiliary stack-word-page ((position, words), base)
    None then missing
    Some prefix then fill-stack ((base, blank, prefix), (at, vector, payloads))

stack-backing? is fn (blank : List Int) -> Boolean
  (entry-count blank) = 4096
    false then false
    true then blank fold true { ok, byte } ok and (byte = 0)

proposal-page is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), initial : Int, stack : ((Int, Int), Int, List Int, List Int, List (Int, List Int))),
  (owner : (Int, Int), base : Int, blank : List Int)
) -> Optional List Int
  missing : Optional List Int is None
  valid is (owner = (stack-owner stack)) and (in-stack? (stack-area stack, base))
  valid and (stack-backing? blank)
    false then missing
    true then build-stack (stack, (base, blank))

pub entry-stack-page is fn (
  entry : EntryProposal, (owner : (Int, Int), base : Int, blank : List Int)
) -> Optional List Int
  missing : Optional List Int is None
  entry
    NoEntryProposal then missing
    PreparedEntry fields then proposal-page (fields, (owner, base, blank))

# TK-DEC-642. The same entry can describe two different placements.
pub StackLayout is Union
  DeliveredLayout : ((Int, Int), List (Int, Int, Int), List (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int))

# TK-DEC-638. Keep the entry, exact usable byte window, initial
# page key and (exclusive ticket limit, supplied slots, page end).
# Advancing a page never changes the original plan.
pub StackPlan is Union
  NoStackPlan
  PlannedStack : (EntryProposal, StackLayout, (Int, Int, Int, Int), (Int, Int, Int))

# TK-DEC-645. The first unused ticket follows all file pieces.
# A page can consume several tickets but must consume at least one.
file-reservation is fn (
  (window : (Int, Int), files : List (Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : (Int, Int, Int, Int))
) -> (Int, Int, Int, Int)
  storage

layout-reservation is fn (layout : StackLayout) -> (Int, Int, Int, Int)
  layout
    DeliveredLayout fields then file-reservation fields

same-reservation? is fn (
  (life : Int, generation : Int, start : Int, count : Int), (owner : Int, fresh : Int, first : Int)
) -> Boolean
  same is (life, generation) = (owner, fresh)
  same and (((start > 0) and (count > 0)) and ((start + count) <= first))

# TK-DEC-636. Each occupied page needs one slot and one ticket.
check-stack-supply is fn (
  (entry : EntryProposal, layout : StackLayout, area : (Int, Int, Int, Int)),
  (owner : Int, fresh : Int, page : Int, first : Int, limit : Int, slots : Int)
) -> StackPlan
  reserved is same-reservation? (layout-reservation layout, (owner, fresh, first))
  (page = 4096) and reserved
    false then NoStackPlan
    true then check-stack-area ((entry, layout, owner, fresh, first, limit, slots), area)

check-stack-area is fn (
  (entry : EntryProposal, layout : StackLayout, owner : Int, fresh : Int, first : Int, limit : Int, slots : Int),
  (life : Int, generation : Int, base : Int, stop : Int)
) -> StackPlan
  size is stop - base
  fits is (((limit - first) * 4096) >= size) and ((slots * 4096) >= size)
  matches is (owner, fresh) = (life, generation)
  matches and ((first > 0) and ((size > 0) and fits))
    false then NoStackPlan
    true then PlannedStack (entry, layout, (life, generation, first, base), (limit, slots, stop))

supplied-stack is fn (
  (entry : EntryProposal, layout : StackLayout), supply : (Int, Int, Int, Int, Int, Int)
) -> StackPlan
  entry-stack-pages entry
    None then NoStackPlan
    Some area then check-stack-supply ((entry, layout, area), supply)

pub plan-loaded-stack is fn (
  (request : OrdinaryRequest, delivery : Record (loaded : Record (proposal : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, (Int, Int, Int, Int, Int, Int, Int, Int)), low : Int, high : Int, arguments : List Int, environment : List Int, filename : List Int), supply : Optional (Int, Int, Int, Int, Int, Int), files : List (Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : Optional (Int, Int, Int, Int))),
  report : Record (owner : (Int, Int), adjustment : Int, machine : Optional (Int, Int, Int, Optional Int, Boolean), task : Optional (Int, Int, Int, Int, Boolean, Boolean, Optional Int), entropy : List Int)
) -> StackPlan
  loaded is delivery loaded
  missing is (empty? (delivery files)) or (empty? (delivery rows))
  grant-for-layout (delivery supply, missing)
    None then NoStackPlan
    Some grant then bind-storage ((plan-loaded-entry ((request, loaded), report), grant), ((loaded low, loaded high), delivery files, delivery rows, delivery storage))

bind-storage is fn (
  (entry : EntryProposal, grant : (Int, Int, Int, Int, Int, Int)),
  (window : (Int, Int), files : List (Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : Optional (Int, Int, Int, Int))
) -> StackPlan
  storage
    None then NoStackPlan
    Some held then supplied-stack ((entry, DeliveredLayout (window, files, rows, held)), grant)

grant-for-layout is fn (supply : Optional (Int, Int, Int, Int, Int, Int), missing : Boolean) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  missing
    true then absent
    false then supply

planned-entry is fn (
  (entry : EntryProposal, layout : StackLayout, key : (Int, Int, Int, Int), budget : (Int, Int, Int))
) -> EntryProposal
  entry

pub stack-entry is fn (plan : StackPlan) -> EntryProposal
  plan
    NoStackPlan then NoEntryProposal
    PlannedStack fields then planned-entry fields

same-layout-fields? is fn (
  (window : (Int, Int), files : List (Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : (Int, Int, Int, Int)),
  (bounds : (Int, Int), versions : List (Int, Int, Int), segments : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), held : (Int, Int, Int, Int))
) -> Boolean
  same is (storage = held) and (window = bounds)
  (same and (files = versions)) and (policy elf-loads same-image-rows? (rows, segments))

current-layout? is fn (
  original : ((Int, Int), List (Int, Int, Int), List (Int, Int, Int, Int, Int, Int, Int, Int, Int), (Int, Int, Int, Int)), current : StackLayout
) -> Boolean
  current
    DeliveredLayout fields then same-layout-fields? (original, fields)

same-layout? is fn (layout : StackLayout, current : StackLayout) -> Boolean
  layout
    DeliveredLayout fields then current-layout? (fields, current)

same-stack-fields? is fn (
  (entry : EntryProposal, layout : StackLayout, key : (Int, Int, Int, Int), budget : (Int, Int, Int)),
  (current : EntryProposal, observed : StackLayout, initial : (Int, Int, Int, Int), capacity : (Int, Int, Int))
) -> Boolean
  same is (same-layout? (layout, observed)) and ((key = initial) and (budget = capacity))
  entry
    NoEntryProposal then false
    PreparedEntry fields then same and (current-entry? (fields, current))

current-stack-plan? is fn (
  (entry : EntryProposal, layout : StackLayout, key : (Int, Int, Int, Int), budget : (Int, Int, Int)), current : StackPlan
) -> Boolean
  current
    NoStackPlan then false
    PlannedStack fields then same-stack-fields? ((entry, layout, key, budget), fields)

same-stack-plan? is fn (plan : StackPlan, current : StackPlan) -> Boolean
  plan
    NoStackPlan then false
    PlannedStack fields then current-stack-plan? (fields, current)

# TK-DEC-593, TK-DEC-634. Keep each confirmed page through handoff,
# including pages occupied only by alignment space.
pub StackLoad is Union
  NoStackLoad
  PendingStack : (StackPlan, (Int, Int, Int, Int), Int, List ((Int, Int, Int, Int), List Int))
  HeldStack : (StackPlan, (Int, Int, Int, Int), List ((Int, Int, Int, Int), List Int))

pub StackChange is Union
  NoStackChange
  StagedStack : (StackPlan, (Int, Int, Int, Int), Int, List Int, List ((Int, Int, Int, Int), List Int))

stack-stop is fn ((limit : Int, slots : Int, stop : Int)) -> Int
  stop

start-stack is fn (
  plan : StackPlan, (entry : EntryProposal, layout : StackLayout, key : (Int, Int, Int, Int), budget : (Int, Int, Int))
) -> StackLoad
  empty : List ((Int, Int, Int, Int), List Int) is Empty
  PendingStack (plan, key, stack-stop budget, empty)

pub stack-begin is fn (plan : StackPlan) -> StackLoad
  plan
    NoStackPlan then NoStackLoad
    PlannedStack fields then start-stack (plan, fields)

stack-ticket is fn (
  (plan : StackPlan, key : (Int, Int, Int, Int), stop : Int, pages : List ((Int, Int, Int, Int), List Int)), current : StackPlan
) -> Optional (Int, Int, Int, Int)
  missing : Optional (Int, Int, Int, Int) is None
  same-stack-plan? (plan, current)
    false then missing
    true then Some key

pub stack-next is fn (load : StackLoad, current : StackPlan) -> Optional (Int, Int, Int, Int)
  missing : Optional (Int, Int, Int, Int) is None
  load
    PendingStack fields then stack-ticket (fields, current)
    otherwise missing

stage-stack is fn (
  (plan : StackPlan, stop : Int, blank : List Int, pages : List ((Int, Int, Int, Int), List Int)),
  (life : Int, generation : Int, tag : Int, base : Int)
) -> StackChange
  entry-stack-page (stack-entry plan, ((life, generation), base, blank))
    None then NoStackChange
    Some bytes then StagedStack (plan, (life, generation, tag, base), stop, bytes, pages)

check-stack-key is fn (
  (plan : StackPlan, key : (Int, Int, Int, Int), stop : Int, pages : List ((Int, Int, Int, Int), List Int)),
  (current : StackPlan, supplied : (Int, Int, Int, Int), blank : List Int)
) -> StackChange
  (key = supplied) and (same-stack-plan? (plan, current))
    false then NoStackChange
    true then stage-stack ((plan, stop, blank, pages), key)

pub stack-stage is fn (
  (load : StackLoad, current : StackPlan), (key : (Int, Int, Int, Int), blank : List Int)
) -> StackChange
  load
    PendingStack fields then check-stack-key (fields, (current, key, blank))
    otherwise NoStackChange

stack-data is fn (
  (plan : StackPlan, key : (Int, Int, Int, Int), stop : Int, bytes : List Int, pages : List ((Int, Int, Int, Int), List Int)),
  (current : StackPlan, supplied : (Int, Int, Int, Int))
) -> Optional List Int
  missing : Optional List Int is None
  (key = supplied) and (same-stack-plan? (plan, current))
    false then missing
    true then Some bytes

pub stack-offer is fn (
  change : StackChange, (current : StackPlan, key : (Int, Int, Int, Int))
) -> Optional List Int
  missing : Optional List Int is None
  change
    NoStackChange then missing
    StagedStack fields then stack-data (fields, (current, key))

advance-stack is fn (
  (plan : StackPlan, stop : Int, pages : List ((Int, Int, Int, Int), List Int)),
  (life : Int, generation : Int, tag : Int, base : Int)
) -> StackLoad
  next is base + 4096
  next = stop
    true then HeldStack (plan, (life, generation, tag, base), pages)
    false then PendingStack (plan, (life, generation, tag + 1, next), stop, pages)

# TK-DEC-647. Count completed stack pages after all file slots.
next-stack-slot is fn (
  (life : Int, generation : Int, first : Int, files : Int), prior : Int
) -> Optional (Int, Int, Int, Int)
  Some (life, generation, first, files + prior)

assigned-slot is fn (plan : StackPlan, prior : Int) -> Optional (Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int) is None
  plan
    NoStackPlan then absent
    PlannedStack fields then next-stack-slot (plan-storage fields, prior)

staged-slot is fn (
  (plan : StackPlan, key : (Int, Int, Int, Int), stop : Int, bytes : List Int, pages : List ((Int, Int, Int, Int), List Int)),
  current : StackPlan
) -> Optional (Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int) is None
  same-stack-plan? (plan, current)
    false then absent
    true then assigned-slot (plan, entry-count pages)

pub stack-slot is fn (change : StackChange, current : StackPlan) -> Optional (Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int) is None
  change
    NoStackChange then absent
    StagedStack fields then staged-slot (fields, current)

# TK-DEC-649. The admitted stack page is always fresh and occupies
# exactly one ticket. Recheck both the plan and the pending key.
no-stack-words is fn () -> (Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int))
  missing : Optional (Int, Int, Int, Int, Int, Int, Int, Int) is None
  empty : List (Int, Int, Int) is Empty
  (missing, empty)

stack-words is fn (
  (slot : (Int, Int, Int, Int), key : (Int, Int, Int, Int)), offer : Optional List Int
) -> (Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int))
  offer
    None then no-stack-words ()
    Some bytes then policy elf-loads fresh-slot-words ((slot, key), (4096, bytes))

pub stack-slot-words is fn (
  change : StackChange, (current : StackPlan, key : (Int, Int, Int, Int))
) -> (Optional (Int, Int, Int, Int, Int, Int, Int, Int), List (Int, Int, Int))
  stack-slot (change, current)
    None then no-stack-words ()
    Some slot then stack-words ((slot, key), stack-offer (change, (current, key)))

# TK-DEC-662. The caller cannot supply a different stack permission.
stack-transfer is fn (
  (header : Optional (Int, Int, Int, Int, Int, Int, Int, Int), words : List (Int, Int, Int))
) -> (Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)), List (Int, Int, Int))
  missing : Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)) is None
  empty : List (Int, Int, Int) is Empty
  header
    None then (missing, empty)
    Some facts then (Some (facts, (true, true, false)), words)

pub stack-slot-transfer is fn (
  change : StackChange, (current : StackPlan, key : (Int, Int, Int, Int))
) -> (Optional ((Int, Int, Int, Int, Int, Int, Int, Int), (Boolean, Boolean, Boolean)), List (Int, Int, Int))
  stack-transfer (stack-slot-words (change, (current, key)))

confirm-stack is fn (
  (plan : StackPlan, key : (Int, Int, Int, Int), stop : Int, bytes : List Int, pages : List ((Int, Int, Int, Int), List Int)),
  (current : StackPlan, slot : (Int, Int, Int, Int), supplied : (Int, Int, Int, Int), observed : List Int)
) -> StackLoad
  same is (key = supplied) and (same-stack-plan? (plan, current))
  held is stack-held? (slot, assigned-slot (plan, entry-count pages))
  (same and held) and (observed = bytes)
    false then NoStackLoad
    true then advance-stack ((plan, stop, pages append (key, bytes)), key)

pub stack-confirm is fn (
  (change : StackChange, current : StackPlan), (slot : (Int, Int, Int, Int), key : (Int, Int, Int, Int), observed : List Int)
) -> StackLoad
  change
    NoStackChange then NoStackLoad
    StagedStack fields then confirm-stack (fields, (current, slot, key, observed))

# TK-DEC-650. The stack has exactly one ticket per occupied page.
stored-stack is fn (
  (life : Int, generation : Int, first : Int, slot : Int, page : Int, base : Int, last : Int, ticket : Int),
  (change : StackChange, current : StackPlan, bytes : List Int)
) -> StackLoad
  label is (life, generation, first, slot)
  key is (life, generation, page, base)
  (ticket = page) and (last = 4095)
    false then NoStackLoad
    true then stack-confirm ((change, current), (label, key, bytes))

pub stack-stored is fn (
  (change : StackChange, current : StackPlan), record : List Int
) -> StackLoad
  observed is policy elf-loads observe-slot (4096, record)
  observed facts
    None then NoStackLoad
    Some fields then stored-stack (fields, (change, current, observed bytes))

stack-held? is fn (key : (Int, Int, Int, Int), held : Optional (Int, Int, Int, Int)) -> Boolean
  held
    None then false
    Some reported then key = reported

match-stack-page is fn (
  (remaining : List ((Int, Int, Int, Int), List Int), valid : Boolean), expected : ((Int, Int, Int, Int), List Int)
) -> (List ((Int, Int, Int, Int), List Int), Boolean)
  remaining
    Empty then (remaining, false)
    Entry (row, rest) then (rest, valid and (row = expected))

complete-stack? is fn ((remaining : List ((Int, Int, Int, Int), List Int), valid : Boolean)) -> Boolean
  valid and (empty? remaining)

# TK-DEC-644. Use the occupied pages of the original stack, including
# alignment gaps, after the last page has been confirmed.
stack-base is fn ((life : Int, generation : Int, tag : Int, base : Int)) -> Int
  base

# TK-DEC-651. Read a fresh inventory from the same reservation. Keep
# the owner's actual bytes for the separate comparison at approval.
stack-record-key is fn (
  (life : Int, generation : Int, tag : Int, base : Int), index : Int
) -> (Int, Int, Int, Int)
  (life, generation, tag + index, base + (4096 * index))

append-stack-record is fn (
  (life : Int, generation : Int, first : Int, slot : Int, page : Int, base : Int, last : Int, ticket : Int),
  (storage : (Int, Int, Int, Int), initial : (Int, Int, Int, Int), pages : List ((Int, Int, Int, Int), List Int), bytes : List Int)
) -> (Boolean, List ((Int, Int, Int, Int), List Int))
  index is entry-count pages
  key is (life, generation, page, base)
  held is stack-held? ((life, generation, first, slot), next-stack-slot (storage, index))
  same is (key = (stack-record-key (initial, index))) and ((ticket = page) and (last = 4095))
  held and same
    false then (false, pages)
    true then (true, pages append (key, bytes))

read-stack-record is fn (
  (storage : (Int, Int, Int, Int), initial : (Int, Int, Int, Int), record : List Int),
  pages : List ((Int, Int, Int, Int), List Int)
) -> (Boolean, List ((Int, Int, Int, Int), List Int))
  observed is policy elf-loads observe-slot (4096, record)
  observed facts
    None then (false, pages)
    Some fields then append-stack-record (fields, (storage, initial, pages, observed bytes))

read-stack-inventory is fn (
  (valid : Boolean, pages : List ((Int, Int, Int, Int), List Int)),
  input : ((Int, Int, Int, Int), (Int, Int, Int, Int), List Int)
) -> (Boolean, List ((Int, Int, Int, Int), List Int))
  valid
    false then (false, pages)
    true then read-stack-record (input, pages)

complete-inventory is fn (
  (valid : Boolean, pages : List ((Int, Int, Int, Int), List Int))
) -> List ((Int, Int, Int, Int), List Int)
  empty : List ((Int, Int, Int, Int), List Int) is Empty
  valid
    false then empty
    true then pages

stack-inventory is fn (
  (entry : EntryProposal, layout : StackLayout, key : (Int, Int, Int, Int), budget : (Int, Int, Int)),
  records : List List Int
) -> List ((Int, Int, Int, Int), List Int)
  empty : List ((Int, Int, Int, Int), List Int) is Empty
  storage is layout-reservation layout
  held is records fold (true, empty) { prior, record } read-stack-inventory (prior, (storage, key, record))
  complete-inventory held

checked-stack-inventory is fn (
  (entry : EntryProposal, layout : StackLayout, key : (Int, Int, Int, Int), budget : (Int, Int, Int)),
  records : List List Int
) -> List ((Int, Int, Int, Int), List Int)
  empty : List ((Int, Int, Int, Int), List Int) is Empty
  (4096 * (entry-count records)) = ((stack-stop budget) - (stack-base key))
    false then empty
    true then stack-inventory ((entry, layout, key, budget), records)

pub stack-slot-pages is fn (
  plan : StackPlan, records : List List Int
) -> List ((Int, Int, Int, Int), List Int)
  empty : List ((Int, Int, Int, Int), List Int) is Empty
  plan
    NoStackPlan then empty
    PlannedStack fields then checked-stack-inventory (fields, records)

layout-access is fn (
  (window : (Int, Int), files : List (Int, Int, Int), rows : List (Int, Int, Int, Int, Int, Int, Int, Int, Int), storage : (Int, Int, Int, Int)),
  (initial : (Int, Int, Int, Int), stop : Int)
) -> List (Int, Int, Boolean, Boolean, Boolean)
  policy elf-loads image-access (rows, (4096, stack-base initial, stop))

plan-access is fn (
  (entry : EntryProposal, layout : StackLayout, key : (Int, Int, Int, Int), budget : (Int, Int, Int))
) -> List (Int, Int, Boolean, Boolean, Boolean)
  layout
    DeliveredLayout fields then layout-access (fields, (key, stack-stop budget))

current-access is fn (plan : StackPlan, current : StackPlan) -> List (Int, Int, Boolean, Boolean, Boolean)
  empty : List (Int, Int, Boolean, Boolean, Boolean) is Empty
  same-stack-plan? (plan, current)
    false then empty
    true then original-access plan

original-access is fn (plan : StackPlan) -> List (Int, Int, Boolean, Boolean, Boolean)
  empty : List (Int, Int, Boolean, Boolean, Boolean) is Empty
  plan
    NoStackPlan then empty
    PlannedStack fields then plan-access fields

held-access is fn (
  (plan : StackPlan, key : (Int, Int, Int, Int), pages : List ((Int, Int, Int, Int), List Int)), current : StackPlan
) -> List (Int, Int, Boolean, Boolean, Boolean)
  current-access (plan, current)

pub stack-access is fn (load : StackLoad, current : StackPlan) -> List (Int, Int, Boolean, Boolean, Boolean)
  empty : List (Int, Int, Boolean, Boolean, Boolean) is Empty
  load
    HeldStack fields then held-access (fields, current)
    otherwise empty

match-access is fn (
  (remaining : List (Int, Int, Boolean, Boolean, Boolean), valid : Boolean), expected : (Int, Int, Boolean, Boolean, Boolean)
) -> (List (Int, Int, Boolean, Boolean, Boolean), Boolean)
  remaining
    Empty then (remaining, false)
    Entry (row, rest) then (rest, valid and (row = expected))

complete-access? is fn ((remaining : List (Int, Int, Boolean, Boolean, Boolean), valid : Boolean)) -> Boolean
  valid and (empty? remaining)

# TK-DEC-646. Use the original reservation and confirmed stack
# count, independently of the observer's rights and slot reports.
plan-storage is fn (
  (entry : EntryProposal, layout : StackLayout, key : (Int, Int, Int, Int), budget : (Int, Int, Int))
) -> (Int, Int, Int, Int)
  layout-reservation layout

# TK-DEC-644, TK-DEC-646. Only the completed stack can request
# the inactive image checks. The budget can exceed actual use.
no-requirements is fn () -> Optional (Int, Int, Int, Int, Int, List (Int, Int, Boolean, Boolean, Boolean))
  missing : Optional (Int, Int, Int, Int, Int, List (Int, Int, Boolean, Boolean, Boolean)) is None
  missing

required-pages is fn (
  (life : Int, generation : Int, first : Int, files : Int),
  (stack : Int, access : List (Int, Int, Boolean, Boolean, Boolean))
) -> Optional (Int, Int, Int, Int, Int, List (Int, Int, Boolean, Boolean, Boolean))
  (stack > 0) and (not (empty? access))
    false then no-requirements ()
    true then Some (life, generation, first, files, stack, access)

held-requirements is fn (
  (plan : StackPlan, key : (Int, Int, Int, Int), pages : List ((Int, Int, Int, Int), List Int)),
  current : StackPlan
) -> Optional (Int, Int, Int, Int, Int, List (Int, Int, Boolean, Boolean, Boolean))
  count : Int is entry-count pages
  access is current-access (plan, current)
  plan
    NoStackPlan then no-requirements ()
    PlannedStack fields then required-pages (plan-storage fields, (count, access))

pub stack-requirements is fn (
  load : StackLoad, current : StackPlan
) -> Optional (Int, Int, Int, Int, Int, List (Int, Int, Boolean, Boolean, Boolean))
  load
    HeldStack fields then held-requirements (fields, current)
    otherwise no-requirements ()

backed-stack? is fn (
  (plan : StackPlan, count : Int),
  observations : (List (Int, Int, Boolean, Boolean, Boolean), List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Boolean
  plan
    NoStackPlan then false
    PlannedStack fields then policy elf-loads image-backed? ((plan-storage fields, 4096, count), observations)

held-approval is fn (
  (plan : StackPlan, key : (Int, Int, Int, Int), pages : List ((Int, Int, Int, Int), List Int)),
  (current : StackPlan, report : Record (last : Optional (Int, Int, Int, Int), pages : List ((Int, Int, Int, Int), List Int), access : List (Int, Int, Boolean, Boolean, Boolean), runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean)), approval : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
  expected is current-access (plan, current)
  start is (report access, not (empty? expected))
  matched is expected fold start { state, row } match-access (state, row)
  backed is backed-stack? ((plan, entry-count pages), (expected, report runs))
  initial is backed and ((complete-access? matched) and (stack-held? (key, report last)))
  checked is pages fold (report pages, initial) { state, page } match-stack-page (state, page)
  complete-stack? checked
    false then absent
    true then entry-approval ((stack-entry plan, stack-entry current), approval)

pub stack-approval is fn (
  (load : StackLoad, current : StackPlan),
  (report : Record (last : Optional (Int, Int, Int, Int), pages : List ((Int, Int, Int, Int), List Int), access : List (Int, Int, Boolean, Boolean, Boolean), runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean)), approval : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int) is None
  load
    HeldStack fields then held-approval (fields, (current, report, approval))
    otherwise absent

# TK-DEC-657. Keep the approved entry and its saved vector together.
# The file owner supplies the exact prefix used to establish delivery.
no-launch is fn () -> Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, Int, List Int)
  missing : Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, Int, List Int) is None
  missing

launch-stack is fn (
  (key : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), space : (Int, Int, Int, Int, Int), initial : Int),
  (owner : (Int, Int), position : Int, words : List Int, vector : List Int, payloads : List (Int, List Int))
) -> Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, Int, List Int)
  Some (key, space, initial, position, vector)

launch-entry is fn (
  (key : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), space : (Int, Int, Int, Int, Int)),
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), initial : Int, stack : ((Int, Int), Int, List Int, List Int, List (Int, List Int)))
) -> Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, Int, List Int)
  launch-stack ((key, space, initial), stack)

approved-launch is fn (
  (entry : EntryProposal, space : (Int, Int, Int, Int, Int)), approval : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)
) -> Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, Int, List Int)
  approval
    None then no-launch ()
    Some key then with-entry ((key, space), entry)

with-entry is fn (
  authorized : (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), (Int, Int, Int, Int, Int)), entry : EntryProposal
) -> Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, Int, List Int)
  entry
    NoEntryProposal then no-launch ()
    PreparedEntry fields then launch-entry (authorized, fields)

launch-owner? is fn (
  (life : Int, generation : Int, first : Int, files : Int),
  (owner : Int, fresh : Int, start : Int, provider : Int, construction : Int)
) -> Boolean
  same is (life, generation, first) = (owner, fresh, start)
  valid is (provider > 0) and (provider < 18446744073709551616)
  same and (valid and ((construction > 0) and (construction < 18446744073709551616)))

launch-inventory? is fn (
  (life : Int, generation : Int, first : Int, files : Int),
  (space : (Int, Int, Int, Int, Int), prefix : List List Int, records : List List Int)
) -> Boolean
  held is launch-owner? ((life, generation, first, files), space)
  held and (((entry-count prefix) = files) and ((entry-count records) > files))
    false then false
    true then prefix = (records select-index (0 .. files))

launch-pages is fn (
  plan : StackPlan, (space : (Int, Int, Int, Int, Int), prefix : List List Int, records : List List Int)
) -> List ((Int, Int, Int, Int), List Int)
  empty : List ((Int, Int, Int, Int), List Int) is Empty
  plan
    NoStackPlan then empty
    PlannedStack fields then inventory-suffix (fields, (space, prefix, records))

inventory-suffix is fn (
  (entry : EntryProposal, layout : StackLayout, key : (Int, Int, Int, Int), budget : (Int, Int, Int)),
  (space : (Int, Int, Int, Int, Int), prefix : List List Int, records : List List Int)
) -> List ((Int, Int, Int, Int), List Int)
  empty : List ((Int, Int, Int, Int), List Int) is Empty
  launch-inventory? (layout-reservation layout, (space, prefix, records))
    false then empty
    true then checked-stack-inventory ((entry, layout, key, budget), records select-index ((entry-count prefix) .. (entry-count records)))

# TK-DEC-661. Reuse the launch decoder before construction. Only
# the retained plan knows the file boundary and occupied stack.
construction-pages is fn (
  (plan : StackPlan, key : (Int, Int, Int, Int), held : List ((Int, Int, Int, Int), List Int)),
  (current : StackPlan, inventory : ((Int, Int, Int, Int, Int), List List Int, List List Int))
) -> Optional (Int, Int, Int, Int, Int, List (Int, Int, Boolean, Boolean, Boolean))
  pages is launch-pages (plan, inventory)
  matched is held fold (pages, not (empty? pages)) { state, page } match-stack-page (state, page)
  complete-stack? matched
    false then no-requirements ()
    true then held-requirements ((plan, key, held), current)

pub construction-requirements is fn (
  (load : StackLoad, current : StackPlan),
  inventory : ((Int, Int, Int, Int, Int), List List Int, List List Int)
) -> Optional (Int, Int, Int, Int, Int, List (Int, Int, Boolean, Boolean, Boolean))
  load
    HeldStack fields then construction-pages (fields, (current, inventory))
    otherwise no-requirements ()

check-launch is fn (
  (load : StackLoad, plan : StackPlan, space : (Int, Int, Int, Int, Int)),
  (observed : Record (last : Optional (Int, Int, Int, Int), access : List (Int, Int, Boolean, Boolean, Boolean), files : List List Int, approval : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)), records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean))
) -> Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, Int, List Int)
  pages is launch-pages (plan, (space, observed files, records))
  report is (last is observed last, pages is pages, access is observed access, runs is runs)
  approved is stack-approval ((load, plan), (report, observed approval))
  approved-launch ((stack-entry plan, space), approved)

pub stack-launch is fn (
  (load : StackLoad, plan : StackPlan),
  (observed : Record (last : Optional (Int, Int, Int, Int), access : List (Int, Int, Boolean, Boolean, Boolean), files : List List Int, approval : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int)), checked : Record (records : List List Int, runs : List (Int, Int, Int, Int, Int, Int, Boolean, Boolean, Boolean), owner : Optional (Int, Int, Int, Int, Int)))
) -> Optional (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int), (Int, Int, Int, Int, Int), Int, Int, List Int)
  checked owner
    None then no-launch ()
    Some space then check-launch ((load, plan, space), (observed, checked records, checked runs))

# Project only the saved vector after matching every visible field.
# The transient payloads must not become part of the procfs file.
no-vector is fn () -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  absent

saved-vector is fn (
  (life : Int, generation : Int),
  (identity : (Int, Int), position : Int, words : List Int, bytes : List Int, payloads : List (Int, List Int))
) -> Optional (Int, Int, List Int)
  identity = (life, generation)
    false then no-vector ()
    true then Some (life, generation, bytes)

process-id is fn ((life : Int, generation : Int, pid : Int, tid : Int, object : Int, size : Int)) -> Int
  pid

same-file? is fn ((object : Int, description : Int, size : Int), (file : Int, length : Int)) -> Boolean
  (object = file) and (size = length)

confirmed-vector is fn (
  (source : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), initial : Int, stack : ((Int, Int), Int, List Int, List Int, List (Int, List Int))),
  (life : Int, generation : Int, pid : Int, tid : Int, object : Int, size : Int)
) -> Optional (Int, Int, List Int)
  caller is (pid = (process-id source)) and (tid = pid)
  file is same-file? (target, (object, size))
  caller and (file and (same-lifetime? (source, (life, generation))))
    false then no-vector ()
    true then saved-vector ((life, generation), stack)

for-running is fn (proposal : EntryProposal, current : (Int, Int, Int, Int, Int, Int)) -> Optional (Int, Int, List Int)
  proposal
    NoEntryProposal then no-vector ()
    PreparedEntry data then confirmed-vector (data, current)

pub confirmed-auxv is fn (
  proposal : EntryProposal, running : Optional (Int, Int, Int, Int, Int, Int)
) -> Optional (Int, Int, List Int)
  running
    None then no-vector ()
    Some current then for-running (proposal, current)

# TK-X64-EXEC-INSPECT-001. A post-copy decision belongs to the
# original spelling and retained description. Report errors to the
# caller. File format and policy on the prefix are separate decisions.
pub ProgramInspection is Union
  UnknownInspection
  InspectionError : ((Int, Int, Int, Int, Int, Int), Int)
  InspectFile : (Int, Int)

inspection-status is fn (
  (source : (Int, Int, Int, Int, Int, Int), object : Int, description : Int), code : Int
) -> ProgramInspection
  code = 0
    true then InspectFile (object, description)
    false then inspection-error (source, code)

inspection-error is fn (source : (Int, Int, Int, Int, Int, Int), code : Int) -> ProgramInspection
  (code < 0) and (code >= -4095)
    true then InspectionError (source, code)
    false then UnknownInspection

matching-copy? is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int, object : Int, size : Int, mode : Int, description : Int),
  (selected : (Int, Int, Int, Int, Int, Int), target : (Int, Int, Int), args : List Int, env : List Int, filename : List Int)
) -> Boolean
  same is (source = selected) and (target = (object, description, size))
  same and (filename = (name append 0))

inspect-reply is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int, object : Int, size : Int, mode : Int, description : Int),
  status : Optional Int
) -> ProgramInspection
  status
    None then UnknownInspection
    Some code then inspection-status ((source, object, description), code)

inspect-checked is fn (
  (live : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), checked : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)),
  (copy : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int), List Int, List Int, List Int), status : Optional Int)
) -> ProgramInspection
  (live = checked) and (matching-copy? (live, copy))
    false then UnknownInspection
    true then inspect-reply (live, status)

inspect-copy is fn (
  (live : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), copy : ((Int, Int, Int, Int, Int, Int), (Int, Int, Int), List Int, List Int, List Int)),
  report : Record (checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), status : Optional Int)
) -> ProgramInspection
  report checked
    None then UnknownInspection
    Some checked then inspect-checked ((live, checked), (copy, report status))

inspect-live is fn (
  (live : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), request : OrdinaryRequest), report : Record (checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), status : Optional Int)
) -> ProgramInspection
  request
    CopiedRequest data then inspect-copy ((live, data), report)
    otherwise UnknownInspection

pub request-inspect is fn (
  (request : OrdinaryRequest, current : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)), report : Record (checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), status : Optional Int)
) -> ProgramInspection
  current
    None then UnknownInspection
    Some live then inspect-live ((live, request), report)

pub inspection-file is fn (decision : ProgramInspection) -> Optional (Int, Int)
  absent : Optional (Int, Int) is None
  decision
    InspectFile file then Some file
    otherwise absent

# TK-X64-EXEC-READERS-001. A version omits the spelling, mode and
# caller. Compare the full reader keys before projecting any versions.
main-version is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int, object : Int, size : Int, mode : Int, description : Int),
  (approved : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), request : OrdinaryRequest, running : (Int, Int, Int, Int, Int, Int), owner : (Int, Int))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  key is (source, name, object, size, mode, description)
  current is (key = approved) and ((source = running) and (same-lifetime? (source, owner)))
  request
    CopiedRequest copy then include-main (current and (matching-copy? (key, copy)), (object, description, size))
    otherwise empty

include-main is fn (valid : Boolean, version : (Int, Int, Int)) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  valid
    false then empty
    true then empty append version

current-main is fn (
  (approved : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), observed : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)),
  (request : OrdinaryRequest, running : (Int, Int, Int, Int, Int, Int), owner : (Int, Int))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  approved
    None then empty
    Some key then observed-main ((key, observed), (request, running, owner))

observed-main is fn (
  (key : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), observed : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)),
  (request : OrdinaryRequest, running : (Int, Int, Int, Int, Int, Int), owner : (Int, Int))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  observed
    None then empty
    Some held then main-version (held, (key, request, running, owner))

origin-matches? is fn ((object : Int, description : Int, size : Int), origin : (Int, Int)) -> Boolean
  (object, description) = origin

include-peer is fn (
  (main : List (Int, Int, Int), approved : (Int, Int, List Int, Int, Int, Int, Int)),
  (object : Int, version : Int, path : List Int, selected : Int, size : Int, mode : Int, description : Int)
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  same is approved = (object, version, path, selected, size, mode, description)
  linked is main fold false { found, row } found or (origin-matches? (row, (object, version)))
  same and (linked and (not (description = version)))
    false then empty
    true then main append (selected, description, size)

observed-peer is fn (
  (main : List (Int, Int, Int), approved : (Int, Int, List Int, Int, Int, Int, Int)),
  held : Optional (Int, Int, List Int, Int, Int, Int, Int)
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  held
    None then empty
    Some key then include-peer ((main, approved), key)

current-files is fn (
  main : List (Int, Int, Int),
  (approved : Optional (Int, Int, List Int, Int, Int, Int, Int), held : Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  approved
    None then direct-files (main, held)
    Some key then observed-peer ((main, key), held)

direct-files is fn (main : List (Int, Int, Int), held : Optional (Int, Int, List Int, Int, Int, Int, Int)) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  held
    None then main
    Some key then empty

missing-owners is fn () -> Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
  running : Optional (Int, Int, Int, Int, Int, Int) is None
  successor : Optional (Int, Int) is None
  empty : List (Int, Int, Int) is Empty
  (running is running, successor is successor, files is empty)

reader-owners is fn (
  (request : OrdinaryRequest, approved : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int), versions : List (Int, Int, Int))),
  (keys : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int)), running : (Int, Int, Int, Int, Int, Int), owner : (Int, Int))
) -> Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
  main is current-main ((approved main, keys main), (request, running, owner))
  files is current-files (main, (approved retained, keys retained))
  (not (empty? files)) and (files = (approved versions))
    false then missing-owners ()
    true then (running is Some running, successor is Some owner, files is files)

pub request-owners is fn (
  (request : OrdinaryRequest, approved : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int), versions : List (Int, Int, Int))),
  (keys : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int)), running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int))
) -> Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
  running
    None then missing-owners ()
    Some source then proposed-owners ((request, approved), (keys, source, successor))

proposed-owners is fn (
  (request : OrdinaryRequest, approved : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int), versions : List (Int, Int, Int))),
  (keys : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int)), running : (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int))
) -> Record (running : Optional (Int, Int, Int, Int, Int, Int), successor : Optional (Int, Int), files : List (Int, Int, Int))
  successor
    None then missing-owners ()
    Some owner then reader-owners ((request, approved), (keys, running, owner))
