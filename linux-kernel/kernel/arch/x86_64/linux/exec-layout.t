use language (version is v0.1)
use library policy (version is v0.1)

# TK-LINUX-EXEC-VECTORS-001, LK-X64-EXEC-001. The selected owner has
# already admitted the executable. Offsets are relative to the new
# entry boundary. Final target values are computed only for startup.
pub StartupPlan is Union
  OtherOperation
  MissingCopyEvidence
  ExecError : Int
  VectorLayout : (List Int, List Int, List Int, (Int, Int))

# Keep the two null slots distinct from offsets, which start above
# the space reserved for the vectors and the auxiliary pairs.
place is fn (
  (args : List (Int, Int), arg-bytes : List Int),
  (env : List (Int, Int), env-bytes : List Int)
) -> StartupPlan
  empty : List Int is Empty
  area is policy exec-auxiliary regions ()
  argc : Int is entry-count args
  with-count is empty append argc
  argv is args fold with-count { words, (at, length) } words append ((area arguments) + at)
  envp is env fold (argv append 0) { words, (at, length) } words append ((area environment) + at)
  vectors is envp append 0
  aux-start is (entry-count vectors) * 8
  aux-end is aux-start + (policy exec-auxiliary auxiliary-size ())
  arg-end is (area arguments) + (entry-count arg-bytes)
  env-end is (area environment) + (entry-count env-bytes)
  fits is (arg-end <= (area environment)) and (env-end <= (area platform))
  fits and (aux-end <= (area arguments))
    false then MissingCopyEvidence
    true then VectorLayout (vectors, arg-bytes, env-bytes, (aux-start, aux-end))

copy-inputs is fn (
  argv : Optional (List (List Int, Optional Boolean), Optional Boolean),
  envp : Optional (List (List Int, Optional Boolean), Optional Boolean)
) -> StartupPlan
  policy exec-vectors copy-vectors (argv, envp)
    UnobservedInput then MissingCopyEvidence
    InaccessibleInput then ExecError (-14)
    ExcessInput then ExecError (-7)
    EmptyArguments then ExecError (-22)
    OwnedVectors data then place data

selected-exec is fn (word : Int) -> Optional Boolean
  absent : Optional Boolean is None
  (word >= 0) and (word < 18446744073709551616)
    false then absent
    true then execute-operation (Nat (word % 4294967296))

execute-operation is fn (number : Nat) -> Optional Boolean
  policy static-linux-dispatch-v6 select-operation number
    Execute then Some true
    otherwise Some false

select-call is fn (
  selected : Boolean,
  vectors : (Optional (List (List Int, Optional Boolean), Optional Boolean), Optional (List (List Int, Optional Boolean), Optional Boolean))
) -> StartupPlan
  selected
    true then copy-inputs vectors
    false then OtherOperation

pub plan-vectors is fn (
  word : Int,
  vectors : (Optional (List (List Int, Optional Boolean), Optional Boolean), Optional (List (List Int, Optional Boolean), Optional Boolean))
) -> StartupPlan
  selected-exec word
    None then MissingCopyEvidence
    Some selected then select-call (selected, vectors)

# TK-VFS-EXEC-COPY-001. A complete copy permits preparing a private
# filter. A known application error retains the current slots. There
# is no image decision for another operation or a missing observation.
pub filter-for-copy is fn (plan : StartupPlan) -> Optional Boolean
  absent : Optional Boolean is None
  plan
    VectorLayout data then Some true
    ExecError code then Some false
    otherwise absent

# TK-X64-EXEC-REQUEST-001. A copy belongs to one running image even
# if the next generation uses exactly the same file and arguments.
pub ExecRequest is Union
  UnboundCopy : StartupPlan
  OwnedCopy : ((Int, Int, Int, Int, Int, Int), StartupPlan, Optional List Int)

pub exec-name-errors is fn () -> Record (inaccessible : Int, too-long : Int, missing : Int)
  (inaccessible is -14, too-long is -36, missing is -2)

