use language (version is v0.1)
use library policy (version is v0.1)

# TK-X64-ELF-TABLE-001. A read designates an immutable file version.
# The resulting pathname still requires resolution and access checks.
pub ProgramStep is Union
  MissingProgramEvidence
  ProgramError : Int
  ReadProgramTable : ((Int, Int), Int, Int)
  ReadProgramName : ((Int, Int), Int, Int)
  NoProgramName : (Int, Int)
  ProgramName : ((Int, Int), List Int)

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

# The table has exactly the requested number of complete entries.
value is fn ((total : Int, scale : Int)) -> Int
  total

little is fn ((bytes : List Int, start : Int, width : Int)) -> Int
  field is bytes select-index (start .. (start + width))
  number is field fold (0, 1) { (n, scale), byte } (n + (scale * byte), scale * 256)
  value number

header is fn (bytes : List Int, at : Int) -> (Int, Int, Int)
  (little (bytes, at, 4), little (bytes, at + 8, 8), little (bytes, at + 32, 8))

request-name is fn (image : (Int, Int), (offset : Int, count : Int)) -> ProgramStep
  ReadProgramName (image, offset, count)

table is fn (image : (Int, Int), bytes : List Int) -> ProgramStep
  size : Int is entry-count bytes
  offsets is collect (0 iterate ({ i } i + 56) take-while ({ i } i < size))
  initial : List (Int, Int, Int) is Empty
  rows is offsets fold initial { state, at } state append (header (bytes, at))
  policy elf-interpreter select-interpreter (rows, 4096)
    NoInterpreter then NoProgramName image
    BadInterpreterSize then ProgramError (-8)
    InterpreterRange span then request-name (image, span)

name is fn (image : (Int, Int), bytes : List Int) -> ProgramStep
  policy elf-interpreter interpreter-name (bytes, 4096)
    None then ProgramError (-8)
    Some path then ProgramName (image, path)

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
    ReadProgramName request then confirm ((true, request), report)
    otherwise MissingProgramEvidence
