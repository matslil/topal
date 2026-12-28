use language (version is v0.1)
use library vfs (version is v0.1)

# TK-X64-EXEC-LOOKUP-001. Retain the caller even on a definite
# name error. A copied name alone does not permit a file search.
pub ProgramName is Union
  NoProgramName
  ProgramNameError : ((Int, Int, Int, Int, Int, Int), Int)
  CopiedProgramName : ((Int, Int, Int, Int, Int, Int), List Int)

pub name-settings is fn () -> Record (limit : Int, inaccessible : Int, missing : Int, too-long : Int)
  (limit is 4096, inaccessible is -14, missing is -2, too-long is -36)

active? is fn ((life : Int, generation : Int, pid : Int, tid : Int, object : Int, size : Int)) -> Boolean
  owner is (life > 0) and (generation > 0)
  process is (pid > 0) and (tid > 0)
  (owner and process) and ((object > 0) and (size > 0))

copy-error is fn (source : (Int, Int, Int, Int, Int, Int), code : Int) -> ProgramName
  settings is name-settings ()
  known is (code = (settings inaccessible)) or (code = (settings missing))
  known or (code = (settings too-long))
    true then ProgramNameError (source, code)
    false then NoProgramName

copy-outcome is fn (source : (Int, Int, Int, Int, Int, Int), error : Optional Int) -> ProgramName
  error
    None then NoProgramName
    Some code then copy-error (source, code)

spelling is fn (source : (Int, Int, Int, Int, Int, Int), bytes : List Int) -> ProgramName
  settings is name-settings ()
  within is (not (empty? bytes)) and ((entry-count bytes) < (settings limit))
  valid is bytes fold within { ok, b } ok and ((b > 0) and (b <= 255))
  valid
    true then CopiedProgramName (source, bytes)
    false then NoProgramName

copied is fn ((source : (Int, Int, Int, Int, Int, Int), bytes : List Int), error : Optional Int) -> ProgramName
  error
    None then spelling (source, bytes)
    Some code then NoProgramName

reported is fn (
  source : (Int, Int, Int, Int, Int, Int), report : Record (name : Optional List Int, error : Optional Int)
) -> ProgramName
  report name
    None then copy-outcome (source, report error)
    Some bytes then copied ((source, bytes), report error)

from-caller is fn (
  source : (Int, Int, Int, Int, Int, Int), report : Record (name : Optional List Int, error : Optional Int)
) -> ProgramName
  active? source
    false then NoProgramName
    true then reported (source, report)

pub program-name is fn (
  caller : Optional (Int, Int, Int, Int, Int, Int), report : Record (name : Optional List Int, error : Optional Int)
) -> ProgramName
  caller
    None then NoProgramName
    Some source then from-caller (source, report)

# Only an owner who has checked the process limit supplies the
# admitted running identity. Keep both identities in the comparison.
qualify is fn (
  (life : Int, generation : Int, pid : Int, tid : Int, object : Int, size : Int),
  bytes : List Int
) -> Optional (Int, Int, List Int)
  Some (life, generation, bytes)

no-origin is fn () -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  absent

from-copy is fn (
  (source : (Int, Int, Int, Int, Int, Int), bytes : List Int),
  current : (Int, Int, Int, Int, Int, Int)
) -> Optional (Int, Int, List Int)
  source = current
    true then qualify (source, bytes)
    false then no-origin ()

for-current is fn (
  name : ProgramName, current : (Int, Int, Int, Int, Int, Int)
) -> Optional (Int, Int, List Int)
  name
    CopiedProgramName data then from-copy (data, current)
    otherwise no-origin ()

search-origin is fn (
  name : ProgramName, admitted : Optional (Int, Int, Int, Int, Int, Int)
) -> Optional (Int, Int, List Int)
  admitted
    None then no-origin ()
    Some current then for-current (name, current)

pub program-search is fn (
  name : ProgramName, admitted : Optional (Int, Int, Int, Int, Int, Int)
) -> Record (origin : Optional (Int, Int, List Int), budget : Int, denied : Int, missing : Int, not-directory : Int, too-long : Int, loop-code : Int, directory : Int)
  (origin is search-origin (name, admitted), budget is 40, denied is -13, missing is -2, not-directory is -20, too-long is -36, loop-code is -40, directory is -13)