# Reserve the execution filename separately from argv[0]. The starting
# offset is relative to the entry boundary, as in the vector layout.
padded-name is fn (bytes : List Int) -> Optional (Int, List Int)
  area is policy exec-auxiliary regions ()
  count is 16 - (entry-count bytes)
  positions is collect (0 iterate ({ i } i + 1) take-while ({ i } i < count))
  field is positions fold bytes { saved, i } saved append 0
  Some (area filename, field)

reject-copy is fn (identity : (Int, Int, Int, Int, Int, Int), code : Int) -> ExecRequest
  absent : Optional List Int is None
  OwnedCopy (identity, ExecError code, absent)

selected-copy is fn (
  (identity : (Int, Int, Int, Int, Int, Int), field : List Int),
  plan : StartupPlan
) -> ExecRequest
  plan
    VectorLayout data then OwnedCopy (identity, plan, Some field)
    ExecError code then reject-copy (identity, code)
    otherwise UnboundCopy MissingCopyEvidence

# Finish selection before entering the independent vector copy.
ExecSelection is Union
  StopExec : ExecRequest
  CopyFrom : ((Int, Int, Int, Int, Int, Int), List Int)

unknown-exec is fn () -> ExecSelection
  StopExec (UnboundCopy MissingCopyEvidence)

matching-member is fn (
  (life : Int, generation : Int, pid : Int, thread : Int, object : Int, size : Int),
  (found : Int, length : Int, bytes : List Int)
) -> ExecSelection
  valid is bytes fold true { ok, b } ok and ((b > 0) and (b <= 255))
  fits is ((entry-count bytes) > 0) and ((entry-count bytes) < 16)
  same is (object = found) and (size = length)
  same and (fits and valid)
    true then CopyFrom ((life, generation, pid, thread, object, size), bytes)
    false then unknown-exec ()

exec-member is fn (identity : (Int, Int, Int, Int, Int, Int), member : Optional (Int, Int, List Int)) -> ExecSelection
  member
    None then unknown-exec ()
    Some data then matching-member (identity, data)

name-failure is fn (
  (identity : (Int, Int, Int, Int, Int, Int), code : Int),
  member : Optional (Int, Int, List Int)
) -> ExecSelection
  member
    Some data then unknown-exec ()
    None then checked-failure (identity, code)

checked-failure is fn (identity : (Int, Int, Int, Int, Int, Int), code : Int) -> ExecSelection
  codes is exec-name-errors ()
  (code = (codes inaccessible)) or ((code = (codes too-long)) or (code = (codes missing)))
    true then StopExec (reject-copy (identity, code))
    false then unknown-exec ()

exec-path is fn (
  identity : (Int, Int, Int, Int, Int, Int),
  (failure : Optional Int, member : Optional (Int, Int, List Int))
) -> ExecSelection
  failure
    None then exec-member (identity, member)
    Some code then name-failure ((identity, code), member)

active-copy is fn (
  (life : Int, generation : Int, pid : Int, thread : Int, object : Int, size : Int),
  path : (Optional Int, Optional (Int, Int, List Int))
) -> ExecSelection
  ((pid > 0) and (thread > 0)) and ((object > 0) and (size > 0))
    true then exec-path ((life, generation, pid, thread, object, size), path)
    false then unknown-exec ()

exec-operation is fn (
  active : Boolean,
  (running : Optional (Int, Int, Int, Int, Int, Int), failure : Optional Int, member : Optional (Int, Int, List Int))
) -> ExecSelection
  active
    false then StopExec (UnboundCopy OtherOperation)
    true then select-owner (running, (failure, member))

select-owner is fn (
  running : Optional (Int, Int, Int, Int, Int, Int),
  path : (Optional Int, Optional (Int, Int, List Int))
) -> ExecSelection
  running
    None then unknown-exec ()
    Some identity then active-copy (identity, path)

