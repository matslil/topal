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

consume is fn (
  (step : ProgramStep, bytes : List Int),
  (tag : Int, object : Int, description : Int, offset : Int, count : Int)
) -> ProgramStep
  none : Optional Int is None
  step
    ReadProgramFields image then fields (image, bytes)
    otherwise program-read (step, (tag = 3, (object, description), offset, count, Some bytes, none))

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
