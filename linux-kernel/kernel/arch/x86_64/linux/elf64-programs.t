use language (version is v0.1)
use library policy (version is v0.1)

# TK-X64-ELF-TABLE-001. A read designates an immutable file version.
# The resulting pathname still requires resolution and access checks.
pub ProgramStep is Union
  MissingProgramEvidence
  ProgramError : Int
  ReadProgramFields : (Int, Int)
  ReadProgramTable : ((Int, Int), Int, Int)
  ReadInterpreterName : ((Int, Int), Int, Int)
  NoInterpreterRequested : (Int, Int)
  InterpreterPath : ((Int, Int), List Int)

half? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 65536)

geometry is fn (
  image : (Int, Int), (offset : Int, width : Int, count : Int)
) -> ProgramStep
  total is width * count
  (width = 56) and ((total > 0) and (total <= 65536))
    true then ReadProgramTable (image, offset, total)
    false then ProgramError (-8)

pub program-table is fn (
  (file : Int, version : Int), (offset : Int, width : Int, count : Int)
) -> ProgramStep
  live is (file > 0) and (version > 0)
  position is (offset >= 0) and (offset < 18446744073709551616)
  (live and position) and ((half? width) and (half? count))
    false then MissingProgramEvidence
    true then geometry ((file, version), (offset, width, count))

# Reconstruct unsigned little-endian fields only after checking the bytes.
value is fn ((total : Int, scale : Int)) -> Int
  total

little is fn ((bytes : List Int, start : Int, width : Int)) -> Int
  field is bytes select-index (start .. (start + width))
  number is field fold (0, 1) { (n, scale), byte } (n + (scale * byte), scale * 256)
  value number

header is fn (bytes : List Int, at : Int) -> (Int, Int, Int)
  (little (bytes, at, 4), little (bytes, at + 8, 8), little (bytes, at + 32, 8))

request-name is fn (image : (Int, Int), (offset : Int, count : Int)) -> ProgramStep
  ReadInterpreterName (image, offset, count)

# The table has exactly the requested number of complete entries.
table is fn (image : (Int, Int), bytes : List Int) -> ProgramStep
  size : Int is entry-count bytes
  offsets is collect (0 iterate ({ i } i + 56) take-while ({ i } i < size))
  initial : List (Int, Int, Int) is Empty
  rows is offsets fold initial { state, at } state append (header (bytes, at))
  policy elf-interpreter select-interpreter (rows, 4096)
    NoInterpreter then NoInterpreterRequested image
    BadInterpreterSize then ProgramError (-8)
    InterpreterRange span then request-name (image, span)

name is fn (image : (Int, Int), bytes : List Int) -> ProgramStep
  policy elf-interpreter interpreter-name (bytes, 4096)
    None then ProgramError (-8)
    Some path then InterpreterPath (image, path)

read-error is fn (naming : Boolean, error : Int) -> ProgramStep
  (error >= -4095) and (error < 0)
    false then MissingProgramEvidence
    true then failed (naming, error)

failed is fn (naming : Boolean, error : Int) -> ProgramStep
  naming
    true then ProgramError error
    false then ProgramError (-8)

decode is fn ((naming : Boolean, image : (Int, Int)), bytes : List Int) -> ProgramStep
  naming
    true then name (image, bytes)
    false then table (image, bytes)

check-count is fn (
  (naming : Boolean, image : (Int, Int), count : Int), bytes : List Int
) -> ProgramStep
  (entry-count bytes) = count
    false then failed (naming, -5)
    true then decode ((naming, image), bytes)

check-bytes is fn (
  (naming : Boolean, image : (Int, Int), count : Int), bytes : List Int
) -> ProgramStep
  (entry-count bytes) <= count
    false then MissingProgramEvidence
    true then check-octets ((naming, image, count), bytes)

check-octets is fn (
  (naming : Boolean, image : (Int, Int), count : Int), bytes : List Int
) -> ProgramStep
  valid is bytes fold true { ok, byte } ok and ((byte >= 0) and (byte <= 255))
  valid
    false then MissingProgramEvidence
    true then check-count ((naming, image, count), bytes)

error-only is fn (naming : Boolean, error : Optional Int) -> ProgramStep
  error
    None then MissingProgramEvidence
    Some code then read-error (naming, code)

bytes-only is fn (
  request : (Boolean, (Int, Int), Int), (bytes : List Int, error : Optional Int)
) -> ProgramStep
  error
    None then check-bytes (request, bytes)
    Some code then MissingProgramEvidence

reply is fn (
  (naming : Boolean, image : (Int, Int), count : Int),
  (bytes : Optional List Int, error : Optional Int)
) -> ProgramStep
  bytes
    None then error-only (naming, error)
    Some data then bytes-only ((naming, image, count), (data, error))

confirm is fn (
  (naming : Boolean, request : ((Int, Int), Int, Int)),
  (phase : Boolean, image : (Int, Int), offset : Int, count : Int, bytes : Optional List Int, error : Optional Int)
) -> ProgramStep
  (naming = phase) and (request = (image, offset, count))
    false then MissingProgramEvidence
    true then reply ((naming, image, count), (bytes, error))

# The phase bit is true only for the name. A terminal step never
# accepts another report. Two absent alternatives mean no observation.
pub program-read is fn (
  step : ProgramStep,
  report : (Boolean, (Int, Int), Int, Int, Optional List Int, Optional Int)
) -> ProgramStep
  step
    ReadProgramTable request then confirm ((false, request), report)
    ReadInterpreterName request then confirm ((true, request), report)
    otherwise MissingProgramEvidence

# Expose only a confirmed spelling to the namespace owner. Keep the
# full step to distinguish direct selection from errors and missing data.
lookup-input is fn (
  (object : Int, description : Int), path : List Int
) -> Optional (Int, Int, List Int)
  Some (object, description, path)

lookup is fn ((image : (Int, Int), path : List Int)) -> Optional (Int, Int, List Int)
  lookup-input (image, path)

pub interpreter-lookup is fn (step : ProgramStep) -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  step
    InterpreterPath data then lookup data
    otherwise absent

# TK-X64-ELF-WINDOW-001. The main ELF format and file rights have
# already been checked. Request only the fields needed for this decision.
pub program-start is fn ((object : Int, description : Int)) -> ProgramStep
  (object > 0) and (description > 0)
    false then MissingProgramEvidence
    true then ReadProgramFields (object, description)

ticket is fn (
  (tag : Int, offset : Int, count : Int), (object : Int, description : Int)
) -> Optional (Int, Int, Int, Int, Int)
  Some (tag, object, description, offset, count)

next-ticket is fn (
  tag : Int, (image : (Int, Int), offset : Int, count : Int)
) -> Optional (Int, Int, Int, Int, Int)
  ticket ((tag, offset, count), image)

pub program-request is fn (step : ProgramStep) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  step
    ReadProgramFields image then ticket ((1, 32, 26), image)
    ReadProgramTable data then next-ticket (2, data)
    ReadInterpreterName data then next-ticket (3, data)
    otherwise absent

fields is fn (image : (Int, Int), bytes : List Int) -> ProgramStep
  valid is bytes fold ((entry-count bytes) = 26) { ok, byte } ok and ((byte >= 0) and (byte <= 255))
  valid
    false then MissingProgramEvidence
    true then program-table (image, (little (bytes, 0, 8), little (bytes, 22, 2), little (bytes, 24, 2)))

# matched has compared the phase, object, description, offset and count
# with program-request. A window carries bytes only. Enter the same
# length and byte checks as program-read without assembling a new reply.
consume is fn (
  (step : ProgramStep, bytes : List Int),
  (tag : Int, object : Int, description : Int, offset : Int, count : Int)
) -> ProgramStep
  step
    ReadProgramFields image then fields (image, bytes)
    ReadProgramTable data then check-bytes ((false, (object, description), count), bytes)
    ReadInterpreterName data then check-bytes ((true, (object, description), count), bytes)
    otherwise MissingProgramEvidence

