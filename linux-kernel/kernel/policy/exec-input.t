use language (version is v0.1)

# TK-LINUX-EXEC-INPUT-001. This is the ordinary MMU path. The earlier
# static copy profile has independent vector bounds and error order.
pub InputSpace is Union
  UnreportedSpace
  InaccessibleString
  ExcessStrings
  StringSpace : (Int, Int)

quotient is fn ((whole : Int, remainder : Int)) -> Int
  whole

# The floor and ceiling are Linux byte limits. The per-string limit
# scales with the target page size independently of this calculation.
cap is fn (quarter : Int) -> Int
  quarter > 6291456
    true then 6291456
    false then quarter

allowance is fn (soft : Int) -> Int
  capped is cap (quotient (soft /% 4))
  capped < 131072
    true then 131072
    false then capped

charged-count is fn (argc : Int) -> Int
  argc = 0
    true then 1
    false then argc

pointer-charge is fn (
  (width : Int, page : Int, soft : Int, position : Int),
  (argc : Int, envc : Int)
) -> InputSpace
  cost is ((charged-count argc) + envc) * width
  space is (allowance soft) - cost
  excess is (argc > 2147483647) or (envc > 2147483647)
  excess or ((space <= 0) or (position < space))
    true then ExcessStrings
    false then StringSpace (space, page * 32)

unsigned? is fn (value : Int) -> Boolean
  (value >= 0) and (value < 18446744073709551616)

pub input-budget is fn (
  (width : Int, page : Int, soft : Int, position : Int),
  (argc : Int, envc : Int)
) -> InputSpace
  dimensions is (width > 0) and (page > 0)
  observations is (unsigned? soft) and (unsigned? position)
  counts is (argc >= 0) and (envc >= 0)
  dimensions and (observations and counts)
    false then UnreportedSpace
    true then pointer-charge ((width, page, soft, position), (argc, envc))

subtract-string is fn ((space : Int, maximum : Int, length : Int), terminated : Boolean) -> InputSpace
  terminated
    false then InaccessibleString
    true then charge-terminated ((space, maximum), length)

charge-terminated is fn ((space : Int, maximum : Int), length : Int) -> InputSpace
  length > space
    true then ExcessStrings
    false then StringSpace (space - length, maximum)

observe-end is fn ((space : Int, maximum : Int, length : Int), ending : Optional Boolean) -> InputSpace
  ending
    None then UnreportedSpace
    Some terminated then subtract-string ((space, maximum, length), terminated)

# A complete nonzero prefix at the per-string ceiling establishes
# excess without a further read. Otherwise termination comes first.
check-length is fn ((space : Int, maximum : Int), (prefix : Int, ending : Optional Boolean)) -> InputSpace
  prefix >= maximum
    true then ExcessStrings
    false then observe-end ((space, maximum, prefix + 1), ending)

pub charge-string is fn (budget : InputSpace, (prefix : Int, ending : Optional Boolean)) -> InputSpace
  budget
    StringSpace limits then checked-charge (limits, (prefix, ending))
    otherwise budget

checked-charge is fn ((space : Int, maximum : Int), (prefix : Int, ending : Optional Boolean)) -> InputSpace
  (prefix < 0) or ((space < 0) or (maximum <= 0))
    true then UnreportedSpace
    false then check-length ((space, maximum), (prefix, ending))

# Only the success arm carries copied data, in application order.
pub ExecInput is Union
  NoInputDecision
  InputReadFailed
  InputTooLarge
  OwnedInput : (List Int, List Int, List Int)

# A null vector and a reported empty vector both count as zero.
vector is fn (
  observed : Optional (List (List Int, Optional Boolean), Optional Boolean)
) -> (List (List Int, Optional Boolean), Optional Boolean)
  empty : List (List Int, Optional Boolean) is Empty
  observed
    None then (empty, Some true)
    Some entries then entries

slot-end is fn (terminated : Boolean, later : InputSpace) -> InputSpace
  terminated
    false then InaccessibleString
    true then later

final-slot is fn (ending : Optional Boolean, later : InputSpace) -> InputSpace
  ending
    None then UnreportedSpace
    Some terminated then slot-end (terminated, later)