pub ProgramTarget is Union
  UnconfirmedTarget
  ProgramStartError : ((Int, Int, Int, Int, Int, Int), Int)
  ProgramSearchError : ((Int, Int, Int, Int, Int, Int), Int)
  CheckProgram : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int)

check-regular is fn (
  (source : (Int, Int, Int, Int, Int, Int), bytes : List Int),
  (object : Int, size : Int, mode : Int)
) -> ProgramTarget
  regular is (object > 0) and (size >= 0)
  regular and ((mode >= 0) and (mode < 4096))
    true then CheckProgram (source, bytes, object, size, mode)
    false then UnconfirmedTarget

failed is fn (source : (Int, Int, Int, Int, Int, Int), code : Int) -> ProgramTarget
  name is (code = -2) or (code = -36)
  directory is (code = -13) or (code = -20)
  name or (directory or (code = -40))
    true then ProgramSearchError (source, code)
    false then UnconfirmedTarget

selected-file is fn (
  (source : (Int, Int, Int, Int, Int, Int), bytes : List Int),
  (selected : Optional (Int, Int, Int), error : Optional Int)
) -> ProgramTarget
  error
    None then selected-facts ((source, bytes), selected)
    Some code then no-facts ((source, code), selected)

selected-facts is fn (
  original : ((Int, Int, Int, Int, Int, Int), List Int), selected : Optional (Int, Int, Int)
) -> ProgramTarget
  selected
    None then UnconfirmedTarget
    Some facts then check-regular (original, facts)

no-facts is fn (
  (source : (Int, Int, Int, Int, Int, Int), code : Int), selected : Optional (Int, Int, Int)
) -> ProgramTarget
  selected
    None then failed (source, code)
    Some facts then UnconfirmedTarget

confirm-report is fn (
  (source : (Int, Int, Int, Int, Int, Int), observed : (Int, Int, List Int), selected : Optional (Int, Int, Int), error : Optional Int),
  (life : Int, generation : Int, bytes : List Int)
) -> ProgramTarget
  observed = (life, generation, bytes)
    true then selected-file ((source, bytes), (selected, error))
    false then UnconfirmedTarget

match-reply is fn (
  (name : ProgramName, source : (Int, Int, Int, Int, Int, Int)),
  (observed : (Int, Int, List Int), selected : Optional (Int, Int, Int), error : Optional Int)
) -> ProgramTarget
  for-current (name, source)
    None then UnconfirmedTarget
    Some expected then confirm-report ((source, observed, selected, error), expected)

for-request is fn (
  (name : ProgramName, source : (Int, Int, Int, Int, Int, Int)),
  report : Record (origin : Optional (Int, Int, List Int), selected : Optional (Int, Int, Int), error : Optional Int)
) -> ProgramTarget
  report origin
    None then UnconfirmedTarget
    Some observed then match-reply ((name, source), (observed, report selected, report error))

pub program-target is fn (
  (name : ProgramName, admitted : Optional (Int, Int, Int, Int, Int, Int)),
  report : Record (origin : Optional (Int, Int, List Int), selected : Optional (Int, Int, Int), error : Optional Int)
) -> ProgramTarget
  admitted
    None then UnconfirmedTarget
    Some current then for-request ((name, current), report)

# TK-X64-EXEC-OPEN-001. Neither a mode nor an object number grants
# execution. The process owner supplies a separate answer for this
# exact pending check. Recheck the caller for both approval and error.
pub ProgramOpen is Union
  UnknownProgramOpen
  ProgramOpenError : ((Int, Int, Int, Int, Int, Int), Int)
  ApprovedProgram : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)

no-check is fn () -> Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int) is None
  absent

pending-check is fn (
  choice : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int),
  running : Optional (Int, Int, Int, Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int)
  running
    None then no-check ()
    Some current then if-current (choice, current)

if-current is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int, object : Int, size : Int, mode : Int),
  current : (Int, Int, Int, Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int)
  source = current
    true then Some (source, name, object, size, mode)
    false then no-check ()

pub program-check is fn (
  target : ProgramTarget, running : Optional (Int, Int, Int, Int, Int, Int)
) -> Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int)
  target
    CheckProgram data then pending-check (data, running)
    otherwise no-check ()