window-result is fn (
  step : ProgramStep, (issued : (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> ProgramStep
  bytes
    None then MissingProgramEvidence
    Some data then consume ((step, data), issued)

pub program-window is fn (
  step : ProgramStep,
  report : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> ProgramStep
  program-request step
    None then MissingProgramEvidence
    Some expected then window-match ((step, expected), report)

window-match is fn (
  (step : ProgramStep, expected : (Int, Int, Int, Int, Int)),
  report : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> ProgramStep
  report ticket
    None then MissingProgramEvidence
    Some issued then matched ((step, expected = issued), (issued, report bytes))

matched is fn (
  (step : ProgramStep, same : Boolean),
  observation : ((Int, Int, Int, Int, Int), Optional List Int)
) -> ProgramStep
  same
    true then window-result (step, observation)
    false then MissingProgramEvidence

# TK-X64-ELF-SEARCH-001. A regular file still needs an independent
# execution decision. Neither a name nor its mode proves admission.
pub InterpreterResolution is Union
  UnknownResolution
  InterpreterFailure : Int
  DirectImage : (Int, Int)
  CheckInterpreter : (Int, Int, List Int, Int, Int, Int)
  ResolvedInterpreter : (Int, Int, List Int, Int, Int, Int)

pub interpreter-search is fn (step : ProgramStep) -> Record (origin : Optional (Int, Int, List Int), budget : Int, denied : Int, missing : Int, not-directory : Int, too-long : Int, loop-code : Int, directory : Int)
  (origin is interpreter-lookup step, budget is 40, denied is -13, missing is -2, not-directory is -20, too-long is -36, loop-code is -40, directory is -13)

valid-origin? is fn ((object : Int, version : Int, path : List Int)) -> Boolean
  valid is path fold true { ok, byte } ok and ((byte > 0) and (byte <= 255))
  ((object > 0) and (version > 0)) and (valid and ((entry-count path) < 4096))

check-file is fn (
  (object : Int, version : Int, path : List Int), (id : Int, size : Int, mode : Int)
) -> InterpreterResolution
  ((id > 0) and (size >= 0)) and ((mode >= 0) and (mode < 4096))
    true then CheckInterpreter (object, version, path, id, size, mode)
    false then UnknownResolution

# An empty kernel name retains the starting directory. The ordinary
# walker reports absence for an empty name. Translate only this case.
empty-interpreter is fn (error : Int) -> InterpreterResolution
  error = -2
    true then InterpreterFailure (-13)
    false then UnknownResolution

search-error is fn ((object : Int, version : Int, path : List Int), error : Int) -> InterpreterResolution
  empty? path
    true then empty-interpreter error
    false then name-error error

name-error is fn (error : Int) -> InterpreterResolution
  ((error = -2) or (error = -13)) or (((error = -20) or (error = -36)) or (error = -40))
    true then InterpreterFailure error
    false then UnknownResolution

selected-file is fn (
  (object : Int, version : Int, path : List Int), selected : Optional (Int, Int, Int)
) -> InterpreterResolution
  empty? path
    true then UnknownResolution
    false then regular ((object, version, path), selected)

regular is fn (
  origin : (Int, Int, List Int), selected : Optional (Int, Int, Int)
) -> InterpreterResolution
  selected
    None then UnknownResolution
    Some facts then check-file (origin, facts)

search-answer is fn (
  origin : (Int, Int, List Int), (selected : Optional (Int, Int, Int), error : Optional Int)
) -> InterpreterResolution
  error
    None then selected-file (origin, selected)
    Some code then failed-search ((origin, code), selected)

failed-search is fn (
  (origin : (Int, Int, List Int), code : Int), selected : Optional (Int, Int, Int)
) -> InterpreterResolution
  selected
    None then search-error (origin, code)
    Some facts then UnknownResolution

confirm-origin is fn (
  (expected : (Int, Int, List Int), observed : (Int, Int, List Int)),
  result : (Optional (Int, Int, Int), Optional Int)
) -> InterpreterResolution
  (expected = observed) and (valid-origin? observed)
    true then search-answer (expected, result)
    false then UnknownResolution

confirm-search is fn (
  (step : ProgramStep, observed : (Int, Int, List Int)),
  result : (Optional (Int, Int, Int), Optional Int)
) -> InterpreterResolution
  interpreter-lookup step
    None then UnknownResolution
    Some expected then confirm-origin ((expected, observed), result)

no-search is fn (step : ProgramStep, (selected : Optional (Int, Int, Int), error : Optional Int)) -> InterpreterResolution
  selected
    None then no-selection (step, error)
    Some facts then UnknownResolution

no-selection is fn (step : ProgramStep, error : Optional Int) -> InterpreterResolution
  error
    None then terminal step
    Some code then UnknownResolution

terminal is fn (step : ProgramStep) -> InterpreterResolution
  step
    ProgramError code then InterpreterFailure code
    NoInterpreterRequested image then DirectImage image
    otherwise UnknownResolution

pub interpreter-resolve is fn (
  step : ProgramStep,
  report : Record (origin : Optional (Int, Int, List Int), selected : Optional (Int, Int, Int), error : Optional Int)
) -> InterpreterResolution
  report origin
    Some observed then confirm-search ((step, observed), (report selected, report error))
    None then no-search (step, (report selected, report error))

pub interpreter-check is fn (step : InterpreterResolution) -> Optional (Int, Int, List Int, Int, Int, Int)
  absent : Optional (Int, Int, List Int, Int, Int, Int) is None
  step
    CheckInterpreter pending then Some pending
    otherwise absent

admit is fn (
  pending : (Int, Int, List Int, Int, Int, Int), code : Int
) -> InterpreterResolution
  code = 0
    true then ResolvedInterpreter pending
    false then admission-error code

admission-error is fn (code : Int) -> InterpreterResolution
  (code < 0) and (code >= -4095)
    true then InterpreterFailure code
    false then UnknownResolution

admission is fn (
  pending : (Int, Int, List Int, Int, Int, Int),
  (observed : (Int, Int, List Int, Int, Int, Int), status : Int)
) -> InterpreterResolution
  pending = observed
    true then admit (pending, status)
    false then UnknownResolution

pub interpreter-authorize is fn (
  step : InterpreterResolution,
  decision : (Optional (Int, Int, List Int, Int, Int, Int), Optional Int)
) -> InterpreterResolution
  step
    CheckInterpreter pending then submitted (pending, decision)
    otherwise UnknownResolution

submitted is fn (
  pending : (Int, Int, List Int, Int, Int, Int),
  (observed : Optional (Int, Int, List Int, Int, Int, Int), status : Optional Int)
) -> InterpreterResolution
  observed
    None then UnknownResolution
    Some key then decided ((pending, key), status)

decided is fn (
  (pending : (Int, Int, List Int, Int, Int, Int), key : (Int, Int, List Int, Int, Int, Int)),
  status : Optional Int
) -> InterpreterResolution
  status
    None then UnknownResolution
    Some code then admission (pending, (key, code))

# TK-X64-ELF-HEADER-001. A complete first read still needs format and
# architecture checks. Its bytes alone grant no execution authority.
pub InterpreterHeader is Union
  UnknownHeader
  ReadInterpreterHeader : (Int, Int, List Int, Int, Int, Int, Int)
  HeaderReadFailure : Int
  InterpreterHeaderData : ((Int, Int, List Int, Int, Int, Int, Int), List Int)

selection-key is fn (
  (object : Int, version : Int, path : List Int, selected : Int, size : Int, mode : Int),
  description : Int
) -> Optional (Int, Int, List Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
  (description > 0) and (not (description = version))
    true then Some (object, version, path, selected, size, mode, description)
    false then absent

pub interpreter-retention-key is fn (
  step : InterpreterResolution, description : Int
) -> Optional (Int, Int, List Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, List Int, Int, Int, Int, Int) is None
  step
    ResolvedInterpreter data then selection-key (data, description)
    otherwise absent

matching-key? is fn (
  expected : (Int, Int, List Int, Int, Int, Int, Int),
  observed : Optional (Int, Int, List Int, Int, Int, Int, Int)
) -> Boolean
  observed
    None then false
    Some key then key = expected

start-header is fn (
  expected : (Int, Int, List Int, Int, Int, Int, Int),
  observed : Optional (Int, Int, List Int, Int, Int, Int, Int)
) -> InterpreterHeader
  matching-key? (expected, observed)
    true then ReadInterpreterHeader expected
    false then UnknownHeader

pub interpreter-header-start is fn (
  step : InterpreterResolution,
  (description : Int, observed : Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> InterpreterHeader
  interpreter-retention-key (step, description)
    None then UnknownHeader
    Some expected then start-header (expected, observed)

header-ticket is fn (
  (object : Int, version : Int, path : List Int, selected : Int, size : Int, mode : Int, description : Int)
) -> (Int, Int, Int, Int, Int)
  (4, selected, description, 0, 64)

pub interpreter-header-request is fn (step : InterpreterHeader) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  step
    ReadInterpreterHeader key then Some (header-ticket key)
    otherwise absent

header-error is fn (error : Optional Int) -> InterpreterHeader
  error
    None then UnknownHeader
    Some code then header-failure code

header-failure is fn (code : Int) -> InterpreterHeader
  (code < 0) and (code >= -4095)
    true then HeaderReadFailure code
    false then UnknownHeader

header-length is fn (
  (object : Int, version : Int, path : List Int, selected : Int, size : Int, mode : Int, description : Int),
  count : Int
) -> Boolean
  (count <= size) and (count <= 64)

header-complete is fn (
  key : (Int, Int, List Int, Int, Int, Int, Int), bytes : List Int
) -> InterpreterHeader
  (entry-count bytes) = 64
    true then InterpreterHeaderData (key, bytes)
    false then HeaderReadFailure (-5)

header-bytes is fn (
  key : (Int, Int, List Int, Int, Int, Int, Int), bytes : List Int
) -> InterpreterHeader
  valid is bytes fold true { ok, b } ok and ((b >= 0) and (b <= 255))
  valid and (header-length (key, entry-count bytes))
    true then header-complete (key, bytes)
    false then UnknownHeader

header-data is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), bytes : List Int), error : Optional Int
) -> InterpreterHeader
  error
    None then header-bytes (key, bytes)
    Some code then UnknownHeader

header-reply is fn (
  key : (Int, Int, List Int, Int, Int, Int, Int),
  (bytes : Optional List Int, error : Optional Int)
) -> InterpreterHeader
  bytes
    None then header-error error
    Some data then header-data ((key, data), error)

header-confirm is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), issued : (Int, Int, Int, Int, Int)),
  (report : Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), error : Optional Int)
) -> InterpreterHeader
  (matching-key? (key, report selection)) and (issued = (header-ticket key))
    true then header-reply (key, (report bytes, error))
    false then UnknownHeader

header-window is fn (
  key : (Int, Int, List Int, Int, Int, Int, Int),
  (report : Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), error : Optional Int)
) -> InterpreterHeader
  report ticket
    None then UnknownHeader
    Some issued then header-confirm ((key, issued), (report, error))