# A non-null slot after the count ceiling has priority over the
# next slot. Otherwise a final slot failure precedes later decisions.
counted is fn ((length : Int, ending : Optional Boolean), later : InputSpace) -> InputSpace
  length > 2147483647
    true then ExcessStrings
    false then final-slot (ending, later)

check-prefix is fn (
  (space : Int, maximum : Int),
  (prefix : List Int, ending : Optional Boolean)
) -> InputSpace
  observed is prefix select-index (0 .. maximum)
  valid is observed fold true { ok, b } ok and ((b > 0) and (b < 256))
  valid
    false then UnreportedSpace
    true then charge-string (StringSpace (space, maximum), (entry-count observed, ending))

charge-entry is fn (prior : InputSpace, entry : (List Int, Optional Boolean)) -> InputSpace
  prior
    StringSpace limits then check-prefix (limits, entry)
    otherwise prior

charge-vector is fn (prior : InputSpace, rows : List (List Int, Optional Boolean)) -> InputSpace
  empty : List (List Int, Optional Boolean) is Empty
  backwards is rows fold empty { result, row } result prepend row
  backwards fold prior { result, row } charge-entry (result, row)

charge-arguments is fn (prior : InputSpace, args : List (List Int, Optional Boolean)) -> InputSpace
  empty? args
    true then charge-string (prior, (0, Some true))
    false then charge-vector (prior, args)

# Pack only a complete observation. The charge pass already checked
# each prefix byte and the terminator, including for an empty string.
pack is fn (rows : List (List Int, Optional Boolean)) -> List Int
  empty : List Int is Empty
  rows fold empty { result, (prefix, end) } result concat (prefix append 0)

normalize is fn (args : List (List Int, Optional Boolean)) -> List Int
  empty : List Int is Empty
  empty? args
    true then empty append 0
    false then pack args

complete-input is fn (
  status : InputSpace,
  (args : List (List Int, Optional Boolean), env : List (List Int, Optional Boolean), filename : List Int)
) -> ExecInput
  status
    UnreportedSpace then NoInputDecision
    InaccessibleString then InputReadFailed
    ExcessStrings then InputTooLarge
    StringSpace limits then OwnedInput (normalize args, pack env, filename)

copy-observed is fn (
  (shape : (Int, Int, Int, Int), filename : List Int, args : List (List Int, Optional Boolean), arg-end : Optional Boolean),
  (env : List (List Int, Optional Boolean), env-end : Optional Boolean)
) -> ExecInput
  argc : Int is entry-count args
  envc : Int is entry-count env
  budget is input-budget (shape, (argc, envc))
  after-arguments is counted ((envc, env-end), budget)
  slots is counted ((argc, arg-end), after-arguments)
  named is charge-string (slots, ((entry-count filename) - 1, Some true))
  variables is charge-vector (named, env)
  complete-input (charge-arguments (variables, args), (args, env, filename))

with-arguments is fn (
  (shape : (Int, Int, Int, Int), filename : List Int, envp : Optional (List (List Int, Optional Boolean), Optional Boolean)),
  (args : List (List Int, Optional Boolean), ending : Optional Boolean)
) -> ExecInput
  copy-observed ((shape, filename, args, ending), vector envp)

name-byte is fn ((valid : Boolean, ended : Boolean), value : Int) -> (Boolean, Boolean)
  octet is (value >= 0) and (value < 256)
  ((valid and (not ended)) and octet, value = 0)

# The name owner has already resolved this terminated pathname.
# An inconsistent report cannot supply an application error.
pub copy-input is fn (
  (shape : (Int, Int, Int, Int), filename : List Int),
  (argv : Optional (List (List Int, Optional Boolean), Optional Boolean), envp : Optional (List (List Int, Optional Boolean), Optional Boolean))
) -> ExecInput
  length : Int is entry-count filename
  size is (length > 1) and (length <= 4096)
  checked is filename fold (true, false) { state, value } name-byte (state, value)
  size and (checked = (true, true))
    false then NoInputDecision
    true then with-arguments ((shape, filename, envp), vector argv)