with-description is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int, object : Int, size : Int, mode : Int),
  (code : Int, description : Int)
) -> ProgramOpen
  (code = 0) and (description > 0)
    true then ApprovedProgram (source, name, object, size, mode, description)
    false then UnknownProgramOpen

without-description is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int, object : Int, size : Int, mode : Int),
  code : Int
) -> ProgramOpen
  (code < 0) and (code >= -4095)
    true then ProgramOpenError (source, code)
    false then UnknownProgramOpen

open-status is fn (
  pending : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int),
  (code : Int, description : Optional Int)
) -> ProgramOpen
  description
    None then without-description (pending, code)
    Some id then with-description (pending, (code, id))

open-check is fn (
  (pending : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int), observed : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int)),
  result : (Int, Optional Int)
) -> ProgramOpen
  pending = observed
    true then open-status (pending, result)
    false then UnknownProgramOpen

reported-check is fn (
  pending : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int),
  (observed : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int), code : Int, description : Optional Int)
) -> ProgramOpen
  observed
    None then UnknownProgramOpen
    Some key then open-check ((pending, key), (code, description))

pending-open is fn (
  pending : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int),
  report : Record (checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int), status : Optional Int, description : Optional Int)
) -> ProgramOpen
  report status
    None then UnknownProgramOpen
    Some code then reported-check (pending, (report checked, code, report description))

pub program-open is fn (
  (target : ProgramTarget, running : Optional (Int, Int, Int, Int, Int, Int)),
  report : Record (checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int), status : Optional Int, description : Optional Int)
) -> ProgramOpen
  program-check (target, running)
    None then UnknownProgramOpen
    Some pending then pending-open (pending, report)

pub program-key is fn (
  opening : ProgramOpen
) -> Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int) is None
  opening
    ApprovedProgram data then Some data
    otherwise absent

# TK-X64-EXEC-INSPECT-001. The process owner supplies a current
# identity only after preparation. Keep the private file and approval
# in agreement even if a different spelling reaches the same object.
held-key is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int, object : Int, size : Int, mode : Int, description : Int),
  (held : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), running : (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int) is None
  chosen is (source, name, object, size, mode, description)
  (running = source) and (held = chosen)
    true then Some chosen
    false then absent

with-current is fn (
  chosen : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int),
  (held : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), running : (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int) is None
  held
    None then absent
    Some key then held-key (chosen, (key, running))

current-key is fn (
  chosen : ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int),
  (held : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), running : Optional (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int) is None
  running
    None then absent
    Some current then with-current (chosen, (held, current))

pub program-current is fn (
  opening : ProgramOpen,
  live : (Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), Optional (Int, Int, Int, Int, Int, Int))
) -> Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int) is None
  opening
    ApprovedProgram data then current-key (data, live)
    otherwise absent

copy-settings is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int, object : Int, size : Int, mode : Int, description : Int), (soft : Int, staging : Int)
) -> Record (source : Optional (Int, Int, Int, Int, Int, Int), target : Optional (Int, Int, Int), soft : Int, staging : Int, filename : List Int)
  (source is Some source, target is Some (object, description, size), soft is soft, staging is staging, filename is name append 0)

pub program-input is fn (
  (opening : ProgramOpen, held : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)),
  (prepared : Optional (Int, Int, Int, Int, Int, Int), soft : Int, staging : Int)
) -> Record (source : Optional (Int, Int, Int, Int, Int, Int), target : Optional (Int, Int, Int), soft : Int, staging : Int, filename : List Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  missing : Optional (Int, Int, Int) is None
  empty : List Int is Empty
  program-current (opening, (held, prepared))
    None then (source is absent, target is missing, soft is soft, staging is staging, filename is empty)
    Some key then copy-settings (key, (soft, staging))

# TK-X64-EXEC-ADMISSION-001. Copy the name before consulting the
# process limit. A negative decision leaves the pending flag alone.
pub ProgramAdmission is Union
  UnknownAdmission
  AdmissionError : ((Int, Int, Int, Int, Int, Int), Int)
  AdmittedName : ((Int, Int, Int, Int, Int, Int), List Int)

recheck-limit is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int), over : Optional Boolean
) -> ProgramAdmission
  over
    None then UnknownAdmission
    Some excess then limit-answer ((source, name), excess)