pub interpreter-header-read is fn (
  step : InterpreterHeader,
  (report : Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), error : Optional Int)
) -> InterpreterHeader
  step
    ReadInterpreterHeader key then header-window (key, (report, error))
    otherwise UnknownHeader

# TK-X64-ELF-INTERPRETER-TABLE-001. The main and interpreter tables
# share geometry. Only the main table supplies an interpreter name.
pub InterpreterTable is Union
  UnknownInterpreterTable
  InterpreterTableFailure : Int
  ReadInterpreterTable : ((Int, Int, List Int, Int, Int, Int, Int), List Int, Int, Int)
  InterpreterTableData : ((Int, Int, List Int, Int, Int, Int, Int), List Int, List Int)

interpreter-image is fn (
  (object : Int, version : Int, path : List Int, selected : Int, size : Int, mode : Int, description : Int)
) -> (Int, Int)
  (selected, description)

interpreter-span is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), bytes : List Int),
  (image : (Int, Int), offset : Int, count : Int)
) -> InterpreterTable
  ReadInterpreterTable (key, bytes, offset, count)

# A short main prefix omits high bytes. The little-endian sum starts
# at zero, so those places contribute zero. Interpreter reads are exact.
file-geometry is fn (bytes : List Int) -> (Int, Int, Int)
  (little (bytes, 32, 8), little (bytes, 54, 2), little (bytes, 56, 2))

interpreter-geometry is fn (
  key : (Int, Int, List Int, Int, Int, Int, Int), bytes : List Int
) -> InterpreterTable
  program-table (interpreter-image key, file-geometry bytes)
    ReadProgramTable range then interpreter-span ((key, bytes), range)
    ProgramError code then InterpreterTableFailure (-80)
    otherwise UnknownInterpreterTable

native-identification? is fn (bytes : List Int) -> Boolean
  empty : List Int is Empty
  signature is (((empty append 127) append 69) append 76) append 70
  identified is (bytes select-index (0 .. 4)) = signature
  identified and ((little (bytes, 18, 2)) = 62)

interpreter-format is fn (key : (Int, Int, List Int, Int, Int, Int, Int), bytes : List Int) -> InterpreterTable
  native-identification? bytes
    true then interpreter-geometry (key, bytes)
    false then InterpreterTableFailure (-80)

main-status is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), bytes : List Int), code : Int
) -> InterpreterTable
  code = 0
    true then interpreter-format (key, bytes)
    false then main-failed code

main-failed is fn (code : Int) -> InterpreterTable
  (code < 0) and (code >= -4095)
    true then InterpreterTableFailure code
    false then UnknownInterpreterTable

main-matches? is fn (
  (object : Int, version : Int, path : List Int, selected : Int, size : Int, mode : Int, description : Int),
  reported : (Int, Int)
) -> Boolean
  (object, version) = reported

check-main is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), bytes : List Int),
  (object : Int, version : Int, code : Int)
) -> InterpreterTable
  main-matches? (key, (object, version))
    false then UnknownInterpreterTable
    true then main-status ((key, bytes), code)

main-completion is fn (
  data : ((Int, Int, List Int, Int, Int, Int, Int), List Int), main : Optional (Int, Int, Int)
) -> InterpreterTable
  main
    None then UnknownInterpreterTable
    Some result then check-main (data, result)

pub interpreter-table-start is fn (
  step : InterpreterHeader, main : Optional (Int, Int, Int)
) -> InterpreterTable
  step
    InterpreterHeaderData data then main-completion (data, main)
    HeaderReadFailure code then InterpreterTableFailure code
    otherwise UnknownInterpreterTable

interpreter-ticket is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), bytes : List Int, offset : Int, count : Int)
) -> Optional (Int, Int, Int, Int, Int)
  Some (table-ticket (interpreter-image key, (offset, count)))

table-ticket is fn (
  (object : Int, description : Int), (offset : Int, count : Int)
) -> (Int, Int, Int, Int, Int)
  (5, object, description, offset, count)

pub interpreter-table-request is fn (step : InterpreterTable) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  step
    ReadInterpreterTable data then interpreter-ticket data
    otherwise absent

# TK-DEC-410. Keep the two observations on one retained version.
# The main table reader would select another name and report -8 here.
table-read-error is fn (status : Optional Int) -> InterpreterTable
  status
    None then UnknownInterpreterTable
    Some code then table-failed code

table-failed is fn (code : Int) -> InterpreterTable
  (code < 0) and (code >= -4095)
    true then InterpreterTableFailure (-80)
    false then UnknownInterpreterTable

table-in-file? is fn (
  (object : Int, version : Int, path : List Int, selected : Int, size : Int, mode : Int, description : Int),
  (offset : Int, amount : Int)
) -> Boolean
  (amount = 0) or ((offset + amount) <= size)

finish-table is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), header : List Int),
  (bytes : List Int, complete : Boolean)
) -> InterpreterTable
  complete
    true then InterpreterTableData (key, header, bytes)
    false then InterpreterTableFailure (-80)

table-bytes is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), header : List Int, offset : Int, count : Int),
  bytes : List Int
) -> InterpreterTable
  amount : Int is entry-count bytes
  valid is bytes fold (amount <= count) { ok, b } ok and ((b >= 0) and (b <= 255))
  valid and (table-in-file? (key, (offset, amount)))
    true then finish-table ((key, header), (bytes, amount = count))
    false then UnknownInterpreterTable

table-only is fn (
  request : ((Int, Int, List Int, Int, Int, Int, Int), List Int, Int, Int),
  (bytes : List Int, error : Optional Int)
) -> InterpreterTable
  error
    None then table-bytes (request, bytes)
    Some code then UnknownInterpreterTable

table-response is fn (
  request : ((Int, Int, List Int, Int, Int, Int, Int), List Int, Int, Int),
  (bytes : Optional List Int, error : Optional Int)
) -> InterpreterTable
  bytes
    None then table-read-error error
    Some data then table-only (request, (data, error))

table-window is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), header : List Int, offset : Int, count : Int),
  (issued : (Int, Int, Int, Int, Int), report : Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), error : Optional Int)
) -> InterpreterTable
  current is matching-key? (key, report selection)
  current and (issued = (table-ticket (interpreter-image key, (offset, count))))
    false then UnknownInterpreterTable
    true then table-response ((key, header, offset, count), (report bytes, error))

table-observed is fn (
  request : ((Int, Int, List Int, Int, Int, Int, Int), List Int, Int, Int),
  (report : Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), error : Optional Int)
) -> InterpreterTable
  report ticket
    None then UnknownInterpreterTable
    Some issued then table-window (request, (issued, report, error))

pub interpreter-table-read is fn (
  step : InterpreterTable,
  (report : Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), error : Optional Int)
) -> InterpreterTable
  step
    ReadInterpreterTable data then table-observed (data, (report, error))
    otherwise UnknownInterpreterTable

# TK-X64-ELF-MAIN-RECORDS-001. Keep the requested offset with the
# accepted bytes. Two tables on the same file can have the same size.
pub MainProgram is Union
  NoMainRecords : ProgramStep
  MainNeedsName : (ProgramStep, (Int, List Int))
  MainReady : (ProgramStep, (Int, List Int))

captured-table is fn (step : ProgramStep, block : (Int, List Int)) -> MainProgram
  step
    NoInterpreterRequested image then MainReady (step, block)
    ReadInterpreterName request then MainNeedsName (step, block)
    otherwise NoMainRecords step

capture-result is fn (
  (image : (Int, Int), offset : Int, count : Int), (step : ProgramStep, observed : Optional List Int)
) -> MainProgram
  observed
    None then NoMainRecords MissingProgramEvidence
    Some bytes then captured-table (step, (offset, bytes))

