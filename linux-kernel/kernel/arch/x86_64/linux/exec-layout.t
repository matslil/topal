use language (version is v0.1)
use library policy (version is v0.1)

# TK-LINUX-EXEC-VECTORS-001, LK-X64-EXEC-001. The selected owner has
# already admitted the executable. Offsets are relative to the new
# entry boundary. No address or application entry is constructed here.
pub StartupPlan is Union
  OtherOperation
  MissingCopyEvidence
  ExecError : Int
  VectorLayout : (List Int, List Int, List Int, (Int, Int))

# Keep the two null slots distinct from offsets, which start above
# the space reserved for the vectors and nineteen auxiliary pairs.
place is fn (
  (args : List (Int, Int), arg-bytes : List Int),
  (env : List (Int, Int), env-bytes : List Int)
) -> StartupPlan
  empty : List Int is Empty
  argc : Int is entry-count args
  with-count is empty append argc
  argv is args fold with-count { words, (at, length) } words append (544 + at)
  envp is env fold (argv append 0) { words, (at, length) } words append (800 + at)
  vectors is envp append 0
  aux-start is (entry-count vectors) * 8
  aux-end is aux-start + (19 * 16)
  fits is ((entry-count arg-bytes) <= 256) and ((entry-count env-bytes) <= 1024)
  fits and (aux-end <= 544)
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

select-call is fn (
  number : Nat,
  vectors : (Optional (List (List Int, Optional Boolean), Optional Boolean), Optional (List (List Int, Optional Boolean), Optional Boolean))
) -> StartupPlan
  policy static-linux-dispatch-v6 select-operation number
    Execute then copy-inputs vectors
    otherwise OtherOperation

pub plan-vectors is fn (
  word : Int,
  vectors : (Optional (List (List Int, Optional Boolean), Optional Boolean), Optional (List (List Int, Optional Boolean), Optional Boolean))
) -> StartupPlan
  (word >= 0) and (word < 18446744073709551616)
    false then MissingCopyEvidence
    true then select-call (Nat (word % 4294967296), vectors)

# TK-VFS-EXEC-COPY-001. A complete copy permits preparing a private
# filter. A known application error retains the current slots. There
# is no image decision for another operation or a missing observation.
pub filter-for-copy is fn (plan : StartupPlan) -> Optional Boolean
  absent : Optional Boolean is None
  plan
    VectorLayout data then Some true
    ExecError code then Some false
    otherwise absent