limit-answer is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int), excess : Boolean
) -> ProgramAdmission
  excess
    true then AdmissionError (source, -11)
    false then AdmittedName (source, name)

pending-limit is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int), (pending : Boolean, over : Optional Boolean)
) -> ProgramAdmission
  pending
    false then AdmittedName (source, name)
    true then recheck-limit ((source, name), over)

limit-state is fn (
  copied : ((Int, Int, Int, Int, Int, Int), List Int), (pending : Optional Boolean, over : Optional Boolean)
) -> ProgramAdmission
  pending
    None then UnknownAdmission
    Some flag then pending-limit (copied, (flag, over))

limit-owner is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int),
  (current : (Int, Int, Int, Int, Int, Int), pending : Optional Boolean, over : Optional Boolean)
) -> ProgramAdmission
  source = current
    false then UnknownAdmission
    true then limit-state ((source, name), (pending, over))

account is fn (
  copied : ((Int, Int, Int, Int, Int, Int), List Int), limits : Record (source : Optional (Int, Int, Int, Int, Int, Int), pending : Optional Boolean, over : Optional Boolean)
) -> ProgramAdmission
  limits source
    None then UnknownAdmission
    Some current then limit-owner (copied, (current, limits pending, limits over))

admit-copied is fn (name : ProgramName, limits : Record (source : Optional (Int, Int, Int, Int, Int, Int), pending : Optional Boolean, over : Optional Boolean)) -> ProgramAdmission
  name
    NoProgramName then UnknownAdmission
    ProgramNameError failure then AdmissionError failure
    CopiedProgramName data then account (data, limits)

pub program-admit is fn (
  (caller : Optional (Int, Int, Int, Int, Int, Int), readable : Optional List Int), limits : Record (source : Optional (Int, Int, Int, Int, Int, Int), pending : Optional Boolean, over : Optional Boolean)
) -> ProgramAdmission
  report is vfs namespace namespace-program-name (readable, name-settings ())
  admit-copied (program-name (caller, report), limits)

cleared is fn ((source : (Int, Int, Int, Int, Int, Int), name : List Int)) -> Optional (Int, Int, Int, Int, Int, Int)
  Some source

# The owner applies this update before search, including on an eventual
# lookup or open failure. An absent directive cannot authorize a search.
pub program-clear-limit is fn (admission : ProgramAdmission) -> Optional (Int, Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int, Int) is None
  admission
    AdmittedName data then cleared data
    otherwise absent

# TK-X64-EXEC-ADMISSION-001. Run the existing caller check to
# completion before entering the VFS walk. Only the owner who
# cleared the pending flag may confirm the current directory view.
admission-name is fn (admission : ProgramAdmission) -> ProgramName
  admission
    AdmittedName data then CopiedProgramName data
    otherwise NoProgramName

before-search is fn (admission : ProgramAdmission) -> ProgramTarget
  admission
    AdmissionError failure then ProgramStartError failure
    otherwise UnconfirmedTarget

# TK-DEC-570. The owner can retain an admitted request while a
# filesystem resolves a suffix. Only the original caller may finish.
pub program-admitted-search is fn (
  admission : ProgramAdmission, confirmed : Optional (Int, Int, Int, Int, Int, Int)
) -> Record (origin : Optional (Int, Int, List Int), budget : Int, denied : Int, missing : Int, not-directory : Int, too-long : Int, loop-code : Int, directory : Int)
  program-search (admission-name admission, confirmed)

pub program-finish-search is fn (
  (admission : ProgramAdmission, confirmed : Optional (Int, Int, Int, Int, Int, Int)),
  report : Record (origin : Optional (Int, Int, List Int), selected : Optional (Int, Int, Int), error : Optional Int)
) -> ProgramTarget
  admission
    AdmittedName data then program-target ((CopiedProgramName data, confirmed), report)
    otherwise before-search admission