pub program-table-records is fn (
  step : ProgramStep, report : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> MainProgram
  step
    ReadProgramTable data then capture-result (data, (program-window (step, report), report bytes))
    otherwise NoMainRecords MissingProgramEvidence

captured-name is fn (step : ProgramStep, block : (Int, List Int)) -> MainProgram
  step
    InterpreterPath data then MainReady (step, block)
    otherwise NoMainRecords step

capture-name is fn (
  (step : ProgramStep, block : (Int, List Int)), report : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> MainProgram
  captured-name (program-window (step, report), block)

pub program-name-records is fn (
  main : MainProgram, report : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> MainProgram
  main
    MainNeedsName data then capture-name (data, report)
    otherwise NoMainRecords MissingProgramEvidence

captured-step is fn ((step : ProgramStep, block : (Int, List Int))) -> ProgramStep
  step

captured-block is fn ((step : ProgramStep, block : (Int, List Int))) -> (Int, List Int)
  block

pub program-progress is fn (main : MainProgram) -> ProgramStep
  main
    NoMainRecords step then step
    MainNeedsName data then captured-step data
    MainReady data then captured-step data

# TK-X64-ELF-MAIN-CHECK-001. In native x86-64 the processor-specific
# callbacks accept both tables and the kernel reads no property payload.
# The main owner must still match the exact choice retained at open.
same-main? is fn (
  (object : Int, version : Int, path : List Int, selected : Int, size : Int, mode : Int, description : Int),
  choice : Optional (Int, Int, List Int)
) -> Boolean
  choice
    None then false
    Some origin then (object, version, path) = origin

main-checked is fn (
  (object : Int, version : Int, path : List Int, selected : Int, size : Int, mode : Int, description : Int)
) -> Optional (Int, Int, Int)
  Some (object, version, 0)

checked-records is fn (
  (step : ProgramStep, block : (Int, List Int)),
  key : (Int, Int, List Int, Int, Int, Int, Int)
) -> Optional (Int, Int, Int)
  missing : Optional (Int, Int, Int) is None
  same-main? (key, interpreter-lookup step)
    true then main-checked key
    false then missing

main-result is fn (
  main : MainProgram, (key : (Int, Int, List Int, Int, Int, Int, Int), header : List Int)
) -> Optional (Int, Int, Int)
  missing : Optional (Int, Int, Int) is None
  main
    MainReady records then checked-records (records, key)
    otherwise missing

pub program-interpreter-table is fn (main : MainProgram, step : InterpreterHeader) -> InterpreterTable
  step
    InterpreterHeaderData data then interpreter-table-start (step, main-result (main, data))
    HeaderReadFailure code then InterpreterTableFailure code
    otherwise UnknownInterpreterTable

# Stack metadata is a compatibility observation, never a permission.
pub StackDeclaration is Union
  UnknownStack
  DefaultStack
  OrdinaryStack : Int
  UnsupportedStack : Int

stack-row is fn (
  previous : Optional Int, (bytes : List Int, at : Int)
) -> Optional Int
  (little (bytes, at, 4)) = 1685382481
    true then Some (little (bytes, at + 4, 4))
    false then previous

stack-flags is fn (flags : Int) -> StackDeclaration
  (flags % 2) = 0
    true then OrdinaryStack flags
    false then UnsupportedStack flags

stack-block is fn ((offset : Int, bytes : List Int)) -> StackDeclaration
  size : Int is entry-count bytes
  offsets is collect (0 iterate ({ i } i + 56) take-while ({ i } i < size))
  absent : Optional Int is None
  last is offsets fold absent { prior, at } stack-row (prior, (bytes, at))
  last
    None then DefaultStack
    Some flags then stack-flags flags

stack-records is fn ((step : ProgramStep, block : (Int, List Int))) -> StackDeclaration
  stack-block block

pub program-stack is fn (main : MainProgram) -> StackDeclaration
  main
    MainReady data then stack-records data
    otherwise UnknownStack

# TK-X64-ELF-TABLES-001. These are inputs to later layout checks.
# Neither the program nor the interpreter can grant any permission.
pub ProgramTables is Union
  MissingTables
  OutsideStackProfile : Int
  DirectTables : ((Int, Int), (Int, List Int), StackDeclaration)
  PairedTables : ((Int, Int, List Int, Int, Int, Int, Int), (Int, List Int), List Int, List Int, StackDeclaration)

direct-stack is fn (
  (image : (Int, Int), block : (Int, List Int)), stack : StackDeclaration
) -> ProgramTables
  stack
    UnknownStack then MissingTables
    UnsupportedStack flags then OutsideStackProfile flags
    DefaultStack then DirectTables (image, block, stack)
    OrdinaryStack flags then DirectTables (image, block, stack)

direct-program is fn ((step : ProgramStep, block : (Int, List Int))) -> ProgramTables
  step
    NoInterpreterRequested image then direct-stack ((image, block), stack-block block)
    otherwise MissingTables

pub program-direct-tables is fn (main : MainProgram) -> ProgramTables
  main
    MainReady records then direct-program records
    otherwise MissingTables

paired-stack is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), main : (Int, List Int), header : List Int, table : List Int),
  stack : StackDeclaration
) -> ProgramTables
  stack
    UnknownStack then MissingTables
    UnsupportedStack flags then OutsideStackProfile flags
    DefaultStack then PairedTables (key, main, header, table, stack)
    OrdinaryStack flags then PairedTables (key, main, header, table, stack)

paired-program is fn (
  (step : ProgramStep, main : (Int, List Int)),
  (key : (Int, Int, List Int, Int, Int, Int, Int), header : List Int, table : List Int)
) -> ProgramTables
  same-main? (key, interpreter-lookup step)
    false then MissingTables
    true then paired-stack ((key, main, header, table), stack-block main)