select-exec is fn (
  selected : Optional Boolean,
  path : (Optional (Int, Int, Int, Int, Int, Int), Optional Int, Optional (Int, Int, List Int))
) -> ExecSelection
  selected
    None then unknown-exec ()
    Some active then exec-operation (active, path)

check-spelling is fn (
  (identity : (Int, Int, Int, Int, Int, Int), bytes : List Int),
  (expected : List Int, limit : Int)
) -> ExecSelection
  (bytes = expected) and ((entry-count bytes) < limit)
    true then CopyFrom (identity, bytes)
    false then unknown-exec ()

check-binding is fn (selected : ExecSelection, binding : (List Int, Int)) -> ExecSelection
  selected
    StopExec outcome then selected
    CopyFrom data then check-spelling (data, binding)

pub plan-exec is fn (
  (word : Int, running : Optional (Int, Int, Int, Int, Int, Int), failure : Optional Int, member : Optional (Int, Int, List Int), binding : (List Int, Int)),
  vectors : (Optional (List (List Int, Optional Boolean), Optional Boolean), Optional (List (List Int, Optional Boolean), Optional Boolean))
) -> ExecRequest
  selected is select-exec (selected-exec word, (running, failure, member))
  check-binding (selected, binding)
    StopExec outcome then outcome
    CopyFrom data then selected-copy (data, copy-inputs vectors)

owned-plan is fn ((identity : (Int, Int, Int, Int, Int, Int), plan : StartupPlan, field : Optional List Int)) -> StartupPlan
  plan

pub exec-plan is fn (request : ExecRequest) -> StartupPlan
  request
    UnboundCopy plan then plan
    OwnedCopy data then owned-plan data

owned-name is fn ((identity : (Int, Int, Int, Int, Int, Int), plan : StartupPlan, field : Optional List Int)) -> Optional (Int, List Int)
  absent : Optional (Int, List Int) is None
  field
    None then absent
    Some bytes then padded-name bytes

pub exec-filename is fn (request : ExecRequest) -> Optional (Int, List Int)
  absent : Optional (Int, List Int) is None
  request
    UnboundCopy plan then absent
    OwnedCopy data then owned-name data

owned-decision is fn ((identity : (Int, Int, Int, Int, Int, Int), plan : StartupPlan, field : Optional List Int)) -> Optional ((Int, Int, Int, Int, Int, Int), Boolean)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Boolean) is None
  filter-for-copy plan
    None then absent
    Some replace then Some (identity, replace)

pub exec-decision is fn (request : ExecRequest) -> Optional ((Int, Int, Int, Int, Int, Int), Boolean)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Boolean) is None
  request
    UnboundCopy plan then absent
    OwnedCopy data then owned-decision data

# TK-VFS-EXEC-STARTUP-001. The serialized owner retains the accepted
# request. Match all six fields of its old image, then require a fresh
# generation and random bytes reported for that successor.
pub StartupRecord is Union
  NoStartupRecord
  StartupData : ((Int, Int), List Int, List (Int, Int), List (Int, List Int))

matches-report is fn (
  (life : Int, generation : Int, pid : Int, thread : Int, object : Int, size : Int),
  (fresh : Int, owner : Int, expected : Int)
) -> Boolean
  (life = owner) and ((fresh = expected) and (not (generation = fresh)))

matches-copy is fn (
  (identity : (Int, Int, Int, Int, Int, Int), replace : Boolean),
  (consumed : (Int, Int, Int, Int, Int, Int), fresh : Int, owner : Int, expected : Int)
) -> Boolean
  (replace and (identity = consumed)) and (matches-report (identity, (fresh, owner, expected)))

accepted-copy is fn (
  (consumed : (Int, Int, Int, Int, Int, Int), fresh : Int),
  (request : ExecRequest, owner : Int, expected : Int)
) -> Boolean
  exec-decision request
    None then false
    Some decision then matches-copy (decision, (consumed, fresh, owner, expected))