pub program-resolve is fn (
  admission : ProgramAdmission,
  (confirmed : Optional (Int, Int, Int, Int, Int, Int), view : Record (rows : List (Int, Int, List Int, Boolean, Boolean, Int, Int), limit : Int, cwd : Optional Int, links : Optional List (Int, List Int, List Int), allowed : List Int, denied : List Int))
) -> ProgramTarget
  request is program-admitted-search (admission, confirmed)
  request origin
    None then before-search admission
    Some key then program-finish-search ((admission, confirmed), vfs namespace namespace-search-report (vfs namespace namespace-search-snapshot view, request))

# A later permission answer cannot replace an earlier failure.
return-failure is fn (
  (source : (Int, Int, Int, Int, Int, Int), code : Int), current : (Int, Int, Int, Int, Int, Int)
) -> ProgramOpen
  current = source
    true then ProgramOpenError (source, code)
    false then UnknownProgramOpen

fail-current is fn (
  failure : ((Int, Int, Int, Int, Int, Int), Int), running : Optional (Int, Int, Int, Int, Int, Int)
) -> ProgramOpen
  running
    None then UnknownProgramOpen
    Some current then return-failure (failure, current)

pub program-complete is fn (
  (target : ProgramTarget, running : Optional (Int, Int, Int, Int, Int, Int)),
  report : Record (checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int), status : Optional Int, description : Optional Int)
) -> ProgramOpen
  target
    ProgramStartError failure then fail-current (failure, running)
    ProgramSearchError failure then fail-current (failure, running)
    otherwise program-open ((target, running), report)

# TK-X64-EXEC-ACCOUNT-001. The serialized owner keeps one current
# attempt, then adopts the returned account before any search.
pub ProgramAccount is Union
  NoAccount
  ActiveAccount : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Boolean)

pub ProgramAttempt is Union
  NoAttempt
  BegunAttempt : (((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Boolean), ProgramName)

pub AccountStep is Union
  Settled : (ProgramAccount, ProgramAdmission)

start-account is fn (
  source : (Int, Int, Int, Int, Int, Int),
  (serial : Int, initial : Int, space : Int, user : Int, pending : Boolean)
) -> ProgramAccount
  labels is (initial > 0) and ((space > 0) and (user >= 0))
  (active? source) and ((serial > 0) and labels)
    true then ActiveAccount (source, serial, initial, space, user, pending)
    false then NoAccount

pub program-account is fn (
  running : Optional (Int, Int, Int, Int, Int, Int), settings : (Int, Int, Int, Int, Boolean)
) -> ProgramAccount
  running
    None then NoAccount
    Some source then start-account (source, settings)

matches-running? is fn (
  (source : (Int, Int, Int, Int, Int, Int), serial : Int, initial : Int, space : Int, user : Int, pending : Boolean),
  running : Optional (Int, Int, Int, Int, Int, Int)
) -> Boolean
  running
    None then false
    Some current then source = current

begin-current is fn (
  saved : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Boolean),
  (running : Optional (Int, Int, Int, Int, Int, Int), readable : Optional List Int)
) -> ProgramAttempt
  matches-running? (saved, running)
    false then NoAttempt
    true then BegunAttempt (saved, program-name (running, vfs namespace namespace-program-name (readable, name-settings ())))

pub program-begin is fn (
  (state : ProgramAccount, running : Optional (Int, Int, Int, Int, Int, Int)), readable : Optional List Int
) -> ProgramAttempt
  state
    NoAccount then NoAttempt
    ActiveAccount saved then begin-current (saved, (running, readable))

count-key is fn (
  (source : (Int, Int, Int, Int, Int, Int), serial : Int, initial : Int, space : Int, user : Int, pending : Boolean)
) -> ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int)
  (source, serial, initial, space, user, 9223372036854775807)

pending? is fn (
  (source : (Int, Int, Int, Int, Int, Int), serial : Int, initial : Int, space : Int, user : Int, pending : Boolean)
) -> Boolean
  pending

count-request is fn ((saved : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Boolean), name : ProgramName)) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int) is None
  name
    CopiedProgramName data then pending-request saved
    otherwise absent

pending-request is fn (saved : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Boolean)) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int) is None
  pending? saved
    true then Some (count-key saved)
    false then absent

pub program-count-request is fn (attempt : ProgramAttempt) -> Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int)
  absent : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int) is None
  attempt
    NoAttempt then absent
    BegunAttempt data then count-request data