current-pair is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), header : List Int, table : List Int),
  (step : ProgramStep, block : (Int, List Int), current : Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> ProgramTables
  matching-key? (key, current)
    false then MissingTables
    true then paired-program ((step, block), (key, header, table))

paired-records is fn (
  (interpreter : InterpreterTable, current : Optional (Int, Int, List Int, Int, Int, Int, Int)),
  (step : ProgramStep, block : (Int, List Int))
) -> ProgramTables
  interpreter
    InterpreterTableData data then current-pair (data, (step, block, current))
    otherwise MissingTables

pub program-paired-tables is fn (
  main : MainProgram,
  (interpreter : InterpreterTable, current : Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> ProgramTables
  main
    MainReady records then paired-records ((interpreter, current), records)
    otherwise MissingTables

# TK-X64-ELF-PREFIX-001. A short main read is an observation.
# Preserve that exact input for the policy decision before format selection.
pub ProgramPrefix is Union
  UnknownPrefix
  PrefixReadFailure : Int
  ObservedPrefix : (Int, Int, List Int)

pub program-prefix-request is fn ((object : Int, description : Int)) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  (object > 0) and (description > 0)
    false then absent
    true then ticket ((6, 0, 256), (object, description))

prefix-failure is fn (status : Optional Int) -> ProgramPrefix
  status
    None then UnknownPrefix
    Some code then prefix-error code

prefix-error is fn (code : Int) -> ProgramPrefix
  (code < 0) and (code >= -4095)
    true then PrefixReadFailure code
    false then UnknownPrefix

prefix-data is fn ((object : Int, description : Int), bytes : List Int) -> ProgramPrefix
  valid is bytes fold ((entry-count bytes) <= 256) { ok, b } ok and ((b >= 0) and (b <= 255))
  valid
    true then ObservedPrefix (object, description, bytes)
    false then UnknownPrefix

prefix-result is fn (
  image : (Int, Int), (bytes : Optional List Int, error : Optional Int)
) -> ProgramPrefix
  bytes
    None then prefix-failure error
    Some data then prefix-success ((image, data), error)

prefix-success is fn (
  (image : (Int, Int), bytes : List Int), error : Optional Int
) -> ProgramPrefix
  error
    None then prefix-data (image, bytes)
    Some code then UnknownPrefix

pub program-prefix-read is fn (
  image : (Int, Int),
  (report : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), error : Optional Int)
) -> ProgramPrefix
  report ticket
    None then UnknownPrefix
    Some issued then prefix-match ((image, issued), (report bytes, error))

prefix-match is fn (
  (image : (Int, Int), issued : (Int, Int, Int, Int, Int)), result : (Optional List Int, Optional Int)
) -> ProgramPrefix
  prefix-ticket? (program-prefix-request image, issued)
    false then UnknownPrefix
    true then prefix-result (image, result)

prefix-ticket? is fn (requested : Optional (Int, Int, Int, Int, Int), issued : (Int, Int, Int, Int, Int)) -> Boolean
  requested
    None then false
    Some expected then expected = issued

pub program-prefix-check is fn (prefix : ProgramPrefix) -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  prefix
    ObservedPrefix data then Some data
    otherwise absent

# TK-X64-EXEC-INSPECT-001. A missing inspection decision permits
# neither a read nor consumption of a reply from an earlier request.
pub program-prefix-for is fn (approved : Optional (Int, Int)) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  approved
    None then absent
    Some image then program-prefix-request image

pub program-observe-for is fn (
  approved : Optional (Int, Int),
  (report : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), error : Optional Int)
) -> ProgramPrefix
  approved
    None then UnknownPrefix
    Some image then program-prefix-read (image, (report, error))

# TK-X64-ELF-FORMAT-001. A decline leaves other binary handlers open.
# A read or policy error ends this decision even when its number is -8.
pub MainFormat is Union
  UnknownMainFormat
  MainFormatFailure : Int
  DeclinedMainFormat
  MainTablePlan : (((Int, Int), Int, Int), List Int)

image-type? is fn (bytes : List Int) -> Boolean
  kind is little (bytes, 16, 2)
  (kind = 2) or (kind = 3)

# The file owner reports the number of mapping hooks out of the two.
# Only one hook means support. The observation grants no mapping rights.
hook-count is fn (image : (Int, Int), (object : Int, description : Int, count : Int)) -> Optional Boolean
  absent : Optional Boolean is None
  (image = (object, description)) and ((count >= 0) and (count <= 2))
    true then Some (count = 1)
    false then absent

mapping-support is fn (image : (Int, Int), report : Optional (Int, Int, Int)) -> Optional Boolean
  absent : Optional Boolean is None
  report
    None then absent
    Some hooks then hook-count (image, hooks)

main-geometry is fn (image : (Int, Int), bytes : List Int) -> MainFormat
  program-table (image, file-geometry bytes)
    ReadProgramTable range then MainTablePlan (range, bytes)
    ProgramError code then DeclinedMainFormat
    otherwise UnknownMainFormat

main-support is fn (
  (image : (Int, Int), bytes : List Int), supported : Optional Boolean
) -> MainFormat
  supported
    None then UnknownMainFormat
    Some available then mappable-main ((image, bytes), available)

mappable-main is fn ((image : (Int, Int), bytes : List Int), available : Boolean) -> MainFormat
  available
    true then main-geometry (image, bytes)
    false then DeclinedMainFormat

native-main is fn (
  (object : Int, description : Int, bytes : List Int), hooks : Optional (Int, Int, Int)
) -> MainFormat
  (native-identification? bytes) and (image-type? bytes)
    false then DeclinedMainFormat
    true then main-support (((object, description), bytes), mapping-support ((object, description), hooks))

policy-status is fn (
  (data : (Int, Int, List Int), hooks : Optional (Int, Int, Int)), code : Int
) -> MainFormat
  code = 0
    true then native-main (data, hooks)
    false then policy-refusal code

policy-refusal is fn (code : Int) -> MainFormat
  (code < 0) and (code >= -4095)
    true then MainFormatFailure code
    false then UnknownMainFormat

checked-prefix is fn (
  (data : (Int, Int, List Int), same : Boolean), (status : Optional Int, hooks : Optional (Int, Int, Int))
) -> MainFormat
  same
    false then UnknownMainFormat
    true then known-policy ((data, hooks), status)

known-policy is fn (
  data : ((Int, Int, List Int), Optional (Int, Int, Int)), status : Optional Int
) -> MainFormat
  status
    None then UnknownMainFormat
    Some code then policy-status (data, code)

main-policy is fn (
  data : (Int, Int, List Int),
  (selection : Optional (Int, Int, List Int), status : Optional Int, hooks : Optional (Int, Int, Int))
) -> MainFormat
  selection
    None then UnknownMainFormat
    Some observed then checked-prefix ((data, data = observed), (status, hooks))

pub program-format is fn (
  prefix : ProgramPrefix,
  report : (Optional (Int, Int, List Int), Optional Int, Optional (Int, Int, Int))
) -> MainFormat
  prefix
    UnknownPrefix then UnknownMainFormat
    PrefixReadFailure code then MainFormatFailure code
    ObservedPrefix data then main-policy (data, report)

planned-step is fn ((range : ((Int, Int), Int, Int), bytes : List Int)) -> ProgramStep
  ReadProgramTable range

pub program-format-step is fn (format : MainFormat) -> ProgramStep
  format
    MainTablePlan data then planned-step data
    otherwise MissingProgramEvidence

# TK-X64-ELF-FILES-001. Type, unrelocated entry, table offset and count
# describe each file. No mapping decision follows from these numbers.
pub ProgramFiles is Union
  UnknownFiles
  OutsideFileProfile
  LateInterpreterType
  LateInterpreterMapping
  SingleFile : ((Int, Int, Int, Int), ProgramTables)
  TwoFiles : ((Int, Int, Int, Int), (Int, Int, Int, Int), ProgramTables)

file-facts is fn (bytes : List Int) -> (Int, Int, Int, Int)
  (little (bytes, 16, 2), little (bytes, 24, 8), little (bytes, 32, 8), little (bytes, 56, 2))

file-profile? is fn (bytes : List Int) -> Boolean
  native is ((little (bytes, 4, 1)) = 2) and ((little (bytes, 5, 1)) = 1)
  current is ((little (bytes, 6, 1)) = 1) and ((little (bytes, 20, 4)) = 1)
  whole is ((entry-count bytes) >= 64) and ((little (bytes, 52, 2)) = 64)
  native and (current and whole)

same-overlap? is fn (prefix : List Int, (offset : Int, bytes : List Int)) -> Boolean
  offset >= (entry-count prefix)
    true then true
    false then compare-overlap (prefix select-index (offset .. (offset + (entry-count bytes))), bytes)

compare-overlap is fn (observed : List Int, bytes : List Int) -> Boolean
  observed = (bytes select-index (0 .. (entry-count observed)))

file-block? is fn (
  (request : ((Int, Int), Int, Int), prefix : List Int),
  (image : (Int, Int), block : (Int, List Int))
) -> Boolean
  (request = (block-size (image, block))) and (same-overlap? (prefix, block))

block-size is fn (image : (Int, Int), (offset : Int, bytes : List Int)) -> ((Int, Int), Int, Int)
  (image, offset, entry-count bytes)

direct-file is fn (
  (tables : ProgramTables, prefix : List Int), hooks : Optional (Int, Int, Int)
) -> ProgramFiles
  hooks
    Some extra then UnknownFiles
    None then direct-profile (tables, prefix)

direct-profile is fn (tables : ProgramTables, prefix : List Int) -> ProgramFiles
  file-profile? prefix
    true then SingleFile (file-facts prefix, tables)
    false then OutsideFileProfile

direct-file-check is fn (
  (plan : (((Int, Int), Int, Int), List Int), tables : ProgramTables, hooks : Optional (Int, Int, Int)),
  (image : (Int, Int), block : (Int, List Int), stack : StackDeclaration)
) -> ProgramFiles
  file-block? (plan, (image, block))
    false then UnknownFiles
    true then direct-file ((tables, planned-prefix plan), hooks)

planned-prefix is fn ((request : ((Int, Int), Int, Int), prefix : List Int)) -> List Int
  prefix

origin-image is fn (
  (object : Int, version : Int, path : List Int, selected : Int, size : Int, mode : Int, description : Int)
) -> (Int, Int)
  (object, version)

paired-profile is fn (
  (tables : ProgramTables, prefix : List Int, header : List Int), available : Boolean
) -> ProgramFiles
  available
    false then LateInterpreterMapping
    true then supported-files (tables, prefix, header)

supported-files is fn ((tables : ProgramTables, prefix : List Int, header : List Int)) -> ProgramFiles
  (file-profile? prefix) and (file-profile? header)
    true then TwoFiles (file-facts prefix, file-facts header, tables)
    false then OutsideFileProfile

paired-support is fn (
  (tables : ProgramTables, prefix : List Int, header : List Int), support : Optional Boolean
) -> ProgramFiles
  support
    None then UnknownFiles
    Some available then paired-profile ((tables, prefix, header), available)

paired-file is fn (
  (tables : ProgramTables, prefix : List Int, header : List Int),
  (image : (Int, Int), hooks : Optional (Int, Int, Int))
) -> ProgramFiles
  image-type? header
    false then LateInterpreterType
    true then paired-support ((tables, prefix, header), mapping-support (image, hooks))

paired-file-check is fn (
  (plan : (((Int, Int), Int, Int), List Int), tables : ProgramTables, hooks : Optional (Int, Int, Int)),
  (key : (Int, Int, List Int, Int, Int, Int, Int), block : (Int, List Int), header : List Int, table : List Int, stack : StackDeclaration)
) -> ProgramFiles
  file-block? (plan, (origin-image key, block))
    false then UnknownFiles
    true then paired-file ((tables, planned-prefix plan, header), (interpreter-image key, hooks))

file-tables is fn (
  plan : (((Int, Int), Int, Int), List Int), (tables : ProgramTables, hooks : Optional (Int, Int, Int))
) -> ProgramFiles
  tables
    DirectTables data then direct-file-check ((plan, tables, hooks), data)
    PairedTables data then paired-file-check ((plan, tables, hooks), data)
    otherwise UnknownFiles

pub program-files is fn (
  format : MainFormat, (tables : ProgramTables, hooks : Optional (Int, Int, Int))
) -> ProgramFiles
  format
    MainTablePlan plan then file-tables (plan, (tables, hooks))
    otherwise UnknownFiles

# TK-DEC-599. Retain the checked prefix until the program records
# are complete. Only the current state can select the next window.
pub MainInspection is Union
  NoInspection
  InspectPrefix : (Int, Int)
  CheckInspection : ProgramPrefix
  InspectTable : MainFormat
  InspectName : (MainFormat, MainProgram)
  InspectedMain : (MainFormat, MainProgram)
  InspectedName : (MainFormat, MainProgram, (Int, List Int))
  InspectionDeclined
  InspectionFailure : Int

pub inspection-begin is fn (approved : Optional (Int, Int)) -> MainInspection
  approved
    None then NoInspection
    Some image then inspection-open image

inspection-open is fn (image : (Int, Int)) -> MainInspection
  program-prefix-request image
    None then NoInspection
    Some issued then InspectPrefix image

inspection-step is fn ((format : MainFormat, records : MainProgram)) -> ProgramStep
  program-progress records

pub inspection-request is fn (state : MainInspection) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  state
    InspectPrefix image then program-prefix-request image
    InspectTable format then program-request (program-format-step format)
    InspectName fields then program-request (inspection-step fields)
    otherwise absent

pub inspection-policy is fn (state : MainInspection) -> Optional (Int, Int, List Int)
  absent : Optional (Int, Int, List Int) is None
  state
    CheckInspection prefix then program-prefix-check prefix
    otherwise absent

inspection-format is fn (format : MainFormat) -> MainInspection
  format
    MainTablePlan plan then InspectTable format
    DeclinedMainFormat then InspectionDeclined
    MainFormatFailure code then InspectionFailure code
    UnknownMainFormat then NoInspection

pub inspection-decide is fn (
  state : MainInspection, decision : (Optional (Int, Int, List Int), Optional Int, Optional (Int, Int, Int))
) -> MainInspection
  state
    CheckInspection prefix then inspection-format (program-format (prefix, decision))
    otherwise NoInspection

inspection-prefix is fn (prefix : ProgramPrefix) -> MainInspection
  prefix
    UnknownPrefix then NoInspection
    PrefixReadFailure code then InspectionFailure code
    ObservedPrefix data then CheckInspection prefix

inspection-records is fn (format : MainFormat, records : MainProgram) -> MainInspection
  records
    NoMainRecords step then inspection-error step
    MainNeedsName fields then InspectName (format, records)
    MainReady fields then InspectedMain (format, records)

inspection-error is fn (step : ProgramStep) -> MainInspection
  step
    ProgramError code then InspectionFailure code
    otherwise NoInspection

inspection-bytes is fn (
  (state : MainInspection, block : (Int, List Int)),
  report : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int)
) -> MainInspection
  state
    InspectTable format then inspection-records (format, program-table-records (program-format-step format, report))
    InspectName fields then inspection-name (fields, (block, report))
    otherwise NoInspection

