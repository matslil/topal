use language (version is v0.1)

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
