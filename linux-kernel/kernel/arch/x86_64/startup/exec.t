use language (version is v0.1)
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

target? is fn ((object : Int, description : Int, size : Int)) -> Boolean
  ((object > 0) and (description > 0)) and (size > 0)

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