inspection-name is fn (
  (format : MainFormat, records : MainProgram),
  (block : (Int, List Int), report : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int))
) -> MainInspection
  completed is program-name-records (records, report)
  completed
    MainReady fields then InspectedName (format, completed, block)
    otherwise inspection-records (format, completed)

# Compare the raw intervals before parsing. A name may even overlap
# a row that follows its own declaration in the table.
shared-bytes? is fn ((start : Int, prior : List Int), (offset : Int, data : List Int)) -> Boolean
  start <= offset
    true then same-overlap? (prior, (offset - start, data))
    false then same-overlap? (data, (start - offset, prior))

prefix-agrees? is fn (format : MainFormat, block : (Int, List Int)) -> Boolean
  format
    MainTablePlan plan then same-overlap? (planned-prefix plan, block)
    otherwise false

table-agrees? is fn ((step : ProgramStep, table : (Int, List Int)), block : (Int, List Int)) -> Boolean
  shared-bytes? (table, block)

name-agrees? is fn ((format : MainFormat, records : MainProgram), block : (Int, List Int)) -> Boolean
  records
    MainNeedsName fields then (prefix-agrees? (format, block)) and (table-agrees? (fields, block))
    otherwise false

inspection-agrees? is fn (state : MainInspection, block : (Int, List Int)) -> Boolean
  state
    InspectTable format then prefix-agrees? (format, block)
    InspectName fields then name-agrees? (fields, block)
    otherwise false

inspection-data is fn (
  (state : MainInspection, data : List Int),
  (tag : Int, object : Int, id : Int, offset : Int, count : Int)
) -> MainInspection
  (entry-count data) <= count
    false then NoInspection
    true then consistent-inspection ((state, data, inspection-agrees? (state, (offset, data))), (tag, object, id, offset, count))

consistent-inspection is fn (
  (state : MainInspection, data : List Int, same : Boolean), (tag : Int, object : Int, id : Int, offset : Int, count : Int)
) -> MainInspection
  issued is (tag, object, id, offset, count)
  same
    false then NoInspection
    true then inspection-bytes ((state, (offset, data)), (ticket is Some issued, bytes is Some data))

inspection-outcome is fn (
  (state : MainInspection, issued : (Int, Int, Int, Int, Int)), (bytes : Optional List Int, error : Optional Int)
) -> MainInspection
  bytes
    None then inspection-read-error (state, error)
    Some data then inspection-result ((state, issued, data), error)

inspection-read-error is fn (state : MainInspection, error : Optional Int) -> MainInspection
  state
    InspectTable format then inspection-error (error-only (false, error))
    InspectName fields then inspection-error (error-only (true, error))
    otherwise NoInspection

inspection-result is fn (
  (state : MainInspection, issued : (Int, Int, Int, Int, Int), data : List Int), error : Optional Int
) -> MainInspection
  error
    None then inspection-data ((state, data), issued)
    Some code then NoInspection

inspection-match is fn (
  (state : MainInspection, bytes : Optional List Int, error : Optional Int), issued : (Int, Int, Int, Int, Int)
) -> MainInspection
  prefix-ticket? (inspection-request state, issued)
    false then NoInspection
    true then inspection-outcome ((state, issued), (bytes, error))

inspection-report is fn (
  (state : MainInspection, bytes : Optional List Int, error : Optional Int), ticket : Optional (Int, Int, Int, Int, Int)
) -> MainInspection
  ticket
    None then NoInspection
    Some issued then inspection-match ((state, bytes, error), issued)

pub inspection-return is fn (
  state : MainInspection, (report : Record (ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), error : Optional Int)
) -> MainInspection
  state
    InspectPrefix image then inspection-prefix (program-prefix-read (image, (report, error)))
    otherwise inspection-report ((state, report bytes, error), report ticket)

pub inspection-main is fn (state : MainInspection) -> ProgramStep
  state
    InspectedMain fields then inspection-step fields
    InspectedName fields then named-step fields
    otherwise MissingProgramEvidence

named-step is fn ((format : MainFormat, records : MainProgram, name : (Int, List Int))) -> ProgramStep
  program-progress records

inspected-direct is fn ((format : MainFormat, records : MainProgram)) -> ProgramFiles
  absent : Optional (Int, Int, Int) is None
  program-files (format, (program-direct-tables records, absent))

pub inspection-direct is fn (state : MainInspection) -> ProgramFiles
  state
    InspectedMain fields then inspected-direct fields
    otherwise UnknownFiles

# TK-DEC-600. Only the name from these main records can start the
# second reader. Keep both records until the current key is checked.
pub InterpreterInspection is Union
  NoInterpreterInspection
  InspectHeader : (MainFormat, MainProgram, InterpreterHeader, List (Int, List Int))
  InspectInterpreterTable : (MainFormat, MainProgram, InterpreterTable, List (Int, List Int))
  InspectedInterpreter : (MainFormat, MainProgram, InterpreterTable)
  InterpreterInspectionError : Int

# TK-DEC-602. Two independent descriptions can name the same object.
# Retain only the observed spans, including the untrimmed name.
alias-header is fn (
  (format : MainFormat, records : MainProgram, header : InterpreterHeader),
  (plan : (((Int, Int), Int, Int), List Int), table : (Int, List Int), name : (Int, List Int), size : Int)
) -> InterpreterInspection
  spans : List (Int, List Int) is Empty
  observed is spans append (0, planned-prefix plan) append table append name
  fits is observed fold true { ok, (offset, bytes) } ok and ((offset + (entry-count bytes)) <= size)
  fits
    true then InspectHeader (format, records, header, observed)
    false then NoInterpreterInspection

alias-records is fn (
  (format : MainFormat, records : MainProgram, header : InterpreterHeader),
  (plan : (((Int, Int), Int, Int), List Int), name : (Int, List Int), size : Int)
) -> InterpreterInspection
  records
    MainReady fields then alias-header ((format, records, header), (plan, captured-block fields, name, size))
    otherwise NoInterpreterInspection

alias-plan is fn (
  (format : MainFormat, records : MainProgram, header : InterpreterHeader),
  (name : (Int, List Int), size : Int)
) -> InterpreterInspection
  format
    MainTablePlan plan then alias-records ((format, records, header), (plan, name, size))
    otherwise NoInterpreterInspection

inspection-identity is fn (
  (format : MainFormat, records : MainProgram, name : (Int, List Int), header : InterpreterHeader),
  (object : Int, version : Int, path : List Int, selected : Int, size : Int, mode : Int, description : Int)
) -> InterpreterInspection
  key is (object, version, path, selected, size, mode, description)
  same-main? (key, interpreter-lookup (program-progress records))
    false then NoInterpreterInspection
    true then inspection-source ((format, records, header), (object = selected, name, size))

inspection-source is fn (
  (format : MainFormat, records : MainProgram, header : InterpreterHeader),
  (same : Boolean, name : (Int, List Int), size : Int)
) -> InterpreterInspection
  separate : List (Int, List Int) is Empty
  same
    false then InspectHeader (format, records, header, separate)
    true then alias-plan ((format, records, header), (name, size))

inspection-header is fn (
  (format : MainFormat, records : MainProgram, name : (Int, List Int)), header : InterpreterHeader
) -> InterpreterInspection
  header
    ReadInterpreterHeader key then inspection-identity ((format, records, name, header), key)
    otherwise NoInterpreterInspection

pub inspection-attach is fn (
  state : MainInspection,
  (authorized : InterpreterResolution, description : Int, retained : Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> InterpreterInspection
  state
    InspectedName fields then inspection-header (fields, interpreter-header-start (authorized, (description, retained)))
    otherwise NoInterpreterInspection

inspection-header-ticket is fn (
  (format : MainFormat, records : MainProgram, header : InterpreterHeader, observed : List (Int, List Int))
) -> Optional (Int, Int, Int, Int, Int)
  interpreter-header-request header

inspection-table-ticket is fn (
  (format : MainFormat, records : MainProgram, table : InterpreterTable, observed : List (Int, List Int))
) -> Optional (Int, Int, Int, Int, Int)
  interpreter-table-request table

pub inspection-peer-request is fn (state : InterpreterInspection) -> Optional (Int, Int, Int, Int, Int)
  absent : Optional (Int, Int, Int, Int, Int) is None
  state
    InspectHeader fields then inspection-header-ticket fields
    InspectInterpreterTable fields then inspection-table-ticket fields
    otherwise absent

agrees-with-main? is fn (observed : List (Int, List Int), block : (Int, List Int)) -> Boolean
  observed fold true { ok, earlier } ok and (shared-bytes? (earlier, block))

consistent-header? is fn (
  observed : List (Int, List Int), (key : (Int, Int, List Int, Int, Int, Int, Int), header : List Int)
) -> Boolean
  agrees-with-main? (observed, (0, header))

consistent-interpreter? is fn (
  observed : List (Int, List Int),
  (key : (Int, Int, List Int, Int, Int, Int, Int), header : List Int, table : List Int)
) -> Boolean
  block is (little (header, 32, 8), table)
  (same-overlap? (header, block)) and (agrees-with-main? (observed, block))

complete-interpreter is fn (
  (format : MainFormat, records : MainProgram, table : InterpreterTable), same : Boolean
) -> InterpreterInspection
  same
    false then NoInterpreterInspection
    true then InspectedInterpreter (format, records, table)

inspection-table is fn (
  (format : MainFormat, records : MainProgram, observed : List (Int, List Int)), table : InterpreterTable
) -> InterpreterInspection
  table
    UnknownInterpreterTable then NoInterpreterInspection
    InterpreterTableFailure code then InterpreterInspectionError code
    ReadInterpreterTable fields then InspectInterpreterTable (format, records, table, observed)
    InterpreterTableData data then complete-interpreter ((format, records, table), consistent-interpreter? (observed, data))

matching-header is fn (header : InterpreterHeader, same : Boolean) -> InterpreterHeader
  same
    true then header
    false then UnknownHeader

checked-header is fn (observed : List (Int, List Int), header : InterpreterHeader) -> InterpreterHeader
  header
    InterpreterHeaderData data then matching-header (header, consistent-header? (observed, data))
    otherwise header

inspect-header-reply is fn (
  (format : MainFormat, records : MainProgram, header : InterpreterHeader, spans : List (Int, List Int)),
  (report : Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), error : Optional Int)
) -> InterpreterInspection
  observed is checked-header (spans, interpreter-header-read (header, (report, error)))
  inspection-table ((format, records, spans), program-interpreter-table (records, observed))

inspect-table-reply is fn (
  (format : MainFormat, records : MainProgram, table : InterpreterTable, spans : List (Int, List Int)),
  (report : Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), error : Optional Int)
) -> InterpreterInspection
  inspection-table ((format, records, spans), interpreter-table-read (table, (report, error)))