startup-reference is fn (base : Int, offset : Int) -> Int
  offset = 0
    true then 0
    false then base + offset

# The first word is a count. Only the remaining words are references.
startup-words is fn (base : Int, vectors : List Int) -> List Int
  empty : List Int is Empty
  vectors
    Empty then empty
    Entry (argc, rest) then rest fold (empty append argc) { result, offset } result append (startup-reference (base, offset))

# TK-X64-EXEC-AUXILIARY-001. These are numeric ABI records only.
# place has already checked the vector, argument and environment ends.
startup-data is fn (
  (vectors : List Int, args : List Int, env : List Int, extent : (Int, Int)),
  (successor : (Int, Int), random : List Int, filename : Int, name : List Int)
) -> StartupRecord
  area is policy exec-auxiliary regions ()
  base is area base
  platform is policy exec-auxiliary platform-name ()
  pairs is policy exec-auxiliary auxiliary ()
  start is (entry-count vectors) * 8
  same is extent = (start, start + ((entry-count pairs) * 16))
  machine is ((area platform) + (entry-count platform)) <= (area random)
  entropy is ((area random) + (entry-count random)) <= filename
  program is (filename + (entry-count name)) <= (area limit)
  empty : List (Int, List Int) is Empty
  arguments is empty append (base + (area arguments), args)
  environment is arguments append (base + (area environment), env)
  hardware is environment append (base + (area platform), platform)
  payloads is hardware append (base + (area random), random) append (base + filename, name)
  (same and machine) and (entropy and program)
    false then NoStartupRecord
    true then StartupData (successor, startup-words (base, vectors), pairs, payloads)

named-startup is fn (
  (plan : StartupPlan, successor : (Int, Int), random : List Int),
  (filename : Int, name : List Int)
) -> StartupRecord
  plan
    VectorLayout data then startup-data (data, (successor, random, filename, name))
    otherwise NoStartupRecord

complete-startup is fn (
  (request : ExecRequest, successor : (Int, Int), random : List Int),
  valid : Boolean
) -> StartupRecord
  valid
    false then NoStartupRecord
    true then selected-startup ((exec-plan request, successor, random), exec-filename request)

selected-startup is fn (
  (plan : StartupPlan, successor : (Int, Int), random : List Int),
  field : Optional (Int, List Int)
) -> StartupRecord
  field
    None then NoStartupRecord
    Some name then named-startup ((plan, successor, random), name)

startup-report is fn (
  (request : ExecRequest, transition : Optional ((Int, Int, Int, Int, Int, Int), Int)),
  (owner : Int, expected : Int, random : List Int)
) -> StartupRecord
  seen is random select-index (0 .. 16)
  valid is seen fold true { ok, b } ok and ((b >= 0) and (b < 256))
  exact is valid and ((entry-count random) = 16)
  transition
    None then NoStartupRecord
    Some data then complete-startup ((request, (owner, expected), random), exact and (accepted-copy (data, (request, owner, expected))))

pub exec-startup is fn (
  (request : ExecRequest, transition : Optional ((Int, Int, Int, Int, Int, Int), Int)),
  report : Optional (Int, Int, List Int)
) -> StartupRecord
  report
    None then NoStartupRecord
    Some data then startup-report ((request, transition), data)

# TK-X64-AUXV-FILE-001. Retain the successor and encoded pairs only.
# Do not retain the stack payloads or derive a vector from a later image.
saved-auxv is fn ((life : Int, generation : Int), bytes : Optional List Int) -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  bytes
    None then absent
    Some data then Some (life, generation, data)

startup-auxv is fn (
  (successor : (Int, Int), words : List Int, pairs : List (Int, Int), payloads : List (Int, List Int))
) -> Optional (Int, Int, List Int)
  saved-auxv (successor, policy exec-auxiliary encode-auxv pairs)

pub exec-auxv is fn (record : StartupRecord) -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  record
    NoStartupRecord then absent
    StartupData data then startup-auxv data