same-request is fn (
  expected : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), (actual : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), over : Optional Boolean)
) -> Optional Boolean
  absent : Optional Boolean is None
  expected = actual
    true then over
    false then absent

count-answer is fn (
  expected : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int),
  receipt : Record (checked : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), over : Optional Boolean)
) -> Optional Boolean
  absent : Optional Boolean is None
  receipt checked
    None then absent
    Some actual then same-request (expected, (actual, receipt over))

still-pending? is fn (pending : Boolean, outcome : ProgramAdmission) -> Boolean
  outcome
    AdmittedName data then false
    otherwise pending

retire is fn (
  (source : (Int, Int, Int, Int, Int, Int), serial : Int, initial : Int, space : Int, user : Int, pending : Boolean),
  (name : ProgramName, over : Optional Boolean)
) -> AccountStep
  outcome is admit-copied (name, (source is Some source, pending is Some pending, over is over))
  next is ActiveAccount (source, serial + 1, initial, space, user, still-pending? (pending, outcome))
  Settled (next, outcome)

settle-name is fn (
  (saved : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Boolean), name : ProgramName),
  receipt : Record (checked : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), over : Optional Boolean)
) -> AccountStep
  absent : Optional Boolean is None
  count-request (saved, name)
    None then retire (saved, (name, absent))
    Some key then retire (saved, (name, count-answer (key, receipt)))

settle-current is fn (
  (saved : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Boolean), name : ProgramName),
  (current : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Boolean), running : Optional (Int, Int, Int, Int, Int, Int), receipt : Record (checked : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), over : Optional Boolean))
) -> AccountStep
  (saved = current) and (matches-running? (current, running))
    false then Settled (ActiveAccount current, UnknownAdmission)
    true then settle-name ((saved, name), receipt)

settle-attempt is fn (
  (current : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Boolean), running : Optional (Int, Int, Int, Int, Int, Int)),
  (attempt : ProgramAttempt, receipt : Record (checked : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), over : Optional Boolean))
) -> AccountStep
  attempt
    NoAttempt then Settled (ActiveAccount current, UnknownAdmission)
    BegunAttempt data then settle-current (data, (current, running, receipt))

pub program-settle is fn (
  (state : ProgramAccount, running : Optional (Int, Int, Int, Int, Int, Int)),
  (attempt : ProgramAttempt, receipt : Record (checked : Optional ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Int), over : Optional Boolean))
) -> AccountStep
  state
    NoAccount then Settled (NoAccount, UnknownAdmission)
    ActiveAccount current then settle-attempt ((current, running), (attempt, receipt))

result-account is fn ((state : ProgramAccount, outcome : ProgramAdmission)) -> ProgramAccount
  state

pub step-account is fn (step : AccountStep) -> ProgramAccount
  step
    Settled data then result-account data

# TK-X64-EXEC-RETRY-001. A later attempt on the same image must
# invalidate an earlier outcome even when both cleared the flag.
check-adoption is fn (
  (installed : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Boolean), running : Optional (Int, Int, Int, Int, Int, Int)),
  (saved : ProgramAccount, outcome : ProgramAdmission)
) -> ProgramAdmission
  saved
    NoAccount then UnknownAdmission
    ActiveAccount expected then accept-adoption ((installed, running), (expected, outcome))

accept-adoption is fn (
  (installed : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Boolean), running : Optional (Int, Int, Int, Int, Int, Int)),
  (expected : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Boolean), outcome : ProgramAdmission)
) -> ProgramAdmission
  (installed = expected) and (matches-running? (installed, running))
    true then outcome
    false then UnknownAdmission

installed-result is fn (
  step : AccountStep,
  (installed : ((Int, Int, Int, Int, Int, Int), Int, Int, Int, Int, Boolean), running : Optional (Int, Int, Int, Int, Int, Int))
) -> ProgramAdmission
  step
    Settled data then check-adoption ((installed, running), data)

pub program-result is fn (
  step : AccountStep, (installed : ProgramAccount, running : Optional (Int, Int, Int, Int, Int, Int))
) -> ProgramAdmission
  installed
    NoAccount then UnknownAdmission
    ActiveAccount current then installed-result (step, (current, running))