pub inspection-peer-return is fn (
  state : InterpreterInspection,
  (report : Record (selection : Optional (Int, Int, List Int, Int, Int, Int, Int), ticket : Optional (Int, Int, Int, Int, Int), bytes : Optional List Int), error : Optional Int)
) -> InterpreterInspection
  state
    InspectHeader fields then inspect-header-reply (fields, (report, error))
    InspectInterpreterTable fields then inspect-table-reply (fields, (report, error))
    otherwise NoInterpreterInspection

inspected-pair is fn (
  (format : MainFormat, records : MainProgram, table : InterpreterTable),
  (retained : Optional (Int, Int, List Int, Int, Int, Int, Int), hooks : Optional (Int, Int, Int))
) -> ProgramFiles
  program-files (format, (program-paired-tables (records, (table, retained)), hooks))

pub inspection-pair is fn (
  state : InterpreterInspection,
  (retained : Optional (Int, Int, List Int, Int, Int, Int, Int), hooks : Optional (Int, Int, Int))
) -> ProgramFiles
  state
    InspectedInterpreter fields then inspected-pair (fields, (retained, hooks))
    otherwise UnknownFiles

# TK-X64-ELF-LOAD-INPUT-001. Decode the accepted table in file order.
# The seven fields are original index, flags, offset, virtual start,
# file length, memory length and alignment. No physical field is used.
load-fields is fn (bytes : List Int, (index : Int, at : Int)) -> (Int, Int, Int, Int, Int, Int, Int)
  flags is little (bytes, at + 4, 4)
  offset is little (bytes, at + 8, 8)
  start is little (bytes, at + 16, 8)
  stored is little (bytes, at + 32, 8)
  memory is little (bytes, at + 40, 8)
  alignment is little (bytes, at + 48, 8)
  (index, flags, offset, start, stored, memory, alignment)

load-entry is fn (
  rows : List (Int, Int, Int, Int, Int, Int, Int), (bytes : List Int, index : Int)
) -> List (Int, Int, Int, Int, Int, Int, Int)
  at is index * 56
  (little (bytes, at, 4)) = 1
    true then rows append (load-fields (bytes, (index, at)))
    false then rows

load-rows is fn (bytes : List Int, count : Int) -> List (Int, Int, Int, Int, Int, Int, Int)
  initial : List (Int, Int, Int, Int, Int, Int, Int) is Empty
  indices is collect (0 iterate ({ i } i + 1) take-while ({ i } i < count))
  indices fold initial { rows, index } load-entry (rows, (bytes, index))

# None means no current input. A complete table may have zero loads.
no-load-input is fn () -> Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
  absent : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)) is None
  absent

load-input is fn (
  (object : Int, version : Int, size : Int),
  (kind : Int, entry : Int, offset : Int, count : Int, bytes : List Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
  width is count * 56
  complete is (width = (entry-count bytes)) and ((count > 0) and (count <= 1170))
  present is (offset >= 0) and ((offset + width) <= size)
  complete and present
    false then no-load-input ()
    true then Some (object, version, size, kind, entry, offset, count, load-rows (bytes, count))

load-position is fn ((kind : Int, entry : Int, offset : Int, count : Int)) -> Int
  offset

same-owner? is fn (image : (Int, Int), (object : Int, version : Int, size : Int)) -> Boolean
  image = (object, version)

main-load-block is fn (
  (image : (Int, Int), owner : (Int, Int, Int), facts : (Int, Int, Int, Int)),
  (offset : Int, bytes : List Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
  (offset = (load-position facts)) and (same-owner? (image, owner))
    true then selected-loads ((owner, bytes), facts)
    false then no-load-input ()

direct-loads is fn (
  (facts : (Int, Int, Int, Int), owner : (Int, Int, Int)),
  (image : (Int, Int), block : (Int, List Int), stack : StackDeclaration)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
  main-load-block ((image, owner, facts), block)

named-loads is fn (
  (facts : (Int, Int, Int, Int), owner : (Int, Int, Int)),
  (key : (Int, Int, List Int, Int, Int, Int, Int), block : (Int, List Int), header : List Int, table : List Int, stack : StackDeclaration)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
  main-load-block ((origin-image key, owner, facts), block)

single-loads is fn (
  (facts : (Int, Int, Int, Int), tables : ProgramTables), owner : (Int, Int, Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
  tables
    DirectTables data then direct-loads ((facts, owner), data)
    otherwise no-load-input ()

first-loads is fn (
  (facts : (Int, Int, Int, Int), second : (Int, Int, Int, Int), tables : ProgramTables), owner : (Int, Int, Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
  tables
    PairedTables data then named-loads ((facts, owner), data)
    otherwise no-load-input ()

selected-main-loads is fn (files : ProgramFiles, owner : (Int, Int, Int)) -> Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
  files
    SingleFile data then single-loads (data, owner)
    TwoFiles data then first-loads (data, owner)
    otherwise no-load-input ()

pub program-main-loads is fn (files : ProgramFiles, current : Optional (Int, Int, Int)) -> Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
  current
    None then no-load-input ()
    Some owner then selected-main-loads (files, owner)

private-owner is fn (
  (object : Int, version : Int, name : List Int, selected : Int, size : Int, mode : Int, description : Int)
) -> (Int, Int, Int)
  (selected, description, size)

private-loads is fn (
  (facts : (Int, Int, Int, Int), current : Optional (Int, Int, List Int, Int, Int, Int, Int)),
  (key : (Int, Int, List Int, Int, Int, Int, Int), block : (Int, List Int), header : List Int, table : List Int, stack : StackDeclaration)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
  (matching-key? (key, current)) and (facts = (file-facts header))
    false then no-load-input ()
    true then selected-loads ((private-owner key, table), facts)

selected-loads is fn (
  (owner : (Int, Int, Int), bytes : List Int), (kind : Int, entry : Int, offset : Int, count : Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
  load-input (owner, (kind, entry, offset, count, bytes))

second-loads is fn (
  (first : (Int, Int, Int, Int), facts : (Int, Int, Int, Int), tables : ProgramTables),
  current : Optional (Int, Int, List Int, Int, Int, Int, Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
  tables
    PairedTables data then private-loads ((facts, current), data)
    otherwise no-load-input ()

pub program-interpreter-loads is fn (
  files : ProgramFiles, current : Optional (Int, Int, List Int, Int, Int, Int, Int)
) -> Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
  files
    TwoFiles data then second-loads (data, current)
    otherwise no-load-input ()

# TK-LINUX-ELF-PROGRAM-001. Derive the required identities before
# observing which file references are still current.
direct-order is fn ((image : (Int, Int), block : (Int, List Int), stack : StackDeclaration)) -> List (Int, Int)
  initial : List (Int, Int) is Empty
  initial append image

single-order is fn ((facts : (Int, Int, Int, Int), tables : ProgramTables)) -> List (Int, Int)
  initial : List (Int, Int) is Empty
  tables
    DirectTables data then direct-order data
    otherwise initial

key-order is fn (
  (object : Int, version : Int, name : List Int, selected : Int, size : Int, mode : Int, description : Int)
) -> List (Int, Int)
  initial : List (Int, Int) is Empty
  initial append (object, version) append (selected, description)

paired-order is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), block : (Int, List Int), header : List Int, table : List Int, stack : StackDeclaration)
) -> List (Int, Int)
  key-order key

two-file-order is fn (
  (first : (Int, Int, Int, Int), second : (Int, Int, Int, Int), tables : ProgramTables)
) -> List (Int, Int)
  initial : List (Int, Int) is Empty
  tables
    PairedTables data then paired-order data
    otherwise initial

pub program-file-order is fn (files : ProgramFiles) -> List (Int, Int)
  initial : List (Int, Int) is Empty
  files
    SingleFile data then single-order data
    TwoFiles data then two-file-order data
    otherwise initial

# TK-DEC-576. Keep the two readers and the placement receipt together.
# The current main observation comes from the checked program opening.
load-version is fn (
  (object : Int, description : Int, size : Int, kind : Int, entry : Int, offset : Int, count : Int, rows : List (Int, Int, Int, Int, Int, Int, Int))
) -> (Int, Int, Int)
  (object, description, size)

include-version is fn (
  versions : List (Int, Int, Int),
  input : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  input
    None then versions
    Some fields then versions append (load-version fields)

file-count is fn (retained : Optional (Int, Int, List Int, Int, Int, Int, Int)) -> Int
  retained
    None then 1
    Some key then 2

no-load-inputs is fn () -> Record (order : List (Int, Int), main : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), versions : List (Int, Int, Int))
  none : List (Int, Int) is Empty
  initial : List (Int, Int, Int) is Empty
  (order is none, main is no-load-input (), interpreter is no-load-input (), versions is initial)

pub program-load-inputs is fn (
  files : ProgramFiles,
  (current : Optional (Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> Record (order : List (Int, Int), main : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), versions : List (Int, Int, Int))
  initial : List (Int, Int, Int) is Empty
  order is program-file-order files
  main is program-main-loads (files, current)
  peer is program-interpreter-loads (files, retained)
  versions is include-version (include-version (initial, main), peer)
  expected is file-count retained
  ((entry-count order) = expected) and ((entry-count versions) = expected)
    false then no-load-inputs ()
    true then (order is order, main is main, interpreter is peer, versions is versions)

# TK-DEC-586. Use the checked opening and the keys from one VFS state.
# Recheck identities without decoding the tables for every small read.
direct-reader-version is fn (
  (facts : (Int, Int, Int, Int), tables : ProgramTables),
  readers : ((Int, Int, Int), Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  tables
    DirectTables fields then checked-direct-version (fields, readers)
    otherwise empty

checked-direct-version is fn (
  (image : (Int, Int), block : (Int, List Int), stack : StackDeclaration),
  readers : ((Int, Int, Int), Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  single-reader-versions (image, readers)

single-reader-versions is fn (
  image : (Int, Int),
  (owner : (Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  (same-owner? (image, owner)) and ((file-count retained) = 1)
    false then empty
    true then empty append owner

checked-pair-versions is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), block : (Int, List Int), header : List Int, table : List Int, stack : StackDeclaration),
  readers : ((Int, Int, Int), Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  two-reader-versions (key, readers)

two-reader-versions is fn (
  key : (Int, Int, List Int, Int, Int, Int, Int),
  (owner : (Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  (matching-key? (key, retained)) and (same-owner? (origin-image key, owner))
    false then empty
    true then empty append owner append (private-owner key)

paired-reader-versions is fn (
  (first : (Int, Int, Int, Int), second : (Int, Int, Int, Int), tables : ProgramTables),
  readers : ((Int, Int, Int), Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  tables
    PairedTables fields then checked-pair-versions (fields, readers)
    otherwise empty

reader-versions is fn (
  files : ProgramFiles, readers : ((Int, Int, Int), Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  files
    SingleFile data then direct-reader-version (data, readers)
    TwoFiles data then paired-reader-versions (data, readers)
    otherwise empty

checked-main-reader is fn (
  (source : (Int, Int, Int, Int, Int, Int), name : List Int, object : Int, size : Int, mode : Int, description : Int),
  held : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)
) -> Optional (Int, Int, Int)
  missing : Optional (Int, Int, Int) is None
  held
    None then missing
    Some key then same-reader (key = (source, name, object, size, mode, description), (object, description, size))

same-reader is fn (matches : Boolean, owner : (Int, Int, Int)) -> Optional (Int, Int, Int)
  absent : Optional (Int, Int, Int) is None
  matches
    true then Some owner
    false then absent

current-reader is fn (
  checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int),
  held : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int)
) -> Optional (Int, Int, Int)
  missing : Optional (Int, Int, Int) is None
  checked
    None then missing
    Some key then checked-main-reader (key, held)

# TK-DEC-678. A map can be needed to read the first metadata.
# Use the same held keys as completed files. Keep this observation
# separate from the record checks that authorize load inputs.
pub inspection-main-versions is fn (
  state : MainInspection,
  (checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), keys : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int)))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  state
    InspectPrefix image then selected-main-versions (image, (current-reader (checked, keys main), keys retained))
    otherwise empty

selected-main-versions is fn (
  image : (Int, Int),
  (current : Optional (Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  current
    None then empty
    Some owner then single-reader-versions (image, (owner, retained))

header-versions is fn (
  (format : MainFormat, records : MainProgram, header : InterpreterHeader, observed : List (Int, List Int)),
  readers : ((Int, Int, Int), Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  header
    ReadInterpreterHeader key then two-reader-versions (key, readers)
    otherwise empty

pending-peer-versions is fn (
  state : InterpreterInspection,
  readers : ((Int, Int, Int), Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  state
    InspectHeader fields then header-versions (fields, readers)
    otherwise empty

pub inspection-peer-versions is fn (
  state : InterpreterInspection,
  (checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), keys : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int)))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  current-reader (checked, keys main)
    None then empty
    Some owner then pending-peer-versions (state, (owner, keys retained))

# TK-DEC-679. Bind each pending metadata request to the versions
# checked at this idle boundary, before any storage reservation.
inspection-read is fn (
  request : Optional (Int, Int, Int, Int, Int), versions : List (Int, Int, Int)
) -> Record (ticket : Optional (Int, Int, Int, Int, Int), versions : List (Int, Int, Int))
  absent : Optional (Int, Int, Int, Int, Int) is None
  empty : List (Int, Int, Int) is Empty
  empty? versions
    true then (ticket is absent, versions is empty)
    false then ticket-versions (request, versions)

ticket-versions is fn (
  request : Optional (Int, Int, Int, Int, Int), versions : List (Int, Int, Int)
) -> Record (ticket : Optional (Int, Int, Int, Int, Int), versions : List (Int, Int, Int))
  empty : List (Int, Int, Int) is Empty
  request
    None then (ticket is request, versions is empty)
    Some issued then (ticket is request, versions is versions)

main-request-versions is fn (
  (tag : Int, object : Int, id : Int, offset : Int, count : Int),
  readers : (Optional (Int, Int, Int), Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  selected-main-versions ((object, id), readers)

pub inspection-main-read is fn (
  state : MainInspection,
  (checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), keys : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int)))
) -> Record (ticket : Optional (Int, Int, Int, Int, Int), versions : List (Int, Int, Int))
  request is inspection-request state
  empty : List (Int, Int, Int) is Empty
  request
    None then inspection-read (request, empty)
    Some issued then inspection-read (request, main-request-versions (issued, (current-reader (checked, keys main), keys retained)))

interpreter-read-versions is fn (
  (key : (Int, Int, List Int, Int, Int, Int, Int), bytes : List Int, offset : Int, count : Int),
  readers : ((Int, Int, Int), Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  two-reader-versions (key, readers)

table-versions is fn (
  (format : MainFormat, records : MainProgram, table : InterpreterTable, observed : List (Int, List Int)),
  readers : ((Int, Int, Int), Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  table
    ReadInterpreterTable fields then interpreter-read-versions (fields, readers)
    otherwise empty

peer-read-versions is fn (
  state : InterpreterInspection,
  readers : ((Int, Int, Int), Optional (Int, Int, List Int, Int, Int, Int, Int))
) -> List (Int, Int, Int)
  state
    InspectInterpreterTable fields then table-versions (fields, readers)
    otherwise pending-peer-versions (state, readers)

pub inspection-peer-read is fn (
  state : InterpreterInspection,
  (checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), keys : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int)))
) -> Record (ticket : Optional (Int, Int, Int, Int, Int), versions : List (Int, Int, Int))
  request is inspection-peer-request state
  empty : List (Int, Int, Int) is Empty
  current-reader (checked, keys main)
    None then inspection-read (request, empty)
    Some owner then inspection-read (request, peer-read-versions (state, (owner, keys retained)))

pub program-reader-versions is fn (
  files : ProgramFiles,
  (checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), keys : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int)))
) -> List (Int, Int, Int)
  empty : List (Int, Int, Int) is Empty
  current-reader (checked, keys main)
    None then empty
    Some owner then reader-versions (files, (owner, keys retained))

pub program-reader-inputs is fn (
  files : ProgramFiles,
  (checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), keys : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int)))
) -> Record (order : List (Int, Int), main : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), versions : List (Int, Int, Int))
  versions is program-reader-versions (files, (checked, keys))
  inputs is program-load-inputs (files, (current-reader (checked, keys main), keys retained))
  versions = (inputs versions)
    false then no-load-inputs ()
    true then inputs

# TK-DEC-613. A storage-backed load also needs the provider's complete
# current observation. Never disclose a partial set on disagreement.
pub program-backed-inputs is fn (
  files : ProgramFiles,
  (checked : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), keys : Record (main : Optional ((Int, Int, Int, Int, Int, Int), List Int, Int, Int, Int, Int), retained : Optional (Int, Int, List Int, Int, Int, Int, Int)), backing : List (Int, Int, Int))
) -> Record (order : List (Int, Int), main : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), interpreter : Optional (Int, Int, Int, Int, Int, Int, Int, List (Int, Int, Int, Int, Int, Int, Int)), versions : List (Int, Int, Int))
  inputs is program-reader-inputs (files, (checked, keys))
  (not (empty? backing)) and (backing = (inputs versions))
    false then no-load-inputs ()
    true then inputs
